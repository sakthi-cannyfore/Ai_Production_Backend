
"""
main.py  —  AI Resume Analyser
────────────────────────────────────────────────────────────────────────
Run: uvicorn main:app --reload
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from db import create_tables
from routes import users_router, match_router, resume_router
from routes.parser import router as parser_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    await create_tables()
    yield


app = FastAPI(title="AI Resume Analyser", version="3.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(users_router)
app.include_router(match_router)
app.include_router(resume_router)
app.include_router(parser_router)  