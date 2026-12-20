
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
    """Build the SQLite database from synthetic library JSON files."""

    books = load_json("books.json", data_dir)
    copies = load_json("book_copies.json", data_dir)
    students = load_json("students.json", data_dir)
    loans = load_json("borrow_records.json", data_dir)

    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON")

        conn.executescript("""
            DROP TABLE IF EXISTS borrow_records;
            DROP TABLE IF EXISTS book_copies;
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

            CREATE INDEX idx_books_title ON books(title);
            CREATE INDEX idx_books_author ON books(author);
            CREATE INDEX idx_books_subject ON books(subject);
            CREATE INDEX idx_loans_student ON borrow_records(student_id);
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
    return conn
