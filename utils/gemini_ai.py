import json
import os
from pathlib import Path
import re


def load_local_env() -> None:
    """Load simple KEY=value entries from a local .env file if present."""
    env_path = Path(__file__).resolve().parents[1] / ".env"

    if not env_path.exists():
        return

    for line in env_path.read_text(encoding="utf-8").splitlines():
        clean_line = line.strip()

        if not clean_line or clean_line.startswith("#") or "=" not in clean_line:
            continue

        key, value = clean_line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")

        if key and key not in os.environ:
            os.environ[key] = value


load_local_env()


def parse_json_response(text: str) -> dict:
    """Parse a Gemini response that should contain one JSON object."""
    clean_text = text.strip()
    clean_text = re.sub(r"^```(?:json)?", "", clean_text, flags=re.IGNORECASE).strip()
    clean_text = re.sub(r"```$", "", clean_text).strip()

    if not clean_text.startswith("{"):
        match = re.search(r"\{.*\}", clean_text, re.DOTALL)
        if match:
            clean_text = match.group(0)

    return json.loads(clean_text)


def as_list(value) -> list[str]:
    """Normalize model output fields that should be lists."""
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]

    if isinstance(value, str) and value.strip():
        return [item.strip() for item in re.split(r",|;", value) if item.strip()]

    return []


def as_number(value, default: float, minimum: float, maximum: float) -> float:
    """Normalize numeric model output into a safe range."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default

    return max(minimum, min(number, maximum))


def as_yes_no(value, default: str = "No") -> str:
    """Normalize model output booleans for model input fields."""
    if isinstance(value, bool):
        return "Yes" if value else "No"

    if isinstance(value, str):
        return "Yes" if value.strip().lower() in {"yes", "true", "1", "present"} else "No"

    return default


def normalize_extraction(data: dict) -> dict:
    """Normalize Gemini resume extraction JSON into app field names."""
    projects = as_list(data.get("projects"))
    certificates = as_list(data.get("certificates") or data.get("certifications_list"))
    training = as_list(data.get("training"))
    education = as_list(data.get("education"))
    skills = as_list(data.get("skills"))

    return {
        "skills": skills,
        "projects": projects,
        "education": education,
        "certificates": certificates,
        "training": training,
        "profile": {
            "cgpa": as_number(data.get("cgpa"), 7.0, 0, 10),
            "internships": int(as_number(data.get("internships"), 0, 0, 5)),
            "projects_count": int(as_number(data.get("projects_count"), len(projects), 0, 10)),
            "certifications": int(as_number(data.get("certifications_count") or data.get("certifications"), len(certificates), 0, 10)),
            "aptitude_score": as_number(data.get("aptitude_score"), 75.0, 0, 100),
            "soft_skills_rating": as_number(data.get("soft_skills_rating"), 4.0 if len(skills) < 8 else 4.4, 0, 5),
            "extracurricular_activities": as_yes_no(data.get("extracurricular_activities")),
            "placement_training": as_yes_no(data.get("placement_training") or bool(training)),
            "ssc_marks": as_number(data.get("ssc_marks"), 75.0, 0, 100),
            "hsc_marks": as_number(data.get("hsc_marks"), 75.0, 0, 100),
        },
    }


def generate_gemini_resume_extraction(resume_text: str) -> dict:
    """Extract structured resume data with Gemini when GEMINI_API_KEY is set."""
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        return {
            "enabled": False,
            "status": "Set GEMINI_API_KEY to enable AI resume extraction.",
            "data": None,
        }

    try:
        from google import genai
    except ImportError:
        return {
            "enabled": False,
            "status": "Install google-genai to enable Gemini resume extraction.",
            "data": None,
        }

    model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    trimmed_resume = resume_text[:12000]

    prompt = f"""
Extract placement dashboard data from this CV.
Return only valid JSON. Do not wrap it in markdown.
Do not invent missing facts. Use 0 for missing counts and use defaults only for aptitude_score, soft_skills_rating, ssc_marks, and hsc_marks.

Required JSON keys:
name, email, phone,
skills: array of technical skills,
projects: array of project titles only, not descriptions,
projects_count: number,
certificates: array of certificate/course titles only,
certifications_count: number,
training: array of training titles,
internships: number of real internships only,
education: array of education lines,
cgpa: number out of 10,
ssc_marks: percentage number,
hsc_marks: percentage number,
aptitude_score: number from 0 to 100,
soft_skills_rating: number from 0 to 5,
extracurricular_activities: true or false,
placement_training: true or false

Important:
- A project sentence containing the word internship is not an internship.
- Count certificate titles, not organizations or date fragments.
- Count only project titles, not bullet descriptions or tech stack lines.
- If there is no internship section or internship role, internships must be 0.

CV text:
{trimmed_resume}
"""

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
        )
        raw_data = parse_json_response(response.text or "")
    except Exception as error:
        return {
            "enabled": True,
            "status": f"Gemini extraction failed: {error}",
            "data": None,
        }

    return {
        "enabled": True,
        "status": "Gemini resume extraction used.",
        "data": normalize_extraction(raw_data),
    }


def parse_suggestions(text: str) -> list[str]:
    """Convert Gemini text into a short list of suggestion lines."""
    suggestions = []

    for line in text.splitlines():
        clean_line = re.sub(r"^\s*(?:[-*]|\d+[.)])\s*", "", line).strip()
        if clean_line:
            suggestions.append(clean_line)

    return suggestions[:6]


def generate_gemini_resume_suggestions(
    resume_text: str,
    profile: dict,
    skills: list[str],
    projects: list[str],
) -> dict:
    """Generate optional AI suggestions with Gemini when GEMINI_API_KEY is set."""
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        return {
            "enabled": False,
            "status": "Set GEMINI_API_KEY to enable AI resume suggestions.",
            "suggestions": [],
        }

    try:
        from google import genai
    except ImportError:
        return {
            "enabled": False,
            "status": "Install google-genai to enable Gemini suggestions.",
            "suggestions": [],
        }

    model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    trimmed_resume = resume_text[:6000]

    prompt = f"""
You are a placement resume reviewer for Indian college students.
Give exactly 5 practical improvement suggestions for this candidate.
Focus on missing skills, project quality, internships, measurable impact, and ATS keywords.
Do not invent facts. Keep each suggestion under 22 words.

Detected profile:
- CGPA: {profile.get("cgpa")}
- Internships: {profile.get("internships")}
- Projects count: {profile.get("projects_count")}
- Certifications: {profile.get("certifications")}
- Skills: {", ".join(skills) if skills else "Not detected"}
- Projects: {"; ".join(projects) if projects else "Not detected"}

Resume text:
{trimmed_resume}
"""

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
        )
    except Exception as error:
        return {
            "enabled": True,
            "status": f"Gemini request failed: {error}",
            "suggestions": [],
        }

    suggestions = parse_suggestions(response.text or "")

    return {
        "enabled": True,
        "status": "Gemini suggestions generated.",
        "suggestions": suggestions,
    }
