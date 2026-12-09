from types import SimpleNamespace
from typing import Optional

import requests
import streamlit as st

from frontend.services import api_client
from frontend.components.dashboard import display_results_dashboard
from frontend.components.mobile_uploader import clear_mobile_uploader, mobile_file_uploader


def _clear_state_key(state_key: str) -> None:
    st.session_state[state_key] = ""


def _clear_all_scorer_state() -> None:
    clear_mobile_uploader("resume_upload_mobile")
    clear_mobile_uploader("jd_upload_mobile")
    st.session_state.pop("scorer_injected_resume", None)
    st.session_state.pop("scorer_analysis", None)
    st.session_state.pop("scorer_pdf_bytes", None)
    if "resume_pasted_text" in st.session_state:
        st.session_state["resume_pasted_text"] = ""
    if "jd_text" in st.session_state:
        st.session_state["jd_text"] = ""


def _read_jd(jd_file, jd_text: str) -> str:
    """
    Turn whatever the user provided into a plain JD string for the backend.

    For .txt files we decode in-process — that's a trivial operation, no need
    for a backend round-trip. For PDF/DOCX, we'd need the backend's parser;
    we don't have a public endpoint for that, so we ask the user to paste text
    instead for non-txt JDs.
    """
    if jd_text:
        return jd_text.strip()
    if jd_file is None:
        return ""
    if jd_file.name.lower().endswith(".txt"):
        return jd_file.getvalue().decode("utf-8", errors="ignore")
    st.warning(
        "Job description files must be `.txt` for now — paste the JD text instead "
        "if you have a PDF or DOCX."
    )
    return ""


def _show_backend_error(exc: Exception) -> None:
    """Translate a `requests` exception into a friendly Streamlit error."""
    if isinstance(exc, requests.ConnectionError):
        st.error("Could not reach the backend. Is `uvicorn backend.main:app` running on port 8000?")
    elif isinstance(exc, requests.Timeout):
        st.error("The backend took too long to respond. Try a smaller resume or check the server logs.")
    elif isinstance(exc, requests.HTTPError) and exc.response is not None:
        try:
            detail = exc.response.json().get("detail", exc.response.text)
        except ValueError:
            detail = exc.response.text
        st.error(f"Backend returned {exc.response.status_code}: {detail}")
    else:
        st.error(f"Unexpected error: {exc}")


def _summary_text(analysis: dict) -> str:
    """Tiny client-side text summary for the Download button."""
    score = analysis.get("ATS_score", analysis.get("ats_score", 0))
    lines = [f"ATS Score: {score:.0f}/100", ""]
    if analysis.get("strengths"):
        lines.append("STRENGTHS:")
        lines.extend(f"  - {s}" for s in analysis["strengths"])
        lines.append("")
    if analysis.get("critical_issues"):
        lines.append("CRITICAL ISSUES:")
        lines.extend(f"  - {s}" for s in analysis["critical_issues"])
        lines.append("")
    if analysis.get("suggestions"):
        lines.append("SUGGESTIONS:")
        lines.extend(f"  - {s}" for s in analysis["suggestions"])
    return "\n".join(lines)


def _render_upload_area(analysis_mode: str):
    """Responsive upload widgets. Returns (resume_file, jd_file, jd_text)."""
    left, right = st.columns(2)

    injected_resume = st.session_state.get("scorer_injected_resume")
    with left:
        st.markdown("### 📄 Upload Resume")
        if injected_resume:
            st.info(f"📄 **Loaded from Resume Builder**: `{injected_resume.name}` ({injected_resume.size / 1024:.1f} KB)")
            if st.button("🔄 Upload a different file instead", key="btn_clear_injected_resume"):
                st.session_state.pop("scorer_injected_resume", None)
                st.rerun()
            resume_file = injected_resume
        else:
            resume_input_mode = st.radio(
                "Resume input:",
                ["Upload File (PDF / DOCX / TXT)", "Paste Resume Text"],
                horizontal=True,
                key="resume_input_mode",
            )
            resume_file = None
            if resume_input_mode == "Paste Resume Text":
                pasted_resume = st.text_area(
                    "Paste your resume text here:",
                    height=200,
                    placeholder="Paste your full resume content (great for mobile browsers)...",
                    key="resume_pasted_text",
                )
                if pasted_resume and pasted_resume.strip():
                    raw_bytes = pasted_resume.strip().encode("utf-8")
                    resume_file = SimpleNamespace(
                        name="pasted_resume.txt",
                        type="text/plain",
                        size=len(raw_bytes),
                        getvalue=lambda b=raw_bytes: b,
                    )
                    st.success(f"✅ Captured pasted resume ({len(pasted_resume.strip())} chars)")
                    st.button(
                        "🗑️ Clear Resume Text",
                        key="btn_clear_pasted_resume",
                        on_click=_clear_state_key,
                        args=("resume_pasted_text",),
                    )
            else:
                uploaded = mobile_file_uploader(
                    title="Tap to select your resume",
                    hint="PDF, DOCX, or TXT (max 5 MB)",
                    max_bytes=5 * 1024 * 1024,
                    key="resume_upload_mobile",
                )
                if uploaded is not None:
                    from backend.services.resume_parser import validate_file
                    file_bytes = uploaded.getvalue()
                    is_valid, err_msg, detected_type = validate_file(file_bytes, uploaded.name or "resume")
                    if not is_valid:
                        st.error(err_msg)
                        if st.button("🔄 Clear & Try Another File", key="btn_clear_invalid_resume"):
                            clear_mobile_uploader("resume_upload_mobile")
                            st.rerun()
                    else:
                        ext_label = (detected_type or "file").upper()
                        st.success(f"✅ {uploaded.name} ({ext_label}, {len(file_bytes) / 1024:.1f} KB)")
                        resume_file = uploaded

    jd_file: Optional[object] = None
    jd_text = ""

    with right:
        if analysis_mode == "Job Description Comparison":
            st.markdown("### 📋 Job Description")
            jd_method = st.radio(
                "Input method:",
                ["Paste Text", "Upload .txt File"],
                horizontal=True,
                key="jd_input_method",
            )
            if jd_method == "Upload .txt File":
                jd_file = mobile_file_uploader(
                    title="Tap to select Job Description (.txt)",
                    hint="Plain text .txt file (max 1 MB)",
                    max_bytes=1 * 1024 * 1024,
                    key="jd_upload_mobile",
                )
                if jd_file:
                    if not (jd_file.name or "").lower().endswith(".txt"):
                        st.warning("Job description file should be a plain `.txt` file — or switch to Paste Text.")
                    else:
                        st.success(f"✅ {jd_file.name}")
            else:
                jd_text = st.text_area(
                    "Paste job description text:",
                    height=200,
                    placeholder="Paste the JD here...",
                    key="jd_text",
                )
                if jd_text:
                    st.success(f"✅ {len(jd_text)} characters")
                    st.button(
                        "🗑️ Clear JD Text",
                        key="btn_clear_jd_text",
                        on_click=_clear_state_key,
                        args=("jd_text",),
                    )
        else:
            st.markdown("### 📋 Job Description")
            st.info("Switch to 'Job Description Comparison' mode to enable JD matching.")

    return resume_file, jd_file, jd_text


def _render_export_buttons(analysis: dict) -> None:
    st.markdown("### 📥 Export Results")
    c1, c2 = st.columns(2)

    with c1:
        # Lazy: only call the backend the first time the user clicks expand.
        if st.button("📑 Generate PDF Report", use_container_width=True, type="primary"):
            try:
                with st.spinner("Generating PDF on backend..."):
                    pdf_bytes = api_client.generate_pdf(
                        analysis,
                        access_token=st.session_state["access_token"],
                    )
                st.session_state["scorer_pdf_bytes"] = pdf_bytes
            except requests.RequestException as exc:
                _show_backend_error(exc)
            except Exception as exc:
                st.error(f"PDF generation error: {exc}")

        if "scorer_pdf_bytes" in st.session_state:
            st.download_button(
                "⬇️ Download PDF",
                data=st.session_state["scorer_pdf_bytes"],
                file_name="ats_resume_report.pdf",
                mime="application/pdf",
                use_container_width=True,
                key="download_pdf_report",
            )

    with c2:
        st.download_button(
            "📄 Download Summary (.txt)",
            data=_summary_text(analysis),
            file_name="ats_summary.txt",
            mime="text/plain",
            use_container_width=True,
            key="download_summary",
        )

    st.markdown("<div style='height: 8px;'></div>", unsafe_allow_html=True)
    st.button(
        "🗑️ Clear Results & Inputs",
        use_container_width=True,
        key="btn_clear_scorer_all",
        on_click=_clear_all_scorer_state,
    )


def render() -> None:
    st.markdown("""
    <div style="margin-bottom: 1.5rem;">
        <h1 style="font-family: 'Outfit', sans-serif; font-size: clamp(1.65rem, 4.5vw, 2.6rem); font-weight: 800; background: linear-gradient(135deg, #1E1B4B 0%, #4F46E5 50%, #7C3AED 100%); -webkit-background-clip: text; -webkit-text-fill-color: transparent; margin-bottom: 6px;">
            🎯 ATS Resume Scorer & Analyzer
        </h1>
        <p style="color: #64748B; font-size: clamp(0.92rem, 2.5vw, 1.05rem);">
            Audit your resume against real applicant tracking system standards: formatting, keyword density, semantic validation, and content impact.
        </p>
    </div>
    """, unsafe_allow_html=True)

    with st.sidebar:
        st.markdown("---")
        st.markdown("## 📊 Analysis Options")
        st.info(
            "**General ATS Score**: resume only — overall compatibility.\n\n"
            "**JD Comparison**: resume + job description — targeted match analysis."
        )

    st.markdown("---")

    analysis_mode = st.radio(
        "Select Analysis Mode:",
        ["General ATS Score", "Job Description Comparison"],
        horizontal=True,
    )

    st.markdown("---")

    resume_file, jd_file, jd_text = _render_upload_area(analysis_mode)

    st.markdown("---")

    if not resume_file:
        st.info("👆 Upload your resume to begin.")
        # If we have a prior result in session, render it again.
        if st.session_state.get("scorer_analysis"):
            display_results_dashboard(st.session_state["scorer_analysis"])
            _render_export_buttons(st.session_state["scorer_analysis"])
        return

    access_token = st.session_state.get("access_token")
    if not access_token:
        st.caption("💡 **Guest Mode**: Analysis runs locally and instant PDF/TXT reports are available. (Sign in from sidebar to sync with cloud account).")

    _, mid, _ = st.columns([1, 2, 1])
    with mid:
        analyze = st.button("🚀 Analyze Resume", use_container_width=True, type="primary", key="btn_analyze_resume")

    if not analyze:
        # Re-show previous result on rerun (e.g. after PDF generation).
        if st.session_state.get("scorer_analysis"):
            display_results_dashboard(st.session_state["scorer_analysis"])
            _render_export_buttons(st.session_state["scorer_analysis"])
        return

    # Fresh analysis — drop any cached PDF/result.
    st.session_state.pop("scorer_pdf_bytes", None)
    st.session_state.pop("scorer_analysis", None)

    job_description = _read_jd(jd_file, jd_text) if analysis_mode == "Job Description Comparison" else ""

    try:
        with st.spinner("Analyzing your resume... this can take 10–30 seconds."):
            analysis = api_client.analyze_resume(
                resume_file=resume_file,
                access_token=access_token,
                job_description=job_description,
            )
    except requests.RequestException as exc:
        _show_backend_error(exc)
        return
    except Exception as exc:
        st.error(f"Analysis error: {exc}")
        return

    st.session_state["scorer_analysis"] = analysis
    st.success("✅ Analysis complete!")
    display_results_dashboard(analysis)
    _render_export_buttons(analysis)