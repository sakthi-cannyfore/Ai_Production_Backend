import re
import io
import fitz
from docx import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

splitter = RecursiveCharacterTextSplitter(
    chunk_size    = 300,
    chunk_overlap = 50,
    separators    = ["\n\n", "\n", ". ", " ", ""],
)

TECH_KEYWORDS = {
    "python", "java", "javascript", "typescript", "c++", "c#", "golang", "rust",
    "kotlin", "swift", "php", "ruby", "scala", "dart", "perl", "matlab", "r",
    "react", "angular", "vue", "nextjs", "svelte", "html", "css", "sass", "scss",
    "tailwind", "bootstrap", "jquery", "redux", "webpack", "vite", "figma",
    "react native", "flutter", "electron", "material ui", "chakra ui",
    "nodejs", "fastapi", "django", "flask", "spring", "express", "nestjs",
    "laravel", "rails", "graphql", "rest", "grpc", "websocket",
    "docker", "kubernetes", "aws", "azure", "gcp", "terraform", "ansible",
    "jenkins", "github actions", "gitlab ci", "ci/cd", "linux", "bash",
    "nginx", "apache", "helm", "vercel", "netlify", "heroku", "render",
    "postgresql", "mysql", "mongodb", "redis", "elasticsearch", "sqlite",
    "cassandra", "dynamodb", "firestore", "supabase", "oracle", "mssql",
    "neondb", "planetscale",
    "machine learning", "deep learning", "nlp", "tensorflow", "pytorch",
    "pandas", "numpy", "scikit-learn", "langchain", "openai", "faiss",
    "huggingface", "keras", "xgboost", "spark", "hadoop", "airflow",
    "tableau", "power bi", "excel", "data analysis", "computer vision",
    "git", "github", "gitlab", "bitbucket", "jira", "confluence", "postman",
    "swagger", "vs code", "intellij", "cloudinary", "stripe", "firebase",
}

SOFT_SKILL_KEYWORDS = {
    "leadership", "communication", "teamwork", "problem solving", "critical thinking",
    "time management", "adaptability", "creativity", "collaboration", "mentoring",
    "project management", "agile", "scrum", "kanban", "presentation", "negotiation",
    "analytical", "detail-oriented", "self-motivated", "multitasking", "decision making",
    "conflict resolution", "empathy", "accountability", "coaching", "planning",
    "organization", "prioritization", "cross-functional", "stakeholder management",
}

SECTION_MAP = {
    "summary": [
        "summary", "professional summary", "career summary", "executive summary",
        "objective", "career objective", "professional objective",
        "about me", "about", "profile", "professional profile",
        "introduction", "overview", "personal statement", "who i am",
        "career profile", "professional overview",
    ],
    "skills": [
        "skills", "key skills", "core skills", "competencies", "abilities",
        "areas of expertise", "expertise", "strengths", "skill set",
        "skill summary", "technical competencies",
    ],
    "technical": [
        "technical skills", "tech skills", "technologies", "tools",
        "tech stack", "technical expertise", "technical proficiencies",
        "technology stack", "programming languages", "software skills",
        "it skills", "hard skills", "technologies used", "tools & technologies",
        "tools and technologies", "languages & tools", "languages and tools",
        "technical knowledge",
    ],
    "experience": [
        "experience", "work experience", "professional experience",
        "employment", "employment history", "work history",
        "career history", "career", "positions held",
        "professional background", "job history", "work",
        "internship", "internships", "industrial experience",
        "industry experience", "relevant experience",
    ],
    "projects": [
        "projects", "personal projects", "key projects", "project experience",
        "academic projects", "side projects", "notable projects",
        "project work", "portfolio", "selected projects", "major projects",
        "project highlights", "projects & achievements", "work projects",
    ],
    "education": [
        "education", "academic background", "academic qualifications",
        "qualification", "qualifications", "degree", "degrees",
        "university", "college", "schooling", "academics",
        "educational background", "academic history",
    ],
    "certifications": [
        "certifications", "certification", "certificates", "certificate",
        "professional certifications", "licenses", "accreditations",
        "courses", "training", "workshops", "online courses",
        "professional development", "continuing education",
    ],
    "achievements": [
        "achievements", "accomplishments", "awards", "honors", "honours",
        "recognition", "accolades", "milestones", "highlights",
        "key achievements", "notable achievements",
    ],
    "languages": [
        "languages", "spoken languages", "language proficiency",
        "language skills", "linguistic skills", "known languages",
    ],
    "interests": [
        "interests", "hobbies", "extracurricular", "activities",
        "personal interests", "passions", "hobbies & interests",
    ],
    "contact": [
        "contact", "contact information", "contact details",
        "personal details", "personal information", "details",
    ],
    "volunteer": [
        "volunteer", "volunteering", "volunteer experience",
        "community service", "social work",
    ],
    "publications": [
        "publications", "research", "papers", "articles",
        "conference papers", "journals",
    ],
    "references": ["references", "referees", "reference"],
    "declaration": ["declaration", "i hereby declare"],
}

ALL_HEADINGS = sorted(
    {h for hlist in SECTION_MAP.values() for h in hlist},
    key=len, reverse=True
)


def safe_public_id(filename: str, email: str) -> str:
    base   = re.sub(r"[^\w\-]", "_", filename.rsplit(".", 1)[0])
    prefix = re.sub(r"[^\w]",   "_", email.split("@")[0])
    return f"{prefix}_{base}"


def extract_text(file_bytes: bytes, ctype: str) -> str:
    if ctype == "application/pdf":
        doc  = fitz.open(stream=file_bytes, filetype="pdf")
        text = "\n".join(page.get_text("text") for page in doc)
    else:
        doc  = Document(io.BytesIO(file_bytes))
        text = "\n".join(p.text for p in doc.paragraphs)
    text = text.replace("\u2013", "-").replace("\u2014", "-")
    text = text.replace("\u2022", "-").replace("\u25cf", "-")
    text = text.replace("\u00a0", " ")
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]+",  " ",   text)
    return text.strip()


def _normalise(line: str) -> str:
    s = line.strip().lower()
    s = re.sub(r"[:\.\-\u2013\u2014]+$", "", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def _is_heading(raw_line: str, headings: list) -> bool:
    norm = _normalise(raw_line)
    norm = re.sub(r"^[\d]+\.\s*", "", norm)
    norm = re.sub(r"^[ivxlIVXL]+\.\s*", "", norm)
    for h in headings:
        if norm == h:
            return True
        if norm.startswith(h) and len(norm) <= len(h) + 3:
            return True
    return False


def _extract_all_sections(text: str) -> dict:
    lines           = text.split("\n")
    buckets         = {k: [] for k in SECTION_MAP}
    current_section = None
    for line in lines:
        raw = line.strip()
        if not raw:
            continue
        matched = None
        for key, headers in SECTION_MAP.items():
            if _is_heading(raw, headers):
                matched = key
                break
        if matched:
            current_section = matched
            continue
        if current_section:
            buckets[current_section].append(raw)
    return {k: " | ".join(v) for k, v in buckets.items()}


def _extract_name(text: str) -> str:
    lines = [l.strip() for l in text.split("\n") if l.strip()][:10]
    for line in lines:
        if re.search(r"[@\d/\\|http]", line):
            continue
        words = line.split()
        if 2 <= len(words) <= 5 and len(line) < 60:
            bad = ["resume", "cv", "curriculum", "profile", "portfolio",
                   "contact", "address", "phone", "email", "mobile"]
            if not any(b in line.lower() for b in bad):
                return line
    return ""


def _extract_contact_info(text: str) -> dict:
    email_m    = re.search(r"[\w\.\+\-]+@[\w\-]+\.[a-zA-Z]{2,}", text)
    phone_m    = re.search(r"(\+?\d{1,3}[\s\-\.]?)?(\(?\d{2,4}\)?[\s\-\.]?)(\d{3,4}[\s\-\.]?\d{4})", text)
    linkedin_m = re.search(r"linkedin\.com/in/[\w\-]+", text, re.IGNORECASE)
    if not linkedin_m:
        linkedin_m = re.search(r"linkedin\.com/[\w\-/]+", text, re.IGNORECASE)
    github_m    = re.search(r"github\.com/[\w\-]+", text, re.IGNORECASE)
    portfolio_m = re.search(r"(https?://[\w\-\.]+\.[a-zA-Z]{2,}[\w\-/\.\?=&%#]*)", text)
    location = ""
    first_block = "\n".join(text.split("\n")[:20])
    loc_m = re.search(r"\b([A-Z][a-z]+([\s,]+[A-Z][a-z]+){0,3}(,\s*[A-Z]{2,3})?)\b", first_block)
    if loc_m:
        candidate = loc_m.group(0).strip()
        if len(candidate.split()) <= 5 and not any(
            kw in candidate.lower() for kw in ["university", "college", "institute"]
        ):
            location = candidate
    return {
        "email":     email_m.group(0)         if email_m     else "",
        "phone":     phone_m.group(0).strip() if phone_m     else "",
        "linkedin":  linkedin_m.group(0)      if linkedin_m  else "",
        "github":    github_m.group(0)        if github_m    else "",
        "portfolio": portfolio_m.group(0)     if portfolio_m else "",
        "location":  location,
    }


def _extract_years_of_experience(experience_text: str, full_text: str) -> str:
    combined = (experience_text + " " + full_text[:500]).lower()
    explicit = re.search(
        r"(\d+\.?\d*)\s*\+?\s*years?\s*(of\s*)?(experience|exp|expertise)?",
        combined
    )
    if explicit:
        val = float(explicit.group(1))
        if 0 < val <= 40:
            return f"{int(val) if val == int(val) else val}+ years"
    years_found = re.findall(r"\b(20\d{2}|19\d{2})\b", experience_text)
    if len(years_found) >= 2:
        year_ints = sorted(set(int(y) for y in years_found))
        span = year_ints[-1] - year_ints[0]
        if 0 < span <= 40:
            return f"~{span} years (approx. {year_ints[0]}\u2013{year_ints[-1]})"
    return ""


def _extract_current_role(experience_text: str, summary_text: str, first_lines: str) -> str:
    search_text = (first_lines + " " + summary_text + " " + experience_text).lower()
    titles = [
        "software engineer", "frontend developer", "front end developer",
        "backend developer", "back end developer", "full stack developer",
        "fullstack developer", "full-stack developer", "web developer",
        "react developer", "angular developer", "vue developer",
        "python developer", "java developer", "node developer",
        "mobile developer", "android developer", "ios developer",
        "data scientist", "data analyst", "data engineer",
        "machine learning engineer", "ai engineer", "ml engineer",
        "devops engineer", "cloud engineer", "site reliability engineer",
        "product manager", "project manager", "program manager",
        "ui/ux designer", "ux designer", "ui designer",
        "tech lead", "technical lead", "engineering lead",
        "senior engineer", "senior developer", "senior software engineer",
        "junior developer", "junior engineer", "associate engineer",
        "software developer", "application developer",
        "systems engineer", "solutions architect",
        "qa engineer", "test engineer", "automation engineer",
        "intern", "trainee", "fresher",
    ]
    for title in titles:
        if title in search_text:
            return title.title()
    return ""


def _extract_tech_from_raw(text: str) -> str:
    tl    = text.lower()
    found = sorted(kw for kw in TECH_KEYWORDS if re.search(r"\b" + re.escape(kw) + r"\b", tl))
    return ", ".join(found)


def _extract_soft_skills(text: str) -> str:
    tl    = text.lower()
    found = sorted(kw for kw in SOFT_SKILL_KEYWORDS if re.search(r"\b" + re.escape(kw) + r"\b", tl))
    return ", ".join(found)


def _enrich_tech_skills(sections: dict, full_text: str) -> str:
    from_section = sections.get("technical", "")
    from_raw     = _extract_tech_from_raw(full_text)
    combined     = set()
    for part in [from_section, from_raw]:
        for item in re.split(r"[,\|.\n]+", part):
            item = item.strip().lower()
            if len(item) >= 2:
                combined.add(item)
    for item in re.split(r"[,\|.\n]+", sections.get("skills", "")):
        item = item.strip().lower()
        if item and any(kw in item for kw in TECH_KEYWORDS):
            combined.add(item)
    return ", ".join(sorted(combined))


def _extract_top_n_projects(text: str, sections: dict, n: int = 3) -> list:
    raw = sections.get("projects", "")
    if not raw:
        return []
    lines    = [l.strip() for l in raw.split(" | ") if l.strip()]
    projects = []
    current  = []

    def _is_project_title(line: str) -> bool:
        if re.match(r"^[\d]+[\.\)]\s+\S", line):
            return True
        if re.match(r"^[\-\u2022\u25aa\*\u25c6\u2192\u2713]\s+\S", line):
            return True
        if line.isupper() and 1 <= len(line.split()) <= 6:
            return True
        words = line.split()
        if (3 <= len(words) <= 8
                and len(line) <= 80
                and not line.endswith((",", ";", "and", "or", "the"))
                and not re.search(r"\b(used|built|developed|implemented|created|designed|worked|managed)\b", line.lower())
                and sum(1 for w in words if w and w[0].isupper()) >= len(words) * 0.5):
            return True
        return False

    for line in lines:
        if _is_project_title(line) and current:
            projects.append(" | ".join(current))
            current = [line]
        else:
            current.append(line)
    if current:
        projects.append(" | ".join(current))
    return [p for p in projects if len(p.split()) >= 5][:n]


def _extract_first_n_lines(text: str, n: int = 50) -> str:
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    return " | ".join(lines[:n])


def parse_resume(text: str) -> dict:
    sections     = _extract_all_sections(text)
    contact      = _extract_contact_info(text)
    first_50     = _extract_first_n_lines(text, n=50)
    raw_skills   = sections.get("skills", "")
    tech         = _enrich_tech_skills(sections, text)
    skills       = raw_skills if raw_skills else tech
    soft         = _extract_soft_skills(text)
    experience   = sections.get("experience", "")
    exp_years    = _extract_years_of_experience(experience, text)
    current_role = _extract_current_role(experience, sections.get("summary", ""), first_50)
    top_projects = _extract_top_n_projects(text, sections, n=3)
    projects_str = "\n---\n".join(
        f"Project {i+1}: {p}" for i, p in enumerate(top_projects)
    ) if top_projects else sections.get("projects", "")

    return {
        "candidate_name":   _extract_name(text),
        "current_role":     current_role,
        "email":            contact["email"],
        "phone":            contact["phone"],
        "location":         contact["location"],
        "linkedin":         contact["linkedin"],
        "github":           contact["github"],
        "portfolio":        contact["portfolio"],
        "first_50_lines":   first_50,
        "summary":          sections.get("summary", ""),
        "skills":           skills,
        "technical_skills": tech,
        "soft_skills":      soft,
        "experience":       experience,
        "experience_years": exp_years,
        "projects":         projects_str,
        "project_list":     top_projects,
        "education":        sections.get("education", ""),
        "certifications":   sections.get("certifications", ""),
        "achievements":     sections.get("achievements", ""),
        "languages":        sections.get("languages", ""),
        "interests":        sections.get("interests", ""),
        "volunteer":        sections.get("volunteer", ""),
        "publications":     sections.get("publications", ""),
        "full_text":        text,
    }