import logging
import os
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import requests

logger = logging.getLogger("supabase_client")

try:
    from dotenv import load_dotenv

    root_dir = Path(__file__).resolve().parent.parent.parent
    load_dotenv(root_dir / ".env")
    load_dotenv(root_dir / "backend" / ".env")
except ImportError:
    pass

try:
    from supabase import create_client, Client
    _IMPORT_ERROR = ""
except Exception as exc:
    create_client = None
    Client = None
    _IMPORT_ERROR = str(exc)

DEFAULT_CLOUD_URL = "https://atsscorer-rqq4g8jbt84njfoqwpdgfx.streamlit.app"
DEFAULT_SUPABASE_URL = "https://rukvjquzujuehnihaivi.supabase.co"
DEFAULT_SUPABASE_PUBLISHABLE_KEY = "sb_publishable_u-f-YLrNpvKML7-_pFF-aw_0aGtFWGG"

SUPABASE_URL = (
    os.getenv("SUPABASE_URL", "")
    or os.getenv("NEXT_PUBLIC_SUPABASE_URL", "")
    or DEFAULT_SUPABASE_URL
)
SUPABASE_KEY = (
    os.getenv("SUPABASE_KEY", "")
    or os.getenv("SUPABASE_ANON_KEY", "")
    or os.getenv("SUPABASE_PUBLISHABLE_KEY", "")
    or os.getenv("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY", "")
    or os.getenv("NEXT_PUBLIC_SUPABASE_ANON_KEY", "")
    or DEFAULT_SUPABASE_PUBLISHABLE_KEY
)
AUTH_REDIRECTED_URL = os.getenv("AUTH_REDIRECTED_URL", DEFAULT_CLOUD_URL)

_client: Optional[Any] = None
_client_config: tuple[str, str] = ("", "")
_client_error: str = _IMPORT_ERROR
_google_enabled: Optional[bool] = None


def get_supabase_url() -> str:
    return (
        os.getenv("SUPABASE_URL", "")
        or os.getenv("NEXT_PUBLIC_SUPABASE_URL", "")
        or SUPABASE_URL
        or DEFAULT_SUPABASE_URL
    ).strip().rstrip("/")


def get_supabase_key() -> str:
    return (
        os.getenv("SUPABASE_KEY", "")
        or os.getenv("SUPABASE_ANON_KEY", "")
        or os.getenv("SUPABASE_PUBLISHABLE_KEY", "")
        or os.getenv("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY", "")
        or os.getenv("NEXT_PUBLIC_SUPABASE_ANON_KEY", "")
        or SUPABASE_KEY
        or DEFAULT_SUPABASE_PUBLISHABLE_KEY
    ).strip()


def is_configured() -> bool:
    return bool(get_supabase_url() and get_supabase_key())


def get_redirect_url() -> str:
    """Resolve redirect URL for email verification, magic links, and OAuth."""
    explicit = os.getenv("AUTH_REDIRECTED_URL", "").strip()
    if explicit:
        return explicit

    try:
        import streamlit as st

        headers = getattr(getattr(st, "context", None), "headers", None)
        if headers:
            host = headers.get("Host") or headers.get("host") or ""
            if host:
                scheme = "http" if ("localhost" in host or "127.0.0.1" in host) else "https"
                return f"{scheme}://{host}"
    except Exception:
        pass

    return AUTH_REDIRECTED_URL or DEFAULT_CLOUD_URL


def get_client() -> Optional[Any]:
    global _client, _client_config, _client_error
    url = get_supabase_url()
    key = get_supabase_key()
    if not create_client or not url or not key:
        return None
    if _client is None or _client_config != (url, key):
        try:
            _client = create_client(url, key)
            _client_config = (url, key)
            _client_error = ""
        except Exception as exc:
            _client = None
            _client_config = ("", "")
            _client_error = str(exc)
            logger.warning(f"Supabase SDK init failed ({exc}); using GoTrue REST fallback.")
    return _client


def _extract_error(exc: Exception) -> str:
    msg = getattr(exc, "message", None) or str(exc)
    return msg.strip() or "Authentication request failed."


def _format_login_error(msg: str, email: str) -> Dict[str, Any]:
    low = msg.lower()
    if "email not confirmed" in low:
        return {
            "error": f"Your email ({email}) is not confirmed yet. Please check your inbox or resend the verification email.",
            "unconfirmed_email": email,
        }
    if "invalid login credentials" in low:
        return {"error": "Invalid email or password. If you just signed up, make sure you verified your email first."}
    return {"error": msg}


def _session_payload(res: Any, fallback_email: Optional[str] = None) -> Dict[str, Any]:
    user = getattr(res, "user", None)
    session = getattr(res, "session", None)
    user_meta = getattr(user, "user_metadata", None) or {}
    return {
        "access_token": getattr(session, "access_token", None),
        "refresh_token": getattr(session, "refresh_token", None),
        "user_id": getattr(user, "id", None),
        "email": getattr(user, "email", None) or fallback_email,
        "full_name": user_meta.get("full_name", "") if isinstance(user_meta, dict) else "",
    }


def _rest_session_payload(data: Dict[str, Any], fallback_email: Optional[str] = None) -> Dict[str, Any]:
    user = data.get("user") or {}
    user_meta = user.get("user_metadata") or {}
    return {
        "access_token": data.get("access_token"),
        "refresh_token": data.get("refresh_token"),
        "user_id": user.get("id"),
        "email": user.get("email") or fallback_email,
        "full_name": user_meta.get("full_name", "") if isinstance(user_meta, dict) else "",
    }


def _rest_request(
    method: str,
    path: str,
    body: Optional[Dict[str, Any]] = None,
    params: Optional[Dict[str, str]] = None,
    bearer_token: Optional[str] = None,
) -> tuple[int, Dict[str, Any]]:
    url = get_supabase_url()
    key = get_supabase_key()
    if not url or not key:
        return 0, {"msg": "Supabase credentials missing (SUPABASE_URL / SUPABASE_KEY)."}

    endpoint = f"{url}/auth/v1/{path.lstrip('/')}"
    headers = {
        "apikey": key,
        "Authorization": f"Bearer {bearer_token or key}",
        "Content-Type": "application/json",
    }
    try:
        resp = requests.request(
            method,
            endpoint,
            json=body,
            params=params,
            headers=headers,
            timeout=15,
        )
        try:
            payload = resp.json() if resp.content else {}
        except ValueError:
            payload = {"msg": resp.text or f"HTTP {resp.status_code}"}
        return resp.status_code, payload if isinstance(payload, dict) else {}
    except Exception as exc:
        return 0, {"msg": str(exc)}


def _rest_error_message(payload: Dict[str, Any], fallback: str = "Authentication request failed.") -> str:
    return (
        payload.get("msg")
        or payload.get("error_description")
        or payload.get("message")
        or payload.get("error")
        or fallback
    )


def sign_in_with_password(email: str, password: str) -> Dict[str, Any]:
    if not is_configured():
        return {"error": "Supabase is not configured. Check your SUPABASE_URL and SUPABASE_KEY."}

    clean_email = email.strip()
    client = get_client()
    if client is not None:
        try:
            res = client.auth.sign_in_with_password({"email": clean_email, "password": password})
            if res and res.session:
                return _session_payload(res, clean_email)
            return {"error": "Invalid login response from server."}
        except Exception as exc:
            return _format_login_error(_extract_error(exc), clean_email)

    status, data = _rest_request(
        "POST",
        "token",
        body={"email": clean_email, "password": password},
        params={"grant_type": "password"},
    )
    if 200 <= status < 300 and data.get("access_token"):
        return _rest_session_payload(data, clean_email)
    return _format_login_error(_rest_error_message(data), clean_email)


def sign_up_with_password(
    email: str,
    password: str,
    full_name: str = "",
) -> Dict[str, Any]:
    if not is_configured():
        return {"error": "Supabase is not configured. Check your SUPABASE_URL and SUPABASE_KEY."}

    clean_email = email.strip()
    redirect_to = get_redirect_url()
    user_data = {"full_name": full_name.strip()} if full_name.strip() else {}

    client = get_client()
    if client is not None:
        options: Dict[str, Any] = {"email_redirect_to": redirect_to}
        if user_data:
            options["data"] = user_data
        try:
            res = client.auth.sign_up({
                "email": clean_email,
                "password": password,
                "options": options,
            })
            if res and res.session:
                return _session_payload(res, clean_email)

            user = getattr(res, "user", None)
            identities = getattr(user, "identities", None)
            if user is not None and identities is not None and len(identities) == 0:
                return {
                    "error": f"An account with {clean_email} already exists. Please sign in or reset your password.",
                    "already_registered": True,
                }
            return {"pending_confirmation": True, "email": clean_email}
        except Exception as exc:
            return {"error": _extract_error(exc)}

    body: Dict[str, Any] = {"email": clean_email, "password": password}
    if user_data:
        body["data"] = user_data
    status, data = _rest_request(
        "POST",
        "signup",
        body=body,
        params={"redirect_to": redirect_to} if redirect_to else None,
    )
    if 200 <= status < 300:
        if data.get("access_token"):
            return _rest_session_payload(data, clean_email)
        user_obj = data.get("user") if isinstance(data.get("user"), dict) else data
        identities = user_obj.get("identities") if isinstance(user_obj, dict) else None
        if isinstance(identities, list) and len(identities) == 0:
            return {
                "error": f"An account with {clean_email} already exists. Please sign in or reset your password.",
                "already_registered": True,
            }
        return {"pending_confirmation": True, "email": clean_email}
    return {"error": _rest_error_message(data)}


def resend_confirmation_email(email: str) -> Dict[str, Any]:
    if not is_configured():
        return {"error": "Supabase is not configured. Check your SUPABASE_URL and SUPABASE_KEY."}

    clean_email = email.strip()
    redirect_to = get_redirect_url()
    client = get_client()
    if client is not None:
        try:
            client.auth.resend({
                "type": "signup",
                "email": clean_email,
                "options": {"email_redirect_to": redirect_to},
            })
            return {"sent": True, "email": clean_email}
        except Exception as exc:
            return {"error": _extract_error(exc)}

    status, data = _rest_request(
        "POST",
        "resend",
        body={"type": "signup", "email": clean_email},
        params={"redirect_to": redirect_to} if redirect_to else None,
    )
    if 200 <= status < 300:
        return {"sent": True, "email": clean_email}
    return {"error": _rest_error_message(data)}


def verify_email_otp(email: str, token: str, otp_type: str = "signup") -> Dict[str, Any]:
    if not is_configured():
        return {"error": "Supabase is not configured. Check your SUPABASE_URL and SUPABASE_KEY."}

    clean_email = email.strip()
    clean_token = token.strip()
    candidate_types = [otp_type] if otp_type == "email" else [otp_type, "email"]
    last_error = "Invalid or expired verification code."

    client = get_client()
    for t in candidate_types:
        if client is not None:
            try:
                res = client.auth.verify_otp({
                    "email": clean_email,
                    "token": clean_token,
                    "type": t,
                })
                if res and res.session:
                    return _session_payload(res, clean_email)
                if res and getattr(res, "user", None):
                    return {"verified_no_session": True, "email": clean_email}
            except Exception as exc:
                last_error = _extract_error(exc)
        else:
            status, data = _rest_request(
                "POST",
                "verify",
                body={"email": clean_email, "token": clean_token, "type": t},
            )
            if 200 <= status < 300:
                if data.get("access_token"):
                    return _rest_session_payload(data, clean_email)
                return {"verified_no_session": True, "email": clean_email}
            last_error = _rest_error_message(data, last_error)
    return {"error": last_error}


def verify_token_hash(token_hash: str, otp_type: str = "signup") -> Dict[str, Any]:
    if not is_configured():
        return {"error": "Supabase is not configured."}

    client = get_client()
    if client is not None:
        try:
            res = client.auth.verify_otp({
                "token_hash": token_hash,
                "type": otp_type,
            })
            if res and res.session:
                payload = _session_payload(res)
                payload["otp_type"] = otp_type
                return payload
            if res and getattr(res, "user", None):
                return {
                    "verified_no_session": True,
                    "email": getattr(res.user, "email", None),
                    "otp_type": otp_type,
                }
            return {"error": "Verification link is invalid or has expired."}
        except Exception as exc:
            return {"error": _extract_error(exc)}

    status, data = _rest_request(
        "POST",
        "verify",
        body={"token_hash": token_hash, "type": otp_type},
    )
    if 200 <= status < 300:
        if data.get("access_token"):
            payload = _rest_session_payload(data)
            payload["otp_type"] = otp_type
            return payload
        user = data.get("user") or {}
        return {
            "verified_no_session": True,
            "email": user.get("email") if isinstance(user, dict) else None,
            "otp_type": otp_type,
        }
    return {"error": _rest_error_message(data, "Verification link is invalid or has expired.")}


def send_magic_link(email: str) -> Dict[str, Any]:
    if not is_configured():
        return {"error": "Supabase is not configured."}

    clean_email = email.strip()
    redirect_to = get_redirect_url()
    client = get_client()
    if client is not None:
        try:
            client.auth.sign_in_with_otp({
                "email": clean_email,
                "options": {
                    "email_redirect_to": redirect_to,
                    "should_create_user": True,
                },
            })
            return {"sent": True, "email": clean_email}
        except Exception as exc:
            return {"error": _extract_error(exc)}

    status, data = _rest_request(
        "POST",
        "otp",
        body={"email": clean_email, "create_user": True},
        params={"redirect_to": redirect_to} if redirect_to else None,
    )
    if 200 <= status < 300:
        return {"sent": True, "email": clean_email}
    return {"error": _rest_error_message(data)}


def send_password_reset_email(email: str) -> Dict[str, Any]:
    if not is_configured():
        return {"error": "Supabase is not configured."}

    clean_email = email.strip()
    redirect_to = get_redirect_url()
    client = get_client()
    if client is not None:
        try:
            client.auth.reset_password_for_email(
                clean_email,
                options={"redirect_to": redirect_to},
            )
            return {"sent": True, "email": clean_email}
        except Exception as exc:
            return {"error": _extract_error(exc)}

    status, data = _rest_request(
        "POST",
        "recover",
        body={"email": clean_email},
        params={"redirect_to": redirect_to} if redirect_to else None,
    )
    if 200 <= status < 300:
        return {"sent": True, "email": clean_email}
    return {"error": _rest_error_message(data)}


def update_password(new_password: str, access_token: str = "", refresh_token: str = "") -> Dict[str, Any]:
    if not is_configured():
        return {"error": "Supabase is not configured."}

    client = get_client()
    if client is not None:
        try:
            if access_token and refresh_token:
                client.auth.set_session(access_token, refresh_token)
            res = client.auth.update_user({"password": new_password})
            if res and getattr(res, "user", None):
                return {"updated": True, "email": getattr(res.user, "email", None)}
            return {"error": "Could not update password."}
        except Exception as exc:
            return {"error": _extract_error(exc)}

    if not access_token:
        return {"error": "Missing recovery session token."}
    status, data = _rest_request(
        "PUT",
        "user",
        body={"password": new_password},
        bearer_token=access_token,
    )
    if 200 <= status < 300:
        return {"updated": True, "email": data.get("email")}
    return {"error": _rest_error_message(data, "Could not update password.")}


def sign_out() -> None:
    client = get_client()
    if client:
        try:
            client.auth.sign_out()
        except Exception:
            pass


def exchange_code_for_session(code: str) -> Dict[str, Any]:
    client = get_client()
    if client is None:
        return {"error": "OAuth code exchange requires the supabase client SDK."}

    try:
        res = client.auth.exchange_code_for_session({"auth_code": code})
        if res and res.session:
            return _session_payload(res)
        return {"error": "Failed to exchange auth code for session."}
    except Exception as exc:
        return {"error": _extract_error(exc)}


def is_google_provider_enabled() -> bool:
    global _google_enabled
    if _google_enabled is not None:
        return _google_enabled
    url = get_supabase_url()
    key = get_supabase_key()
    if not url or not key:
        _google_enabled = False
        return False
    try:
        resp = requests.get(f"{url}/auth/v1/settings", headers={"apikey": key}, timeout=3.0)
        if resp.status_code == 200:
            data = resp.json()
            _google_enabled = bool(data.get("external", {}).get("google", False))
            return _google_enabled
    except Exception:
        pass
    _google_enabled = False
    return False


def google_oauth_url() -> Dict[str, Any]:
    if not is_configured():
        return {"error": "Supabase is not configured."}

    if not is_google_provider_enabled():
        return {"error": "Google Sign-In is not enabled in your Supabase project."}

    redirect_to = get_redirect_url()
    client = get_client()
    if client is not None:
        try:
            res = client.auth.sign_in_with_oauth({
                "provider": "google",
                "options": {"redirect_to": redirect_to},
            })
            if hasattr(res, "url") and res.url:
                return {"url": res.url}
            elif isinstance(res, dict) and "url" in res:
                return {"url": res["url"]}
        except Exception as exc:
            err_msg = _extract_error(exc)
            if "Unsupported provider" in err_msg or "provider is not enabled" in err_msg:
                return {"error": "Google sign-in is not enabled in your Supabase project."}
            return {"error": err_msg}

    query = urlencode({"provider": "google", "redirect_to": redirect_to})
    return {"url": f"{get_supabase_url()}/auth/v1/authorize?{query}"}


def sync_user_profile(
    user_id: Optional[str],
    email: Optional[str],
    full_name: str = "",
    access_token: Optional[str] = None,
) -> None:
    """Non-blocking upsert of user profile into public.user_profiles."""
    if not user_id or not access_token or not is_configured():
        return
    url = get_supabase_url()
    key = get_supabase_key()
    payload: Dict[str, Any] = {"id": user_id}
    if email:
        payload["email"] = email
    if full_name:
        payload["full_name"] = full_name
    try:
        requests.post(
            f"{url}/rest/v1/user_profiles",
            params={"on_conflict": "id"},
            headers={
                "apikey": key,
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
                "Prefer": "resolution=merge-duplicates,return=minimal",
            },
            json=payload,
            timeout=4.0,
        )
    except Exception:
        pass
