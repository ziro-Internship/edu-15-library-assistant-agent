
"""SQLite database setup for the synthetic college library."""

import json
import sqlite3
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = DATA_DIR / "library.db"


def load_json(filename: str, data_dir: Path = DATA_DIR) -> list[dict]:
    """Load records from an existing JSON file."""
    file_path = data_dir / filename
    with file_path.open("r", encoding="utf-8") as file:
        return json.load(file)


def build_database(
    db_path: Path = DB_PATH,
    data_dir: Path = DATA_DIR,
) -> None:
    """Build the SQLite database from library JSON files."""

    books = load_json("books.json", data_dir)
    copies = load_json("book_copies.json", data_dir)
    students = load_json("students.json", data_dir)
    loans = load_json("borrow_records.json", data_dir)

    fines = load_json("fines.json", data_dir)
    renewals = load_json("renewals.json", data_dir)
    courses = load_json("courses.json", data_dir)
    syllabus_topics = load_json("syllabus_topics.json", data_dir)

    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON")

        conn.executescript("""
            DROP TABLE IF EXISTS syllabus_topics;
            DROP TABLE IF EXISTS reservations;
            DROP TABLE IF EXISTS renewals;
            DROP TABLE IF EXISTS fines;
            DROP TABLE IF EXISTS borrow_records;
            DROP TABLE IF EXISTS book_copies;
            DROP TABLE IF EXISTS courses;
            DROP TABLE IF EXISTS students;
            DROP TABLE IF EXISTS books;

            CREATE TABLE books (
                book_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                author TEXT NOT NULL,
                subject TEXT NOT NULL,
                isbn TEXT,
                publisher TEXT
            );

            CREATE TABLE book_copies (
                copy_id TEXT PRIMARY KEY,
                book_id TEXT NOT NULL,
                shelf_location TEXT,
                status TEXT NOT NULL,
                FOREIGN KEY (book_id) REFERENCES books(book_id)
            );

            CREATE TABLE students (
                student_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT,
                department TEXT,
                membership_status TEXT
            );

            CREATE TABLE borrow_records (
                borrow_id TEXT PRIMARY KEY,
                student_id TEXT NOT NULL,
                copy_id TEXT NOT NULL,
                issue_date TEXT,
                due_date TEXT,
                return_date TEXT,
                status TEXT NOT NULL,
                FOREIGN KEY (student_id) REFERENCES students(student_id),
                FOREIGN KEY (copy_id) REFERENCES book_copies(copy_id)
            );

            CREATE TABLE fines (
                fine_id TEXT PRIMARY KEY,
                borrow_id TEXT NOT NULL,
                amount_inr REAL NOT NULL,
                reason TEXT NOT NULL,
                payment_status TEXT NOT NULL,
                FOREIGN KEY (borrow_id)
                    REFERENCES borrow_records(borrow_id)
            );

            CREATE TABLE renewals (
                renewal_id TEXT PRIMARY KEY,
                borrow_id TEXT NOT NULL,
                request_date TEXT,
                new_due_date TEXT,
                status TEXT NOT NULL,
                FOREIGN KEY (borrow_id)
                    REFERENCES borrow_records(borrow_id)
            );

            CREATE TABLE reservations (
                reservation_id TEXT PRIMARY KEY,
                student_id TEXT NOT NULL,
                book_id TEXT NOT NULL,
                request_date TEXT NOT NULL,
                status TEXT NOT NULL,
                FOREIGN KEY (student_id) REFERENCES students(student_id),
                FOREIGN KEY (book_id) REFERENCES books(book_id)
            );

            CREATE TABLE courses (
                course_id TEXT PRIMARY KEY,
                course_name TEXT NOT NULL,
                department TEXT NOT NULL,
                semester INTEGER NOT NULL
            );

            CREATE TABLE syllabus_topics (
                topic_id TEXT PRIMARY KEY,
                course_id TEXT NOT NULL,
                topic_name TEXT NOT NULL,
                subject TEXT NOT NULL,
                FOREIGN KEY (course_id)
                    REFERENCES courses(course_id)
            );

            CREATE INDEX idx_books_title ON books(title);
            CREATE INDEX idx_books_author ON books(author);
            CREATE INDEX idx_books_subject ON books(subject);
            CREATE INDEX idx_loans_student ON borrow_records(student_id);
            CREATE INDEX idx_fines_borrow ON fines(borrow_id);
            CREATE INDEX idx_renewals_borrow ON renewals(borrow_id);

            CREATE INDEX idx_reservations_book_status
            ON reservations(book_id, status);

            CREATE UNIQUE INDEX idx_reservations_unique_waiting
            ON reservations(student_id, book_id)
            WHERE status = 'waiting';

            CREATE INDEX idx_courses_name ON courses(course_name);
            CREATE INDEX idx_topics_course ON syllabus_topics(course_id);
            CREATE INDEX idx_topics_name ON syllabus_topics(topic_name);
        """)

        conn.executemany(
            """INSERT INTO books
            VALUES (:book_id, :title, :author, :subject, :isbn, :publisher)""",
            books,
        )

        conn.executemany(
            """INSERT INTO book_copies
            VALUES (:copy_id, :book_id, :shelf_location, :status)""",
            copies,
        )

        conn.executemany(
            """INSERT INTO students
            VALUES (:student_id, :name, :email, :department, :membership_status)""",
            students,
        )

        conn.executemany(
            """INSERT INTO borrow_records
            VALUES (:borrow_id, :student_id, :copy_id, :issue_date,
                    :due_date, :return_date, :status)""",
            loans,
        )

        conn.executemany(
            """INSERT INTO fines
            VALUES (:fine_id, :borrow_id, :amount_inr, :reason,
                    :payment_status)""",
            fines,
        )

        conn.executemany(
            """INSERT INTO renewals
            VALUES (:renewal_id, :borrow_id, :request_date,
                    :new_due_date, :status)""",
            renewals,
        )

        conn.executemany(
            """INSERT INTO courses
            VALUES (:course_id, :course_name, :department, :semester)""",
            courses,
        )

        conn.executemany(
            """INSERT INTO syllabus_topics
            VALUES (:topic_id, :course_id, :topic_name, :subject)""",
            syllabus_topics,
        )


def get_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    """Get a connection to the library database."""

    db_path = Path(db_path)

    if not db_path.exists():
        if db_path == DB_PATH:
            build_database(db_path)
        else:
            raise FileNotFoundError(f"Database not found: {db_path}")

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    # Non-destructive migration for databases created before reservations.
    conn.execute("""
        CREATE TABLE IF NOT EXISTS reservations (
            reservation_id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            book_id TEXT NOT NULL,
            request_date TEXT NOT NULL,
            status TEXT NOT NULL,
            FOREIGN KEY (student_id) REFERENCES students(student_id),
            FOREIGN KEY (book_id) REFERENCES books(book_id)
        )
    """)

    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_reservations_book_status
        ON reservations(book_id, status)
    """)

    conn.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS idx_reservations_unique_waiting
        ON reservations(student_id, book_id)
        WHERE status = 'waiting'
    """)

    conn.commit()
    return conn
