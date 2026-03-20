import asyncpg
from fastapi import HTTPException
from config import NEON_URL


async def get_conn():
    if not NEON_URL:
        raise HTTPException(
            status_code=500,
            detail="NEON_DATABASE_URL is missing. Check your .env file."
        )
    return await asyncpg.connect(NEON_URL)