
"""Generate synthetic library data for the Library Assistant Agent.

Run:
    python scripts/generate_data.py --rows 200 --seed 42

The --rows value controls the number of students, book copies,
and borrowing records. Existing data/sample.json is not modified.
"""

import argparse
import json
import random
from datetime import date, timedelta
from pathlib import Path

from faker import Faker


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"

AS_OF = date(2026, 12, 19)

DEPARTMENTS = [
    "Computer Science",
    "Information Technology",
    "Electronics",
    "Mechanical Engineering",
    "Civil Engineering",
    "Electrical Engineering",
]

SUBJECTS = [
    "Computer Science",
    "Mathematics",
    "Physics",
    "Electronics",
    "Mechanical Engineering",
    "Civil Engineering",
]

COURSE_INFO = [
    ("Computer Science", "Computer Science", 1),
    ("Data Structures", "Computer Science", 2),
    ("Database Management", "Computer Science", 3),
    ("Mathematics", "Mathematics", 1),
    ("Applied Physics", "Physics", 1),
    ("Digital Electronics", "Electronics", 2),
    ("Engineering Mechanics", "Mechanical Engineering", 1),
    ("Structural Engineering", "Civil Engineering", 3),
]

# Syllabus topics generated using an external LLM.
# Four synthetic topics are provided for each subject.
TOPICS_BY_SUBJECT = {
    "Computer Science": [
        "Design and Analysis of Algorithms",
        "Relational Database Management Systems",
        "Operating System Kernel Architecture",
        "Computer Networks and Protocol Suites",
    ],
    "Mathematics": [
        "Differential Equations and Laplace Transforms",
        "Linear Algebra and Matrix Theory",
        "Complex Variables and Contour Integration",
        "Probability Distributions and Stochastic Processes",
    ],
    "Physics": [
        "Semiconductor Device Physics",
        "Quantum Mechanics and Wave Functions",
        "Laser Systems and Fiber Optics",
        "Electromagnetic Field Theory",
    ],
    "Electronics": [
        "Analog Integrated Circuits",
        "Digital Signal Processing",
        "Microprocessors and Microcontroller Interfacing",
        "VLSI Design and Fabrication",
    ],
    "Mechanical Engineering": [
        "Engineering Thermodynamics and Heat Transfer",
        "Kinematics and Dynamics of Machinery",
        "Fluid Mechanics and Hydraulic Machines",
        "Manufacturing Processes and CNC Machining",
    ],
    "Civil Engineering": [
        "Structural Analysis and Reinforced Concrete Design",
        "Geotechnical and Foundation Engineering",
        "Environmental and Wastewater Engineering",
        "Surveying and Transportation Infrastructure",
    ],
}


def make_datasets(rows: int, seed: int) -> dict:
    if rows < 1:
        raise ValueError("--rows must be at least 1")

    fake = Faker("en_IN")
    fake.seed_instance(seed)
    rng = random.Random(seed)

    # 1. Students
    students = []
    for i in range(1, rows + 1):
        student_id = f"S{i:04d}"
        students.append({
            "student_id": student_id,
            "name": fake.name(),
            "email": f"{student_id.lower()}@example.com",
            "department": rng.choice(DEPARTMENTS),
            "membership_status": rng.choice(["active", "inactive"]),
        })

    # 2. Books
    book_count = max(20, rows // 2)
    books = []
    for i in range(1, book_count + 1):
        subject = rng.choice(SUBJECTS)
        books.append({
            "book_id": f"B{i:04d}",
            "title": f"{subject}: Academic Reference Book {i}",
            "author": fake.name(),
            "subject": subject,
            "isbn": "".join(str(rng.randint(0, 9)) for _ in range(13)),
            "publisher": fake.company(),
        })

    # 3. Book Copies
    book_copies = []
    shelf_locations = [
        "A-01", "A-02", "B-01", "B-02",
        "C-01", "C-02", "D-01", "D-02",
    ]

    for i in range(1, rows + 1):
        book_copies.append({
            "copy_id": f"C{i:04d}",
            "book_id": rng.choice(books)["book_id"],
            "shelf_location": rng.choice(shelf_locations),
            "status": "available",
        })

    # 4. Borrow Records
    borrow_records = []
    returned_flags = []

    for i, copy in enumerate(book_copies, start=1):
        issue_date = AS_OF - timedelta(days=rng.randint(1, 60))
        due_date = issue_date + timedelta(days=14)

        is_returned = rng.random() < 0.4
        return_date = None

        if is_returned:
            days_after_issue = (AS_OF - issue_date).days
            return_date = (
                issue_date + timedelta(days=rng.randint(1, days_after_issue))
            )

        borrow_records.append({
            "borrow_id": f"BR{i:04d}",
            "student_id": rng.choice(students)["student_id"],
            "copy_id": copy["copy_id"],
            "issue_date": issue_date.isoformat(),
            "due_date": due_date.isoformat(),
            "return_date": (
                return_date.isoformat() if return_date else None
            ),
            "status": "issued",
        })

        returned_flags.append(is_returned)

    # 5. Renewals: only create requests for books not yet returned.
    eligible_indices = [
        i for i, returned in enumerate(returned_flags)
        if not returned
    ]
    rng.shuffle(eligible_indices)

    renewal_count = min(len(eligible_indices), rows // 4)
    renewals = []

    for index in eligible_indices[:renewal_count]:
        borrow = borrow_records[index]
        issue_date = date.fromisoformat(borrow["issue_date"])
        old_due_date = date.fromisoformat(borrow["due_date"])

        request_days = (AS_OF - issue_date).days
        request_date = issue_date + timedelta(
            days=rng.randint(0, request_days)
        )

        status = rng.choice(["pending", "approved", "rejected"])
        new_due_date = old_due_date + timedelta(days=14)

        renewals.append({
            "renewal_id": f"RN{len(renewals) + 1:04d}",
            "borrow_id": borrow["borrow_id"],
            "request_date": request_date.isoformat(),
            "new_due_date": new_due_date.isoformat(),
            "status": status,
        })

        if status == "approved":
            borrow["due_date"] = new_due_date.isoformat()

    # 6. Fines and final borrowing statuses
    fines = []

    for index, borrow in enumerate(borrow_records):
        due_date = date.fromisoformat(borrow["due_date"])
        return_date = (
            date.fromisoformat(borrow["return_date"])
            if borrow["return_date"] else None
        )

        if return_date:
            borrow["status"] = "returned"
            book_copies[index]["status"] = "available"
            is_late = return_date > due_date
            fine_reason = "Late return"
        else:
            borrow["status"] = (
                "overdue" if due_date < AS_OF else "issued"
            )
            book_copies[index]["status"] = "borrowed"
            is_late = due_date < AS_OF
            fine_reason = "Overdue loan"

        if is_late:
            fines.append({
                "fine_id": f"F{len(fines) + 1:04d}",
                "borrow_id": borrow["borrow_id"],
                "amount_inr": rng.randrange(10, 101, 10),
                "reason": fine_reason,
                "payment_status": rng.choice(["pending", "paid"]),
            })

    # 7. Courses
    courses = []
    course_subjects = {}

    for i, (course_name, subject, semester) in enumerate(
        COURSE_INFO, start=1
    ):
        course_id = f"CR{i:04d}"
        courses.append({
            "course_id": course_id,
            "course_name": course_name,
            "department": subject,
            "semester": semester,
        })
        course_subjects[course_id] = subject

    # 8. Syllabus Topics
    syllabus_topics = []

    for course in courses:
        subject = course_subjects[course["course_id"]]

        for topic in TOPICS_BY_SUBJECT[subject]:
            syllabus_topics.append({
                "topic_id": f"T{len(syllabus_topics) + 1:04d}",
                "course_id": course["course_id"],
                "topic_name": topic,
                "subject": subject,
            })

    return {
        "students": students,
        "books": books,
        "book_copies": book_copies,
        "borrow_records": borrow_records,
        "renewals": renewals,
        "fines": fines,
        "courses": courses,
        "syllabus_topics": syllabus_topics,
    }


def validate_datasets(datasets: dict) -> None:
    """Check that generated foreign-key references exist."""

    student_ids = {r["student_id"] for r in datasets["students"]}
    book_ids = {r["book_id"] for r in datasets["books"]}
    copy_ids = {r["copy_id"] for r in datasets["book_copies"]}
    borrow_ids = {r["borrow_id"] for r in datasets["borrow_records"]}
    course_ids = {r["course_id"] for r in datasets["courses"]}

    for row in datasets["book_copies"]:
        assert row["book_id"] in book_ids

    for row in datasets["borrow_records"]:
        assert row["student_id"] in student_ids
        assert row["copy_id"] in copy_ids

    for row in datasets["renewals"]:
        assert row["borrow_id"] in borrow_ids

    for row in datasets["fines"]:
        assert row["borrow_id"] in borrow_ids

    for row in datasets["syllabus_topics"]:
        assert row["course_id"] in course_ids


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rows", type=int, default=200)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    datasets = make_datasets(args.rows, args.seed)
    validate_datasets(datasets)

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    print("Generated synthetic library datasets:")
    for name, records in datasets.items():
        output_file = DATA_DIR / f"{name}.json"
        output_file.write_text(
            json.dumps(records, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"{name}.json: {len(records)} rows")

    print("\nAll foreign-key checks passed.")
    print("Existing sample.json was not modified.")

