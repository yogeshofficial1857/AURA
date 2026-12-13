# AURA - Student Virtual Assistant

A clean, offline-first, mobile-friendly student productivity web application built with Python 3, Flask, SQLite3, HTML5, and custom CSS3 in a black-and-white theme.

## Features
- **Student Login (`/login`)**: Roll Number and university/school-issued password authentication using salted PBKDF2-SHA256 password hashing and Flask sessions. Each student has completely isolated subjects, chapters, reminders, chat history, and marks predictions.
- **Dashboard (`/`)**: 6 overview metrics, clickable subject progress list, pending reminders with quick Done actions, and a combined recent activity feed.
- **Virtual Assistant (`/assistant`)**: Offline voice and text commands using the browser Web Speech API, voice reply toggle, live Pomodoro/study countdown timer, safe arithmetic calculator, reminders panel, live Study Report queries, and built-in student Q&A.
- **Marks Predictor (`/predictor`)**: Manual K-Nearest Neighbors (`K=5`, Selection Sort) and Manual Linear Regression written from scratch in pure Python over 25 built-in historical student records, with saved prediction history.
- **Study Report Manager (`/report`)**: Unlimited subjects, chapters (with auto-numbering), custom checklist columns (add, rename, delete), checkbox progress matrix, and SQL `LIKE` search across subjects and chapters.
- **About (`/about`)**: Project overview, tech stack, and 4-member team details.

## University Demo Login Credentials
On the first run, AURA seeds 4 university-issued student accounts in `database/aura.db` (each with separate sample data):

| Roll Number | Student Name | Password |
| :--- | :--- | :--- |
| `2026CS001` | Yogesh | `aura101` |
| `2026CS002` | Kartik | `aura102` |
| `2026CS003` | Gurleen | `aura103` |
| `2026CS004` | Tanu | `aura104` |

## Run Locally
```bash
cd AURA
pip install -r requirements.txt
python app.py
```
Open `http://127.0.0.1:5000` in your browser and sign in with any roll number and password above.

## Deploy to Vercel
1. Push the `AURA` folder to a GitHub repository.
2. Import the repository in Vercel.
3. Optional: add a `SECRET_KEY` environment variable in Vercel Project Settings for session signing.
4. Vercel reads `vercel.json` and `requirements.txt` automatically. When `VERCEL` is set in the environment, SQLite stores `aura.db` in `/tmp/aura.db`.

## Team
- **Kartik**: Frontend UI/UX & CSS Styling
- **Gurleen**: Marks Predictor (Manual KNN & Linear Regression)
- **Tanu**: SQLite Database & Assistant Commands
- **Yogesh**: Flask Core, Study Report Manager & Integration
