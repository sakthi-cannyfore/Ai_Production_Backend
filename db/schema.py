from db.database import get_conn


async def create_tables():
    conn = await get_conn()
    try:
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id         SERIAL PRIMARY KEY,
                username   VARCHAR(100) NOT NULL,
                email      VARCHAR(255) NOT NULL UNIQUE,
                role       VARCHAR(50)  NOT NULL,
                phone      VARCHAR(20),
                image_url  TEXT,
                resume_url TEXT,
                created_at TIMESTAMP DEFAULT NOW()
            )
        """)
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS resume_data (
                id               SERIAL PRIMARY KEY,
                user_id          INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                candidate_name   TEXT,
                skills           TEXT,
                technical_skills TEXT,
                experience       TEXT,
                education        TEXT,
                certifications   TEXT,
                raw_text         TEXT,
                created_at       TIMESTAMP DEFAULT NOW(),
                UNIQUE (user_id)
            )
        """)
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
        print("✅ NeonDB tables ready.")
    finally:
        await conn.close()