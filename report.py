from database import get_connection, get_timestamp


DEFAULT_COLUMNS = ["NCERT", "Notes", "DPP", "PYQs", "Revision"]


def calculate_subject_stats(conn, subject_id):
    cur = conn.cursor()

    cur.execute("SELECT id FROM chapters WHERE subject_id = ?", (subject_id,))
    chapter_rows = cur.fetchall()

    cur.execute(
        "SELECT id FROM checklist_columns WHERE subject_id = ? ORDER BY position ASC, id ASC",
        (subject_id,),
    )
    column_rows = cur.fetchall()

    total_chapters = len(chapter_rows)
    total_columns = len(column_rows)
    total_tasks = total_chapters * total_columns
    done_tasks = 0
    completed_chapters = 0

    for ch in chapter_rows:
        ch_id = ch["id"]
        ch_done_count = 0
        for col in column_rows:
            cur.execute(
                "SELECT is_done FROM chapter_progress WHERE chapter_id = ? AND column_id = ?",
                (ch_id, col["id"]),
            )
            prog = cur.fetchone()
            if prog is not None and prog["is_done"] == 1:
                done_tasks = done_tasks + 1
                ch_done_count = ch_done_count + 1

        if total_columns > 0 and ch_done_count == total_columns:
            completed_chapters = completed_chapters + 1

    remaining_chapters = total_chapters - completed_chapters
    pending_tasks = total_tasks - done_tasks

    if total_tasks > 0:
        progress_percent = round((done_tasks / total_tasks) * 100.0, 1)
    else:
        progress_percent = 0.0

    stats = {
        "total_chapters": total_chapters,
        "completed_chapters": completed_chapters,
        "remaining_chapters": remaining_chapters,
        "total_tasks": total_tasks,
        "done_tasks": done_tasks,
        "pending_tasks": pending_tasks,
        "progress_percent": progress_percent,
    }
    return stats


def subject_belongs_to_student(conn, subject_id, student_id):
    cur = conn.cursor()
    cur.execute(
        "SELECT id FROM subjects WHERE id = ? AND student_id = ?",
        (subject_id, student_id),
    )
    row = cur.fetchone()
    if row is None:
        return False
    return True


def get_all_subjects_with_stats(student_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM subjects WHERE student_id = ? ORDER BY id ASC",
        (student_id,),
    )
    rows = cur.fetchall()

    result = []
    for row in rows:
        item = dict(row)
        stats = calculate_subject_stats(conn, row["id"])
        item["total_chapters"] = stats["total_chapters"]
        item["completed_chapters"] = stats["completed_chapters"]
        item["remaining_chapters"] = stats["remaining_chapters"]
        item["total_tasks"] = stats["total_tasks"]
        item["done_tasks"] = stats["done_tasks"]
        item["pending_tasks"] = stats["pending_tasks"]
        item["progress_percent"] = stats["progress_percent"]
        result.append(item)

    conn.close()
    return result


def get_overall_stats(student_id):
    subjects = get_all_subjects_with_stats(student_id)
    total_subjects = len(subjects)
    total_chapters = 0
    done_tasks = 0
    pending_tasks = 0
    total_tasks = 0

    for sub in subjects:
        total_chapters = total_chapters + sub["total_chapters"]
        done_tasks = done_tasks + sub["done_tasks"]
        pending_tasks = pending_tasks + sub["pending_tasks"]
        total_tasks = total_tasks + sub["total_tasks"]

    if total_tasks > 0:
        overall_percent = round((done_tasks / total_tasks) * 100.0, 1)
    else:
        overall_percent = 0.0

    return {
        "total_subjects": total_subjects,
        "total_chapters": total_chapters,
        "done_tasks": done_tasks,
        "pending_tasks": pending_tasks,
        "total_tasks": total_tasks,
        "overall_percent": overall_percent,
        "subjects": subjects,
    }


def get_subject_detail(student_id, subject_id):
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        "SELECT * FROM subjects WHERE id = ? AND student_id = ?",
        (subject_id, student_id),
    )
    sub_row = cur.fetchone()
    if sub_row is None:
        conn.close()
        return None

    subject = dict(sub_row)
    stats = calculate_subject_stats(conn, subject_id)
    subject["total_chapters"] = stats["total_chapters"]
    subject["completed_chapters"] = stats["completed_chapters"]
    subject["remaining_chapters"] = stats["remaining_chapters"]
    subject["done_tasks"] = stats["done_tasks"]
    subject["pending_tasks"] = stats["pending_tasks"]
    subject["progress_percent"] = stats["progress_percent"]

    cur.execute(
        "SELECT * FROM checklist_columns WHERE subject_id = ? ORDER BY position ASC, id ASC",
        (subject_id,),
    )
    col_rows = cur.fetchall()
    columns = []
    for col in col_rows:
        columns.append(dict(col))

    cur.execute(
        "SELECT * FROM chapters WHERE subject_id = ? ORDER BY chapter_number ASC, id ASC",
        (subject_id,),
    )
    ch_rows = cur.fetchall()
    chapters = []
    for ch in ch_rows:
        ch_dict = dict(ch)
        progress_map = {}
        done_count = 0
        for col in columns:
            cur.execute(
                "SELECT is_done FROM chapter_progress WHERE chapter_id = ? AND column_id = ?",
                (ch["id"], col["id"]),
            )
            prog = cur.fetchone()
            if prog is not None and prog["is_done"] == 1:
                progress_map[col["id"]] = 1
                done_count = done_count + 1
            else:
                progress_map[col["id"]] = 0

        ch_dict["progress"] = progress_map
        if len(columns) > 0 and done_count == len(columns):
            ch_dict["is_completed"] = True
        else:
            ch_dict["is_completed"] = False
        chapters.append(ch_dict)

    conn.close()

    return {
        "subject": subject,
        "columns": columns,
        "chapters": chapters,
    }


def add_subject(student_id, name):
    clean_name = name.strip()
    if clean_name == "":
        return False, "Subject name cannot be empty."

    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        "SELECT id FROM subjects WHERE student_id = ? AND LOWER(name) = LOWER(?)",
        (student_id, clean_name),
    )
    existing = cur.fetchone()
    if existing is not None:
        conn.close()
        return False, "A subject with that name already exists."

    now = get_timestamp()
    cur.execute(
        "INSERT INTO subjects (student_id, name, created_at) VALUES (?, ?, ?)",
        (student_id, clean_name, now),
    )
    subject_id = cur.lastrowid

    pos = 1
    for col_name in DEFAULT_COLUMNS:
        cur.execute(
            "INSERT INTO checklist_columns (subject_id, name, position) VALUES (?, ?, ?)",
            (subject_id, col_name, pos),
        )
        pos = pos + 1

    conn.commit()
    conn.close()
    return True, subject_id


def delete_subject(student_id, subject_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "DELETE FROM subjects WHERE id = ? AND student_id = ?",
        (subject_id, student_id),
    )
    conn.commit()
    conn.close()


def add_chapter(student_id, subject_id, title, chapter_number_raw=""):
    clean_title = title.strip()
    if clean_title == "":
        return False, "Chapter title cannot be empty."

    conn = get_connection()
    if not subject_belongs_to_student(conn, subject_id, student_id):
        conn.close()
        return False, "Subject not found."

    cur = conn.cursor()

    chapter_number = None
    if str(chapter_number_raw).strip() != "":
        try:
            chapter_number = int(str(chapter_number_raw).strip())
        except ValueError:
            chapter_number = None

    if chapter_number is None or chapter_number <= 0:
        cur.execute(
            "SELECT MAX(chapter_number) AS max_num FROM chapters WHERE subject_id = ?",
            (subject_id,),
        )
        row = cur.fetchone()
        if row is None or row["max_num"] is None:
            chapter_number = 1
        else:
            chapter_number = row["max_num"] + 1

    now = get_timestamp()
    cur.execute(
        "INSERT INTO chapters (subject_id, chapter_number, title, created_at) VALUES (?, ?, ?, ?)",
        (subject_id, chapter_number, clean_title, now),
    )
    chapter_id = cur.lastrowid

    cur.execute("SELECT id FROM checklist_columns WHERE subject_id = ?", (subject_id,))
    cols = cur.fetchall()
    for col in cols:
        cur.execute(
            "INSERT INTO chapter_progress (chapter_id, column_id, is_done, updated_at) VALUES (?, ?, 0, ?)",
            (chapter_id, col["id"], now),
        )

    conn.commit()
    conn.close()
    return True, chapter_id


def delete_chapter(student_id, subject_id, chapter_id):
    conn = get_connection()
    if not subject_belongs_to_student(conn, subject_id, student_id):
        conn.close()
        return
    cur = conn.cursor()
    cur.execute(
        "DELETE FROM chapters WHERE id = ? AND subject_id = ?",
        (chapter_id, subject_id),
    )
    conn.commit()
    conn.close()


def add_checklist_column(student_id, subject_id, column_name):
    clean_name = column_name.strip()
    if clean_name == "":
        return False, "Column name cannot be empty."

    conn = get_connection()
    if not subject_belongs_to_student(conn, subject_id, student_id):
        conn.close()
        return False, "Subject not found."

    cur = conn.cursor()
    cur.execute(
        "SELECT MAX(position) AS max_pos FROM checklist_columns WHERE subject_id = ?",
        (subject_id,),
    )
    row = cur.fetchone()
    if row is None or row["max_pos"] is None:
        next_pos = 1
    else:
        next_pos = row["max_pos"] + 1

    cur.execute(
        "INSERT INTO checklist_columns (subject_id, name, position) VALUES (?, ?, ?)",
        (subject_id, clean_name, next_pos),
    )
    col_id = cur.lastrowid

    now = get_timestamp()
    cur.execute("SELECT id FROM chapters WHERE subject_id = ?", (subject_id,))
    chapters = cur.fetchall()
    for ch in chapters:
        cur.execute(
            "INSERT INTO chapter_progress (chapter_id, column_id, is_done, updated_at) VALUES (?, ?, 0, ?)",
            (ch["id"], col_id, now),
        )

    conn.commit()
    conn.close()
    return True, col_id


def rename_checklist_column(student_id, subject_id, column_id, new_name):
    clean_name = new_name.strip()
    if clean_name == "":
        return False
    conn = get_connection()
    if not subject_belongs_to_student(conn, subject_id, student_id):
        conn.close()
        return False
    cur = conn.cursor()
    cur.execute(
        "UPDATE checklist_columns SET name = ? WHERE id = ? AND subject_id = ?",
        (clean_name, column_id, subject_id),
    )
    conn.commit()
    conn.close()
    return True


def delete_checklist_column(student_id, subject_id, column_id):
    conn = get_connection()
    if not subject_belongs_to_student(conn, subject_id, student_id):
        conn.close()
        return
    cur = conn.cursor()
    cur.execute(
        "DELETE FROM checklist_columns WHERE id = ? AND subject_id = ?",
        (column_id, subject_id),
    )
    conn.commit()
    conn.close()


def save_subject_progress(student_id, subject_id, form_data):
    conn = get_connection()
    if not subject_belongs_to_student(conn, subject_id, student_id):
        conn.close()
        return

    cur = conn.cursor()
    cur.execute("SELECT id FROM chapters WHERE subject_id = ?", (subject_id,))
    chapters = cur.fetchall()

    cur.execute("SELECT id FROM checklist_columns WHERE subject_id = ?", (subject_id,))
    columns = cur.fetchall()

    now = get_timestamp()

    for ch in chapters:
        ch_id = ch["id"]
        for col in columns:
            col_id = col["id"]
            field_name = "chk_" + str(ch_id) + "_" + str(col_id)
            if field_name in form_data:
                new_status = 1
            else:
                new_status = 0

            # Simple SELECT followed by UPDATE or INSERT
            cur.execute(
                "SELECT id, is_done FROM chapter_progress WHERE chapter_id = ? AND column_id = ?",
                (ch_id, col_id),
            )
            existing = cur.fetchone()
            if existing is not None:
                if existing["is_done"] != new_status:
                    cur.execute(
                        "UPDATE chapter_progress SET is_done = ?, updated_at = ? WHERE id = ?",
                        (new_status, now, existing["id"]),
                    )
            else:
                cur.execute(
                    "INSERT INTO chapter_progress (chapter_id, column_id, is_done, updated_at) VALUES (?, ?, ?, ?)",
                    (ch_id, col_id, new_status, now),
                )

    conn.commit()
    conn.close()


def search_report(student_id, query):
    clean_q = query.strip()
    pattern = "%" + clean_q + "%"

    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        "SELECT * FROM subjects WHERE student_id = ? AND name LIKE ? ORDER BY name ASC",
        (student_id, pattern),
    )
    subject_rows = cur.fetchall()
    matched_subjects = []
    for row in subject_rows:
        item = dict(row)
        stats = calculate_subject_stats(conn, row["id"])
        item["total_chapters"] = stats["total_chapters"]
        item["completed_chapters"] = stats["completed_chapters"]
        item["progress_percent"] = stats["progress_percent"]
        matched_subjects.append(item)

    cur.execute(
        """
        SELECT chapters.id, chapters.chapter_number, chapters.title,
               chapters.subject_id, subjects.name AS subject_name
        FROM chapters
        JOIN subjects ON chapters.subject_id = subjects.id
        WHERE subjects.student_id = ? AND chapters.title LIKE ?
        ORDER BY subjects.name ASC, chapters.chapter_number ASC
        """,
        (student_id, pattern),
    )
    chapter_rows = cur.fetchall()
    matched_chapters = []
    for row in chapter_rows:
        matched_chapters.append(dict(row))

    conn.close()

    return {
        "subjects": matched_subjects,
        "chapters": matched_chapters,
    }


def find_subject_by_name(student_id, name):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM subjects WHERE student_id = ? AND LOWER(name) = LOWER(?)",
        (student_id, name.strip()),
    )
    row = cur.fetchone()
    if row is None:
        pattern = "%" + name.strip() + "%"
        cur.execute(
            "SELECT * FROM subjects WHERE student_id = ? AND LOWER(name) LIKE LOWER(?) LIMIT 1",
            (student_id, pattern),
        )
        row = cur.fetchone()
    conn.close()
    if row is None:
        return None
    return dict(row)
