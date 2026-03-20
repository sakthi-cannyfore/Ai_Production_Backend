from fastapi import APIRouter, Query

from db import get_conn
from services.faiss_service import faiss_index, faiss_meta, embed_texts

router = APIRouter()


@router.get("/debug/users")
async def debug_users():
    conn = await get_conn()
    try:
        users = await conn.fetch(
            "SELECT id, username, email, role, resume_url FROM users ORDER BY id"
        )
        resume_data = await conn.fetch(
            "SELECT user_id, candidate_name, skills, technical_skills FROM resume_data"
        )
    finally:
        await conn.close()

    res_map = {r["user_id"]: dict(r) for r in resume_data}

    faiss_counts: dict = {}
    for m in faiss_meta:
        uid = m["user_id"]
        faiss_counts[uid] = faiss_counts.get(uid, 0) + 1

    result = []
    for u in users:
        uid = u["id"]
        result.append({
            "user_id":       uid,
            "username":      u["username"],
            "email":         u["email"],
            "role":          u["role"],
            "resume_url":    u["resume_url"],
            "parsed_name":   res_map.get(uid, {}).get("candidate_name"),
            "parsed_skills": res_map.get(uid, {}).get("skills"),
            "parsed_tech":   res_map.get(uid, {}).get("technical_skills"),
            "faiss_vectors": faiss_counts.get(uid, 0),
        })

    return {
        "total_users":   len(result),
        "total_vectors": faiss_index.ntotal,
        "users":         result,
    }


@router.get("/debug/search")
async def debug_search(q: str = Query(..., description="Search query to test")):
    if faiss_index.ntotal == 0:
        return {"error": "FAISS index is empty. Upload resumes first."}

    import numpy as np
    query_vec       = embed_texts([q])
    k               = min(10, faiss_index.ntotal)
    scores, indices = faiss_index.search(query_vec, k)

    hits = []
    for idx, score in zip(indices[0], scores[0]):
        if idx < 0 or idx >= len(faiss_meta):
            continue
        meta = faiss_meta[idx]
        hits.append({
            "faiss_index":   int(idx),
            "user_id":       meta["user_id"],
            "score":         round(float(score), 4),
            "chunk_preview": meta["chunk_text"][:200],
        })

    return {"query": q, "total_vectors": faiss_index.ntotal, "hits": hits}


@router.get("/health")
async def health():
    return {
        "status":        "ok",
        "faiss_vectors": faiss_index.ntotal,
        "faiss_users":   len(set(m["user_id"] for m in faiss_meta)),
    }