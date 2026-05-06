"""
Generate a sample placement dataset with 10,000 rows.

How to run:
    python generate_dataset.py

Output:
    data/placement_data.csv

Note:
    This is a synthetic dataset for learning and project demonstration.
    Real college/company data will give more realistic predictions.
"""

import csv
import random
from pathlib import Path


DATA_PATH = Path("data/placement_data.csv")
TOTAL_ROWS = 10_000


def calculate_placement_chance(
    cgpa: float,
    skills_count: int,
    projects_count: int,
    internships: int,
    certifications: int,
) -> float:
    """Calculate a simple placement chance between 0 and 1."""
    chance = 0.08

    chance += (cgpa - 5) * 0.070
    chance += skills_count * 0.018
    chance += projects_count * 0.035
    chance += internships * 0.080
    chance += certifications * 0.018

    # Add small randomness so the dataset does not look too perfect.
    chance += random.uniform(-0.12, 0.12)

    return max(0.02, min(chance, 0.98))


def main() -> None:
    """Create and save the synthetic placement dataset."""
    random.seed(42)
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)

    with DATA_PATH.open("w", newline="") as csv_file:
        writer = csv.writer(csv_file)
        writer.writerow(
            [
                "cgpa",
                "skills_count",
                "projects_count",
                "internships",
                "certifications",
                "placed",
            ]
        )

        for _ in range(TOTAL_ROWS):
            cgpa = round(random.uniform(5.0, 10.0), 2)
            skills_count = random.randint(0, 12)
            projects_count = random.randint(0, 6)
            internships = random.randint(0, 3)
            certifications = random.randint(0, 5)

            placement_chance = calculate_placement_chance(
                cgpa=cgpa,
                skills_count=skills_count,
                projects_count=projects_count,
                internships=internships,
                certifications=certifications,
            )
            placed = 1 if random.random() < placement_chance else 0

            writer.writerow(
                [
                    cgpa,
                    skills_count,
                    projects_count,
                    internships,
                    certifications,
                    placed,
                ]
            )

    print(f"Dataset created successfully at: {DATA_PATH}")
    print(f"Total rows: {TOTAL_ROWS}")


if __name__ == "__main__":
    main()
