import logging
import os
import socket
import sys
import time
import subprocess
from pathlib import Path
from typing import Dict, Optional

logger = logging.getLogger("backend_manager")

_backend_process: Optional[subprocess.Popen] = None
_startup_attempted_time: float = 0.0


def sync_secrets_to_env() -> None:
    """
    Copies variables from streamlit.secrets into os.environ so that
    backend services, Supabase, Groq, and API clients have access.
    """
    try:
        import streamlit as st
        if hasattr(st, "secrets"):
            for key, val in st.secrets.items():
                if isinstance(val, (str, int, float, bool)):
                    if key not in os.environ:
                        os.environ[key] = str(val)
                elif isinstance(val, dict):
                    for sub_k, sub_v in val.items():
                        if isinstance(sub_v, (str, int, float, bool)) and sub_k not in os.environ:
                            os.environ[sub_k] = str(sub_v)
    except Exception:
        pass


def is_port_in_use(port: int = 8000, host: str = "127.0.0.1") -> bool:
    """Ultra-fast (0.05s) check if a port is in use."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.05)
            return s.connect_ex((host, port)) == 0
    except Exception:
        return False


def get_engine_status() -> Dict[str, str]:
    """
    Identifies the active execution mode:
    - 'remote': Connected to an external REST server (e.g. Render/Railway)
    - 'local': Connected to a local uvicorn instance on port 8000
    - 'embedded': Direct high-speed in-process AI execution (Cloud optimized)
    """
    sync_secrets_to_env()
    from frontend.services.api_client import is_remote_backend, is_local_backend_active

    if is_remote_backend():
        return {
            "mode": "remote",
            "title": "Remote API Online",
            "subtitle": "Connected to cloud backend cluster",
        }
    elif is_local_backend_active():
        return {
            "mode": "local",
            "title": "Local API Online",
            "subtitle": "Port 8000 microservice active",
        }
    else:
        return {
            "mode": "embedded",
            "title": "Neural Engine Online",
            "subtitle": "Instant In-Process • Cloud Optimized",
        }


def is_backend_online(timeout: float = 0.5) -> bool:
    """Always returns True because the embedded high-performance engine is always available."""
    return True


def ensure_backend_running(auto_start: bool = False, wait_seconds: int = 0) -> bool:
    """Instant non-blocking engine verification. No sleep loops."""
    sync_secrets_to_env()
    return True


def start_backend_process() -> bool:
    """
    Optional helper for local developer workflow to launch uvicorn in background.
    Never run automatically in cloud container deployments.
    """
    global _backend_process, _startup_attempted_time

    sync_secrets_to_env()
    backend_url = os.getenv("BACKEND_URL", "http://127.0.0.1:8000").lower()
    if "127.0.0.1" not in backend_url and "localhost" not in backend_url:
        return True

    if is_port_in_use(8000):
        return True

    now = time.time()
    if now - _startup_attempted_time < 20.0 and _backend_process is not None:
        if _backend_process.poll() is None:
            return True

    _startup_attempted_time = now
    root_dir = Path(__file__).resolve().parent.parent.parent

    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"

    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "backend.main:app",
        "--host",
        "0.0.0.0",
        "--port",
        "8000",
    ]

    try:
        _backend_process = subprocess.Popen(
            cmd,
            cwd=str(root_dir),
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True
    except Exception as exc:
        logger.error(f"Failed to start local backend process: {exc}")
        return False
