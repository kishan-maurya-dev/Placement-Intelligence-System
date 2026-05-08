"""
Flask web app for Placement Prediction + Resume Analyzer.

How to run:
    flask --app app run --port 5001
"""

import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

import joblib
import pandas as pd
from flask import Flask, jsonify, render_template, request

from utils.features import analyze_resume_text
from utils.gemini_ai import generate_gemini_resume_extraction, generate_gemini_resume_suggestions
from utils.parser import ResumeExtractionError, extract_resume_text
from utils.recommendation import generate_resume_feedback


app = Flask(__name__)

MODEL_PATH = Path("models/placement_model.pkl")

FEATURE_COLUMNS = [
    "cgpa",
    "internships",
    "projects",
    "workshops_certifications",
    "aptitudetestscore",
    "softskillsrating",
    "extracurricularactivities",
    "placementtraining",
    "ssc_marks",
    "hsc_marks",
]

MODEL = joblib.load(MODEL_PATH) if MODEL_PATH.exists() else None


def get_field_name(mode: str, key: str) -> str:
    """Use separate form fields for manual and resume modes."""
    return f"{mode}_{key}"


def get_float(form, mode: str, key: str, default: float = 0.0) -> float:
    """Read a float value from form data."""
    try:
        return float(form.get(get_field_name(mode, key), default))
    except ValueError:
        return default


def get_int(form, mode: str, key: str, default: int = 0) -> int:
    """Read an integer value from form data."""
    try:
        return int(float(form.get(get_field_name(mode, key), default)))
    except ValueError:
        return default


def split_skills(skills_text: str) -> list[str]:
    """Convert comma-separated skills into a clean list."""
    skills = []

    for skill in skills_text.split(","):
        clean_skill = skill.strip().lower()
        if clean_skill:
            skills.append(clean_skill)

    return skills


def count_keywords(text: str, keywords: list[str]) -> int:
    """Count how many resume lines mention a group of keywords."""
    count = 0

    for line in text.splitlines():
        lower_line = line.lower()
        if any(keyword in lower_line for keyword in keywords):
            count += 1

    return count


def line_has_keyword(line: str, keywords: list[str]) -> bool:
    """Match resume keywords without letting Class X match Class XII."""
    lower_line = line.lower()

    for keyword in keywords:
        escaped_keyword = re.escape(keyword.lower()).replace(r"\ ", r"\s+")
        if re.search(rf"(?<!\w){escaped_keyword}(?!\w)", lower_line):
            return True

    return False


def find_first_number(
    text: str,
    keywords: list[str],
    default: float,
    minimum: float = 0,
    maximum: float = 100,
) -> float:
    """Find a useful number near important resume keywords."""
    for line in text.splitlines():
        if line_has_keyword(line, keywords):
            numbers = re.findall(r"\d+(?:\.\d+)?", line)
            plausible_numbers = [
                float(number)
                for number in numbers
                if minimum <= float(number) <= maximum
            ]
            if plausible_numbers:
                return plausible_numbers[-1]

    return default


def clamp_number(value: float, minimum: float, maximum: float) -> float:
    """Keep a numeric resume value inside the model's expected range."""
    return max(minimum, min(value, maximum))


def find_percentage_from_lines(lines: list[str], keywords: list[str], default: float) -> float:
    """Find percentage marks from education lines."""
    for line in lines:
        lower_line = line.lower()
        if line_has_keyword(line, keywords):
            percent_match = re.search(r"(\d+(?:\.\d+)?)\s*%", line)
            if percent_match:
                return clamp_number(float(percent_match.group(1)), 0, 100)

            percentage_match = re.search(
                r"(?:percentage|marks|score|secured)\s*[:\-]?\s*(\d+(?:\.\d+)?)",
                lower_line,
            )
            if percentage_match:
                return clamp_number(float(percentage_match.group(1)), 0, 100)

            numbers = [float(number) for number in re.findall(r"\d+(?:\.\d+)?", line)]
            plausible_marks = [number for number in numbers if 35 <= number <= 100]
            if plausible_marks:
                return clamp_number(plausible_marks[-1], 0, 100)

    return default


def find_cgpa(text: str, default: float = 7.0) -> float:
    """Find CGPA from patterns like CGPA: 7.0 or 8.2/10."""
    patterns = [
        r"(?:cgpa|gpa|sgpa)\s*[:\-]?\s*(\d+(?:\.\d+)?)(?:\s*/\s*(10|100))?",
        r"(\d+(?:\.\d+)?)(?:\s*/\s*(10|100))?\s*(?:cgpa|gpa|sgpa)",
    ]
    match = None

    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            break

    if not match:
        return default

    cgpa = float(match.group(1))
    scale = match.group(2) if len(match.groups()) > 1 else None

    if scale == "100" or cgpa > 10:
        cgpa = round(cgpa / 10, 1)

    return clamp_number(cgpa, 0, 10)


def count_resume_items(lines: list[str], fallback_text: str, keywords: list[str]) -> int:
    """Count section items and fall back to keyword mentions in the whole CV."""
    useful_items = []

    for line in lines:
        if not line.strip() or re.fullmatch(r"[\W_]+", line.strip()):
            continue

        split_items = re.split(r",|;", line)
        useful_items.extend(item.strip() for item in split_items if item.strip())

    if useful_items:
        return len(useful_items)

    return count_keywords(fallback_text, keywords)


def count_internships_from_resume(resume_text: str) -> int:
    """Count real internship entries without matching generic project descriptions."""
    internship_lines = []

    for line in resume_text.splitlines():
        lower_line = line.lower()

        if not any(keyword in lower_line for keyword in ["intern", "internship", "trainee"]):
            continue

        if len(line.split()) > 18 and any(word in lower_line for word in ["project", "feature", "system", "app"]):
            continue

        looks_like_role = re.search(
            r"\b(?:intern|internship|trainee)\b.*(?:at|@|\||-)|(?:at|@|\||-).*\b(?:intern|internship|trainee)\b",
            lower_line,
        )
        if looks_like_role:
            internship_lines.append(line)

    return len(internship_lines)


def infer_profile_from_resume(resume_text: str, resume_data: dict) -> dict:
    """Estimate model fields from resume text so upload mode needs no manual input."""
    lower_text = resume_text.lower()
    education_lines = resume_data.get("education", [])

    cgpa = find_cgpa(resume_text)

    projects_count = len(resume_data.get("projects", []))

    if projects_count == 0:
        projects_count = count_keywords(
            resume_text,
            ["project", "github", "portfolio", "dashboard", "website", "app"],
        )
    certificates = resume_data.get("certificates", [])
    training_lines = resume_data.get("training", [])

    internships = count_internships_from_resume(resume_text)
    certifications = count_resume_items(
        certificates,
        resume_text,
        ["certification", "certificate", "certified", "course", "workshop"],
    )

    skills_count = len(resume_data.get("skills", []))
    soft_skills_rating = 4.4 if skills_count >= 8 else 4.0

    return {
        "cgpa": clamp_number(cgpa, 0, 10),
        "internships": min(internships, 5),
        "projects_count": min(projects_count, 10),
        "certifications": min(certifications, 10),
        "aptitude_score": find_first_number(
            resume_text,
            ["aptitude", "aptitude score", "test score", "assessment score", "coding score"],
            78.0 if "leetcode" in lower_text or "hacker rank" in lower_text else 75.0,
            0,
            100,
        ),
        "soft_skills_rating": soft_skills_rating,
        "extracurricular_activities": "Yes" if any(word in lower_text for word in ["club", "volunteer", "event", "sports", "leadership", "achievements"]) else "No",
        "placement_training": "Yes" if training_lines or "placement training" in lower_text else "No",
        "ssc_marks": find_percentage_from_lines(
            education_lines or resume_text.splitlines(),
            ["matriculate", "ssc", "10th", "class x", "x standard"],
            75.0,
        ),
        "hsc_marks": find_percentage_from_lines(
            education_lines or resume_text.splitlines(),
            ["intermediate", "hsc", "12th", "class xii", "xii", "higher secondary"],
            75.0,
        ),
    }


def build_model_input(profile: dict) -> pd.DataFrame:
    """Create one-row input for the trained ML model."""
    row = {
        "cgpa": profile["cgpa"],
        "internships": profile["internships"],
        "projects": profile["projects_count"],
        "workshops_certifications": profile["certifications"],
        "aptitudetestscore": profile["aptitude_score"],
        "softskillsrating": profile["soft_skills_rating"],
        "extracurricularactivities": profile["extracurricular_activities"],
        "placementtraining": profile["placement_training"],
        "ssc_marks": profile["ssc_marks"],
        "hsc_marks": profile["hsc_marks"],
    }

    return pd.DataFrame([row], columns=FEATURE_COLUMNS)


def predict_placement(profile: dict) -> dict:
    """Predict placement result and probability."""
    if MODEL is None:
        return {"available": False, "prediction": "Model not trained", "probability": None}

    model_input = build_model_input(profile)
    prediction = MODEL.predict(model_input)[0]
    probability = None

    if hasattr(MODEL, "predict_proba"):
        probability = float(MODEL.predict_proba(model_input)[0][1])

    return {
        "available": True,
        "prediction": "Placed" if int(prediction) == 1 else "Not Placed",
        "probability": probability,
    }


def build_profile_from_request(mode: str) -> dict:
    """Read student profile fields for only the selected mode."""
    form = request.form

    if mode == "resume":
        return {
            "mode": mode,
            "cgpa": 7.0,
            "internships": 0,
            "projects_count": 0,
            "certifications": 0,
            "aptitude_score": 75.0,
            "soft_skills_rating": 4.0,
            "extracurricular_activities": "No",
            "placement_training": "No",
            "ssc_marks": 75.0,
            "hsc_marks": 75.0,
            "skills": [],
        }

    return {
        "mode": mode,
        "cgpa": get_float(form, mode, "cgpa"),
        "internships": get_int(form, mode, "internships"),
        "projects_count": get_int(form, mode, "projects"),
        "certifications": get_int(form, mode, "certifications"),
        "aptitude_score": get_float(form, mode, "aptitude_score"),
        "soft_skills_rating": get_float(form, mode, "soft_skills_rating"),
        "extracurricular_activities": form.get(get_field_name(mode, "extracurricular_activities"), "No"),
        "placement_training": form.get(get_field_name(mode, "placement_training"), "No"),
        "ssc_marks": get_float(form, mode, "ssc_marks"),
        "hsc_marks": get_float(form, mode, "hsc_marks"),
        "skills": split_skills(form.get(get_field_name(mode, "skills"), "")),
    }


def analyze_uploaded_resume(profile: dict) -> dict:
    """Extract resume information only for resume upload mode."""
    uploaded_file = request.files.get("resume_file")

    if profile["mode"] != "resume" or uploaded_file is None or uploaded_file.filename == "":
        return {
            "uploaded": False,
            "skills": profile["skills"],
            "projects": [],
            "education": [],
            "text_preview": "",
            "error": "",
        }

    suffix = Path(uploaded_file.filename).suffix

    with NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
        uploaded_file.save(temp_file.name)
        temp_path = Path(temp_file.name)

    try:
        resume_text = extract_resume_text(temp_path)
    except ResumeExtractionError as error:
        return {
            "uploaded": True,
            "skills": [],
            "projects": [],
            "education": [],
            "certificates": [],
            "training": [],
            "text_preview": "",
            "error": str(error),
        }
    except Exception:
        return {
            "uploaded": True,
            "skills": [],
            "projects": [],
            "education": [],
            "certificates": [],
            "training": [],
            "text_preview": "",
            "error": "This resume could not be read. Please try a text-based PDF, DOCX, DOC, RTF, TXT, PNG, or JPG file.",
        }
    finally:
        temp_path.unlink(missing_ok=True)

    resume_data = analyze_resume_text(resume_text)
    inferred_profile = infer_profile_from_resume(resume_text, resume_data)
    ai_extraction = generate_gemini_resume_extraction(resume_text)
    ai_data = ai_extraction.get("data")

    if ai_data:
        resume_data = {
            "skills": ai_data.get("skills") or resume_data["skills"],
            "projects": ai_data.get("projects") or resume_data["projects"],
            "education": ai_data.get("education") or resume_data["education"],
            "certificates": ai_data.get("certificates") or resume_data.get("certificates", []),
            "training": ai_data.get("training") or resume_data.get("training", []),
        }
        inferred_profile.update(ai_data.get("profile", {}))

    return {
        "uploaded": True,
        "skills": resume_data["skills"],
        "projects": resume_data["projects"],
        "education": resume_data["education"],
        "certificates": resume_data.get("certificates", []),
        "training": resume_data.get("training", []),
        "text_preview": resume_text[:1200],
        "full_text": resume_text,
        "inferred_profile": inferred_profile,
        "extraction": {
            "source": "gemini" if ai_data else "local",
            "enabled": ai_extraction["enabled"],
            "status": ai_extraction["status"],
        },
        "error": "",
    }


def build_extra_suggestions(profile: dict, probability: float | None) -> list[str]:
    """Suggestions based on dataset-specific fields."""
    suggestions = []

    if profile["aptitude_score"] < 75:
        suggestions.append("Practice aptitude questions regularly to improve shortlisting chances.")

    if profile["soft_skills_rating"] < 4:
        suggestions.append("Improve communication, teamwork, and interview presentation skills.")

    if profile["placement_training"] == "No":
        suggestions.append("Attend placement training or mock interview sessions.")

    if profile["extracurricular_activities"] == "No":
        suggestions.append("Add leadership, club, volunteer, or event experience if available.")

    if profile["ssc_marks"] < 70 or profile["hsc_marks"] < 70:
        suggestions.append("Highlight projects and skills strongly to balance lower school marks.")

    if probability is not None and probability < 0.5:
        suggestions.append("Focus first on aptitude score, project count, and internship experience.")

    return suggestions


@app.route("/")
def home():
    """Show the main page."""
    return render_template("index.html", model_loaded=MODEL is not None)


@app.route("/health")
def health():
    """Health check endpoint for Render."""
    return jsonify({"status": "ok", "model_loaded": MODEL is not None})


@app.route("/api/analyze", methods=["POST"])
def analyze():
    """Analyze selected input mode and return JSON for JavaScript."""
    mode = request.form.get("input_mode", "manual")

    if mode not in {"manual", "resume"}:
        mode = "manual"

    profile = build_profile_from_request(mode)
    resume = analyze_uploaded_resume(profile)

    if mode == "resume":
        profile.update(resume.get("inferred_profile", {}))
        profile["skills"] = resume["skills"]
        skills = resume["skills"]
        projects_for_score = resume["projects"] or ["Project"] * profile["projects_count"]
        ai_feedback = generate_gemini_resume_suggestions(
            resume.get("full_text", ""),
            profile,
            skills,
            resume["projects"],
        )
    else:
        skills = profile["skills"]
        projects_for_score = ["Project"] * profile["projects_count"]
        ai_feedback = {
            "enabled": False,
            "status": "AI suggestions run only for resume uploads.",
            "suggestions": [],
        }
        resume = {
            "uploaded": False,
            "skills": skills,
            "projects": [],
            "education": [],
            "text_preview": "Manual input mode selected. Resume extraction was not used.",
        }

    feedback = generate_resume_feedback(
        cgpa=profile["cgpa"],
        skills=skills,
        projects=projects_for_score,
        internships=profile["internships"],
        certifications=profile["certifications"],
    )

    prediction = predict_placement(profile)
    feedback["suggestions"] = feedback["suggestions"] + build_extra_suggestions(
        profile,
        prediction["probability"],
    )
    feedback["ai"] = ai_feedback
    resume.pop("full_text", None)

    return jsonify(
        {
            "profile": profile,
            "resume": resume,
            "feedback": feedback,
            "prediction": prediction,
            "mode": mode,
            "charts": {
                "profile_counts": [
                    {"label": "Internships", "value": profile["internships"], "max": 3},
                    {"label": "Projects", "value": profile["projects_count"], "max": 6},
                    {"label": "Certifications", "value": profile["certifications"], "max": 5},
                    {"label": "Aptitude", "value": profile["aptitude_score"], "max": 100},
                    {"label": "Soft Skills", "value": profile["soft_skills_rating"], "max": 5},
                    {"label": "SSC", "value": profile["ssc_marks"], "max": 100},
                    {"label": "HSC", "value": profile["hsc_marks"], "max": 100},
                ],
                "score_breakdown": feedback["score_breakdown"],
            },
        }
    )


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(debug=True, host="0.0.0.0", port=port)
