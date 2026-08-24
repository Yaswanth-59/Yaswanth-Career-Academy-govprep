from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    jsonify,
    flash
)

import sqlite3
import os
import random
import json


# =========================================================
# APP CONFIGURATION
# =========================================================

app = Flask(__name__)

app.secret_key = os.environ.get(
    "SECRET_KEY",
    "yaswanth-career-academy-secret"
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DB = os.path.join(BASE_DIR, "govprep.db")


# =========================================================
# EXAMS
# =========================================================

EXAMS = [
    {
        "name": "SSC",
        "icon": "🎯",
        "desc": "SSC CGL, CHSL & other practice"
    },
    {
        "name": "Banking",
        "icon": "🏦",
        "desc": "IBPS & SBI style practice"
    },
    {
        "name": "Railway",
        "icon": "🚆",
        "desc": "RRB exam practice"
    },
    {
        "name": "UPSC",
        "icon": "🏛️",
        "desc": "General studies practice"
    },
    {
        "name": "APPSC",
        "icon": "🌴",
        "desc": "Andhra Pradesh exam practice"
    },
    {
        "name": "Police",
        "icon": "👮",
        "desc": "Police recruitment practice"
    }
]


# =========================================================
# DATABASE
# =========================================================

def get_db():

    conn = sqlite3.connect(DB)

    conn.row_factory = sqlite3.Row

    return conn


# =========================================================
# INITIALIZE DATABASE
# =========================================================

def init_db():

    conn = get_db()

    # Attempts table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            exam TEXT NOT NULL,
            score INTEGER NOT NULL,
            total INTEGER NOT NULL,
            accuracy REAL NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Bookmarks table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS bookmarks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question_id INTEGER UNIQUE NOT NULL
        )
    """)

    # Questions table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            exam TEXT NOT NULL,
            subject TEXT NOT NULL,
            question TEXT NOT NULL,
            option_a TEXT NOT NULL,
            option_b TEXT NOT NULL,
            option_c TEXT NOT NULL,
            option_d TEXT NOT NULL,
            answer TEXT NOT NULL,
            explanation TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()

    # -----------------------------------------------------
    # Load questions.json only when database is empty
    # -----------------------------------------------------

    count = conn.execute(
        "SELECT COUNT(*) FROM questions"
    ).fetchone()[0]

    if count == 0:

        json_path = os.path.join(
            BASE_DIR,
            "questions.json"
        )

        if os.path.exists(json_path):

            try:

                with open(
                    json_path,
                    "r",
                    encoding="utf-8"
                ) as f:

                    data = json.load(f)

                for q in data:

                    opts = q.get("options", [])

                    if len(opts) < 4:
                        continue

                    conn.execute("""
                        INSERT INTO questions
                        (
                            exam,
                            subject,
                            question,
                            option_a,
                            option_b,
                            option_c,
                            option_d,
                            answer,
                            explanation
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        q.get("exam", "General"),
                        q.get("subject", "General"),
                        q.get("question", ""),
                        opts[0],
                        opts[1],
                        opts[2],
                        opts[3],
                        q.get("answer", ""),
                        q.get("explanation", "")
                    ))

                conn.commit()

            except Exception as e:

                print(
                    "Question JSON loading error:",
                    e
                )

    conn.close()


# =========================================================
# QUESTION HELPER
# =========================================================

def all_questions(exam=None):

    conn = get_db()

    if exam:

        rows = conn.execute(
            """
            SELECT *
            FROM questions
            WHERE exam = ?
            ORDER BY id
            """,
            (exam,)
        ).fetchall()

    else:

        rows = conn.execute(
            """
            SELECT *
            FROM questions
            ORDER BY id
            """
        ).fetchall()

    conn.close()

    result = []

    for r in rows:

        result.append({
            "id": r["id"],
            "exam": r["exam"],
            "subject": r["subject"],
            "question": r["question"],
            "options": [
                r["option_a"],
                r["option_b"],
                r["option_c"],
                r["option_d"]
            ],
            "answer": r["answer"],
            "explanation": r["explanation"]
        })

    return result


# =========================================================
# LANDING PAGE
# =========================================================

@app.route("/")
def index():

    # FIRST PAGE
    # Yaswanth Career Academy

    return render_template(
        "index.html"
    )


# =========================================================
# GET STARTED
# =========================================================

@app.route("/prep")
def prep():

    # Academy Website
    #        ↓
    # Get Started
    #        ↓
    # GovPrep Home

    return redirect(
        url_for("home")
    )


# =========================================================
# GOVPREP HOME
# =========================================================

@app.route("/home")
def home():

    conn = get_db()

    # Total questions
    total_questions = conn.execute(
        "SELECT COUNT(*) FROM questions"
    ).fetchone()[0]

    # Total attempted questions
    attempted = conn.execute(
        """
        SELECT COALESCE(SUM(total), 0)
        FROM attempts
        """
    ).fetchone()[0]

    # Accuracy
    avg_accuracy = conn.execute(
        """
        SELECT AVG(accuracy)
        FROM attempts
        """
    ).fetchone()[0]

    accuracy = round(
        avg_accuracy or 0,
        1
    )

    # Recent attempts
    attempts = conn.execute(
        """
        SELECT *
        FROM attempts
        ORDER BY id DESC
        LIMIT 10
        """
    ).fetchall()

    conn.close()

    return render_template(
        "home.html",
        exams=EXAMS,
        questions=total_questions,
        attempted=attempted,
        accuracy=accuracy,
        attempts=attempts
    )


# =========================================================
# EXAMS
# =========================================================

@app.route("/exams")
def exams():

    return render_template(
        "exams.html",
        exams=EXAMS
    )


# =========================================================
# QUIZ
# Supports:
# /quiz/SSC
# /quiz?exam=SSC
# =========================================================

@app.route("/quiz")
@app.route("/quiz/<exam>")
def quiz(exam=None):

    if exam is None:

        exam = request.args.get(
            "exam",
            "SSC"
        )

    qs = all_questions(exam)

    if not qs:

        flash(
            "No questions available for this exam yet.",
            "warning"
        )

        return redirect(
            url_for("exams")
        )

    # Maximum 10 questions
    selected = random.sample(
        qs,
        min(10, len(qs))
    )

    session["quiz_questions"] = [
        q["id"]
        for q in selected
    ]

    session["quiz_exam"] = exam

    return render_template(
        "quiz.html",
        exam=exam,
        questions=selected
    )


# =========================================================
# SUBMIT QUIZ
# =========================================================

@app.route(
    "/submit",
    methods=["POST"]
)
def submit():

    ids = session.get(
        "quiz_questions",
        []
    )

    exam = session.get(
        "quiz_exam",
        "SSC"
    )

    all_qs = all_questions()

    lookup = {
        q["id"]: q
        for q in all_qs
    }

    score = 0

    answers = []

    for qid in ids:

        q = lookup.get(qid)

        if not q:
            continue

        selected = request.form.get(
            f"q{qid}",
            ""
        )

        correct = (
            selected == q["answer"]
        )

        if correct:
            score += 1

        answers.append({
            "question": q["question"],
            "selected": selected,
            "answer": q["answer"],
            "correct": correct,
            "explanation": q["explanation"]
        })

    total = len(ids)

    if total:

        accuracy = round(
            (score / total) * 100
        )

    else:

        accuracy = 0

    # Save attempt
    conn = get_db()

    conn.execute(
        """
        INSERT INTO attempts
        (
            exam,
            score,
            total,
            accuracy
        )
        VALUES (?, ?, ?, ?)
        """,
        (
            exam,
            score,
            total,
            accuracy
        )
    )

    conn.commit()

    conn.close()

    # Save result in session
    session["last_result"] = {
        "exam": exam,
        "score": score,
        "total": total,
        "accuracy": accuracy,
        "answers": answers
    }

    return redirect(
        url_for("result")
    )


# =========================================================
# RESULT
# =========================================================

@app.route("/result")
def result():

    result_data = session.get(
        "last_result"
    )

    if not result_data:

        return redirect(
            url_for("home")
        )

    return render_template(
        "result.html",
        result=result_data
    )


# =========================================================
# DASHBOARD
# =========================================================

@app.route("/dashboard")
def dashboard():

    conn = get_db()

    rows = conn.execute(
        """
        SELECT *
        FROM attempts
        ORDER BY id DESC
        """
    ).fetchall()

    total_questions = conn.execute(
        """
        SELECT COUNT(*)
        FROM questions
        """
    ).fetchone()[0]

    conn.close()

    total_q = sum(
        r["total"]
        for r in rows
    )

    total_correct = sum(
        r["score"]
        for r in rows
    )

    if total_q:

        accuracy = round(
            total_correct /
            total_q *
            100
        )

    else:

        accuracy = 0

    best = (
        max(
            rows,
            key=lambda r: r["accuracy"]
        )
        if rows
        else None
    )

    return render_template(
        "dashboard.html",
        rows=rows,
        total_q=total_q,
        accuracy=accuracy,
        best=best,
        total_questions=total_questions
    )


# =========================================================
# BOOKMARKS
# =========================================================

@app.route("/bookmarks")
def bookmarks():

    conn = get_db()

    rows = conn.execute(
        """
        SELECT q.*
        FROM questions q
        JOIN bookmarks b
        ON q.id = b.question_id
        ORDER BY q.id DESC
        """
    ).fetchall()

    conn.close()

    questions = []

    for r in rows:

        questions.append({
            "id": r["id"],
            "exam": r["exam"],
            "subject": r["subject"],
            "question": r["question"],
            "answer": r["answer"],
            "explanation": r["explanation"]
        })

    return render_template(
        "bookmarks.html",
        questions=questions
    )


# =========================================================
# ADD / REMOVE BOOKMARK
# =========================================================

@app.route(
    "/bookmark/<int:qid>",
    methods=["POST"]
)
def bookmark(qid):

    conn = get_db()

    exists = conn.execute(
        """
        SELECT 1
        FROM bookmarks
        WHERE question_id = ?
        """,
        (qid,)
    ).fetchone()

    if exists:

        conn.execute(
            """
            DELETE FROM bookmarks
            WHERE question_id = ?
            """,
            (qid,)
        )

        added = False

    else:

        conn.execute(
            """
            INSERT OR IGNORE INTO bookmarks
            (question_id)
            VALUES (?)
            """,
            (qid,)
        )

        added = True

    conn.commit()

    conn.close()

    return jsonify({
        "bookmarked": added
    })


# =========================================================
# QUESTION BANK
#
# Supports:
# /questions
# /question-bank
# =========================================================

@app.route("/questions")
@app.route("/question-bank")
def question_bank():

    exam = request.args.get(
        "exam",
        ""
    )

    search = request.args.get(
        "search",
        ""
    ).strip()

    conn = get_db()

    sql = """
        SELECT *
        FROM questions
        WHERE 1=1
    """

    params = []

    if exam:

        sql += " AND exam = ?"

        params.append(exam)

    if search:

        sql += """
            AND (
                question LIKE ?
                OR subject LIKE ?
                OR exam LIKE ?
            )
        """

        search_value = f"%{search}%"

        params.extend([
            search_value,
            search_value,
            search_value
        ])

    sql += """
        ORDER BY id DESC
    """

    rows = conn.execute(
        sql,
        params
    ).fetchall()

    counts = conn.execute(
        """
        SELECT exam, COUNT(*) c
        FROM questions
        GROUP BY exam
        """
    ).fetchall()

    total = conn.execute(
        """
        SELECT COUNT(*)
        FROM questions
        """
    ).fetchone()[0]

    conn.close()

    return render_template(
        "questions.html",
        questions=rows,
        exams=EXAMS,
        selected_exam=exam,
        search=search,
        counts=counts,
        total=total
    )


# =========================================================
# ADD QUESTION
#
# Supports:
# /questions/add
# /add-question
# =========================================================

@app.route(
    "/questions/add",
    methods=["GET", "POST"]
)
@app.route(
    "/add-question",
    methods=["GET", "POST"]
)
def add_question():

    if request.method == "POST":

        exam = request.form.get(
            "exam",
            ""
        ).strip()

        subject = request.form.get(
            "subject",
            ""
        ).strip()

        question = request.form.get(
            "question",
            ""
        ).strip()

        options = [
            request.form.get(
                "option_a",
                ""
            ).strip(),

            request.form.get(
                "option_b",
                ""
            ).strip(),

            request.form.get(
                "option_c",
                ""
            ).strip(),

            request.form.get(
                "option_d",
                ""
            ).strip()
        ]

        answer = request.form.get(
            "answer",
            ""
        ).strip()

        explanation = request.form.get(
            "explanation",
            ""
        ).strip()

        # Validate
        if not all([
            exam,
            subject,
            question,
            *options,
            answer,
            explanation
        ]):

            flash(
                "Please fill all fields.",
                "danger"
            )

            return render_template(
                "add_question.html",
                exams=EXAMS
            )

        # Validate answer
        if answer not in options:

            flash(
                "Correct answer must exactly match one of the four options.",
                "danger"
            )

            return render_template(
                "add_question.html",
                exams=EXAMS
            )

        conn = get_db()

        conn.execute(
            """
            INSERT INTO questions
            (
                exam,
                subject,
                question,
                option_a,
                option_b,
                option_c,
                option_d,
                answer,
                explanation
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                exam,
                subject,
                question,
                options[0],
                options[1],
                options[2],
                options[3],
                answer,
                explanation
            )
        )

        conn.commit()

        conn.close()

        flash(
            "Question added successfully! 🎉",
            "success"
        )

        return redirect(
            url_for("question_bank")
        )

    return render_template(
        "add_question.html",
        exams=EXAMS
    )


# =========================================================
# EDIT QUESTION
# =========================================================

@app.route(
    "/questions/edit/<int:qid>",
    methods=["GET", "POST"]
)
def edit_question(qid):

    conn = get_db()

    q = conn.execute(
        """
        SELECT *
        FROM questions
        WHERE id = ?
        """,
        (qid,)
    ).fetchone()

    if not q:

        conn.close()

        flash(
            "Question not found.",
            "danger"
        )

        return redirect(
            url_for("question_bank")
        )

    if request.method == "POST":

        exam = request.form.get(
            "exam",
            ""
        ).strip()

        subject = request.form.get(
            "subject",
            ""
        ).strip()

        question = request.form.get(
            "question",
            ""
        ).strip()

        options = [
            request.form.get(
                "option_a",
                ""
            ).strip(),

            request.form.get(
                "option_b",
                ""
            ).strip(),

            request.form.get(
                "option_c",
                ""
            ).strip(),

            request.form.get(
                "option_d",
                ""
            ).strip()
        ]

        answer = request.form.get(
            "answer",
            ""
        ).strip()

        explanation = request.form.get(
            "explanation",
            ""
        ).strip()

        if not all([
            exam,
            subject,
            question,
            *options,
            answer,
            explanation
        ]):

            conn.close()

            flash(
                "Please fill all fields.",
                "danger"
            )

            return redirect(
                url_for(
                    "edit_question",
                    qid=qid
                )
            )

        if answer not in options:

            conn.close()

            flash(
                "Correct answer must match one of the options.",
                "danger"
            )

            return redirect(
                url_for(
                    "edit_question",
                    qid=qid
                )
            )

        conn.execute(
            """
            UPDATE questions
            SET
                exam = ?,
                subject = ?,
                question = ?,
                option_a = ?,
                option_b = ?,
                option_c = ?,
                option_d = ?,
                answer = ?,
                explanation = ?
            WHERE id = ?
            """,
            (
                exam,
                subject,
                question,
                options[0],
                options[1],
                options[2],
                options[3],
                answer,
                explanation,
                qid
            )
        )

        conn.commit()

        conn.close()

        flash(
            "Question updated successfully. ✨",
            "success"
        )

        return redirect(
            url_for("question_bank")
        )

    conn.close()

    return render_template(
        "edit_question.html",
        q=q,
        exams=EXAMS
    )


# =========================================================
# DELETE QUESTION
# =========================================================

@app.route(
    "/questions/delete/<int:qid>",
    methods=["POST"]
)
def delete_question(qid):

    conn = get_db()

    conn.execute(
        """
        DELETE FROM questions
        WHERE id = ?
        """,
        (qid,)
    )

    conn.execute(
        """
        DELETE FROM bookmarks
        WHERE question_id = ?
        """,
        (qid,)
    )

    conn.commit()

    conn.close()

    flash(
        "Question deleted.",
        "success"
    )

    return redirect(
        url_for("question_bank")
    )


# =========================================================
# API
# =========================================================

@app.route(
    "/api/questions/<exam>"
)
def api_questions(exam):

    return jsonify(
        all_questions(exam)
    )


# =========================================================
# ERROR HANDLERS
# =========================================================

@app.errorhandler(404)
def page_not_found(error):

    return """
    <div style="font-family:Arial;text-align:center;padding:80px">
        <h1>404</h1>
        <h2>Page Not Found</h2>
        <a href="/home">Go to GovPrep Home</a>
    </div>
    """, 404


# =========================================================
# START DATABASE
# =========================================================

init_db()


# =========================================================
# RUN APP
# =========================================================

if __name__ == "__main__":

    port = int(
        os.environ.get(
            "PORT",
            5001
        )
    )

    app.run(
        host="0.0.0.0",
        port=port,
        debug=True
    )