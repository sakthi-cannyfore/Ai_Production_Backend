from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from config import ALLOWED_RESUME_TYPES
from db import get_conn
from services import upload_resume_to_supabase, faiss_upsert
from services.faiss_service import faiss_index
from utils import splitter


router = APIRouter()


@router.post("/rawresume")
async def upload_raw_resume(
    user_id: int        = Form(...),
    resume:  UploadFile = File(...),
):
    if resume.content_type not in ALLOWED_RESUME_TYPES:
        raise HTTPException(status_code=422, detail=f"Only PDF or DOCX allowed.")

    try:
        file_bytes = await resume.read()

        file_url = await upload_resume_to_supabase(
            user_id      = user_id,
            file_bytes   = file_bytes,
            filename     = resume.filename,
            content_type = resume.content_type,
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Supabase upload failed: {e}")

    conn = await get_conn()
    try:
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS raw_resumes (
                id               SERIAL PRIMARY KEY,
                user_id          INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                file_name        TEXT,
                file_type        TEXT,
                resume_file_url  TEXT,
                uploaded_at      TIMESTAMP DEFAULT NOW()
            )
        """)

        user = await conn.fetchrow("SELECT id FROM users WHERE id = $1", user_id)
        if not user:
            raise HTTPException(status_code=404, detail=f"user_id {user_id} not found.")

        await conn.execute(
            """
            INSERT INTO raw_resumes (user_id, file_name, file_type, resume_file_url)
            VALUES ($1, $2, $3, $4)
            """,
            user_id,
            resume.filename,
            resume.content_type,
            file_url,
        )
        print(f"✅ Saved to raw_resumes for user_id={user_id}")

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"DB save failed: {e}")
    finally:
        await conn.close()

    return {
        "message":         "Resume uploaded successfully.",
        "user_id":         user_id,
        "file_name":       resume.filename,
        "file_type":       resume.content_type,
        "resume_file_url": file_url,
    }


@router.post("/reindex/{user_id}")
async def reindex_user(user_id: int):
    conn = await get_conn()
    try:
        row = await conn.fetchrow(
            "SELECT raw_text FROM resume_data WHERE user_id=$1", user_id
        )
    finally:
        await conn.close()

    if not row or not row["raw_text"]:
        raise HTTPException(status_code=404, detail="No raw_text found for this user.")

    chunks = splitter.split_text(row["raw_text"])
    if not chunks:
        raise HTTPException(status_code=400, detail="Could not split resume text into chunks.")

    faiss_upsert(user_id, chunks)

    return {
        "message":        f"Re-indexed user_id={user_id}",
        "chunks_created": len(chunks),
        "total_vectors":  faiss_index.ntotal,
    }