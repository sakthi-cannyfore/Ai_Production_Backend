from pydantic import BaseModel
from typing import Optional, List


HIRING_STATUSES = [
    "Screening",
    "L1 Interview",
    "L2 Interview",
    "HR Interview",
    "Offer Released",
    "Pre-Onboarding",
    "Onboarded",
    "Rejected",
    "Awaiting Feedback",
    "On Hold",
    "Offer Rejected",
]


class UserResponse(BaseModel):
    id:                  int
    username:            str
    email:               str
    role:                str
    phone:               Optional[str]
    image_url:           Optional[str]
    resume_url:          Optional[str]
    resume_file_url:     Optional[str] = None
    skills:              Optional[str] = None
    total_exp:           Optional[str] = None
    preferred_location:  Optional[str] = None
    rel_exp:             Optional[str] = None
    ctc:                 Optional[str] = None
    ectc:                Optional[str] = None
    notice_period:       Optional[str] = None
    company:             Optional[str] = None
    current_location:    Optional[str] = None
    date_profile_taken:  Optional[str] = None
    status:              Optional[str] = "Screening"
    message:             str


class CandidateAnalysis(BaseModel):
    matching_score:    str
    matched_skills:    str
    missing_skills:    str
    skills_to_improve: str
    overall_summary:   str


class MatchedCandidate(BaseModel):
    user_id:             int
    username:            str
    email:               str
    role:                str
    phone:               Optional[str]
    image_url:           Optional[str]
    resume_url:          Optional[str]
    candidate_name:      Optional[str]
    skills:              Optional[str]
    technical_skills:    Optional[str]
    experience:          Optional[str]
    education:           Optional[str]
    certifications:      Optional[str]
    similarity_score:    float
    matched_chunk:       str
    resume_file_url:     Optional[str] = None
    status:              Optional[str] = None
    ai_analysis:         Optional[CandidateAnalysis] = None


class JDMatchResponse(BaseModel):
    job_description: str
    total_matches:   int
    results:         List[MatchedCandidate]


class AIExtractResponse(BaseModel):
    """Returned by POST /parse-resume — temp extraction, nothing stored."""
    candidate_name:      str
    email:               str
    role:                str
    phone:               str
    skills:              str
    total_exp:           str
    current_location:    str
    company:             str
    notice_period:       str
    ctc:                 str
    ectc:                str
    preferred_location:  str
    rel_exp:             str