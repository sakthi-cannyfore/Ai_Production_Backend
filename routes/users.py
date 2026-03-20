import re
import traceback
import cloudinary
import cloudinary.uploader
import asyncpg
from typing import Optional
from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from config import ALLOWED_IMAGE_TYPES, ALLOWED_RESUME_TYPES
from db import get_conn
from models import UserResponse, HIRING_STATUSES
from utils import extract_text, parse_resume, safe_public_id, splitter
from services import faiss_upsert, upload_resume_to_supabase

router = APIRouter()


@router.post("/users", response_model=UserResponse, status_code=201)
async def create_user(
    username:            str                  = Form(...),
    email:               str                  = Form(...),
    role:                str                  = Form(...),
    phone:               Optional[str]        = Form(None),
    image:               Optional[UploadFile] = File(None),
    resume:              Optional[UploadFile] = File(None),
    skills:              Optional[str]        = Form(None),
    total_exp:           Optional[str]        = Form(None),
    preferred_location:  Optional[str]        = Form(None),
    rel_exp:             Optional[str]        = Form(None),
    ctc:                 Optional[str]        = Form(None),
    ectc:                Optional[str]        = Form(None),
    notice_period:       Optional[str]        = Form(None),
    company:             Optional[str]        = Form(None),
    current_location:    Optional[str]        = Form(None),
    date_profile_taken:  Optional[str]        = Form(None),
    status:              Optional[str]        = Form("Screening"),
):
    if phone and not re.match(r"^\+?[\d\s\-()]{7,20}$", phone):
        raise HTTPException(status_code=422, detail="Invalid phone number.")

    if status and status not in HIRING_STATUSES:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid status. Choose from: {', '.join(HIRING_STATUSES)}"
        )

    image_url: Optional[str] = None
    if image:
        if image.content_type not in ALLOWED_IMAGE_TYPES:
            raise HTTPException(status_code=422, detail=f"Bad image type: {image.content_type}")
        try:
            r = cloudinary.uploader.upload(
                await image.read(),
                folder        = "resume_app/images",
                public_id     = safe_public_id(image.filename, email),
                resource_type = "image",
                overwrite     = True,
            )
            image_url = r["secure_url"]
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Image upload error: {e}")

    resume_url:   Optional[str]   = None
    resume_bytes: Optional[bytes] = None
    resume_ctype: Optional[str]   = None

    if resume:
        if resume.content_type not in ALLOWED_RESUME_TYPES:
            raise HTTPException(status_code=422, detail=f"Bad resume type: {resume.content_type}")
        resume_bytes = await resume.read()
        resume_ctype = resume.content_type
        try:
            r = cloudinary.uploader.upload(
                resume_bytes,
                folder        = "resume_app/resumes",
                public_id     = safe_public_id(resume.filename, email),
                resource_type = "raw",
                overwrite     = True,
            )
            resume_url = r["secure_url"]
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Resume upload error: {e}")

    from datetime import date as date_type
    parsed_date = None
    if date_profile_taken:
        try:
            parsed_date = date_type.fromisoformat(date_profile_taken)
        except ValueError:
            parsed_date = None   

    conn = await get_conn()
    try:
        row = await conn.fetchrow(
            """
            INSERT INTO users (
                username, email, role, phone, image_url, resume_url,
                skills, total_exp, preferred_location, rel_exp,
                ctc, ectc, notice_period, company, current_location,
                date_profile_taken, status
            )
            VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17)
            RETURNING id, username, email, role, phone, image_url, resume_url,
                      skills, total_exp, preferred_location, rel_exp,
                      ctc, ectc, notice_period, company, current_location,
                      date_profile_taken, status
            """,
            username, email, role, phone, image_url, resume_url,
            skills, total_exp, preferred_location, rel_exp,
            ctc, ectc, notice_period, company, current_location,
            parsed_date, status or "Screening",
        )
    except asyncpg.UniqueViolationError:
        raise HTTPException(status_code=409, detail="Email already registered.")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"DB error: {e}")
    finally:
        await conn.close()

    user_id: int = row["id"]

    if resume_bytes and resume_ctype:
        try:
            raw_text = extract_text(resume_bytes, resume_ctype)
            print(f"📄 Extracted {len(raw_text)} chars for user_id={user_id}")

            parsed = parse_resume(raw_text)
            print(f"🔎 Parsed: {parsed}")

            chunks = splitter.split_text(raw_text)
            print(f"✂️  {len(chunks)} chunks")

            conn2 = await get_conn()
            try:
                await conn2.execute(
                    """
                    INSERT INTO resume_data
                        (user_id, candidate_name, skills, technical_skills,
                         experience, education, certifications, raw_text)
                    VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
                    ON CONFLICT (user_id) DO UPDATE SET
                        candidate_name   = EXCLUDED.candidate_name,
                        skills           = EXCLUDED.skills,
                        technical_skills = EXCLUDED.technical_skills,
                        experience       = EXCLUDED.experience,
                        education        = EXCLUDED.education,
                        certifications   = EXCLUDED.certifications,
                        raw_text         = EXCLUDED.raw_text
                    """,
                    user_id,
                    parsed["candidate_name"],
                    parsed["skills"],
                    parsed["technical_skills"],
                    parsed["experience"],
                    parsed["education"],
                    parsed["certifications"],
                    raw_text,
                )
            finally:
                await conn2.close()

            faiss_upsert(user_id, chunks)

        except Exception:
            traceback.print_exc()
            print(f"⚠️  Resume processing error for user {user_id}")

    raw_resume_url: Optional[str] = None
    if resume_bytes and resume_ctype and resume:
        try:
            raw_resume_url = await upload_resume_to_supabase(
                user_id      = user_id,
                file_bytes   = resume_bytes,
                filename     = resume.filename,
                content_type = resume_ctype,
            )
            conn3 = await get_conn()
            try:
                await conn3.execute(
                    """
                    INSERT INTO raw_resumes (user_id, file_name, file_type, resume_file_url)
                    VALUES ($1, $2, $3, $4)
                    """,
                    user_id, resume.filename, resume_ctype, raw_resume_url,
                )
                print(f"✅ raw_resumes saved for user_id={user_id}")
            finally:
                await conn3.close()
        except Exception as e:
            print(f"⚠️  Supabase/raw_resumes error for user {user_id}: {e}")

    return {
        **dict(row),
        "date_profile_taken": str(row["date_profile_taken"]) if row["date_profile_taken"] else None,
        "message":            "User registered successfully.",
        "resume_file_url":    raw_resume_url,
    }

@router.patch("/users/{user_id}/status")
async def update_user_status(user_id: int, status: str = Form(...)):
    if status not in HIRING_STATUSES:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid status. Allowed: {', '.join(HIRING_STATUSES)}"
        )
    conn = await get_conn()
    try:
        result = await conn.execute(
            "UPDATE users SET status=$1 WHERE id=$2", status, user_id
        )
        if result == "UPDATE 0":
            raise HTTPException(status_code=404, detail="User not found.")
    finally:
        await conn.close()
    return {"user_id": user_id, "status": status, "message": "Status updated."}


@router.get("/users")
async def list_all_users(
    name:   Optional[str] = None,
    email:  Optional[str] = None,
    role:   Optional[str] = None,
    skills: Optional[str] = None,
    status: Optional[str] = None,
):
    conn = await get_conn()
    try:
        conditions = []
        params     = []
        idx        = 1

        if name:
            conditions.append(f"u.username ILIKE ${idx}")
            params.append(f"%{name}%")
            idx += 1
        if email:
            conditions.append(f"u.email ILIKE ${idx}")
            params.append(f"%{email}%")
            idx += 1
        if role:
            conditions.append(f"u.role ILIKE ${idx}")
            params.append(f"%{role}%")
            idx += 1
        if status:
            conditions.append(f"u.status ILIKE ${idx}")
            params.append(f"%{status}%")
            idx += 1
        if skills:
            conditions.append(
                f"(u.skills ILIKE ${idx} OR rd.skills ILIKE ${idx} OR rd.technical_skills ILIKE ${idx})"
            )
            params.append(f"%{skills}%")
            idx += 1

        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""

        user_rows = await conn.fetch(
            f"""
            SELECT u.id, u.username, u.email, u.role, u.phone,
                   u.image_url, u.resume_url, u.skills, u.total_exp,
                   u.preferred_location, u.rel_exp, u.ctc, u.ectc,
                   u.notice_period, u.company, u.current_location,
                   u.date_profile_taken, u.status, u.created_at,
                   rd.skills AS parsed_skills
            FROM users u
            LEFT JOIN resume_data rd ON rd.user_id = u.id
            {where}
            ORDER BY u.id
            """,
            *params,
        )

        resume_rows = await conn.fetch(
            "SELECT id, user_id, file_name, file_type, resume_file_url, uploaded_at FROM raw_resumes ORDER BY uploaded_at DESC"
        )
    finally:
        await conn.close()

    resume_map: dict = {}
    for r in resume_rows:
        uid = r["user_id"]
        if uid not in resume_map:
            resume_map[uid] = []
        resume_map[uid].append({
            "raw_resume_id":   r["id"],
            "file_name":       r["file_name"],
            "file_type":       r["file_type"],
            "resume_file_url": r["resume_file_url"],
            "uploaded_at":     str(r["uploaded_at"]),
        })

    result = []
    for u in user_rows:
        uid = u["id"]
        result.append({
            "user_id":            uid,
            "username":           u["username"],
            "email":              u["email"],
            "role":               u["role"],
            "phone":              u["phone"],
            "image_url":          u["image_url"],
            "resume_url":         u["resume_url"],
            "skills":             u["skills"] or u["parsed_skills"],
            "total_exp":          u["total_exp"],
            "preferred_location": u["preferred_location"],
            "rel_exp":            u["rel_exp"],
            "ctc":                u["ctc"],
            "ectc":               u["ectc"],
            "notice_period":      u["notice_period"],
            "company":            u["company"],
            "current_location":   u["current_location"],
            "date_profile_taken": str(u["date_profile_taken"]) if u["date_profile_taken"] else None,
            "status":             u["status"],
            "created_at":         str(u["created_at"]),
            "raw_resumes":        resume_map.get(uid, []),
        })

    return {"total_users": len(result), "users": result}