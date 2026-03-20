import os
import cloudinary
from dotenv import load_dotenv

load_dotenv()

# ── Database ──────────────────────────────────────────────────────────────────
NEON_URL   = os.getenv("NEON_DATABASE_URL")

# ── AI Keys ───────────────────────────────────────────────────────────────────
GROQ_KEY   = os.getenv("GROQ_API_KEY")

# ── Supabase ──────────────────────────────────────────────────────────────────
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

# ── Cloudinary ────────────────────────────────────────────────────────────────
cloudinary.config(
    cloud_name = os.getenv("CLOUDINARY_CLOUD_NAME"),
    api_key    = os.getenv("CLOUDINARY_API_KEY"),
    api_secret = os.getenv("CLOUDINARY_API_SECRET"),
    secure     = True,
)

# ── Debug prints ──────────────────────────────────────────────────────────────
print(f"🔗 NEON_URL    : {'✅ YES' if NEON_URL    else '❌ MISSING'}")
print(f"🤖 GROQ_KEY    : {'✅ YES' if GROQ_KEY    else '⚠️  MISSING'}")
print(f"📦 SUPABASE_URL: {'✅ YES' if SUPABASE_URL else '⚠️  MISSING'}")

# ── Allowed file types ────────────────────────────────────────────────────────
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
ALLOWED_RESUME_TYPES = {
    "application/pdf",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}