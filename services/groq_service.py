from config import GROQ_KEY

def _parse_llm_response(text: str) -> dict:
    """Parse structured LLM response into a clean dict."""
    result = {
        "matching_score":    "N/A",
        "matched_skills":    "N/A",
        "missing_skills":    "N/A",
        "skills_to_improve": "N/A",
        "overall_summary":   "N/A",
    }
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("MATCHING_SCORE:"):
            result["matching_score"]    = line.split(":", 1)[1].strip()
        elif line.startswith("MATCHED_SKILLS:"):
            result["matched_skills"]    = line.split(":", 1)[1].strip()
        elif line.startswith("MISSING_SKILLS:"):
            result["missing_skills"]    = line.split(":", 1)[1].strip()
        elif line.startswith("SKILLS_TO_IMPROVE:"):
            result["skills_to_improve"] = line.split(":", 1)[1].strip()
        elif line.startswith("OVERALL_SUMMARY:"):
            result["overall_summary"]   = line.split(":", 1)[1].strip()
    return result


async def analyse_candidate_with_groq(job_description: str, candidate: dict) -> dict:
    if not GROQ_KEY:
        return {
            "matching_score":    "N/A — add GROQ_API_KEY to .env",
            "matched_skills":    "N/A",
            "missing_skills":    "N/A",
            "skills_to_improve": "N/A",
            "overall_summary":   "Groq skipped — GROQ_API_KEY not set in .env",
        }

    prompt = f"""You are an expert AI Resume Analyser.

Carefully read the Job Description and this Candidate's full profile.
Give a detailed, honest, individual assessment comparing this candidate to the JD requirements.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
JOB DESCRIPTION:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{job_description}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
CANDIDATE PROFILE:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Name             : {candidate.get("candidate_name") or "N/A"}
Current Role     : {candidate.get("role") or "N/A"}
Skills           : {candidate.get("skills") or "N/A"}
Technical Skills : {candidate.get("technical_skills") or "N/A"}
Experience       : {candidate.get("experience") or "N/A"}
Education        : {candidate.get("education") or "N/A"}
Certifications   : {candidate.get("certifications") or "N/A"}
FAISS Score      : {candidate.get("similarity_score", 0)} / 1.0

Most Relevant Resume Chunk:
{candidate.get("matched_chunk") or "N/A"}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Respond in EXACTLY this format — no extra lines, no markdown, no bullets:

MATCHING_SCORE: [your percentage estimate e.g. "74% match"]
MATCHED_SKILLS: [comma-separated skills this candidate HAS that the JD needs]
MISSING_SKILLS: [comma-separated skills the JD requires that this candidate lacks]
SKILLS_TO_IMPROVE: [specific actionable steps this candidate should take]
OVERALL_SUMMARY: [2-3 sentences on overall fit, strengths, and gaps]"""

    
    try:
        from groq import Groq
        import asyncio

        client = Groq(api_key=GROQ_KEY)

        def _call_groq():
            completion = client.chat.completions.create(
                model                 = "openai/gpt-oss-120b",
                messages              = [{"role": "user", "content": prompt}],
                temperature           = 0.2,
                max_completion_tokens = 1024,
                top_p                 = 1,
                reasoning_effort      = "medium",
                stream                = False,
                stop                  = None,
            )
            return completion.choices[0].message.content

        raw = await asyncio.get_event_loop().run_in_executor(None, _call_groq)
        raw = raw.strip()

        print(f"🤖 Groq → {candidate.get('candidate_name', 'unknown')}:\n{raw[:400]}\n")
        return _parse_llm_response(raw)

    except Exception as e:
        print(f"⚠️  Groq failed for {candidate.get('candidate_name', 'unknown')}: {e}")
        return {
            "matching_score":    "Analysis failed",
            "matched_skills":    "Analysis failed",
            "missing_skills":    "Analysis failed",
            "skills_to_improve": "Analysis failed",
            "overall_summary":   f"Groq error: {str(e)}",
        }
