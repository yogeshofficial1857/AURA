import re
from datetime import datetime
from urllib.parse import quote_plus
from database import get_connection, get_timestamp
import report


QA_RESPONSES = {
    "hello": "Hello! I am AURA, your student virtual assistant. How can I help with your studies today?",
    "hi": "Hi there! Ask me about your study progress, set a timer, add a reminder, or ask a study question.",
    "good morning": "Good morning! Ready to tackle today's chapters? You can start a 25-minute Pomodoro timer anytime.",
    "good evening": "Good evening! This is a great time to revise today's notes and check your pending reminders.",
    "good night": "Good night! Get proper rest so your memory consolidates what you studied today.",
    "bye": "Goodbye! Come back whenever you want to track chapters or review your schedule.",
    "thank you": "You are welcome! Keep up the steady effort.",
    "who are you": "I am AURA, an offline Student Virtual Assistant built with Python, Flask, and SQLite by a first-semester college team.",
    "what can you do": "I can tell the current time and date, start study timers, manage reminders, check or update your Study Report, solve basic math, open app pages or websites, and answer study questions.",
    "study tips": "Use active recall instead of passive rereading. Study in 25-minute focused blocks, test yourself after every topic, and review notes within 24 hours.",
    "exam tips": "Finish core syllabus chapters first, solve previous year question papers under timed conditions, and keep the last two days strictly for revision.",
    "motivation": "Small daily progress beats last-minute cramming. Even finishing one checklist item today moves you forward.",
    "python": "Python is a readable, beginner-friendly programming language widely used for web apps, automation, and data processing.",
    "html": "HTML (HyperText Markup Language) defines the structure of a web page using elements like headings, paragraphs, forms, and tables.",
    "css": "CSS (Cascading Style Sheets) controls the visual styling of HTML pages, including layout, typography, spacing, and mobile responsiveness.",
    "flask": "Flask is a lightweight Python web framework that maps URL routes to Python functions and renders HTML using Jinja2 templates.",
    "sqlite": "SQLite is a lightweight, file-based relational database built right into Python through the sqlite3 module, requiring no separate server.",
    "how to study": "Break each subject into small chapters, set a clear 25-minute goal, write short summary notes in your own words, and practice questions right after.",
    "how to score good marks": "Stay consistent with class attendance, complete assignments on time, track every chapter in your Study Report, and practice previous year papers.",
    "how to stay motivated": "Track visible progress in small steps, keep your study desk distraction-free, and focus on completing just the next 20 minutes rather than the whole syllabus at once.",
}


def clean_text(text):
    lowered = text.lower().strip()
    cleaned = ""
    for ch in lowered:
        if ch.isalnum() or ch == " ":
            cleaned = cleaned + ch
    parts = cleaned.split()
    return " ".join(parts)


def get_chat_history(student_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM chat_history WHERE student_id = ? ORDER BY id ASC",
        (student_id,),
    )
    rows = cur.fetchall()
    conn.close()
    history = []
    for row in rows:
        history.append(dict(row))
    return history


def save_chat_message(student_id, user_message, bot_reply):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO chat_history (student_id, user_message, bot_reply, created_at) VALUES (?, ?, ?, ?)",
        (student_id, user_message, bot_reply, get_timestamp()),
    )
    conn.commit()
    conn.close()


def clear_chat_history(student_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM chat_history WHERE student_id = ?", (student_id,))
    conn.commit()
    conn.close()


def get_reminders(student_id, only_pending=False):
    conn = get_connection()
    cur = conn.cursor()
    if only_pending:
        cur.execute(
            "SELECT * FROM reminders WHERE student_id = ? AND is_done = 0 ORDER BY id DESC",
            (student_id,),
        )
    else:
        cur.execute(
            "SELECT * FROM reminders WHERE student_id = ? ORDER BY is_done ASC, id DESC",
            (student_id,),
        )
    rows = cur.fetchall()
    conn.close()
    items = []
    for row in rows:
        items.append(dict(row))
    return items


def add_reminder(student_id, text):
    clean = text.strip()
    if clean == "":
        return False
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO reminders (student_id, text, is_done, created_at) VALUES (?, ?, 0, ?)",
        (student_id, clean, get_timestamp()),
    )
    conn.commit()
    conn.close()
    return True


def toggle_reminder(student_id, reminder_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT is_done FROM reminders WHERE id = ? AND student_id = ?",
        (reminder_id, student_id),
    )
    row = cur.fetchone()
    if row is not None:
        if row["is_done"] == 1:
            new_val = 0
        else:
            new_val = 1
        cur.execute(
            "UPDATE reminders SET is_done = ? WHERE id = ? AND student_id = ?",
            (new_val, reminder_id, student_id),
        )
        conn.commit()
    conn.close()


def mark_reminder_done(student_id, reminder_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "UPDATE reminders SET is_done = 1 WHERE id = ? AND student_id = ?",
        (reminder_id, student_id),
    )
    conn.commit()
    conn.close()


def delete_reminder(student_id, reminder_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "DELETE FROM reminders WHERE id = ? AND student_id = ?",
        (reminder_id, student_id),
    )
    conn.commit()
    conn.close()


def apply_operator(values, ops):
    if len(values) < 2 or len(ops) == 0:
        return False
    right = values.pop()
    left = values.pop()
    op = ops.pop()

    if op == "+":
        values.append(left + right)
    elif op == "-":
        values.append(left - right)
    elif op == "*":
        values.append(left * right)
    elif op == "/":
        if right == 0:
            return False
        values.append(left / right)
    else:
        return False
    return True


def precedence(op):
    if op == "+" or op == "-":
        return 1
    if op == "*" or op == "/":
        return 2
    return 0


def safe_calculate(expression):
    expr = expression.replace("x", "*").replace("X", "*").replace(" ", "")
    if expr == "":
        return None

    tokens = []
    i = 0
    while i < len(expr):
        ch = expr[i]
        if ch.isdigit() or ch == ".":
            num_str = ""
            dot_count = 0
            while i < len(expr) and (expr[i].isdigit() or expr[i] == "."):
                if expr[i] == ".":
                    dot_count = dot_count + 1
                num_str = num_str + expr[i]
                i = i + 1
            if dot_count > 1:
                return None
            tokens.append(float(num_str))
            continue
        elif ch in "+-*/()":
            if ch == "-" and (len(tokens) == 0 or tokens[len(tokens) - 1] in ["+", "-", "*", "/", "("]):
                tokens.append(0.0)
            tokens.append(ch)
            i = i + 1
        else:
            return None

    values = []
    ops = []

    for tok in tokens:
        if type(tok) is float:
            values.append(tok)
        elif tok == "(":
            ops.append(tok)
        elif tok == ")":
            while len(ops) > 0 and ops[len(ops) - 1] != "(":
                ok = apply_operator(values, ops)
                if not ok:
                    return None
            if len(ops) == 0:
                return None
            ops.pop()
        else:
            while len(ops) > 0 and precedence(ops[len(ops) - 1]) >= precedence(tok):
                ok = apply_operator(values, ops)
                if not ok:
                    return None
            ops.append(tok)

    while len(ops) > 0:
        if ops[len(ops) - 1] == "(":
            return None
        ok = apply_operator(values, ops)
        if not ok:
            return None

    if len(values) != 1:
        return None

    result = values[0]
    if result == int(result):
        return str(int(result))
    return str(round(result, 4))


def try_calculator(raw_text):
    lowered = raw_text.lower().strip()

    percent_match = re.search(r"(\d+(?:\.\d+)?)\s*%\s*of\s*(\d+(?:\.\d+)?)", lowered)
    if percent_match:
        pct = float(percent_match.group(1))
        base = float(percent_match.group(2))
        ans = (pct / 100.0) * base
        if ans == int(ans):
            ans_text = str(int(ans))
        else:
            ans_text = str(round(ans, 4))
        return percent_match.group(1) + "% of " + percent_match.group(2) + " is " + ans_text + "."

    prefixes = ["calculate ", "calc ", "solve ", "what is ", "evaluate "]
    expr_candidate = lowered
    has_prefix = False
    for prefix in prefixes:
        if expr_candidate.startswith(prefix):
            expr_candidate = expr_candidate[len(prefix):].strip()
            has_prefix = True
            break

    expr_candidate = expr_candidate.rstrip("?").strip()
    has_operator = False
    for op_char in ["+", "-", "*", "/", "x"]:
        if op_char in expr_candidate:
            has_operator = True
            break

    if has_operator and (has_prefix or re.match(r"^[\d\s\+\-\*\/\(\)\.x]+$", expr_candidate)):
        calc_result = safe_calculate(expr_candidate)
        if calc_result is not None:
            return "The result is " + calc_result + "."

    return None


def process_command(student_id, user_message):
    raw = user_message.strip()
    cleaned = clean_text(raw)

    response = {
        "reply": "",
        "redirect_url": "",
        "open_url": "",
        "timer_seconds": 0,
        "timer_label": "",
        "refresh_reminders": False,
    }

    if raw == "":
        response["reply"] = "Please type or speak a command."
        return response

    # 1. Time and Date commands
    if "time" in cleaned and ("what" in cleaned or "current" in cleaned or cleaned == "time"):
        now_time = datetime.now().strftime("%I:%M %p")
        response["reply"] = "The current time is " + now_time + "."
        save_chat_message(student_id, raw, response["reply"])
        return response

    if "date" in cleaned or ("today" in cleaned and ("day" in cleaned or "date" in cleaned)):
        today_str = datetime.now().strftime("%A, %d %B %Y")
        response["reply"] = "Today is " + today_str + "."
        save_chat_message(student_id, raw, response["reply"])
        return response

    # 2. Study Timer / Pomodoro commands
    if "pomodoro" in cleaned:
        response["timer_seconds"] = 25 * 60
        response["timer_label"] = "Pomodoro Session (25 min)"
        response["reply"] = "Started a 25-minute Pomodoro study timer. Stay focused!"
        save_chat_message(student_id, raw, response["reply"])
        return response

    if "timer" in cleaned:
        sec_match = re.search(r"(\d+)\s*(second|seconds|sec|secs)", cleaned)
        min_match = re.search(r"(\d+)\s*(minute|minutes|min|mins)", cleaned)
        hr_match = re.search(r"(\d+)\s*(hour|hours|hr|hrs)", cleaned)

        total_seconds = 0
        if hr_match:
            total_seconds = total_seconds + (int(hr_match.group(1)) * 3600)
        if min_match:
            total_seconds = total_seconds + (int(min_match.group(1)) * 60)
        if sec_match:
            total_seconds = total_seconds + int(sec_match.group(1))

        if total_seconds <= 0:
            num_match = re.search(r"(\d+)", cleaned)
            if num_match:
                total_seconds = int(num_match.group(1)) * 60
            else:
                total_seconds = 25 * 60

        minutes_display = round(total_seconds / 60.0, 1)
        response["timer_seconds"] = total_seconds
        response["timer_label"] = "Study Timer"
        if total_seconds < 60:
            response["reply"] = "Study timer set for " + str(total_seconds) + " seconds."
        else:
            response["reply"] = "Study timer set for " + str(minutes_display) + " minutes."
        save_chat_message(student_id, raw, response["reply"])
        return response

    # 3. Reminder commands
    if cleaned.startswith("remind me to ") or cleaned.startswith("add reminder "):
        reminder_text = raw[13:].strip()
        if reminder_text != "":
            add_reminder(student_id, reminder_text)
            response["refresh_reminders"] = True
            response["reply"] = "Reminder saved: " + reminder_text
        else:
            response["reply"] = "Tell me what you want to be reminded about, for example: remind me to revise physics."
        save_chat_message(student_id, raw, response["reply"])
        return response

    if "reminders" in cleaned and ("show" in cleaned or "list" in cleaned or "my" in cleaned):
        pending = get_reminders(student_id, only_pending=True)
        if len(pending) == 0:
            response["reply"] = "You have no pending reminders right now."
        else:
            lines = []
            idx = 1
            for item in pending:
                lines.append(str(idx) + ". " + item["text"])
                idx = idx + 1
            response["reply"] = "Pending reminders: " + " | ".join(lines)
        save_chat_message(student_id, raw, response["reply"])
        return response

    # 4. Live SQLite Study Report commands
    if "overall progress" in cleaned or "study progress" in cleaned or "my progress" in cleaned:
        stats = report.get_overall_stats(student_id)
        response["reply"] = (
            "Overall progress is "
            + str(stats["overall_percent"])
            + "% across "
            + str(stats["total_subjects"])
            + " subjects ("
            + str(stats["done_tasks"])
            + " tasks done, "
            + str(stats["pending_tasks"])
            + " pending)."
        )
        save_chat_message(student_id, raw, response["reply"])
        return response

    if cleaned.startswith("add subject "):
        subject_name = raw[12:].strip()
        ok, info = report.add_subject(student_id, subject_name)
        if ok:
            response["reply"] = "Added subject '" + subject_name + "' with default checklist columns."
        else:
            response["reply"] = info
        save_chat_message(student_id, raw, response["reply"])
        return response

    add_ch_match = re.match(r"^add\s+chapter\s+(.+?)\s+to\s+(.+)$", raw.strip(), re.IGNORECASE)
    if add_ch_match:
        chapter_title = add_ch_match.group(1).strip()
        subject_name = add_ch_match.group(2).strip()
        sub = report.find_subject_by_name(student_id, subject_name)
        if sub is None:
            response["reply"] = "I could not find a subject named '" + subject_name + "'."
        else:
            ok, info = report.add_chapter(student_id, sub["id"], chapter_title)
            if ok:
                response["reply"] = "Added chapter '" + chapter_title + "' to " + sub["name"] + "."
            else:
                response["reply"] = info
        save_chat_message(student_id, raw, response["reply"])
        return response

    if "progress" in cleaned:
        all_subjects = report.get_all_subjects_with_stats(student_id)
        matched_subject = None
        for sub in all_subjects:
            if sub["name"].lower() in cleaned:
                matched_subject = sub
                break

        if matched_subject is not None:
            response["reply"] = (
                matched_subject["name"]
                + " progress is "
                + str(matched_subject["progress_percent"])
                + "% ("
                + str(matched_subject["completed_chapters"])
                + " of "
                + str(matched_subject["total_chapters"])
                + " chapters fully completed, "
                + str(matched_subject["done_tasks"])
                + " tasks done)."
            )
            save_chat_message(student_id, raw, response["reply"])
            return response

    # 5. Navigation commands
    if "open dashboard" in cleaned or "go to dashboard" in cleaned or "open home" in cleaned:
        response["redirect_url"] = "/"
        response["reply"] = "Opening Dashboard."
        save_chat_message(student_id, raw, response["reply"])
        return response

    if "open study report" in cleaned or "open report" in cleaned or "go to study report" in cleaned:
        response["redirect_url"] = "/report"
        response["reply"] = "Opening Study Report."
        save_chat_message(student_id, raw, response["reply"])
        return response

    if "open marks predictor" in cleaned or "open predictor" in cleaned or "go to predictor" in cleaned:
        response["redirect_url"] = "/predictor"
        response["reply"] = "Opening Marks Predictor."
        save_chat_message(student_id, raw, response["reply"])
        return response

    if "open about" in cleaned or "go to about" in cleaned:
        response["redirect_url"] = "/about"
        response["reply"] = "Opening About page."
        save_chat_message(student_id, raw, response["reply"])
        return response

    # 6. Website launcher & web search
    if cleaned == "open youtube" or "open youtube" in cleaned:
        response["open_url"] = "https://www.youtube.com"
        response["reply"] = "Opening YouTube in a new tab."
        save_chat_message(student_id, raw, response["reply"])
        return response

    if cleaned == "open google" or "open google" in cleaned:
        response["open_url"] = "https://www.google.com"
        response["reply"] = "Opening Google in a new tab."
        save_chat_message(student_id, raw, response["reply"])
        return response

    if cleaned.startswith("search "):
        query = raw[7:].strip()
        if query != "":
            response["open_url"] = "https://www.google.com/search?q=" + quote_plus(query)
            response["reply"] = "Searching Google for: " + query
            save_chat_message(student_id, raw, response["reply"])
            return response

    # 7. Safe calculator
    calc_reply = try_calculator(raw)
    if calc_reply is not None:
        response["reply"] = calc_reply
        save_chat_message(student_id, raw, response["reply"])
        return response

    # 8. Built-in Student Q&A dictionary
    if cleaned in QA_RESPONSES:
        response["reply"] = QA_RESPONSES[cleaned]
        save_chat_message(student_id, raw, response["reply"])
        return response

    for key in QA_RESPONSES:
        if key in cleaned and len(key) >= 4:
            response["reply"] = QA_RESPONSES[key]
            save_chat_message(student_id, raw, response["reply"])
            return response

    response["reply"] = (
        "I did not recognize that command. Try 'what time is it', 'pomodoro', "
        "'overall progress', 'remind me to revise physics', 'calculate 25% of 400', or 'study tips'."
    )
    save_chat_message(student_id, raw, response["reply"])
    return response
