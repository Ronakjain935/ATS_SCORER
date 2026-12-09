import base64
from pathlib import Path
from types import SimpleNamespace
from typing import Optional

import streamlit as st
import streamlit.components.v1 as components

_COMPONENT_DIR = Path(__file__).resolve().parent
_mobile_uploader_component = components.declare_component(
    "mobile_file_uploader",
    path=str(_COMPONENT_DIR),
)


def mobile_file_uploader(
    title: str = "Tap to select your resume",
    hint: str = "PDF, DOCX, or TXT (max 5 MB)",
    max_bytes: int = 5 * 1024 * 1024,
    key: str = "mobile_resume_upload",
) -> Optional[SimpleNamespace]:
    """
    Mobile-safe file uploader that reads file bytes immediately in the browser
    via FileReader/arrayBuffer and transmits them over Streamlit's WebSocket.

    Avoids Android ERR_UPLOAD_FILE_CHANGED on content:// URIs and mobile
    _stcore/upload_file XSRF/CORS errors that show a red '!' in st.file_uploader.
    """
    state_key = f"_mobile_uploader_file_{key}"
    uid_key = f"_mobile_uploader_uid_{key}"

    existing = st.session_state.get(state_key)
    selected_name = getattr(existing, "name", "") if existing else ""
    selected_size = getattr(existing, "size", 0) if existing else 0

    val = _mobile_uploader_component(
        title=title,
        hint=hint,
        max_bytes=max_bytes,
        selected_name=selected_name,
        selected_size=selected_size,
        key=key,
        default=None,
    )

    if isinstance(val, dict):
        uid = val.get("uid")
        if uid and uid != st.session_state.get(uid_key):
            st.session_state[uid_key] = uid
            if val.get("cleared"):
                st.session_state.pop(state_key, None)
            elif val.get("data_b64"):
                try:
                    raw_bytes = base64.b64decode(val["data_b64"])
                    filename = str(val.get("name") or "resume.pdf")
                    mime_type = str(val.get("type") or "application/octet-stream")
                    st.session_state[state_key] = SimpleNamespace(
                        name=filename,
                        type=mime_type,
                        size=len(raw_bytes),
                        getvalue=lambda b=raw_bytes: b,
                    )
                except Exception as exc:
                    st.error(f"Could not decode uploaded file: {exc}")
                    st.session_state.pop(state_key, None)

    return st.session_state.get(state_key)


def clear_mobile_uploader(key: str = "mobile_resume_upload") -> None:
    """Clears the stored file for a mobile_file_uploader instance."""
    st.session_state.pop(f"_mobile_uploader_file_{key}", None)
