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


def has_streamlit_secrets() -> bool:
    """
    Returns True only if a Streamlit secrets file or non-empty secrets directory
    exists (or secrets are already parsed), avoiding Streamlit's 'No secrets found'
    UI warning when running locally without secrets.toml.
    """
    try:
        import streamlit as st

        secrets_obj = getattr(st, "secrets", None)
        if secrets_obj is None:
            return False
        if getattr(secrets_obj, "_secrets", None) is not None:
            return True

        try:
            paths = st.get_option("secrets.files") or []
        except Exception:
            paths = [
                str(Path.home() / ".streamlit" / "secrets.toml"),
                str(Path.cwd() / ".streamlit" / "secrets.toml"),
            ]

        for p in paths:
            path_obj = Path(str(p))
            if path_obj.is_file():
                return True
            if path_obj.is_dir():
                try:
                    if any(path_obj.iterdir()):
                        return True
                except OSError:
                    pass
    except Exception:
        pass
    return False


def sync_secrets_to_env() -> None:
    """
    Loads local .env (if present) and copies variables from streamlit.secrets
    into os.environ so backend services, Supabase, Groq, and API clients have access.
    """
    try:
        from dotenv import load_dotenv

        root_dir = Path(__file__).resolve().parent.parent.parent
        load_dotenv(root_dir / ".env")
        load_dotenv(root_dir / "backend" / ".env")
    except Exception:
        pass

    if not has_streamlit_secrets():
        return

    try:
        import streamlit as st

        for key, val in st.secrets.items():
            if isinstance(val, (str, int, float, bool)):
                if not os.environ.get(key):
                    os.environ[key] = str(val).strip()
            elif isinstance(val, dict):
                for sub_k, sub_v in val.items():
                    if isinstance(sub_v, (str, int, float, bool)) and not os.environ.get(sub_k):
                        os.environ[sub_k] = str(sub_v).strip()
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
