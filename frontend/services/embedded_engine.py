import asyncio
import concurrent.futures
import logging
from typing import Any, Dict, List, Optional
import streamlit as st

logger = logging.getLogger("ats_embedded_engine")


def _run_async(coro, timeout: float = 10.0):
    """Safely runs an async coroutine from synchronous Streamlit code."""
    try:
        return asyncio.run(coro)
    except RuntimeError:
        # An event loop is already active in this thread
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(asyncio.run, coro)
            return future.result(timeout=timeout)


@st.cache_resource(show_spinner=False)
def get_cached_models():
    """
    Lazy-loads NLP and embedder models once and caches them in Streamlit's process.
    Never called at app open time - only called on first analysis run.
    """
    from backend.core.config import (
        SPACY_MODEL_PRIMARY,
        SPACY_MODEL_SECONDARY,
        SENTENCE_TRANSFORMER_MODEL,
    )

    logger.info("Initializing embedded NLP engine...")
    nlp = None
    try:
        import spacy
        try:
            nlp = spacy.load(SPACY_MODEL_PRIMARY)
            logger.info(f"Loaded primary spaCy: {SPACY_MODEL_PRIMARY}")
        except Exception:
            try:
                nlp = spacy.load(SPACY_MODEL_SECONDARY)
                logger.info(f"Loaded secondary spaCy: {SPACY_MODEL_SECONDARY}")
            except Exception:
                nlp = spacy.blank("en")
                if "sentencizer" not in nlp.pipe_names:
                    nlp.add_pipe("sentencizer")
                logger.info("Loaded spacy.blank('en') fallback")
    except Exception as exc:
        logger.warning(f"spaCy unavailable ({exc}) - continuing with regex/token fallback")
        nlp = None

    logger.info("Initializing embedded semantic embedder...")
    try:
        from sentence_transformers import SentenceTransformer
        embedder = SentenceTransformer(SENTENCE_TRANSFORMER_MODEL)
        logger.info(f"Loaded SentenceTransformer: {SENTENCE_TRANSFORMER_MODEL}")
    except Exception as exc:
        logger.warning(f"Could not load SentenceTransformer ({exc}) - using FallbackEmbedder")
        from backend.services.embedder_fallback import FallbackEmbedder
        embedder = FallbackEmbedder(nlp)

    return nlp, embedder


def analyze_resume_embedded(
    resume_file: Any,
    job_description: str = "",
    access_token: Optional[str] = None,
    user_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Performs full ATS resume parsing and scoring directly in-process.
    Eliminates all network overhead, port conflicts, and duplicate memory consumption.
    """
    from backend.services.resume_parser import parse_resume_file
    from backend.services.resume_analyzer import analyze_full_resume

    # 1. Read file bytes and filename
    if hasattr(resume_file, "name"):
        filename = resume_file.name
    else:
        filename = "resume.pdf"

    if hasattr(resume_file, "getvalue"):
        file_bytes = resume_file.getvalue()
    elif hasattr(resume_file, "read"):
        file_bytes = resume_file.read()
    else:
        file_bytes = bytes(resume_file)

    # 2. Extract structured text
    resume_text, _metadata = parse_resume_file(file_bytes, filename)

    # 3. Get cached AI models (lazy-loaded on demand)
    nlp, embedder = get_cached_models()

    # 4. Run the full scoring & analysis pipeline
    result = analyze_full_resume(
        resume_text=resume_text,
        nlp=nlp,
        embedder=embedder,
        job_description=job_description or "",
    )

    # 5. Format JD comparison
    jd_comparison_result = None
    if result.get("jd_comparison"):
        jd_comparison_result = {
            "match_percentage": round(float(result["jd_comparison"].get("match_percentage", 0.0)), 1),
            "semantic_similarity": round(float(result["jd_comparison"].get("semantic_similarity", 0.0)), 3),
            "matched_keywords": result["jd_comparison"].get("matched_keywords", [])[:20],
            "missing_keywords": result["jd_comparison"].get("missing_keywords", [])[:15],
            "skills_gap": result["jd_comparison"].get("skills_gap", [])[:10],
        }

    # 6. Format detailed feedback objects to dicts
    detailed_fb = [
        fb.model_dump() if hasattr(fb, "model_dump") else (
            dict(fb) if isinstance(fb, dict) else {
                "issue_title": getattr(fb, "issue_title", "Issue"),
                "severity_level": getattr(fb, "severity_level", "medium"),
                "ats_impact": getattr(fb, "ats_impact", "Medium impact"),
                "explanation": getattr(fb, "explanation", ""),
                "how_to_fix": getattr(fb, "how_to_fix", ""),
                "example_improvement": getattr(fb, "example_improvement", None),
                "action_items": getattr(fb, "action_items", []),
                "where_it_appears": getattr(fb, "where_it_appears", None),
            }
        )
        for fb in result.get("detailed_feedback", [])
    ]

    svd_raw = result.get("skill_validation_details") or {}
    skill_val_details = {
        "validated": svd_raw.get("validated", []),
        "unvalidated": svd_raw.get("unvalidated", []),
        "total": svd_raw.get("total", 0),
        "validated_count": svd_raw.get("validated_count", 0),
        "validation_pct": svd_raw.get("validation_pct", 0.0),
    }

    # Match exact AnalysisResponse format
    response_dict = {
        "ATS_score": result["ats_score"],
        "component_scores": result["component_scores"],
        "issues_summary": result["issues_summary"],
        "detailed_feedback": detailed_fb,
        "jd_match_analysis": jd_comparison_result,
        "skill_validation_details": skill_val_details,

        # Retro-compatibility fields
        "ats_score": result["ats_score"],
        "keyword_match": jd_comparison_result["match_percentage"] if jd_comparison_result else 0.0,
        "missing_keywords": result.get("missing_keywords", []),
        "matched_keywords": result.get("matched_keywords", []),
        "skills": list(result.get("skills", [])[:20]),
        "jd_comparison": jd_comparison_result,
        "interpretation": result.get("interpretation", ""),
        "skills_gap_analysis": result.get("skills_gap_analysis"),
        "recommended_jobs": result.get("recommended_jobs"),
        "strengths": result.get("strengths", []),
        "critical_issues": result.get("critical_issues", []),
        "suggestions": result.get("suggestions", []),
    }

    # 7. Persist to Supabase if authenticated (non-blocking)
    if user_id:
        try:
            from backend.database.supabase_db import save_analysis
            _run_async(
                save_analysis(user_id, filename, response_dict, access_token=access_token),
                timeout=8.0,
            )
        except Exception as exc:
            logger.warning(f"History save skipped: {exc}")

    return response_dict


def generate_pdf_embedded(analysis: Dict[str, Any]) -> bytes:
    """Generates the combined ATS PDF audit report in-process."""
    from backend.services.report_generator import generate_html_reports
    from backend.services.pdf_export import generate_combined_pdf

    html_docs = generate_html_reports(analysis)
    return generate_combined_pdf(html_docs)


def get_history_embedded(user_id: str, access_token: Optional[str] = None) -> List[Dict[str, Any]]:
    """Retrieves analysis history from Supabase in-process."""
    from backend.database.supabase_db import get_user_history
    return _run_async(get_user_history(user_id, access_token=access_token), timeout=8.0) or []


def delete_history_embedded(
    analysis_id: str,
    user_id: str,
    access_token: Optional[str] = None,
) -> Dict[str, Any]:
    """Deletes an analysis record from Supabase in-process."""
    from backend.database.supabase_db import delete_analysis
    success = _run_async(
        delete_analysis(analysis_id, user_id, access_token=access_token),
        timeout=8.0,
    )
    return {"status": "deleted" if success else "failed", "id": analysis_id}


def get_history_pdf_embedded(
    analysis_id: str,
    user_id: str,
    access_token: Optional[str] = None,
) -> bytes:
    """Generates historical analysis PDF in-process."""
    from backend.database.supabase_db import get_user_history
    from backend.services.report_generator import generate_html_reports
    from backend.services.pdf_export import generate_combined_pdf

    history = _run_async(get_user_history(user_id, access_token=access_token), timeout=8.0) or []
    analysis_data = next((item["analysis_result"] for item in history if item.get("id") == analysis_id), None)
    if not analysis_data:
        raise ValueError("Analysis record not found")
    html_docs = generate_html_reports(analysis_data)
    return generate_combined_pdf(html_docs)
