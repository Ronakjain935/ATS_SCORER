"""
Job Recommendations & Skill Gap Matrix Component.
Displays what skills the resume has, what skills are remaining/missing,
recommended industry jobs based on candidate skills, and provides a 1-click
bridge to the Tailored Resume Builder.
"""

from typing import Any, Dict, List, Optional
import streamlit as st


def display_job_recommendations_and_gap(analysis: Dict[str, Any]) -> None:
    """
    Renders the Skill Gap Analysis and Recommended Jobs section with high-contrast,
    crystal-clear typography and modern accessible styling.
    """
    skills_gap = analysis.get("skills_gap_analysis")
    recommended_jobs = analysis.get("recommended_jobs")

    # If backend didn't compute it (e.g. older response), compute on the fly as fallback
    if not recommended_jobs or not skills_gap:
        from backend.services.job_matcher import match_candidate_to_jobs, analyze_candidate_skill_gap
        extracted_skills = analysis.get("skills", [])
        if not recommended_jobs:
            recommended_jobs = match_candidate_to_jobs(extracted_skills)
        if not skills_gap:
            skills_gap = analyze_candidate_skill_gap(extracted_skills)

    st.markdown("""
    <div style="margin: 2.2rem 0 1rem 0;">
        <h2 style="font-family: 'Outfit', sans-serif; font-size: 1.85rem; font-weight: 700; color: #0F172A; display: flex; align-items: center; gap: 10px;">
            <span>🧭 Career Pathways & Skill Gap Analysis</span>
        </h2>
        <p style="color: #475569; font-size: 0.95rem; margin-top: 4px;">
            Deep assessment of skills extracted from your resume, critical competencies remaining, and tailored career matching.
        </p>
    </div>
    """, unsafe_allow_html=True)

    # ──────────────────────────────────────────────────────────────────────────
    # SECTION 1: SKILL GAP & REMAINING SKILLS MATRIX
    # ──────────────────────────────────────────────────────────────────────────
    st.markdown("### 🧩 1. Remaining Skills & Industry Benchmark Matrix")

    readiness = skills_gap.get("overall_readiness_pct", 0.0)
    possessed_cnt = skills_gap.get("possessed_count", 0)
    remaining_cnt = skills_gap.get("remaining_count", 0)

    col_m1, col_m2, col_m3 = st.columns(3)
    with col_m1:
        st.markdown(f"""
        <div style="background: #FFFFFF; border: 1.5px solid #BFDBFE; border-radius: 14px; padding: 16px; text-align: center; box-shadow: 0 4px 12px rgba(37, 99, 235, 0.06);">
            <div style="color: #1E40AF; font-size: 0.78rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em;">Benchmark Readiness</div>
            <div style="font-family: 'Outfit', sans-serif; font-size: 2.1rem; font-weight: 800; color: #2563EB; margin-top: 4px; line-height: 1.2;">{readiness}%</div>
            <div style="color: #475569; font-size: 0.75rem; margin-top: 4px; font-weight: 500;">Against Modern Tech Standards</div>
        </div>
        """, unsafe_allow_html=True)

    with col_m2:
        st.markdown(f"""
        <div style="background: #F0FDF4; border: 1.5px solid #BBF7D0; border-radius: 14px; padding: 16px; text-align: center; box-shadow: 0 4px 12px rgba(22, 163, 74, 0.06);">
            <div style="color: #166534; font-size: 0.78rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em;">Skills Mastered</div>
            <div style="font-family: 'Outfit', sans-serif; font-size: 2.1rem; font-weight: 800; color: #15803D; margin-top: 4px; line-height: 1.2;">{possessed_cnt}</div>
            <div style="color: #166534; font-size: 0.75rem; margin-top: 4px; font-weight: 500;">Detected in Resume</div>
        </div>
        """, unsafe_allow_html=True)

    with col_m3:
        st.markdown(f"""
        <div style="background: #FFFBEB; border: 1.5px solid #FDE68A; border-radius: 14px; padding: 16px; text-align: center; box-shadow: 0 4px 12px rgba(217, 119, 6, 0.06);">
            <div style="color: #92400E; font-size: 0.78rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em;">Skills Remaining</div>
            <div style="font-family: 'Outfit', sans-serif; font-size: 2.1rem; font-weight: 800; color: #D97706; margin-top: 4px; line-height: 1.2;">{remaining_cnt}</div>
            <div style="color: #92400E; font-size: 0.75rem; margin-top: 4px; font-weight: 500;">Opportunities for Growth</div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<div style='height: 14px;'></div>", unsafe_allow_html=True)

    # High Priority skills to acquire immediately
    high_prio = skills_gap.get("high_priority_to_learn", [])
    if high_prio:
        pills_html = " ".join(
            f'<span style="display:inline-block; background: #FFFFFF; color: #B91C1C; border: 1.5px solid #FCA5A5; border-radius: 9999px; padding: 4px 12px; font-size: 0.82rem; font-weight: 700; margin: 3px; box-shadow: 0 2px 4px rgba(239, 68, 68, 0.08);">⚡ {s}</span>'
            for s in high_prio
        )
        st.markdown(f"""
        <div style="background: #FEF2F2; border: 1.5px solid #FECACA; border-radius: 12px; padding: 14px 18px; margin-bottom: 16px;">
            <div style="color: #991B1B; font-size: 0.9rem; font-weight: 700; margin-bottom: 8px; display: flex; align-items: center; gap: 6px;">
                <span>🔥</span> <span>Critical Remaining Skills to Boost Interview Callbacks:</span>
            </div>
            <div>{pills_html}</div>
        </div>
        """, unsafe_allow_html=True)

    # Categorized skill breakdown tabs
    categories = skills_gap.get("categories", {})
    if categories:
        cat_tabs = st.tabs(list(categories.keys()))
        for idx, (cat_name, cat_data) in enumerate(categories.items()):
            with cat_tabs[idx]:
                col_have, col_missing = st.columns(2)
                with col_have:
                    st.markdown("""
                    <div style="font-weight: 700; font-size: 0.95rem; color: #065F46; margin-bottom: 8px; display: flex; align-items: center; gap: 6px;">
                        <span>🟢</span> <span>Skills You Have</span>
                    </div>
                    """, unsafe_allow_html=True)
                    possessed = cat_data.get("possessed", [])
                    if possessed:
                        tags_have = "".join(
                            f'<span style="display:inline-block; background: #ECFDF5; color: #065F46; border: 1.5px solid #A7F3D0; border-radius: 8px; padding: 5px 12px; font-size: 0.82rem; font-weight: 600; margin: 3px; box-shadow: 0 1px 3px rgba(16, 185, 129, 0.08);">✓ {s}</span>'
                            for s in possessed
                        )
                        st.markdown(tags_have, unsafe_allow_html=True)
                    else:
                        st.caption("None detected in this category.")

                with col_missing:
                    st.markdown("""
                    <div style="font-weight: 700; font-size: 0.95rem; color: #92400E; margin-bottom: 8px; display: flex; align-items: center; gap: 6px;">
                        <span>⚠️</span> <span>Skills Remaining (Missing)</span>
                    </div>
                    """, unsafe_allow_html=True)
                    missing = cat_data.get("missing", [])
                    if missing:
                        tags_missing = "".join(
                            f'<span style="display:inline-block; background: #FFFBEB; color: #92400E; border: 1.5px solid #FDE68A; border-radius: 8px; padding: 5px 12px; font-size: 0.82rem; font-weight: 600; margin: 3px; box-shadow: 0 1px 3px rgba(245, 158, 11, 0.08);">+ {s}</span>'
                            for s in missing
                        )
                        st.markdown(tags_missing, unsafe_allow_html=True)
                    else:
                        st.success("All standard benchmark skills present!")

    st.markdown("<div style='height: 24px;'></div>", unsafe_allow_html=True)
    st.markdown("---")

    # ──────────────────────────────────────────────────────────────────────────
    # SECTION 2: RECOMMENDED JOBS & ROLE-TAILORED RESUME GENERATOR
    # ──────────────────────────────────────────────────────────────────────────
    st.markdown("""
    <div style="margin: 1.5rem 0 0.75rem 0;">
        <h3 style="font-family: 'Outfit', sans-serif; font-size: 1.6rem; font-weight: 700; color: #0F172A;">
            💼 2. Recommended Jobs Based on Your Skills
        </h3>
        <p style="color: #475569; font-size: 0.9rem;">
            Ranked by match percentage against your current technical stack. Click <strong>Tailor Resume For This Job</strong> to automatically optimize your resume for that specific target position.
        </p>
    </div>
    """, unsafe_allow_html=True)

    if not recommended_jobs:
        st.info("No specific job recommendations could be generated.")
        return

    # Render top 5 matching jobs
    for i, job in enumerate(recommended_jobs[:5]):
        match_pct = job.get("match_percentage", 0.0)
        title = job.get("title", "Software Engineer")
        category = job.get("category", "Technology")
        demand = job.get("market_demand", "High")
        salary = job.get("salary_range", "Competitive")
        desc = job.get("description", "")
        matched_skills = job.get("matched_skills", [])
        missing_skills = job.get("missing_skills", [])

        # Color coding for match badge
        if match_pct >= 70:
            badge_bg = "linear-gradient(135deg, #059669 0%, #10B981 100%)"
            border_color = "#BBF7D0"
        elif match_pct >= 50:
            badge_bg = "linear-gradient(135deg, #D97706 0%, #F59E0B 100%)"
            border_color = "#FDE68A"
        else:
            badge_bg = "linear-gradient(135deg, #4F46E5 0%, #6366F1 100%)"
            border_color = "#C7D2FE"

        with st.container():
            st.markdown(f"""
            <div style="background: #FFFFFF; border: 1.5px solid #E2E8F0; border-top: 3px solid {border_color}; border-radius: 14px; padding: 18px 22px; margin-bottom: 16px; box-shadow: 0 4px 16px rgba(15, 23, 42, 0.04);">
                <div style="display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 10px;">
                    <div>
                        <div style="display: flex; align-items: center; gap: 8px; flex-wrap: wrap;">
                            <span style="font-size: 1.25rem; font-weight: 700; color: #0F172A;">#{i+1} {title}</span>
                            <span style="background: #F1F5F9; color: #334155; border: 1px solid #CBD5E1; font-size: 0.75rem; font-weight: 600; padding: 3px 9px; border-radius: 6px;">{category}</span>
                            <span style="background: #FAF5FF; color: #7E22CE; border: 1px solid #E9D5FF; font-size: 0.75rem; font-weight: 600; padding: 3px 9px; border-radius: 6px;">🔥 Demand: {demand}</span>
                        </div>
                        <div style="color: #334155; font-size: 0.88rem; margin-top: 8px; line-height: 1.5;">
                            {desc}
                        </div>
                        <div style="color: #1D4ED8; font-size: 0.85rem; font-weight: 600; margin-top: 8px;">
                            💰 Salary Benchmark: {salary}
                        </div>
                    </div>
                    <div style="text-align: right;">
                        <div style="background: {badge_bg}; color: #FFFFFF; font-weight: 800; font-size: 1.15rem; padding: 6px 16px; border-radius: 10px; box-shadow: 0 4px 12px rgba(0,0,0,0.12); display: inline-block;">
                            {match_pct}% Match
                        </div>
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)

            col_tags1, col_tags2, col_btn = st.columns([4, 4, 3])

            with col_tags1:
                st.markdown("""
                <div style="font-weight: 700; font-size: 0.88rem; color: #065F46; margin-bottom: 4px;">
                    🟢 Skills You Have:
                </div>
                """, unsafe_allow_html=True)
                if matched_skills:
                    tags_html = " ".join(
                        f'<span style="display:inline-block; background: #ECFDF5; color: #065F46; border: 1px solid #A7F3D0; border-radius: 6px; padding: 3px 8px; font-size: 0.78rem; font-weight: 600; margin: 2px;">{s}</span>'
                        for s in matched_skills[:7]
                    )
                    st.markdown(tags_html, unsafe_allow_html=True)
                else:
                    st.caption("No matching skills detected.")

            with col_tags2:
                st.markdown("""
                <div style="font-weight: 700; font-size: 0.88rem; color: #92400E; margin-bottom: 4px;">
                    ⚠️ Skills Remaining for Role:
                </div>
                """, unsafe_allow_html=True)
                if missing_skills:
                    tags_html = " ".join(
                        f'<span style="display:inline-block; background: #FFFBEB; color: #92400E; border: 1px solid #FDE68A; border-radius: 6px; padding: 3px 8px; font-size: 0.78rem; font-weight: 600; margin: 2px;">+{s}</span>'
                        for s in missing_skills[:7]
                    )
                    st.markdown(tags_html, unsafe_allow_html=True)
                else:
                    st.caption("Full match on key skills!")

            with col_btn:
                st.markdown("<div style='height: 18px;'></div>", unsafe_allow_html=True)
                if st.button(
                    f"🚀 Tailor Resume for {title.split()[0]}",
                    key=f"btn_tailor_{job.get('role_id')}_{i}",
                    use_container_width=True,
                    type="primary" if i == 0 else "secondary",
                ):
                    # Store selected job blueprint in session state
                    st.session_state["tailor_for_job"] = job
                    # Navigate to Smart Resume Builder
                    st.session_state["current_view"] = "builder"
                    st.rerun()

            st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)
