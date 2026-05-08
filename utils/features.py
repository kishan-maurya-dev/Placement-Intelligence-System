"""
Feature extraction utilities.

This file finds useful information from resume text:
    1. Skills
    2. Projects
    3. Education
"""

import re


COMMON_SKILLS = [
    "python",
    "java",
    "c++",
    "c",
    "javascript",
    "html",
    "css",
    "sql",
    "mysql",
    "mongodb",
    "machine learning",
    "deep learning",
    "data analysis",
    "pandas",
    "numpy",
    "matplotlib",
    "seaborn",
    "scikit-learn",
    "power bi",
    "power query",
    "dax",
    "excel",
    "tensorflow",
    "django",
    "flask",
    "streamlit",
    "react",
    "git",
    "github",
    "docker",
    "aws",
    "azure",
    "linux",
    "node",
    "node.js",
    "express",
    "typescript",
    "tailwind",
    "bootstrap",
    "php",
    "laravel",
    "spring",
    "spring boot",
    "rest api",
    "api",
    "firebase",
    "tableau",
    "nlp",
    "opencv",
    "keras",
]

SECTION_ALIASES = {
    "skills": [
        "skills",
        "technical skills",
        "key skills",
        "core skills",
        "technologies",
        "tools and technologies",
        "programming languages",
    ],
    "projects": [
        "projects",
        "academic projects",
        "personal projects",
        "project work",
        "major projects",
        "minor projects",
    ],
    "training": [
        "training",
        "trainings",
        "workshops",
        "industrial training",
        "placement training",
    ],
    "certificates": [
        "certificates",
        "certifications",
        "courses",
        "licenses and certifications",
    ],
    "education": [
        "education",
        "academic details",
        "academic qualification",
        "academic qualifications",
        "educational qualification",
        "educational qualifications",
        "qualification",
        "qualifications",
    ],
    "experience": [
        "experience",
        "work experience",
        "internship",
        "internships",
        "professional experience",
    ],
    "achievements": [
        "achievements",
        "activities",
        "extra curricular",
        "extracurricular",
    ],
}

SECTION_HEADINGS = {
    heading for headings in SECTION_ALIASES.values() for heading in headings
}

EDUCATION_KEYWORDS = [
    "b.tech",
    "btech",
    "bachelor",
    "engineering",
    "computer science",
    "information technology",
    "cgpa",
    "university",
    "college",
    "intermediate",
    "matriculate",
    "percentage",
]


def clean_text(text: str) -> str:
    """Convert text into a cleaner format for searching."""
    text = text.lower()
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def get_lines(resume_text: str) -> list[str]:
    """Return non-empty resume lines."""
    return [line.strip() for line in resume_text.splitlines() if line.strip()]


def normalize_heading(line: str) -> str:
    """Normalize a possible section heading for tolerant matching."""
    line = line.strip().lower()
    line = re.sub(r"^[\W\d_]+", "", line)
    line = re.sub(r"[:\-–—|]+$", "", line)
    line = re.sub(r"\s+", " ", line)
    return line.strip()


def is_section_heading(line: str) -> bool:
    """Check whether a line is a resume section heading."""
    heading_part = line.partition(":")[0]
    normalized = normalize_heading(heading_part)
    return normalized in SECTION_HEADINGS


def get_section_lines(resume_text: str, heading_names: list[str]) -> list[str]:
    """Get lines that appear below a specific resume section."""
    lines = get_lines(resume_text)
    wanted_headings = set()
    for heading in heading_names:
        normalized_heading = normalize_heading(heading)
        wanted_headings.add(normalized_heading)
        wanted_headings.update(SECTION_ALIASES.get(normalized_heading, []))

    section_lines = []
    inside_section = False

    for line in lines:
        heading_part, separator, inline_value = line.partition(":")
        lower_line = normalize_heading(heading_part if separator else line)

        if lower_line in wanted_headings:
            inside_section = True
            if inline_value.strip():
                section_lines.append(inline_value.strip())
            continue

        if inside_section and is_section_heading(line):
            break

        if inside_section:
            section_lines.append(line)

    return section_lines


def extract_skills(resume_text: str) -> list[str]:
    """Find known technical skills in resume text."""
    text = clean_text(resume_text)
    found_skills = []

    for skill in COMMON_SKILLS:
        if skill == "c++":
            pattern = r"(?<!\w)c\+\+(?!\w)"
        elif skill == "c":
            pattern = r"(?<!\w)c(?![\w+#])"
        else:
            escaped_skill = re.escape(skill)
            pattern = rf"(?<!\w){escaped_skill}(?!\w)"

        if re.search(pattern, text):
            found_skills.append(skill)

    return found_skills


def extract_projects(resume_text: str) -> list[str]:
    """Find project title lines from the Projects section."""
    project_section = get_section_lines(resume_text, ["projects"])
    project_lines = []

    explicit_project_titles = []
    for line in project_section or get_lines(resume_text):
        match = re.search(r"\bproject\s+title\s*:\s*(.+)", line, re.IGNORECASE)
        if match:
            explicit_project_titles.append(match.group(1).strip())

    if explicit_project_titles:
        return explicit_project_titles

    title_lines = []
    for line in project_section:
        clean_line = re.sub(r"^[\s•*-]+", "", line).strip()
        lower_line = clean_line.lower()

        if re.search(r"^(?:description|technologies used|impact/achievements|demo/code link|tech stack)\s*:", lower_line):
            continue

        starts_like_description = re.search(
            r"^(?:developed|built|designed|added|implemented|analyzed|cleaned|trained|learned|gained|created|worked|used)\b",
            lower_line,
        )
        is_probable_title = (
            ("|" in clean_line or "github" in lower_line)
            and len(clean_line.split()) <= 18
            and not starts_like_description
        )

        if clean_line and is_probable_title:
            title_lines.append(clean_line)

    if title_lines:
        return title_lines

    for line in project_section:
        clean_line = re.sub(r"^[\s•*-]+", "", line).strip()
        lower_line = clean_line.lower()

        if re.search(r"^(?:description|technologies used|impact/achievements|demo/code link|tech stack)\s*:", lower_line):
            continue

        starts_like_description = re.search(
            r"^(?:developed|built|designed|added|implemented|analyzed|cleaned|trained|learned|gained|created|worked|used)\b",
            lower_line,
        )
        looks_like_project_title = re.search(
            r"\b(app|system|portal|website|dashboard|prediction|management|simulator)\b",
            lower_line,
        )
        is_description = len(clean_line.split()) > 14 or starts_like_description

        if clean_line and looks_like_project_title and not is_description:
            project_lines.append(clean_line)

    if project_lines:
        return project_lines

    for line in project_section:
        clean_line = re.sub(r"^[\s•*-]+", "", line).strip()
        if 2 <= len(clean_line.split()) <= 14:
            project_lines.append(clean_line)

    if project_lines:
        return project_lines

    for line in get_lines(resume_text):
        clean_line = re.sub(r"^[\s•*-]+", "", line).strip()
        lower_line = clean_line.lower()

        if ("project" in lower_line or "github" in lower_line) and len(clean_line) > 5:
            project_lines.append(clean_line)

    return project_lines


def extract_education(resume_text: str) -> list[str]:
    """Find education-related lines from resume text."""
    education_section = get_section_lines(resume_text, ["education"])

    if education_section:
        return education_section

    education_lines = []

    for line in get_lines(resume_text):
        lower_line = line.lower()
        has_education_keyword = any(
            keyword in lower_line for keyword in EDUCATION_KEYWORDS
        )
        has_class_marks = re.search(
            r"\b(?:10th|12th|xii|class\s*x|class\s*xii|ssc|hsc)\b.*(?:%|percentage|marks|cgpa)",
            lower_line,
        )

        if (has_education_keyword or has_class_marks) and len(line) > 3:
            education_lines.append(line)

    return education_lines


def extract_certificates(resume_text: str) -> list[str]:
    """Find certificate lines from the Certificates section."""
    certificate_lines = get_section_lines(resume_text, ["certificates"])

    if certificate_lines:
        return certificate_lines

    return [
        line
        for line in get_lines(resume_text)
        if any(word in line.lower() for word in ["certificate", "certification", "certified", "course"])
    ]


def extract_training(resume_text: str) -> list[str]:
    """Find training lines from the Training section."""
    training_lines = get_section_lines(resume_text, ["training"])

    if training_lines:
        return training_lines

    return [
        line
        for line in get_lines(resume_text)
        if any(word in line.lower() for word in ["training", "industrial training", "placement training", "bootcamp"])
    ]


def analyze_resume_text(resume_text: str) -> dict:
    """Return all extracted resume details in one dictionary."""
    return {
        "skills": extract_skills(resume_text),
        "projects": extract_projects(resume_text),
        "education": extract_education(resume_text),
        "certificates": extract_certificates(resume_text),
        "training": extract_training(resume_text),
    }
