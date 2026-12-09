import json
import logging
import os
from datetime import datetime, timezone
from typing import Dict, List, Optional

import httpx

from backend.core.config import SUPABASE_KEY as _CFG_KEY, SUPABASE_URL as _CFG_URL

logger = logging.getLogger("ats_resume_scorer")


def _get_supabase_config() -> tuple[str, str]:
    url = (
        os.getenv("SUPABASE_URL", "")
        or os.getenv("NEXT_PUBLIC_SUPABASE_URL", "")
        or _CFG_URL
        or ""
    ).strip().rstrip("/")
    key = (
        os.getenv("SUPABASE_KEY", "")
        or os.getenv("SUPABASE_ANON_KEY", "")
        or os.getenv("SUPABASE_PUBLISHABLE_KEY", "")
        or os.getenv("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY", "")
        or os.getenv("NEXT_PUBLIC_SUPABASE_ANON_KEY", "")
        or _CFG_KEY
        or ""
    ).strip()
    return url, key


def _get_headers(access_token: Optional[str] = None, prefer: str = "return=representation") -> Optional[Dict[str, str]]:
    url, key = _get_supabase_config()
    if not url or not key:
        return None
    bearer = (access_token or "").strip() or key
    return {
        "apikey": key,
        "Authorization": f"Bearer {bearer}",
        "Content-Type": "application/json",
        "Prefer": prefer,
    }


async def upsert_user_profile(
    user_id: str,
    email: Optional[str] = None,
    full_name: Optional[str] = None,
    access_token: Optional[str] = None,
) -> bool:
    if not user_id or user_id == "anonymous_user" or not access_token:
        return False
    url, _ = _get_supabase_config()
    headers = _get_headers(access_token=access_token, prefer="resolution=merge-duplicates,return=minimal")
    if not url or not headers:
        return False

    payload: Dict[str, object] = {
        "id": user_id,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    if email:
        payload["email"] = email
    if full_name:
        payload["full_name"] = full_name

    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            response = await client.post(
                f"{url}/rest/v1/user_profiles",
                headers=headers,
                params={"on_conflict": "id"},
                json=payload,
            )
            response.raise_for_status()
            return True
    except Exception as exc:
        logger.warning(f"Profile upsert skipped: {exc}")
        return False


async def save_analysis(
    user_id: str,
    filename: str,
    analysis_result: Dict,
    access_token: Optional[str] = None,
) -> Optional[str]:
    if not user_id or user_id == "anonymous_user":
        return None
    url, _ = _get_supabase_config()
    headers = _get_headers(access_token=access_token)
    if not url or not headers:
        return None

    def _json_default(o):
        if hasattr(o, "model_dump"):
            return o.model_dump()
        return str(o)

    serializable_result = json.loads(json.dumps(analysis_result, default=_json_default))
    jd_comp = serializable_result.get("jd_comparison") or serializable_result.get("jd_match_analysis") or {}
    keyword_match = serializable_result.get("keyword_match")
    if keyword_match is None and isinstance(jd_comp, dict):
        keyword_match = jd_comp.get("match_percentage", 0)

    doc = {
        "user_id": user_id,
        "filename": filename,
        "ats_score": serializable_result.get("ats_score", serializable_result.get("ATS_score", 0)),
        "keyword_match": keyword_match or 0,
        "missing_keywords": serializable_result.get("missing_keywords", []),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "analysis_result": serializable_result,
    }

    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            response = await client.post(f"{url}/rest/v1/analyses", headers=headers, json=doc)
            response.raise_for_status()
            data = response.json()
            if data and len(data) > 0:
                inserted_id = str(data[0].get("id"))
                logger.info(f"Saved analysis for user {user_id}: {inserted_id}")
                return inserted_id
            return None
    except Exception as exc:
        logger.error(f"Failed to save analysis to Supabase: {exc}")
        return None


async def get_user_history(
    user_id: str,
    access_token: Optional[str] = None,
) -> List[Dict]:
    if not user_id or user_id == "anonymous_user":
        return []
    url, _ = _get_supabase_config()
    headers = _get_headers(access_token=access_token)
    if not url or not headers:
        return []

    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            response = await client.get(
                f"{url}/rest/v1/analyses",
                headers=headers,
                params={
                    "user_id": f"eq.{user_id}",
                    "order": "created_at.desc",
                },
            )
            response.raise_for_status()
            docs = response.json()

            results = []
            for doc in docs:
                analysis_res = doc.get("analysis_result", {}) or {}
                rec_jobs = analysis_res.get("recommended_jobs") or []
                top_role = rec_jobs[0].get("role", "Resume Audit") if rec_jobs and isinstance(rec_jobs[0], dict) else "Resume Audit"
                results.append({
                    "id": str(doc.get("id")),
                    "filename": doc.get("filename", "resume"),
                    "resume_name": doc.get("filename", "resume"),
                    "job_title": top_role,
                    "ats_score": doc.get("ats_score", 0),
                    "keyword_match": doc.get("keyword_match", 0),
                    "missing_keywords": doc.get("missing_keywords", []),
                    "date": doc.get("created_at", ""),
                    "created_at": doc.get("created_at", ""),
                    "analysis_result": analysis_res,
                })
            return results
    except Exception as exc:
        logger.error(f"Failed to fetch history from Supabase: {exc}")
        return []


async def delete_analysis(
    analysis_id: str,
    user_id: str,
    access_token: Optional[str] = None,
) -> bool:
    if not user_id or user_id == "anonymous_user":
        return False
    url, _ = _get_supabase_config()
    headers = _get_headers(access_token=access_token)
    if not url or not headers:
        return False

    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            response = await client.delete(
                f"{url}/rest/v1/analyses",
                headers=headers,
                params={
                    "id": f"eq.{analysis_id}",
                    "user_id": f"eq.{user_id}",
                },
            )
            response.raise_for_status()
            return True
    except Exception as exc:
        logger.error(f"Failed to delete analysis {analysis_id}: {exc}")
        return False
