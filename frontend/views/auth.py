import re
from typing import Dict
import streamlit as st

from frontend.services import supabase_client


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _apply_session(result: Dict) -> None:
    st.session_state.access_token = result.get("access_token")
    st.session_state.refresh_token = result.get("refresh_token")
    st.session_state.user_id = result.get("user_id")
    st.session_state.user_email = result.get("email")
    st.session_state.user_name = result.get("full_name", "")
    st.session_state.guest_mode = False
    st.session_state.pending_confirmation_email = None
    st.session_state.pending_otp_type = "signup"
    st.session_state.unconfirmed_email = None
    supabase_client.sync_user_profile(
        user_id=st.session_state.user_id,
        email=st.session_state.user_email,
        full_name=st.session_state.user_name,
        access_token=st.session_state.access_token,
    )


def _render_auth_styles() -> None:
    st.markdown(
        """
        <style>
            section[data-testid="stSidebar"],
            [data-testid="stSidebarCollapsedControl"],
            [data-testid="collapsedControl"] {
                display: none !important;
            }
            .auth-hero {
                background: linear-gradient(135deg, #0F172A 0%, #1E1B4B 55%, #0F172A 100%);
                border: 1px solid rgba(129, 140, 248, 0.25);
                border-radius: 20px;
                padding: 2rem 1.75rem;
                text-align: center;
                margin-bottom: 1.5rem;
                box-shadow: 0 18px 36px -14px rgba(79, 70, 229, 0.35);
            }
            .auth-badge {
                display: inline-block;
                background: rgba(99, 102, 241, 0.22);
                border: 1px solid rgba(165, 180, 252, 0.4);
                color: #E0E7FF !important;
                padding: 4px 12px;
                border-radius: 9999px;
                font-size: 0.72rem;
                font-weight: 700;
                letter-spacing: 0.06em;
                text-transform: uppercase;
                margin-bottom: 0.75rem;
            }
            .auth-title {
                font-family: 'Outfit', sans-serif;
                font-size: 2rem;
                font-weight: 800;
                color: #FFFFFF !important;
                -webkit-text-fill-color: #FFFFFF !important;
                margin: 0 0 0.5rem 0;
                letter-spacing: -0.02em;
                line-height: 1.2;
            }
            .auth-subtitle {
                color: #E2E8F0 !important;
                font-size: 0.94rem;
                margin: 0;
                line-height: 1.55;
            }
            .verify-card {
                background: linear-gradient(135deg, rgba(99, 102, 241, 0.07), rgba(16, 185, 129, 0.06));
                border: 1px solid rgba(99, 102, 241, 0.28);
                border-radius: 16px;
                padding: 1.5rem;
                margin-bottom: 1.25rem;
            }
            .verify-title {
                font-family: 'Outfit', sans-serif;
                font-size: 1.25rem;
                font-weight: 700;
                color: #0F172A;
                margin-bottom: 0.4rem;
            }
            .verify-desc {
                color: #334155;
                font-size: 0.92rem;
                line-height: 1.6;
                margin: 0;
            }
            @media (max-width: 768px) {
                .auth-hero {
                    padding: 1.35rem 1rem;
                    border-radius: 16px;
                    margin-bottom: 1rem;
                }
                .auth-title {
                    font-size: 1.48rem;
                }
                .auth-subtitle {
                    font-size: 0.86rem;
                }
                .verify-card {
                    padding: 1.1rem;
                }
                .verify-title {
                    font-size: 1.1rem;
                }
            }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _render_password_recovery_view() -> None:
    st.markdown(
        """
        <div class="verify-card">
            <div class="verify-title">🔐 Set Your New Password</div>
            <p class="verify-desc">Your email reset link was verified. Choose a new password to continue.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    with st.form("reset_pw_update_form", clear_on_submit=False):
        new_pw = st.text_input("New Password (min 6 chars)", type="password", key="recovery_new_pw")
        confirm_pw = st.text_input("Confirm New Password", type="password", key="recovery_confirm_pw")
        submitted = st.form_submit_button("Update Password & Continue", type="primary", use_container_width=True)

    if submitted:
        if len(new_pw) < 6:
            st.error("Password must be at least 6 characters.")
            return
        if new_pw != confirm_pw:
            st.error("Passwords do not match.")
            return
        res = supabase_client.update_password(
            new_pw,
            access_token=st.session_state.get("recovery_access_token", ""),
            refresh_token=st.session_state.get("recovery_refresh_token", ""),
        )
        if "error" in res:
            st.error(res["error"])
            return
        st.session_state.access_token = st.session_state.pop("recovery_access_token", None)
        st.session_state.refresh_token = st.session_state.pop("recovery_refresh_token", None)
        st.session_state.pending_password_reset = False
        st.session_state.auth_info = "Password updated successfully!"
        st.rerun()


def _render_email_verification_view(email: str, otp_type: str) -> None:
    is_magic = otp_type == "email"
    heading = "📬 Check Your Email to Sign In" if is_magic else "📬 Verify Your Email Address"
    action_text = (
        f"We sent a sign-in link and verification code to <strong>{email}</strong>."
        if is_magic
        else f"We sent a confirmation link and verification message to <strong>{email}</strong>."
    )

    st.markdown(
        f"""
        <div class="verify-card">
            <div class="verify-title">{heading}</div>
            <p class="verify-desc">
                {action_text}<br><br>
                <strong>Step 1:</strong> Open your inbox (and check Spam/Promotions if needed).<br>
                <strong>Step 2:</strong> Click the verification link in the email <em>or</em> enter the 6-digit code below.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.form("otp_verify_form", clear_on_submit=False):
        otp_code = st.text_input(
            "Verification Code (from email)",
            placeholder="Enter 6-digit code",
            key="verify_otp_input",
        )
        verify_btn = st.form_submit_button("✅ Verify & Enter App", type="primary", use_container_width=True)

    if verify_btn:
        if not otp_code.strip():
            st.error("Please enter the verification code from your email, or click the link in your inbox.")
        else:
            res = supabase_client.verify_email_otp(email, otp_code.strip(), otp_type=otp_type)
            if "error" in res:
                st.error(res["error"])
            elif res.get("verified_no_session"):
                st.session_state.pending_confirmation_email = None
                st.session_state.auth_info = f"Email {email} verified! You can now sign in with your password."
                st.rerun()
            else:
                _apply_session(res)
                st.rerun()

    col1, col2 = st.columns(2)
    with col1:
        if st.button("🔁 Resend Email", use_container_width=True, key="btn_resend_verification"):
            if is_magic:
                res = supabase_client.send_magic_link(email)
            else:
                res = supabase_client.resend_confirmation_email(email)
            if "error" in res:
                st.error(res["error"])
            else:
                st.success(f"Verification email re-sent to {email}!")
    with col2:
        if st.button("← Back to Sign In", use_container_width=True, key="btn_back_to_signin"):
            st.session_state.pending_confirmation_email = None
            st.session_state.pending_otp_type = "signup"
            st.rerun()


def render_auth_page() -> None:
    """Renders the full-page authentication gate before accessing the ATS Scorer app."""
    _render_auth_styles()

    _, center_col, _ = st.columns([1, 1.45, 1])
    with center_col:
        st.markdown(
            """
            <div class="auth-hero">
                <div class="auth-badge">🎯 ATS SCORER PRO</div>
                <div class="auth-title" role="heading" aria-level="1">Welcome to ATS Resume Scorer</div>
                <p class="auth-subtitle">
                    Sign in or verify your email to unlock AI Resume Scoring,
                    Job Description Matching, Smart Resume Builder &amp; Audit History.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if st.session_state.get("auth_error"):
            st.error(st.session_state.auth_error)
            st.session_state.auth_error = None
        if st.session_state.get("auth_info"):
            st.success(st.session_state.auth_info)
            st.session_state.auth_info = None

        if st.session_state.get("pending_password_reset"):
            _render_password_recovery_view()
            return

        supabase_configured = supabase_client.is_configured()

        if not supabase_configured:
            st.info(
                "Supabase authentication is not configured in this local environment "
                "(missing `SUPABASE_URL` / `SUPABASE_KEY`)."
            )
            if st.button("⚡ Continue in Local Guest Mode", type="primary", use_container_width=True, key="btn_guest_enter"):
                st.session_state.guest_mode = True
                st.rerun()
            with st.expander("How to enable Email Verification & Accounts locally"):
                st.caption(
                    "Add `SUPABASE_URL`, `SUPABASE_KEY`, and optionally `AUTH_REDIRECTED_URL=http://localhost:8501` "
                    "to your `.env` file in the project root, then restart Streamlit."
                )
            return

        pending_email = st.session_state.get("pending_confirmation_email")
        if pending_email:
            _render_email_verification_view(
                pending_email,
                st.session_state.get("pending_otp_type", "signup"),
            )
            return

        tab_in, tab_up, tab_recover = st.tabs(["Sign In", "Create Account", "Email Link / Reset"])

        with tab_in:
            with st.form("auth_signin_form", clear_on_submit=False):
                email_in = st.text_input("Email Address", placeholder="you@example.com", key="login_email")
                pw_in = st.text_input("Password", type="password", placeholder="Enter your password", key="login_pw")
                submitted_in = st.form_submit_button("Sign In", type="primary", use_container_width=True)

            if submitted_in:
                if not EMAIL_RE.match(email_in.strip()):
                    st.error("Please enter a valid email address.")
                elif not pw_in:
                    st.error("Please enter your password.")
                else:
                    result = supabase_client.sign_in_with_password(email_in, pw_in)
                    if "error" in result:
                        st.error(result["error"])
                        if result.get("unconfirmed_email"):
                            st.session_state.unconfirmed_email = result["unconfirmed_email"]
                    else:
                        _apply_session(result)
                        st.rerun()

            unconfirmed = st.session_state.get("unconfirmed_email")
            if unconfirmed:
                c1, c2 = st.columns(2)
                with c1:
                    if st.button("📧 Resend Verification Email", use_container_width=True, key="btn_resend_unconfirmed"):
                        res = supabase_client.resend_confirmation_email(unconfirmed)
                        if "error" in res:
                            st.error(res["error"])
                        else:
                            st.session_state.pending_confirmation_email = unconfirmed
                            st.session_state.pending_otp_type = "signup"
                            st.rerun()
                with c2:
                    if st.button("🔢 Enter Email Code", use_container_width=True, key="btn_enter_code_unconfirmed"):
                        st.session_state.pending_confirmation_email = unconfirmed
                        st.session_state.pending_otp_type = "signup"
                        st.rerun()

            oauth = supabase_client.google_oauth_url()
            if "url" in oauth:
                st.markdown(
                    "<div style='text-align:center; margin: 10px 0; color:#64748B; font-size:0.85rem;'>or</div>",
                    unsafe_allow_html=True,
                )
                st.link_button("Continue with Google", url=oauth["url"], use_container_width=True)

        with tab_up:
            with st.form("auth_signup_form", clear_on_submit=False):
                full_name_up = st.text_input("Full Name (optional)", placeholder="Alex Rivera", key="signup_name")
                email_up = st.text_input("Email Address", placeholder="you@example.com", key="signup_email")
                pw_up = st.text_input("Password (min 6 characters)", type="password", placeholder="Create a password", key="signup_pw")
                pw_confirm = st.text_input("Confirm Password", type="password", placeholder="Re-enter password", key="signup_pw_confirm")
                submitted_up = st.form_submit_button("Create Account & Send Verification Email", type="primary", use_container_width=True)

            if submitted_up:
                if not EMAIL_RE.match(email_up.strip()):
                    st.error("Please enter a valid email address.")
                elif len(pw_up) < 6:
                    st.error("Password must be at least 6 characters long.")
                elif pw_up != pw_confirm:
                    st.error("Passwords do not match.")
                else:
                    result = supabase_client.sign_up_with_password(email_up, pw_up, full_name=full_name_up)
                    if "error" in result:
                        st.error(result["error"])
                    elif result.get("pending_confirmation"):
                        st.session_state.pending_confirmation_email = result["email"]
                        st.session_state.pending_otp_type = "signup"
                        st.rerun()
                    else:
                        _apply_session(result)
                        st.rerun()

        with tab_recover:
            mode = st.radio(
                "Choose an email authentication option",
                ["Email Login Link / Code", "Forgot Password Reset"],
                horizontal=True,
                key="auth_recover_mode",
            )
            with st.form("auth_recover_form", clear_on_submit=False):
                email_rec = st.text_input("Email Address", placeholder="you@example.com", key="recover_email")
                btn_label = (
                    "Send Sign-In Email"
                    if mode == "Email Login Link / Code"
                    else "Send Password Reset Email"
                )
                submitted_rec = st.form_submit_button(btn_label, type="primary", use_container_width=True)

            if submitted_rec:
                if not EMAIL_RE.match(email_rec.strip()):
                    st.error("Please enter a valid email address.")
                elif mode == "Email Login Link / Code":
                    res = supabase_client.send_magic_link(email_rec)
                    if "error" in res:
                        st.error(res["error"])
                    else:
                        st.session_state.pending_confirmation_email = res["email"]
                        st.session_state.pending_otp_type = "email"
                        st.rerun()
                else:
                    res = supabase_client.send_password_reset_email(email_rec)
                    if "error" in res:
                        st.error(res["error"])
                    else:
                        st.success(
                            f"Password reset email sent to **{res['email']}**. "
                            "Check your inbox and click the reset link."
                        )
