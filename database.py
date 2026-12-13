import hashlib
import hmac
import os
import sqlite3
from datetime import datetime


def get_db_path():
    # Use /tmp on Vercel because the deployment directory is read-only
    if os.environ.get("VERCEL"):
        return os.path.join("/tmp", "aura.db")

    base_dir = os.path.dirname(os.path.abspath(__file__))
    db_folder = os.path.join(base_dir, "database")
    if not os.path.exists(db_folder):
        os.makedirs(db_folder)
    return os.path.join(db_folder, "aura.db")


def get_connection():
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_timestamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def hash_password(password):
    salt = os.urandom(16).hex()
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100000)
    return salt + "$" + dk.hex()


def verify_password(password, stored_hash):
    parts = stored_hash.split("$")
    if len(parts) != 2:
        return False
    salt = parts[0]
    expected_hex = parts[1]
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100000)
    return hmac.compare_digest(dk.hex(), expected_hex)


def authenticate_student(roll_number, password):
    clean_roll = roll_number.strip().upper()
    if clean_roll == "" or password == "":
        return None

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM students WHERE UPPER(roll_number) = ?",
        (clean_roll,),
    )
    row = cur.fetchone()
    conn.close()

    if row is None:
        return None

    if verify_password(password, row["password_hash"]):
        return dict(row)
    return None


def get_student_by_id(student_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, roll_number, full_name, department FROM students WHERE id = ?", (student_id,))
    row = cur.fetchone()
    conn.close()
    if row is None:
        return None
    return dict(row)


def init_db():
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            roll_number TEXT NOT NULL UNIQUE,
            full_name TEXT NOT NULL,
            department TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(student_id, name),
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS chapters (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject_id INTEGER NOT NULL,
            chapter_number INTEGER NOT NULL,
            title TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS checklist_columns (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            position INTEGER NOT NULL,
            FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS chapter_progress (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chapter_id INTEGER NOT NULL,
            column_id INTEGER NOT NULL,
            is_done INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (chapter_id) REFERENCES chapters(id) ON DELETE CASCADE,
            FOREIGN KEY (column_id) REFERENCES checklist_columns(id) ON DELETE CASCADE
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS predictions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            current_marks REAL NOT NULL,
            attendance REAL NOT NULL,
            study_hours REAL NOT NULL,
            assignment_score REAL NOT NULL,
            previous_marks REAL NOT NULL,
            knn_prediction REAL NOT NULL,
            lr_prediction REAL NOT NULL,
            avg_prediction REAL NOT NULL,
            performance_level TEXT NOT NULL,
            recommendation TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS chat_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            user_message TEXT NOT NULL,
            bot_reply TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS reminders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            text TEXT NOT NULL,
            is_done INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
        )
        """
    )

    conn.commit()
    seed_sample_data(conn)
    conn.close()


def seed_student_records(conn, student_id, progress_offset, student_name):
    cur = conn.cursor()
    now = get_timestamp()

    sample_subjects = [
        (
            "Physics",
            [
                "Units and Measurements",
                "Motion in a Straight Line",
                "Laws of Motion",
                "Work, Energy and Power",
                "Rotational Motion",
                "Gravitation",
                "Thermodynamics",
                "Waves and Oscillations",
                "Ray Optics",
            ],
        ),
        (
            "Chemistry",
            [
                "Some Basic Concepts of Chemistry",
                "Structure of Atom",
                "Chemical Bonding",
                "States of Matter",
                "Chemical Thermodynamics",
                "Equilibrium",
                "Redox Reactions",
                "Organic Chemistry Basics",
            ],
        ),
        (
            "Mathematics",
            [
                "Sets and Functions",
                "Trigonometric Functions",
                "Complex Numbers",
                "Linear Inequalities",
                "Permutations and Combinations",
                "Binomial Theorem",
                "Sequences and Series",
                "Straight Lines",
                "Limits and Derivatives",
            ],
        ),
        (
            "Computer Science",
            [
                "Computer Systems Overview",
                "Number Systems and Encoding",
                "Problem Solving and Flowcharts",
                "Python Fundamentals",
                "Control Flow and Loops",
                "Strings, Lists and Dictionaries",
                "Functions and Modules",
                "SQL and Relational Databases",
            ],
        ),
        (
            "English",
            [
                "Reading Comprehension",
                "Note Making and Summarizing",
                "Formal Letter Writing",
                "Report Writing",
                "Tenses and Clauses",
                "Active and Passive Voice",
                "Vocabulary and Idioms",
                "Presentation Skills",
            ],
        ),
    ]

    default_columns = ["NCERT", "Notes", "DPP", "PYQs", "Revision"]

    subject_index = 0
    for subject_name, chapter_titles in sample_subjects:
        cur.execute(
            "INSERT INTO subjects (student_id, name, created_at) VALUES (?, ?, ?)",
            (student_id, subject_name, now),
        )
        subject_id = cur.lastrowid

        col_ids = []
        col_pos = 1
        for col_name in default_columns:
            cur.execute(
                "INSERT INTO checklist_columns (subject_id, name, position) VALUES (?, ?, ?)",
                (subject_id, col_name, col_pos),
            )
            col_ids.append(cur.lastrowid)
            col_pos = col_pos + 1

        chapter_num = 1
        for ch_title in chapter_titles:
            cur.execute(
                "INSERT INTO chapters (subject_id, chapter_number, title, created_at) VALUES (?, ?, ?, ?)",
                (subject_id, chapter_num, ch_title, now),
            )
            chapter_id = cur.lastrowid

            # Varied progress per student so each account looks distinct
            col_idx = 0
            for col_id in col_ids:
                done_flag = 0
                if chapter_num <= (1 + progress_offset):
                    done_flag = 1
                elif chapter_num <= (3 + progress_offset):
                    if col_idx <= 2:
                        done_flag = 1
                elif chapter_num == (4 + progress_offset):
                    if subject_index % 2 == 0 and col_idx <= 1:
                        done_flag = 1

                cur.execute(
                    "INSERT INTO chapter_progress (chapter_id, column_id, is_done, updated_at) VALUES (?, ?, ?, ?)",
                    (chapter_id, col_id, done_flag, now),
                )
                col_idx = col_idx + 1

            chapter_num = chapter_num + 1

        subject_index = subject_index + 1

    sample_predictions = [
        (student_id, 82.0, 90.0, 4.5, 86.0, 80.0, 84.4, 83.7, 84.1, "Good", "Keep up your steady pace and revise weak topics with timed practice papers.", now),
        (student_id, 68.0, 78.0, 2.5, 72.0, 65.0, 70.2, 69.8, 70.0, "Average", "Add one extra daily study hour and focus on completing pending DPPs and PYQs.", now),
        (student_id, 92.0, 96.0, 6.0, 95.0, 91.0, 94.0, 93.4, 93.7, "Excellent", "Strong consistency across all areas. Maintain revision cycles before finals.", now),
        (student_id, 54.0, 65.0, 1.5, 58.0, 52.0, 56.6, 56.1, 56.4, "Needs Improvement", "Prioritize daily attendance, clear basic concepts first, and review class notes daily.", now),
    ]

    for pred in sample_predictions:
        cur.execute(
            """
            INSERT INTO predictions (
                student_id, current_marks, attendance, study_hours, assignment_score, previous_marks,
                knn_prediction, lr_prediction, avg_prediction, performance_level,
                recommendation, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            pred,
        )

    sample_chats = [
        (
            student_id,
            "What can you do?",
            "Hello " + student_name + "! I can check time and date, run study timers, manage your reminders, inspect or update your Study Report, calculate math, open sites, and answer study questions.",
            now,
        ),
        (
            student_id,
            "What is my overall progress?",
            "Ask 'overall progress' or 'check physics progress' anytime to read your live SQLite progress.",
            now,
        ),
    ]

    for sid, user_msg, bot_msg, ts in sample_chats:
        cur.execute(
            "INSERT INTO chat_history (student_id, user_message, bot_reply, created_at) VALUES (?, ?, ?, ?)",
            (sid, user_msg, bot_msg, ts),
        )

    sample_reminders = [
        (student_id, "Revise Physics Laws of Motion notes before lab", 0, now),
        (student_id, "Solve 15 Mathematics Trigonometry practice questions", 0, now),
    ]

    for sid, rem_text, is_done, ts in sample_reminders:
        cur.execute(
            "INSERT INTO reminders (student_id, text, is_done, created_at) VALUES (?, ?, ?, ?)",
            (sid, rem_text, is_done, ts),
        )


def seed_sample_data(conn):
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) AS total FROM students")
    row = cur.fetchone()
    if row["total"] > 0:
        return

    now = get_timestamp()

    # University-issued student accounts (Roll Number, Name, Department, Password, Progress Offset)
    university_students = [
        ("2026CS001", "Yogesh", "B.Tech CSE", "aura101", 2),
        ("2026CS002", "Kartik", "B.Tech CSE", "aura102", 1),
        ("2026CS003", "Gurleen", "B.Tech CSE", "aura103", 3),
        ("2026CS004", "Tanu", "B.Tech CSE", "aura104", 2),
    ]

    for roll_no, full_name, dept, plain_pass, offset in university_students:
        pw_hash = hash_password(plain_pass)
        cur.execute(
            "INSERT INTO students (roll_number, full_name, department, password_hash, created_at) VALUES (?, ?, ?, ?, ?)",
            (roll_no, full_name, dept, pw_hash, now),
        )
        sid = cur.lastrowid
        seed_student_records(conn, sid, offset, full_name)

    conn.commit()
