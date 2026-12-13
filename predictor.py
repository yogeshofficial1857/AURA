import math
from database import get_connection, get_timestamp

# 25 historical student records:
# (current_marks, attendance, study_hours, assignment_score, previous_marks, final_marks)
TRAINING_DATA = [
    (95.0, 98.0, 6.5, 96.0, 94.0, 96.0),
    (91.0, 95.0, 5.5, 92.0, 90.0, 92.5),
    (88.0, 92.0, 5.0, 90.0, 86.0, 89.5),
    (85.0, 90.0, 4.5, 88.0, 84.0, 87.0),
    (82.0, 88.0, 4.0, 84.0, 80.0, 83.5),
    (79.0, 85.0, 4.0, 80.0, 78.0, 81.0),
    (76.0, 84.0, 3.5, 78.0, 75.0, 78.0),
    (74.0, 80.0, 3.5, 75.0, 72.0, 75.5),
    (71.0, 78.0, 3.0, 74.0, 70.0, 73.0),
    (68.0, 76.0, 2.5, 70.0, 66.0, 70.0),
    (65.0, 74.0, 2.5, 68.0, 64.0, 67.5),
    (62.0, 72.0, 2.0, 65.0, 60.0, 64.0),
    (59.0, 70.0, 2.0, 62.0, 58.0, 61.5),
    (56.0, 66.0, 1.5, 58.0, 55.0, 58.0),
    (52.0, 64.0, 1.5, 55.0, 50.0, 54.5),
    (48.0, 60.0, 1.0, 52.0, 46.0, 50.5),
    (44.0, 56.0, 1.0, 48.0, 42.0, 46.5),
    (39.0, 52.0, 0.8, 42.0, 38.0, 41.5),
    (34.0, 48.0, 0.5, 38.0, 35.0, 37.0),
    (93.0, 94.0, 6.0, 94.0, 92.0, 94.5),
    (86.0, 89.0, 5.0, 85.0, 87.0, 88.0),
    (77.0, 82.0, 3.8, 79.0, 76.0, 79.5),
    (69.0, 79.0, 3.0, 71.0, 68.0, 71.5),
    (60.0, 68.0, 2.2, 61.0, 59.0, 62.0),
    (45.0, 58.0, 1.2, 47.0, 44.0, 47.5),
]


def clamp_score(value):
    if value < 0.0:
        return 0.0
    if value > 100.0:
        return 100.0
    return round(value, 2)


def scale_features(current_marks, attendance, study_hours, assignment_score, previous_marks):
    scaled_hours = (study_hours / 24.0) * 100.0
    return [
        current_marks,
        attendance,
        scaled_hours,
        assignment_score,
        previous_marks,
    ]


def euclidean_distance(vec_a, vec_b):
    total = 0.0
    for i in range(len(vec_a)):
        diff = vec_a[i] - vec_b[i]
        total = total + (diff * diff)
    return math.sqrt(total)


def selection_sort_distances(pairs):
    n = len(pairs)
    for i in range(n):
        min_index = i
        for j in range(i + 1, n):
            if pairs[j][0] < pairs[min_index][0]:
                min_index = j
        if min_index != i:
            temp = pairs[i]
            pairs[i] = pairs[min_index]
            pairs[min_index] = temp
    return pairs


def predict_knn(current_marks, attendance, study_hours, assignment_score, previous_marks, k=5):
    user_vec = scale_features(
        current_marks, attendance, study_hours, assignment_score, previous_marks
    )

    distance_list = []
    for record in TRAINING_DATA:
        rec_vec = scale_features(
            record[0], record[1], record[2], record[3], record[4]
        )
        dist = euclidean_distance(user_vec, rec_vec)
        distance_list.append((dist, record[5]))

    sorted_pairs = selection_sort_distances(distance_list)

    total_marks = 0.0
    for i in range(k):
        total_marks = total_marks + sorted_pairs[i][1]

    avg_marks = total_marks / k
    return clamp_score(avg_marks)


def compute_composite_x(current_marks, attendance, study_hours, assignment_score, previous_marks):
    scaled_hours = (study_hours / 24.0) * 100.0
    score_x = (
        (0.30 * current_marks)
        + (0.15 * attendance)
        + (0.15 * scaled_hours)
        + (0.15 * assignment_score)
        + (0.25 * previous_marks)
    )
    return score_x


def predict_linear_regression(current_marks, attendance, study_hours, assignment_score, previous_marks):
    x_values = []
    y_values = []

    for record in TRAINING_DATA:
        x_val = compute_composite_x(
            record[0], record[1], record[2], record[3], record[4]
        )
        x_values.append(x_val)
        y_values.append(record[5])

    n = len(x_values)
    sum_x = 0.0
    sum_y = 0.0
    for i in range(n):
        sum_x = sum_x + x_values[i]
        sum_y = sum_y + y_values[i]

    mean_x = sum_x / n
    mean_y = sum_y / n

    numerator = 0.0
    denominator = 0.0
    for i in range(n):
        dx = x_values[i] - mean_x
        dy = y_values[i] - mean_y
        numerator = numerator + (dx * dy)
        denominator = denominator + (dx * dx)

    if denominator == 0.0:
        slope = 0.0
    else:
        slope = numerator / denominator

    intercept = mean_y - (slope * mean_x)

    user_x = compute_composite_x(
        current_marks, attendance, study_hours, assignment_score, previous_marks
    )
    predicted_y = (slope * user_x) + intercept
    return clamp_score(predicted_y)


def get_performance_level(score):
    if score >= 90.0:
        return "Excellent"
    elif score >= 75.0:
        return "Good"
    elif score >= 60.0:
        return "Average"
    else:
        return "Needs Improvement"


def get_recommendation(score, attendance, study_hours):
    if score >= 90.0:
        return "Strong overall performance. Keep revising completed chapters and solve previous year papers under timed conditions."
    elif score >= 75.0:
        if study_hours < 3.0:
            return "Good standing. Adding 30 to 60 minutes of focused daily revision can push you into the Excellent range."
        return "Good consistency. Focus on weak chapters and review mistakes from previous tests."
    elif score >= 60.0:
        if attendance < 75.0:
            return "Average projection. Improving class attendance and completing weekly assignments will lift your score."
        return "Average projection. Set a fixed daily study block and finish pending chapter checklists steadily."
    else:
        return "Needs immediate attention. Build a daily 2-hour study routine, attend classes regularly, and start with core fundamentals."


def run_and_save_prediction(student_id, current_marks, attendance, study_hours, assignment_score, previous_marks):
    knn_pred = predict_knn(
        current_marks, attendance, study_hours, assignment_score, previous_marks, k=5
    )
    lr_pred = predict_linear_regression(
        current_marks, attendance, study_hours, assignment_score, previous_marks
    )
    avg_pred = clamp_score((knn_pred + lr_pred) / 2.0)
    level = get_performance_level(avg_pred)
    recommendation = get_recommendation(avg_pred, attendance, study_hours)
    created_at = get_timestamp()

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO predictions (
            student_id, current_marks, attendance, study_hours, assignment_score, previous_marks,
            knn_prediction, lr_prediction, avg_prediction, performance_level,
            recommendation, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            student_id,
            current_marks,
            attendance,
            study_hours,
            assignment_score,
            previous_marks,
            knn_pred,
            lr_pred,
            avg_pred,
            level,
            recommendation,
            created_at,
        ),
    )
    conn.commit()
    pred_id = cur.lastrowid
    conn.close()

    result = {
        "id": pred_id,
        "current_marks": current_marks,
        "attendance": attendance,
        "study_hours": study_hours,
        "assignment_score": assignment_score,
        "previous_marks": previous_marks,
        "knn_prediction": knn_pred,
        "lr_prediction": lr_pred,
        "avg_prediction": avg_pred,
        "performance_level": level,
        "recommendation": recommendation,
        "created_at": created_at,
    }
    return result


def get_prediction_history(student_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM predictions WHERE student_id = ? ORDER BY id DESC",
        (student_id,),
    )
    rows = cur.fetchall()
    conn.close()

    history = []
    for row in rows:
        history.append(dict(row))
    return history


def get_latest_prediction(student_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM predictions WHERE student_id = ? ORDER BY id DESC LIMIT 1",
        (student_id,),
    )
    row = cur.fetchone()
    conn.close()

    if row is None:
        return None
    return dict(row)


def delete_prediction(student_id, prediction_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "DELETE FROM predictions WHERE id = ? AND student_id = ?",
        (prediction_id, student_id),
    )
    conn.commit()
    conn.close()
