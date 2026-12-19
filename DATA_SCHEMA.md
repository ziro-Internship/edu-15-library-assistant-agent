# Data schema (Day 3)

All data is synthetic. No real people or real student records are used.

## Tables

### 1. Students

| Field | Type | Example | Notes |
|---|---|---|---|
| student_id | text | S0001 | Primary key |
| name | text | Ananya Rao | Fake student name |
| email | text | ananya@example.com | Synthetic email |
| department | text | Computer Science | Student department |
| membership_status | text | active | Library membership status |

### 2. Books

| Field | Type | Example | Notes |
|---|---|---|---|
| book_id | text | B0001 | Primary key |
| title | text | Python Programming | Book title |
| author | text | Mark Lutz | Author name |
| subject | text | Programming | Book subject |
| isbn | text | 9780596009250 | Sample ISBN |
| publisher | text | O'Reilly Media | Publisher name |

### 3. Book Copies

| Field | Type | Example | Notes |
|---|---|---|---|
| copy_id | text | C0001 | Primary key |
| book_id | text | B0001 | References Books |
| shelf_location | text | CS-A12 | Library shelf |
| status | text | available | Available, borrowed or maintenance |

### 4. Borrow Records

| Field | Type | Example | Notes |
|---|---|---|---|
| borrow_id | text | BR0001 | Primary key |
| student_id | text | S0001 | References Students |
| copy_id | text | C0001 | References Book Copies |
| issue_date | date | 2026-12-01 | Borrowing date |
| due_date | date | 2026-12-15 | Expected return date |
| return_date | date/null | null | Actual return date |
| status | text | overdue | Issued, returned or overdue |

### 5. Renewals

| Field | Type | Example | Notes |
|---|---|---|---|
| renewal_id | text | RN0001 | Primary key |
| borrow_id | text | BR0001 | References Borrow Records |
| request_date | date | 2026-12-14 | Renewal request date |
| new_due_date | date | 2026-12-29 | Proposed updated due date |
| status | text | approved | Pending, approved or rejected |

### 6. Fines

| Field | Type | Example | Notes |
|---|---|---|---|
| fine_id | text | F0001 | Primary key |
| borrow_id | text | BR0001 | References Borrow Records |
| amount_inr | integer | 20 | Fine in Indian rupees |
| reason | text | Late return | Reason for fine |
| payment_status | text | pending | Pending or paid |

### 7. Courses

| Field | Type | Example | Notes |
|---|---|---|---|
| course_id | text | CR0001 | Primary key |
| course_name | text | Data Structures | Course name |
| department | text | Computer Science | Department |
| semester | integer | 3 | Semester number |

### 8. Syllabus Topics

| Field | Type | Example | Notes |
|---|---|---|---|
| topic_id | text | T0001 | Primary key |
| course_id | text | CR0001 | References Courses |
| topic_name | text | Trees and Graphs | Syllabus topic |
| subject | text | Data Structures | Related subject |

## Sample rows

### 1. Students

| student_id | name | email | department | membership_status |
|---|---|---|---|---|
| S0001 | Ananya Rao | ananya.s0001@example.com | Computer Science | active |
| S0002 | Rahul Mehta | rahul.s0002@example.com | Electronics | active |
| S0003 | Priya Sharma | priya.s0003@example.com | Information Technology | active |
| S0004 | Arjun Reddy | arjun.s0004@example.com | Mechanical Engineering | active |
| S0005 | Neha Verma | neha.s0005@example.com | Computer Science | active |

### 2. Books

| book_id | title | author | subject | isbn | publisher |
|---|---|---|---|---|---|
| B0001 | Introduction to Algorithms | Thomas H. Cormen | Computer Science | 9780262046305 | MIT Press |
| B0002 | Database System Concepts | Abraham Silberschatz | Database Management | 9780078022159 | McGraw Hill |
| B0003 | Operating System Concepts | Abraham Silberschatz | Operating Systems | 9781119800361 | Wiley |
| B0004 | Computer Networks | Andrew S. Tanenbaum | Networking | 9780132126953 | Pearson |
| B0005 | Artificial Intelligence: A Modern Approach | Stuart Russell | Artificial Intelligence | 9780134610993 | Pearson |

### 3. Book Copies

| copy_id | book_id | shelf_location | status |
|---|---|---|---|
| C0001 | B0001 | CS-A1 | available |
| C0002 | B0002 | CS-B2 | borrowed |
| C0003 | B0003 | CS-A3 | available |
| C0004 | B0004 | CS-C1 | borrowed |
| C0005 | B0005 | CS-D2 | available |

### 4. Borrow Records

| borrow_id | student_id | copy_id | issue_date | due_date | return_date | status |
|---|---|---|---|---|---|---|
| BR0001 | S0001 | C0002 | 2026-12-01 | 2026-12-15 | null | overdue |
| BR0002 | S0002 | C0004 | 2026-12-10 | 2026-12-24 | null | issued |
| BR0003 | S0003 | C0001 | 2026-11-01 | 2026-11-15 | 2026-11-14 | returned |
| BR0004 | S0004 | C0003 | 2026-12-05 | 2026-12-19 | null | issued |
| BR0005 | S0005 | C0005 | 2026-11-20 | 2026-12-04 | 2026-12-03 | returned |

### 5. Renewals

| renewal_id | borrow_id | request_date | new_due_date | status |
|---|---|---|---|---|
| RN0001 | BR0001 | 2026-12-08 | 2026-12-15 | approved |
| RN0002 | BR0002 | 2026-12-18 | 2027-01-01 | approved |
| RN0003 | BR0003 | 2026-11-10 | 2026-11-22 | approved |
| RN0004 | BR0004 | 2026-12-12 | 2026-12-26 | pending |
| RN0005 | BR0005 | 2026-11-28 | 2026-12-12 | rejected |

### 6. Fines

| fine_id | borrow_id | amount_inr | reason | payment_status |
|---|---|---:|---|---|
| F0001 | BR0001 | 50 | Late return | pending |
| F0002 | BR0002 | 0 | No overdue fine | paid |
| F0003 | BR0003 | 0 | Returned on time | paid |
| F0004 | BR0004 | 0 | Not overdue | paid |
| F0005 | BR0005 | 0 | Returned on time | paid |

### 7. Courses

| course_id | course_name | department | semester |
|---|---|---|---|
| CR0001 | Data Structures and Algorithms | Computer Science | 3 |
| CR0002 | Database Management Systems | Computer Science | 4 |
| CR0003 | Operating Systems | Information Technology | 4 |
| CR0004 | Computer Networks | Electronics | 5 |
| CR0005 | Artificial Intelligence | Computer Science | 6 |

### 8. Syllabus Topics

| topic_id | course_id | topic_name | subject |
|---|---|---|---|
| T0001 | CR0001 | Sorting and Searching | Algorithms |
| T0002 | CR0002 | SQL and Normalization | Database Management |
| T0003 | CR0003 | Process Management | Operating Systems |
| T0004 | CR0004 | Network Protocols | Networking |
| T0005 | CR0005 | Machine Learning Basics | Artificial Intelligence |

## How tables connect

- `books.book_id` → `book_copies.book_id`
- `students.student_id` → `borrow_records.student_id`
- `book_copies.copy_id` → `borrow_records.copy_id`
- `borrow_records.borrow_id` → `renewals.borrow_id`
- `borrow_records.borrow_id` → `fines.borrow_id`
- `courses.course_id` → `syllabus_topics.course_id`
- `books.subject` and `syllabus_topics.subject` can be matched for book recommendations. This is a subject-based match, not a foreign key.