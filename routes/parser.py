"""
routes/parser.py  —  POST /parse-resume
- Accepts PDF or DOCX
- Extracts text → splits chunks → temp in-memory FAISS (discarded)
- Uses LangChain + Groq (llama-3.3-70b) to extract fields
- Returns JSON — NOTHING stored anywhere, separate from match route Groq usage
"""

import os
import json
import traceback
import numpy as np
import faiss

from fastapi import APIRouter, File, UploadFile, HTTPException
from sentence_transformers import SentenceTransformer
from langchain_groq import ChatGroq
from langchain_core.prompts import PromptTemplate

from config import ALLOWED_RESUME_TYPES
from utils import extract_text, splitter
from models import AIExtractResponse

router = APIRouter()

GROQ_API_KEY = os.environ.get("GROQ_KEY", "")

llm = ChatGroq(
    model       = "llama-3.3-70b-versatile",
    api_key     = GROQ_API_KEY,
    temperature = 0,
)

PROMPT_TEMPLATE = PromptTemplate(
    input_variables=["resume_text"],
    template="""You are an expert HR resume parser. Extract the following fields from the resume text below.
Return ONLY a valid JSON object with exactly these keys. If a field is not found, use "".

Fields:
- candidate_name      : Full name
- email               : Email address
- role                : Current or target job role
- phone               : Phone number
- skills              : Comma-separated technical and soft skills
- total_exp           : Total years of experience (e.g. "4 years")
- current_location    : Current city/location
- company             : Current or most recent company
- notice_period       : Notice period (e.g. "30 days", "Immediate")
- ctc                 : Current CTC if mentioned (e.g. "12 LPA")
- ectc                : Expected CTC if mentioned
- preferred_location  : Preferred work location
- rel_exp             : Relevant experience in core domain (e.g. "3 years")

Resume Text:
---
{resume_text}
---

Return ONLY the JSON object. No explanation, no markdown, no ```json wrapper.""",
)

chain = PROMPT_TEMPLATE | llm

_embed_model = SentenceTransformer("all-MiniLM-L6-v2")
EMBED_DIM    = 384

FIELD_DEFAULTS = {
    "candidate_name": "", "email": "", "role": "", "phone": "",
    "skills": "", "total_exp": "", "current_location": "", "company": "",
    "notice_period": "", "ctc": "", "ectc": "",
    "preferred_location": "", "rel_exp": "",
}


def _temp_embed_and_discard(chunks: list):
    vecs = _embed_model.encode(
        chunks, convert_to_numpy=True, show_progress_bar=False
    ).astype(np.float32)
    faiss.normalize_L2(vecs)
    tmp = faiss.IndexFlatIP(EMBED_DIM)
    tmp.add(vecs)


def _clean_json(raw: str) -> str:
    raw = raw.strip()
    if raw.startswith("```"):
        parts = raw.split("```")
        raw   = parts[1] if len(parts) > 1 else raw
        if raw.startswith("json"):
            raw = raw[4:]
    return raw.strip()


@router.post("/parse-resume", response_model=AIExtractResponse)
async def parse_resume_ai(resume: UploadFile = File(...)):
    if not GROQ_API_KEY:
        raise HTTPException(status_code=500, detail="GROQ_KEY not set in environment.")

    if resume.content_type not in ALLOWED_RESUME_TYPES:
        raise HTTPException(
            status_code=422,
            detail=f"Bad file type: {resume.content_type}. Use PDF or DOCX."
        )

    try:
        resume_bytes = await resume.read()
        raw_text     = extract_text(resume_bytes, resume.content_type)

        if not raw_text or len(raw_text) < 50:
            raise HTTPException(status_code=422, detail="Could not extract text from resume.")

        print(f"📄 Temp parse: {len(raw_text)} chars")

        chunks = splitter.split_text(raw_text)
        print(f"✂️  {len(chunks)} temp chunks (not stored)")

        _temp_embed_and_discard(chunks)

        resume_text = "\n\n".join(chunks[:20])

        response = await chain.ainvoke({"resume_text": resume_text})
        raw_json = response.content if hasattr(response, "content") else str(response)
        raw_json = _clean_json(raw_json)

        data = json.loads(raw_json)
        for k, v in FIELD_DEFAULTS.items():
            data.setdefault(k, v)

        print(f"✅ Extracted: name={data.get('candidate_name')} | skills={str(data.get('skills'))[:60]}")
        return data

    except json.JSONDecodeError as e:
        print(f"⚠️  Invalid JSON from Groq: {e}")
        raise HTTPException(status_code=500, detail=f"AI returned invalid JSON: {e}")
    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Parse error: {e}")