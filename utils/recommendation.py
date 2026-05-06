"""
Resume scoring and recommendation utilities.

This file gives:
    1. Resume score out of 100
    2. Strengths
    3. Weaknesses
    4. Improvement suggestions
"""


def calculate_resume_score(
    cgpa: float = 0.0,
    skills: list[str] | None = None,
    projects: list[str] | None = None,
    internships: int = 0,
    certifications: int = 0,
) -> int:
    """
    Calculate a simple resume score out of 100.

    Score distribution:
        CGPA: 25 marks
        Skills: 30 marks
        Projects: 20 marks
        Internships: 15 marks
        Certifications: 10 marks
    """
    skills = skills or []
    projects = projects or []

    score = 0

    # CGPA score: full 25 marks for CGPA 10.
    score += min(cgpa, 10) * 2.5

    # Skills score: full 30 marks for 10 or more skills.
    score += min(len(skills), 10) * 3

    # Projects score: full 20 marks for 4 or more projects.
    score += min(len(projects), 4) * 5

    # Internship score: full 15 marks for 2 or more internships.
    score += min(internships, 2) * 7.5

    # Certification score: full 10 marks for 3 or more certifications.
    score += min(certifications, 3) * (10 / 3)

    return round(score)


def calculate_score_breakdown(
    cgpa: float = 0.0,
    skills: list[str] | None = None,
    projects: list[str] | None = None,
    internships: int = 0,
    certifications: int = 0,
) -> dict[str, float]:
    """Return marks earned in each resume score category."""
    skills = skills or []
    projects = projects or []

    return {
        "CGPA": round(min(cgpa, 10) * 2.5, 1),
        "Skills": round(min(len(skills), 10) * 3, 1),
        "Projects": round(min(len(projects), 4) * 5, 1),
        "Internships": round(min(internships, 2) * 7.5, 1),
        "Certifications": round(min(certifications, 3) * (10 / 3), 1),
    }


def get_strengths(
    cgpa: float = 0.0,
    skills: list[str] | None = None,
    projects: list[str] | None = None,
    internships: int = 0,
    certifications: int = 0,
) -> list[str]:
    """Find strong areas in the candidate profile."""
    skills = skills or []
    projects = projects or []
    strengths = []

    if cgpa >= 8:
        strengths.append("Good academic performance")

    if len(skills) >= 6:
        strengths.append("Strong technical skill set")

    if len(projects) >= 2:
        strengths.append("Good project experience")

    if internships >= 1:
        strengths.append("Has internship experience")

    if certifications >= 1:
        strengths.append("Has completed certifications")

    if not strengths:
        strengths.append("Profile has a good starting point for improvement")

    return strengths


def get_weaknesses(
    cgpa: float = 0.0,
    skills: list[str] | None = None,
    projects: list[str] | None = None,
    internships: int = 0,
    certifications: int = 0,
) -> list[str]:
    """Find weak areas in the candidate profile."""
    skills = skills or []
    projects = projects or []
    weaknesses = []

    if cgpa < 7:
        weaknesses.append("CGPA is below many common placement shortlisting criteria")

    if len(skills) < 4:
        weaknesses.append("Technical skills section needs more depth")

    if len(projects) < 2:
        weaknesses.append("Project experience is limited")

    if internships == 0:
        weaknesses.append("No internship experience mentioned")

    if certifications == 0:
        weaknesses.append("No certifications mentioned")

    if not weaknesses:
        weaknesses.append("No major weakness found from the given details")

    return weaknesses


def get_suggestions(
    cgpa: float = 0.0,
    skills: list[str] | None = None,
    projects: list[str] | None = None,
    internships: int = 0,
    certifications: int = 0,
) -> list[str]:
    """Give practical suggestions to improve placement chances."""
    skills = skills or []
    projects = projects or []
    suggestions = []

    if cgpa < 7:
        suggestions.append("Try to improve CGPA or highlight strong projects to balance it")

    if len(skills) < 4:
        suggestions.append("Add important skills like Python, SQL, Git, and one web framework")

    if len(projects) < 2:
        suggestions.append("Build at least two complete projects and add GitHub links")

    if internships == 0:
        suggestions.append("Apply for internships, virtual internships, or open-source programs")

    if certifications == 0:
        suggestions.append("Complete one or two certifications related to your target role")

    if "python" in skills and "sql" not in skills:
        suggestions.append("Learn SQL because it is useful for most software and data roles")

    if not suggestions:
        suggestions.append("Keep your resume updated with measurable achievements")

    return suggestions


def generate_resume_feedback(
    cgpa: float = 0.0,
    skills: list[str] | None = None,
    projects: list[str] | None = None,
    internships: int = 0,
    certifications: int = 0,
) -> dict:
    """Generate complete resume feedback in one dictionary."""
    skills = skills or []
    projects = projects or []

    return {
        "score": calculate_resume_score(
            cgpa=cgpa,
            skills=skills,
            projects=projects,
            internships=internships,
            certifications=certifications,
        ),
        "score_breakdown": calculate_score_breakdown(
            cgpa=cgpa,
            skills=skills,
            projects=projects,
            internships=internships,
            certifications=certifications,
        ),
        "strengths": get_strengths(
            cgpa=cgpa,
            skills=skills,
            projects=projects,
            internships=internships,
            certifications=certifications,
        ),
        "weaknesses": get_weaknesses(
            cgpa=cgpa,
            skills=skills,
            projects=projects,
            internships=internships,
            certifications=certifications,
        ),
        "suggestions": get_suggestions(
            cgpa=cgpa,
            skills=skills,
            projects=projects,
            internships=internships,
            certifications=certifications,
        ),
    }
