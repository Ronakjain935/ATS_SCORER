import streamlit as st
import sys
from pathlib import Path

# Put the repo root on sys.path so `from frontend.views import ...` resolves
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from frontend.services import backend_manager, supabase_client


def load_css():
    """Load custom CSS safely."""
    try:
        css_path = Path(__file__).parent / 'assets' / 'styles.css'
        if css_path.exists():
            with open(css_path, 'r', encoding='utf-8', errors='ignore') as f:
                return f'<style>{f.read()}</style>'
    except Exception:
        pass
    return ''


def _init_session_state() -> None:
    defaults = [
        ("access_token", None),
        ("refresh_token", None),
        ("user_id", None),       # Supabase auth user id (uuid); also used by api_client
        ("user_email", None),
        ("user_name", ""),
        ("guest_mode", False),
        ("pending_confirmation_email", None),
        ("pending_otp_type", "signup"),
        ("pending_password_reset", False),
        ("unconfirmed_email", None),
        ("auth_error", None),
        ("auth_info", None),
        ("current_view", "landing"),
    ]
    for key, default in defaults:
        if key not in st.session_state:
            st.session_state[key] = default


def _handle_auth_callbacks() -> None:
    """Process OAuth, email confirmation, magic link, or password-reset query params."""
    if "error_description" in st.query_params or "error" in st.query_params:
        err = st.query_params.get("error_description") or st.query_params.get("error")
        st.query_params.clear()
        st.session_state.auth_error = f"Authentication failed: {err}"
        st.rerun()

    if not st.session_state.access_token and "code" in st.query_params:
        result = supabase_client.exchange_code_for_session(st.query_params["code"])
        st.query_params.clear()
        if "error" in result:
            st.session_state.auth_error = f"Sign-in failed: {result['error']}"
        else:
            st.session_state.access_token = result.get("access_token")
            st.session_state.refresh_token = result.get("refresh_token")
            st.session_state.user_id = result.get("user_id")
            st.session_state.user_email = result.get("email")
            st.session_state.user_name = result.get("full_name", "")
            st.session_state.guest_mode = False
            st.session_state.pending_confirmation_email = None
        st.rerun()

    if not st.session_state.access_token and "token_hash" in st.query_params:
        token_hash = st.query_params["token_hash"]
        otp_type = st.query_params.get("type", "signup")
        result = supabase_client.verify_token_hash(token_hash, otp_type=otp_type)
        st.query_params.clear()
        if "error" in result:
            st.session_state.auth_error = f"Email verification failed: {result['error']}"
        elif otp_type == "recovery" and result.get("access_token"):
            st.session_state.pending_password_reset = True
            st.session_state.recovery_access_token = result.get("access_token")
            st.session_state.recovery_refresh_token = result.get("refresh_token")
            st.session_state.user_id = result.get("user_id")
            st.session_state.user_email = result.get("email")
        elif result.get("verified_no_session"):
            st.session_state.pending_confirmation_email = None
            st.session_state.auth_info = "Email verified! Please sign in with your password."
        else:
            st.session_state.access_token = result.get("access_token")
            st.session_state.refresh_token = result.get("refresh_token")
            st.session_state.user_id = result.get("user_id")
            st.session_state.user_email = result.get("email")
            st.session_state.user_name = result.get("full_name", "")
            st.session_state.guest_mode = False
            st.session_state.pending_confirmation_email = None
        st.rerun()


def main():
    # Sync secrets & .env before checking auth configuration
    backend_manager.sync_secrets_to_env()
    _init_session_state()

    supabase_configured = supabase_client.is_configured()
    is_authenticated = (
        bool(st.session_state.access_token)
        or (bool(st.session_state.guest_mode) and not supabase_configured)
    ) and not bool(st.session_state.pending_password_reset)

    # Configure page
    try:
        st.set_page_config(
            page_title="ATS Resume Scorer",
            page_icon="🎯",
            layout="wide",
            initial_sidebar_state="expanded" if is_authenticated else "collapsed",
        )
    except Exception:
        pass

    # Process any email verification / OAuth redirect params
    _handle_auth_callbacks()

    # Apply CSS
    st.markdown(load_css(), unsafe_allow_html=True)

    sidebar_slot = st.sidebar.empty()

    # Auth Gate: always show Login / Sign Up / Email Verification page first
    if not is_authenticated:
        sidebar_slot.empty()
        from frontend.views import auth
        auth.render_auth_page()
        return

    # Fast non-blocking engine status detection (<1ms)
    engine_status = backend_manager.get_engine_status()

    # Sidebar (only shown after login)
    with sidebar_slot.container():
        st.markdown("""
        <div style="padding: 6px 0 16px 0;">
            <div style="font-family: 'Outfit', sans-serif; font-size: 1.45rem; font-weight: 800; letter-spacing: -0.02em; color: #FFFFFF; display: flex; align-items: center; gap: 8px;">
                <span>🎯 ATS SCORER</span>
                <span style="font-size: 0.65rem; font-weight: 700; background: linear-gradient(135deg, #6366F1, #D946EF); color: white; padding: 2px 8px; border-radius: 9999px; letter-spacing: 0.06em;">PRO</span>
            </div>
            <div style="color: #94A3B8; font-size: 0.78rem; margin-top: 4px;">Next-Gen Resume Optimization</div>
        </div>
        """, unsafe_allow_html=True)

        cur_view = st.session_state.current_view

        if st.button("🏠 Home Overview", use_container_width=True, key="btn_nav_home",
                     type="primary" if cur_view == "landing" else "secondary"):
            st.session_state.current_view = "landing"
            st.rerun()

        if st.button("🎯 ATS Resume Scorer", use_container_width=True, key="btn_nav_scorer",
                     type="primary" if cur_view == "scorer" else "secondary"):
            st.session_state.current_view = "scorer"
            st.rerun()

        if st.button("📝 Smart Resume Builder", use_container_width=True, key="btn_nav_builder",
                     type="primary" if cur_view == "builder" else "secondary"):
            st.session_state.current_view = "builder"
            st.rerun()

        if st.button("📊 Analysis History", use_container_width=True, key="btn_nav_history",
                     type="primary" if cur_view == "history" else "secondary"):
            st.session_state.current_view = "history"
            st.rerun()

        st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)
        st.markdown("<hr style='border-color: rgba(255,255,255,0.08); margin: 8px 0 16px 0;'>", unsafe_allow_html=True)

        st.markdown(f"""
        <div style="background: rgba(16, 185, 129, 0.08); border: 1px solid rgba(16, 185, 129, 0.25); border-radius: 12px; padding: 10px 14px; margin-bottom: 8px;">
            <div style="display: flex; align-items: center; gap: 8px;">
                <div class="pulse-dot"></div>
                <span style="color: #34D399; font-size: 0.84rem; font-weight: 600;">{engine_status['title']}</span>
            </div>
            <div style="color: #94A3B8; font-size: 0.72rem; margin-top: 4px; padding-left: 14px;">{engine_status['subtitle']}</div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("<hr style='border-color: rgba(255,255,255,0.08); margin: 12px 0 16px 0;'>", unsafe_allow_html=True)
        st.markdown("### 👤 Account")

        if st.session_state.access_token:
            display_label = st.session_state.user_name or st.session_state.user_email
            st.caption(f"Signed in as **{display_label}**")
            if st.session_state.user_name and st.session_state.user_email:
                st.caption(st.session_state.user_email)
            if st.button("Sign out", use_container_width=True, key="btn_sign_out"):
                if supabase_configured:
                    supabase_client.sign_out()
                for k in (
                    "access_token",
                    "refresh_token",
                    "user_id",
                    "user_email",
                    "user_name",
                    "guest_mode",
                    "scorer_analysis",
                    "scorer_pdf_bytes",
                ):
                    st.session_state[k] = "" if k == "user_name" else (False if k == "guest_mode" else None)
                st.session_state.current_view = "landing"
                st.rerun()
        else:
            st.caption("⚡ **Local Guest Mode**")
            if st.button("Back to Login Screen", use_container_width=True, key="btn_back_login"):
                st.session_state.guest_mode = False
                st.rerun()

    # Main content area - render based on current view
    cur_view = st.session_state.current_view
    if cur_view == 'landing':
        from frontend.views import landing
        landing.render()
    elif cur_view == 'scorer':
        from frontend.views import scorer
        scorer.render()
    elif cur_view == 'builder':
        from frontend.views import builder
        builder.render()
    elif cur_view == 'history':
        from frontend.views import history
        history.render()
    else:
        st.session_state.current_view = 'landing'
        from frontend.views import landing
        landing.render()


if __name__ == "__main__":
    main()
