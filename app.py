import os
from flask import Flask, render_template, request, redirect, url_for, jsonify, session
import database
import report
import predictor
import assistant


app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "aura-student-local-secret-key")
database.init_db()


def get_current_student():
    if "student_id" not in session:
        return None
    student = database.get_student_by_id(session["student_id"])
    if student is None:
        session.clear()
        return None
    return student


def get_recent_activity(student_id, limit=8):
    conn = database.get_connection()
    cur = conn.cursor()
    activities = []

    cur.execute(
        """
        SELECT cp.updated_at AS ts, s.name AS subject_name, c.title AS chapter_title,
               cc.name AS col_name, cp.is_done AS is_done
        FROM chapter_progress cp
        JOIN chapters c ON cp.chapter_id = c.id
        JOIN subjects s ON c.subject_id = s.id
        JOIN checklist_columns cc ON cp.column_id = cc.id
        WHERE s.student_id = ?
        ORDER BY cp.updated_at DESC, cp.id DESC
        LIMIT 5
        """,
        (student_id,),
    )
    prog_rows = cur.fetchall()
    for row in prog_rows:
        if row["is_done"] == 1:
            action_text = "Completed " + row["col_name"] + " for " + row["chapter_title"] + " (" + row["subject_name"] + ")"
        else:
            action_text = "Updated " + row["col_name"] + " for " + row["chapter_title"] + " (" + row["subject_name"] + ")"
        activities.append(
            {
                "source": "Study Report",
                "detail": action_text,
                "created_at": row["ts"],
            }
        )

    cur.execute(
        "SELECT avg_prediction, performance_level, created_at FROM predictions WHERE student_id = ? ORDER BY id DESC LIMIT 4",
        (student_id,),
    )
    pred_rows = cur.fetchall()
    for row in pred_rows:
        detail_text = (
            "Predicted "
            + str(row["avg_prediction"])
            + "% ("
            + row["performance_level"]
            + ")"
        )
        activities.append(
            {
                "source": "Marks Predictor",
                "detail": detail_text,
                "created_at": row["created_at"],
            }
        )

    cur.execute(
        "SELECT user_message, created_at FROM chat_history WHERE student_id = ? ORDER BY id DESC LIMIT 4",
        (student_id,),
    )
    chat_rows = cur.fetchall()
    for row in chat_rows:
        activities.append(
            {
                "source": "Assistant",
                "detail": "Asked: " + row["user_message"],
                "created_at": row["created_at"],
            }
        )

    conn.close()

    # Sort combined activity newest first using simple Selection Sort
    n = len(activities)
    for i in range(n):
        max_idx = i
        for j in range(i + 1, n):
            if activities[j]["created_at"] > activities[max_idx]["created_at"]:
                max_idx = j
        if max_idx != i:
            temp = activities[i]
            activities[i] = activities[max_idx]
            activities[max_idx] = temp

    trimmed = []
    count = 0
    for item in activities:
        if count >= limit:
            break
        trimmed.append(item)
        count = count + 1
    return trimmed


@app.route("/login", methods=["GET", "POST"])
def login_page():
    if get_current_student() is not None:
        return redirect(url_for("home"))

    error_message = ""
    roll_value = ""

    if request.method == "POST":
        roll_value = request.form.get("roll_number", "").strip()
        password = request.form.get("password", "")

        student = database.authenticate_student(roll_value, password)
        if student is not None:
            session["student_id"] = student["id"]
            session["roll_number"] = student["roll_number"]
            session["full_name"] = student["full_name"]
            return redirect(url_for("home"))
        else:
            error_message = "Invalid roll number or password. Please check the credentials issued by your university or school."

    return render_template(
        "login.html",
        error_message=error_message,
        roll_value=roll_value,
    )


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login_page"))


@app.route("/")
def home():
    student = get_current_student()
    if student is None:
        return redirect(url_for("login_page"))

    sid = student["id"]
    stats = report.get_overall_stats(sid)
    latest_pred = predictor.get_latest_prediction(sid)
    pending_reminders = assistant.get_reminders(sid, only_pending=True)
    recent_activity = get_recent_activity(sid, limit=8)

    return render_template(
        "home.html",
        active_page="home",
        current_student=student,
        stats=stats,
        latest_pred=latest_pred,
        pending_reminders=pending_reminders,
        recent_activity=recent_activity,
    )


@app.route("/dashboard/reminder/done/<int:reminder_id>", methods=["POST"])
def dashboard_reminder_done(reminder_id):
    student = get_current_student()
    if student is None:
        return redirect(url_for("login_page"))

    assistant.mark_reminder_done(student["id"], reminder_id)
    return redirect(url_for("home"))


@app.route("/assistant")
def assistant_page():
    student = get_current_student()
    if student is None:
        return redirect(url_for("login_page"))

    sid = student["id"]
    chat_history = assistant.get_chat_history(sid)
    reminders = assistant.get_reminders(sid, only_pending=False)
    return render_template(
        "assistant.html",
        active_page="assistant",
        current_student=student,
        chat_history=chat_history,
        reminders=reminders,
    )


@app.route("/api/assistant", methods=["POST"])
def api_assistant():
    student = get_current_student()
    if student is None:
        return jsonify({"reply": "Please log in first.", "redirect_url": "/login"}), 401

    data = request.get_json(silent=True)
    message = ""
    if data is not None and "message" in data:
        message = str(data["message"])

    result = assistant.process_command(student["id"], message)
    return jsonify(result)


@app.route("/assistant/clear", methods=["POST"])
def assistant_clear():
    student = get_current_student()
    if student is None:
        return redirect(url_for("login_page"))

    assistant.clear_chat_history(student["id"])
    return redirect(url_for("assistant_page"))


@app.route("/assistant/reminder/add", methods=["POST"])
def assistant_reminder_add():
    student = get_current_student()
    if student is None:
        return redirect(url_for("login_page"))

    text = request.form.get("reminder_text", "")
    assistant.add_reminder(student["id"], text)
    return redirect(url_for("assistant_page"))


@app.route("/assistant/reminder/toggle/<int:reminder_id>", methods=["POST"])
def assistant_reminder_toggle(reminder_id):
    student = get_current_student()
    if student is None:
        return redirect(url_for("login_page"))

    assistant.toggle_reminder(student["id"], reminder_id)
    return redirect(url_for("assistant_page"))


@app.route("/assistant/reminder/delete/<int:reminder_id>", methods=["POST"])
def assistant_reminder_delete(reminder_id):
    student = get_current_student()
    if student is None:
        return redirect(url_for("login_page"))

    assistant.delete_reminder(student["id"], reminder_id)
    return redirect(url_for("assistant_page"))


@app.route("/predictor", methods=["GET", "POST"])
def predictor_page():
    student = get_current_student()
    if student is None:
        return redirect(url_for("login_page"))

    sid = student["id"]
    latest_result = None
    error_message = ""
    form_values = {
        "current_marks": "",
        "attendance": "",
        "study_hours": "",
        "assignment_score": "",
        "previous_marks": "",
    }

    if request.method == "POST":
        form_values["current_marks"] = request.form.get("current_marks", "").strip()
        form_values["attendance"] = request.form.get("attendance", "").strip()
        form_values["study_hours"] = request.form.get("study_hours", "").strip()
        form_values["assignment_score"] = request.form.get("assignment_score", "").strip()
        form_values["previous_marks"] = request.form.get("previous_marks", "").strip()

        try:
            current_marks = float(form_values["current_marks"])
            attendance = float(form_values["attendance"])
            study_hours = float(form_values["study_hours"])
            assignment_score = float(form_values["assignment_score"])
            previous_marks = float(form_values["previous_marks"])

            if current_marks < 0 or current_marks > 100:
                error_message = "Current Marks must be between 0 and 100."
            elif attendance < 0 or attendance > 100:
                error_message = "Attendance must be between 0 and 100."
            elif study_hours < 0 or study_hours > 24:
                error_message = "Study Hours/Day must be between 0 and 24."
            elif assignment_score < 0 or assignment_score > 100:
                error_message = "Assignment Score must be between 0 and 100."
            elif previous_marks < 0 or previous_marks > 100:
                error_message = "Previous Test Marks must be between 0 and 100."
            else:
                latest_result = predictor.run_and_save_prediction(
                    sid,
                    current_marks,
                    attendance,
                    study_hours,
                    assignment_score,
                    previous_marks,
                )
        except ValueError:
            error_message = "Please enter valid numeric values in all fields."

    history = predictor.get_prediction_history(sid)
    return render_template(
        "predictor.html",
        active_page="predictor",
        current_student=student,
        latest_result=latest_result,
        error_message=error_message,
        form_values=form_values,
        history=history,
    )


@app.route("/predictor/delete/<int:prediction_id>", methods=["POST"])
def predictor_delete(prediction_id):
    student = get_current_student()
    if student is None:
        return redirect(url_for("login_page"))

    predictor.delete_prediction(student["id"], prediction_id)
    return redirect(url_for("predictor_page"))


@app.route("/report")
def report_page():
    student = get_current_student()
    if student is None:
        return redirect(url_for("login_page"))

    sid = student["id"]
    query = request.args.get("q", "").strip()
    subjects = report.get_all_subjects_with_stats(sid)
    search_results = None
    if query != "":
        search_results = report.search_report(sid, query)

    return render_template(
        "report.html",
        active_page="report",
        current_student=student,
        subjects=subjects,
        selected=None,
        query=query,
        search_results=search_results,
        message=request.args.get("msg", ""),
    )


@app.route("/report/subject/<int:subject_id>")
def subject_detail_page(subject_id):
    student = get_current_student()
    if student is None:
        return redirect(url_for("login_page"))

    sid = student["id"]
    subjects = report.get_all_subjects_with_stats(sid)
    selected = report.get_subject_detail(sid, subject_id)
    if selected is None:
        return redirect(url_for("report_page"))

    return render_template(
        "report.html",
        active_page="report",
        current_student=student,
        subjects=subjects,
        selected=selected,
        query="",
        search_results=None,
        message=request.args.get("msg", ""),
    )


@app.route("/report/subject/add", methods=["POST"])
def report_add_subject():
    student = get_current_student()
    if student is None:
        return redirect(url_for("login_page"))

    name = request.form.get("subject_name", "")
    ok, info = report.add_subject(student["id"], name)
    if ok:
        return redirect(url_for("subject_detail_page", subject_id=info, msg="Subject added."))
    return redirect(url_for("report_page", msg=info))


@app.route("/report/subject/delete/<int:subject_id>", methods=["POST"])
def report_delete_subject(subject_id):
    student = get_current_student()
    if student is None:
        return redirect(url_for("login_page"))

    report.delete_subject(student["id"], subject_id)
    return redirect(url_for("report_page", msg="Subject deleted."))


@app.route("/report/subject/<int:subject_id>/chapter/add", methods=["POST"])
def report_add_chapter(subject_id):
    student = get_current_student()
    if student is None:
        return redirect(url_for("login_page"))

    title = request.form.get("chapter_title", "")
    chapter_number = request.form.get("chapter_number", "")
    ok, info = report.add_chapter(student["id"], subject_id, title, chapter_number)
    if ok:
        return redirect(url_for("subject_detail_page", subject_id=subject_id, msg="Chapter added."))
    return redirect(url_for("subject_detail_page", subject_id=subject_id, msg=info))


@app.route("/report/subject/<int:subject_id>/chapter/delete/<int:chapter_id>", methods=["POST"])
def report_delete_chapter(subject_id, chapter_id):
    student = get_current_student()
    if student is None:
        return redirect(url_for("login_page"))

    report.delete_chapter(student["id"], subject_id, chapter_id)
    return redirect(url_for("subject_detail_page", subject_id=subject_id, msg="Chapter deleted."))


@app.route("/report/subject/<int:subject_id>/column/add", methods=["POST"])
def report_add_column(subject_id):
    student = get_current_student()
    if student is None:
        return redirect(url_for("login_page"))

    col_name = request.form.get("column_name", "")
    ok, info = report.add_checklist_column(student["id"], subject_id, col_name)
    if ok:
        return redirect(url_for("subject_detail_page", subject_id=subject_id, msg="Column added."))
    return redirect(url_for("subject_detail_page", subject_id=subject_id, msg=info))


@app.route("/report/subject/<int:subject_id>/column/rename/<int:column_id>", methods=["POST"])
def report_rename_column(subject_id, column_id):
    student = get_current_student()
    if student is None:
        return redirect(url_for("login_page"))

    new_name = request.form.get("new_column_name", "")
    report.rename_checklist_column(student["id"], subject_id, column_id, new_name)
    return redirect(url_for("subject_detail_page", subject_id=subject_id, msg="Column renamed."))


@app.route("/report/subject/<int:subject_id>/column/delete/<int:column_id>", methods=["POST"])
def report_delete_column(subject_id, column_id):
    student = get_current_student()
    if student is None:
        return redirect(url_for("login_page"))

    report.delete_checklist_column(student["id"], subject_id, column_id)
    return redirect(url_for("subject_detail_page", subject_id=subject_id, msg="Column deleted."))


@app.route("/report/subject/<int:subject_id>/save", methods=["POST"])
def report_save_progress(subject_id):
    student = get_current_student()
    if student is None:
        return redirect(url_for("login_page"))

    report.save_subject_progress(student["id"], subject_id, request.form)
    return redirect(url_for("subject_detail_page", subject_id=subject_id, msg="Progress saved."))


@app.route("/about")
def about_page():
    student = get_current_student()
    if student is None:
        return redirect(url_for("login_page"))

    team = [
        {"name": "Kartik", "role": "Frontend UI/UX & CSS Styling"},
        {"name": "Gurleen", "role": "Marks Predictor (Manual KNN & Linear Regression)"},
        {"name": "Tanu", "role": "SQLite Database & Assistant Commands"},
        {"name": "Yogesh", "role": "Flask Core, Study Report Manager & Integration"},
    ]
    return render_template(
        "about.html",
        active_page="about",
        current_student=student,
        team=team,
    )


if __name__ == "__main__":
    app.run(debug=True)
