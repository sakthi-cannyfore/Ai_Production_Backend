import uuid
from supabase import create_client
from config import SUPABASE_URL, SUPABASE_KEY

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)


async def upload_resume_to_supabase(
    user_id:      int,
    file_bytes:   bytes,
    filename:     str,
    content_type: str,
) -> str:
    """Upload PDF/DOCX to Supabase Storage and return public URL."""
    unique_id = uuid.uuid4().hex[:8]
    file_path = f"user_{user_id}/{unique_id}_{filename}"

    supabase.storage.from_("resumes").upload(
        path         = file_path,
        file         = file_bytes,
        file_options = {"content-type": content_type},
    )

    public_url = supabase.storage.from_("resumes").get_public_url(file_path)
    print(f"☁️  Supabase upload success: {public_url}")
    return public_url