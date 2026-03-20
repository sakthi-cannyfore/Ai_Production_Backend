from typing import List
from fastapi import APIRouter, Form, HTTPException

from db import get_conn
from models import MatchedCandidate, JDMatchResponse, CandidateAnalysis
from services import faiss_search, analyse_candidate_with_groq
from services.faiss_service import faiss_index

router = APIRouter()


@router.post("/match-jd", response_model=JDMatchResponse)
async def match_jd(
    job_description: str = Form(..., description="Paste the full job description"),
    top_k: int           = Form(3,   description="Number of top matches to return"),
):
    if not job_description.strip():
        raise HTTPException(status_code=422, detail="Job description is empty.")

    print(f"\n🔍 JD search | top_k={top_k} | FAISS vectors={faiss_index.ntotal}")

    hits = faiss_search(job_description, top_k=top_k)

    if not hits:
        return JDMatchResponse(
            job_description=job_description[:200],
            total_matches=0,
            results=[],
        )

    uid_list = [uid for uid, _, _ in hits]

    conn = await get_conn()
    try:
        user_rows = await conn.fetch(
            "SELECT id, username, email, role, phone, image_url, resume_url FROM users WHERE id = ANY($1::int[])",
            uid_list,
        )
        users_map = {r["id"]: dict(r) for r in user_rows}

        res_rows = await conn.fetch(
            """SELECT user_id, candidate_name, skills, technical_skills,
                      experience, education, certifications
               FROM   resume_data WHERE user_id = ANY($1::int[])""",
            uid_list,
        )
        res_map = {r["user_id"]: dict(r) for r in res_rows}

        raw_rows = await conn.fetch(
            """SELECT DISTINCT ON (user_id) user_id, resume_file_url
               FROM raw_resumes
               WHERE user_id = ANY($1::int[])
               ORDER BY user_id, uploaded_at DESC""",
            uid_list,
        )
        raw_map = {r["user_id"]: r["resume_file_url"] for r in raw_rows}

    finally:
        await conn.close()

    results: List[MatchedCandidate] = []
    for user_id, score, matched_chunk in hits:
        u = users_map.get(user_id)
        if not u:
            continue
        r = res_map.get(user_id, {})

        candidate_data = {
            "candidate_name":   r.get("candidate_name"),
            "role":             u.get("role"),
            "skills":           r.get("skills"),
            "technical_skills": r.get("technical_skills"),
            "experience":       r.get("experience"),
            "education":        r.get("education"),
            "certifications":   r.get("certifications"),
            "similarity_score": round(score, 4),
            "matched_chunk":    matched_chunk,
        }

        groq_raw    = await analyse_candidate_with_groq(job_description, candidate_data)
        ai_analysis = CandidateAnalysis(**groq_raw)

        results.append(MatchedCandidate(
            user_id          = user_id,
            username         = u["username"],
            email            = u["email"],
            role             = u["role"],
            phone            = u.get("phone"),
            image_url        = u.get("image_url"),
            resume_url       = u.get("resume_url"),
            candidate_name   = r.get("candidate_name"),
            skills           = r.get("skills"),
            technical_skills = r.get("technical_skills"),
            experience       = r.get("experience"),
            education        = r.get("education"),
            certifications   = r.get("certifications"),
            similarity_score = round(score, 4),
            matched_chunk    = matched_chunk,
            resume_file_url  = raw_map.get(user_id),
            ai_analysis      = ai_analysis,
        ))

    jd_preview = job_description[:300] + ("..." if len(job_description) > 300 else "")
    return JDMatchResponse(
        job_description=jd_preview,
        total_matches=len(results),
        results=results,
    )