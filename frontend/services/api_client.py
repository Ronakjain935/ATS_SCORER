import logging
import os
import socket
from typing import Any, Dict, List, Optional
import requests

logger = logging.getLogger("api_client")


def get_backend_url() -> str:
    """
    Resolves backend URL with precedence:
    1. os.environ['BACKEND_URL']
    2. streamlit.secrets['BACKEND_URL']
    3. Default to empty or localhost
    """
    url = os.getenv("BACKEND_URL", "").strip()
    if not url:
        try:
            from frontend.services.backend_manager import has_streamlit_secrets
            if has_streamlit_secrets():
                import streamlit as st
                if "BACKEND_URL" in st.secrets:
                    url = str(st.secrets["BACKEND_URL"]).strip()
        except Exception:
            pass
    return url.rstrip("/")


BACKEND_URL = get_backend_url()


def is_remote_backend() -> bool:
    """Returns True if BACKEND_URL points to an external remote server (e.g. Render/Railway)."""
    url = get_backend_url().lower()
    return bool(url and "127.0.0.1" not in url and "localhost" not in url)


def is_local_backend_active(port: int = 8000, host: str = "127.0.0.1") -> bool:
    """Ultra-fast (0.05s) check if a local backend is actively listening on port 8000."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.05)
            return s.connect_ex((host, port)) == 0
    except Exception:
        return False


def _auth_headers(access_token: Optional[str] = None) -> Dict[str, str]:
    headers: Dict[str, str] = {}
    if access_token:
        headers["Authorization"] = f"Bearer {access_token}"
    return headers


def _get_current_user_id() -> Optional[str]:
    try:
        import streamlit as st
        return st.session_state.get("user_id")
    except Exception:
        return None


def analyze_resume(
    resume_file: Any,
    access_token: Optional[str] = None,
    job_description: str = "",
) -> Dict[str, Any]:
    """
    Analyzes resume against ATS criteria and optional job description.
    Tries remote/local API if available; otherwise uses fast embedded engine.
    """
    # 1. Try remote backend if configured
    if is_remote_backend():
        try:
            base_url = get_backend_url()
            url = f"{base_url}/api/v1/analyze-resume"
            headers = _auth_headers(access_token)
            files = _prepare_file_payload(resume_file)
            data = {"job_description": job_description or ""}
            response = requests.post(url, files=files, data=data, headers=headers, timeout=60)
            if response.status_code == 200:
                return response.json()
        except Exception as exc:
            logger.warning(f"Remote backend failed ({exc}) - falling back to embedded engine.")

    # 2. Try local backend if actively listening
    if is_local_backend_active():
        try:
            url = "http://127.0.0.1:8000/api/v1/analyze-resume"
            headers = _auth_headers(access_token)
            files = _prepare_file_payload(resume_file)
            data = {"job_description": job_description or ""}
            response = requests.post(url, files=files, data=data, headers=headers, timeout=60)
            if response.status_code == 200:
                return response.json()
        except Exception as exc:
            logger.warning(f"Local backend failed ({exc}) - falling back to embedded engine.")

    # 3. Direct In-Process Embedded Engine
    from frontend.services.embedded_engine import analyze_resume_embedded
    return analyze_resume_embedded(
        resume_file=resume_file,
        job_description=job_description,
        access_token=access_token,
        user_id=_get_current_user_id(),
    )


def _prepare_file_payload(resume_file: Any):
    filename = getattr(resume_file, "name", "resume.pdf")
    if hasattr(resume_file, "getvalue"):
        content = resume_file.getvalue()
    elif hasattr(resume_file, "read"):
        content = resume_file.read()
    else:
        content = bytes(resume_file)
    mime_type = getattr(resume_file, "type", None) or "application/octet-stream"
    return {"resume": (filename, content, mime_type)}


def generate_pdf(
    analysis: Dict[str, Any],
    access_token: Optional[str] = None,
) -> bytes:
    """Generates PDF audit report either via API or embedded engine."""
    if is_remote_backend() or is_local_backend_active():
        base = get_backend_url() if is_remote_backend() else "http://127.0.0.1:8000"
        try:
            url = f"{base}/api/v1/generate-pdf"
            headers = _auth_headers(access_token)
            headers["Content-Type"] = "application/json"
            response = requests.post(url, json=analysis, headers=headers, timeout=30)
            if response.status_code == 200:
                return response.content
        except Exception as exc:
            logger.warning(f"API PDF generation failed ({exc}) - falling back to embedded.")

    from frontend.services.embedded_engine import generate_pdf_embedded
    return generate_pdf_embedded(analysis)


def get_history(access_token: str) -> List[Dict[str, Any]]:
    """Retrieves user scan history either via API or direct Supabase client."""
    if is_remote_backend() or is_local_backend_active():
        base = get_backend_url() if is_remote_backend() else "http://127.0.0.1:8000"
        try:
            url = f"{base}/api/v1/history"
            headers = _auth_headers(access_token)
            response = requests.get(url, headers=headers, timeout=10)
            if response.status_code == 200:
                return response.json()
        except Exception as exc:
            logger.warning(f"API history failed ({exc}) - falling back to embedded.")

    user_id = _get_current_user_id()
    if not user_id:
        return []
    from frontend.services.embedded_engine import get_history_embedded
    return get_history_embedded(user_id, access_token=access_token)


def delete_history_entry(analysis_id: str, access_token: str) -> Dict[str, Any]:
    """Deletes an analysis record."""
    if is_remote_backend() or is_local_backend_active():
        base = get_backend_url() if is_remote_backend() else "http://127.0.0.1:8000"
        try:
            url = f"{base}/api/v1/history/{analysis_id}"
            headers = _auth_headers(access_token)
            response = requests.delete(url, headers=headers, timeout=10)
            if response.status_code == 200:
                return response.json()
        except Exception:
            pass

    user_id = _get_current_user_id()
    if not user_id:
        return {"status": "error", "message": "User not authenticated"}
    from frontend.services.embedded_engine import delete_history_embedded
    return delete_history_embedded(analysis_id, user_id, access_token=access_token)


def get_history_pdf(analysis_id: str, access_token: str) -> bytes:
    """Downloads historical analysis PDF."""
    if is_remote_backend() or is_local_backend_active():
        base = get_backend_url() if is_remote_backend() else "http://127.0.0.1:8000"
        try:
            url = f"{base}/api/v1/history/{analysis_id}/pdf"
            headers = _auth_headers(access_token)
            response = requests.get(url, headers=headers, timeout=20)
            if response.status_code == 200:
                return response.content
        except Exception:
            pass

    user_id = _get_current_user_id()
    if not user_id:
        raise ValueError("User not authenticated")
    from frontend.services.embedded_engine import get_history_pdf_embedded
    return get_history_pdf_embedded(analysis_id, user_id, access_token=access_token)


def check_health(timeout: float = 0.5) -> Dict[str, Any]:
    """Fast, non-blocking health check."""
    if is_remote_backend():
        try:
            url = f"{get_backend_url()}/health"
            res = requests.get(url, timeout=timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass

    if is_local_backend_active():
        try:
            res = requests.get("http://127.0.0.1:8000/health", timeout=timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass

    return {
        "status": "healthy",
        "mode": "embedded",
        "nlp_loaded": True,
        "embedder_loaded": True,
    }
