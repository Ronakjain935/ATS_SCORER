import os
from pathlib import Path
from typing import Any, Dict, Optional

try:
    from dotenv import load_dotenv

    root_dir = Path(__file__).resolve().parent.parent.parent
    load_dotenv(root_dir / ".env")
    load_dotenv(root_dir / "backend" / ".env")
except ImportError:
    pass

try:
    from supabase import create_client, Client
except ImportError:
    create_client = None
    Client = None

DEFAULT_CLOUD_URL = "https://atsscorer-rqq4g8jbt84njfoqwpdgfx.streamlit.app"

SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_KEY = os.getenv("SUPABASE_KEY", os.getenv("SUPABASE_ANON_KEY", ""))
AUTH_REDIRECTED_URL = os.getenv("AUTH_REDIRECTED_URL", DEFAULT_CLOUD_URL)

_client: Optional[Any] = None
_client_config: tuple[str, str] = ("", "")
_google_enabled: Optional[bool] = None


def get_supabase_url() -> str:
    return os.getenv("SUPABASE_URL", SUPABASE_URL).strip()


def get_supabase_key() -> str:
    return (
        os.getenv("SUPABASE_KEY", "")
        or os.getenv("SUPABASE_ANON_KEY", "")
        or SUPABASE_KEY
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
    global _client, _client_config
    url = get_supabase_url()
    key = get_supabase_key()
    if not create_client or not url or not key:
        return None
    if _client is None or _client_config != (url, key):
        try:
            _client = create_client(url, key)
            _client_config = (url, key)
        except Exception:
            _client = None
            _client_config = ("", "")
    return _client


def _extract_error(exc: Exception) -> str:
    msg = getattr(exc, "message", None) or str(exc)
    return msg.strip() or "Authentication request failed."


def _session_payload(res: Any, fallback_email: Optional[str] = None) -> Dict[str, Any]:
    user = getattr(res, "user", None)
    session = getattr(res, "session", None)
    user_meta = getattr(user, "user_metadata", None) or {}
    return {
        "access_token": session.access_token,
        "refresh_token": session.refresh_token,
        "user_id": user.id if user else None,
        "email": (user.email if user and user.email else fallback_email),
        "full_name": user_meta.get("full_name", "") if isinstance(user_meta, dict) else "",
    }


def sign_in_with_password(email: str, password: str) -> Dict[str, Any]:
    client = get_client()
    if not client:
        return {"error": "Supabase client not initialized. Check your SUPABASE_URL and SUPABASE_KEY."}

    clean_email = email.strip()
    try:
        res = client.auth.sign_in_with_password({"email": clean_email, "password": password})
        if res and res.session:
            return _session_payload(res, clean_email)
        return {"error": "Invalid login response from server."}
    except Exception as exc:
        msg = _extract_error(exc)
        low = msg.lower()
        if "email not confirmed" in low:
            return {
                "error": f"Your email ({clean_email}) is not confirmed yet. Please check your inbox or resend the verification email.",
                "unconfirmed_email": clean_email,
            }
        if "invalid login credentials" in low:
            return {"error": "Invalid email or password. If you just signed up, make sure you verified your email first."}
        return {"error": msg}


def sign_up_with_password(
    email: str,
    password: str,
    full_name: str = "",
) -> Dict[str, Any]:
    client = get_client()
    if not client:
        return {"error": "Supabase client not initialized. Check your SUPABASE_URL and SUPABASE_KEY."}

    clean_email = email.strip()
    options: Dict[str, Any] = {"email_redirect_to": get_redirect_url()}
    if full_name.strip():
        options["data"] = {"full_name": full_name.strip()}

    try:
        res = client.auth.sign_up({
            "email": clean_email,
            "password": password,
            "options": options,
        })
        if res and res.session:
            return _session_payload(res, clean_email)

        # Supabase returns an empty identities list when an account with this
        # email already exists and email confirmation is enabled.
        user = getattr(res, "user", None)
        identities = getattr(user, "identities", None)
        if user is not None and identities is not None and len(identities) == 0:
            return {
                "error": f"An account with {clean_email} already exists. Please sign in or reset your password.",
                "already_registered": True,
            }

        return {
            "pending_confirmation": True,
            "email": clean_email,
        }
    except Exception as exc:
        return {"error": _extract_error(exc)}


def resend_confirmation_email(email: str) -> Dict[str, Any]:
    client = get_client()
    if not client:
        return {"error": "Supabase client not initialized."}

    clean_email = email.strip()
    try:
        client.auth.resend({
            "type": "signup",
            "email": clean_email,
            "options": {"email_redirect_to": get_redirect_url()},
        })
        return {"sent": True, "email": clean_email}
    except Exception as exc:
        return {"error": _extract_error(exc)}


def verify_email_otp(email: str, token: str, otp_type: str = "signup") -> Dict[str, Any]:
    client = get_client()
    if not client:
        return {"error": "Supabase client not initialized."}

    clean_email = email.strip()
    clean_token = token.strip()
    # Try requested type first, then fall back to 'email' OTP type if needed
    candidate_types = [otp_type] if otp_type == "email" else [otp_type, "email"]
    last_error = "Invalid or expired verification code."
    for t in candidate_types:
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
    return {"error": last_error}


def verify_token_hash(token_hash: str, otp_type: str = "signup") -> Dict[str, Any]:
    client = get_client()
    if not client:
        return {"error": "Supabase client not initialized."}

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


def send_magic_link(email: str) -> Dict[str, Any]:
    client = get_client()
    if not client:
        return {"error": "Supabase client not initialized."}

    clean_email = email.strip()
    try:
        client.auth.sign_in_with_otp({
            "email": clean_email,
            "options": {
                "email_redirect_to": get_redirect_url(),
                "should_create_user": True,
            },
        })
        return {"sent": True, "email": clean_email}
    except Exception as exc:
        return {"error": _extract_error(exc)}


def send_password_reset_email(email: str) -> Dict[str, Any]:
    client = get_client()
    if not client:
        return {"error": "Supabase client not initialized."}

    clean_email = email.strip()
    try:
        client.auth.reset_password_for_email(
            clean_email,
            options={"redirect_to": get_redirect_url()},
        )
        return {"sent": True, "email": clean_email}
    except Exception as exc:
        return {"error": _extract_error(exc)}


def update_password(new_password: str, access_token: str = "", refresh_token: str = "") -> Dict[str, Any]:
    client = get_client()
    if not client:
        return {"error": "Supabase client not initialized."}

    try:
        if access_token and refresh_token:
            client.auth.set_session(access_token, refresh_token)
        res = client.auth.update_user({"password": new_password})
        if res and getattr(res, "user", None):
            return {"updated": True, "email": getattr(res.user, "email", None)}
        return {"error": "Could not update password."}
    except Exception as exc:
        return {"error": _extract_error(exc)}


def sign_out() -> None:
    client = get_client()
    if client:
        try:
            client.auth.sign_out()
        except Exception:
            pass


def exchange_code_for_session(code: str) -> Dict[str, Any]:
    client = get_client()
    if not client:
        return {"error": "Supabase client not initialized."}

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
        import httpx

        resp = httpx.get(f"{url.rstrip('/')}/auth/v1/settings", headers={"apikey": key}, timeout=3.0)
        if resp.status_code == 200:
            data = resp.json()
            _google_enabled = bool(data.get("external", {}).get("google", False))
            return _google_enabled
    except Exception:
        pass
    _google_enabled = False
    return False


def google_oauth_url() -> Dict[str, Any]:
    client = get_client()
    if not client:
        return {"error": "Supabase client not initialized."}

    if not is_google_provider_enabled():
        return {
            "error": "Google Sign-In is not enabled in your Supabase project."
        }

    try:
        res = client.auth.sign_in_with_oauth({
            "provider": "google",
            "options": {
                "redirect_to": get_redirect_url(),
            },
        })
        if hasattr(res, "url") and res.url:
            return {"url": res.url}
        elif isinstance(res, dict) and "url" in res:
            return {"url": res["url"]}
        return {"error": "OAuth redirect URL could not be generated."}
    except Exception as exc:
        err_msg = _extract_error(exc)
        if "Unsupported provider" in err_msg or "provider is not enabled" in err_msg:
            err_msg = "Google sign-in is not enabled in your Supabase project (Authentication -> Providers -> Google)."
        return {"error": err_msg}
