# Data card (Day 4)

- **What:** Synthetic data representing a fictional Indian college library system. It covers students, books, book copies, borrowing records, renewals, fines, courses, and syllabus topics, following `DATA_SCHEMA.md`.
- **How made:** `scripts/generate_data.py` using Python Faker (`en_IN`) and Python's random module with seed 42. LLM: Not used.
- **Rows:**
  - Students: 200
  - Books: 100
  - Book Copies: 200
  - Borrow Records: 200
  - Renewals: 50
  - Fines: 118
  - Courses: 8
  - Syllabus Topics: 32
  - **Total: 908 records**
- **Real data?** No. Every name, number, and record is synthetic. No real student or institutional library data is used.
- **Known gaps:** The dataset does not represent a real college library. It does not include real student records, actual book inventories, institutional borrowing policies, verified syllabus information, or real-time transactions.