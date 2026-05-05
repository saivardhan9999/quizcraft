from __future__ import annotations

import hashlib
import json
import uuid
from pathlib import Path

from flask import Flask, redirect, render_template, request, session, url_for


BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "data" / "quizcraft.json"

app = Flask(__name__)
app.secret_key = "quizcraft-demo-secret"
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0


CHAPTERS = [
    {"name": "Knowledge Islands", "copy": "Build quizzes as immersive chapters instead of plain forms."},
    {"name": "Question Trails", "copy": "Guide players through cinematic question cards and instant feedback."},
    {"name": "Result Atlas", "copy": "Track attempts, scores, and the strongest learner journeys."},
]

SEED_QUIZZES = [
    {
        "id": "q1",
        "title": "World Cultures Trail",
        "category": "Travel",
        "level": "Medium",
        "description": "A cinematic quiz about places, culture, and global curiosity.",
        "cover": "https://images.unsplash.com/photo-1528164344705-47542687000d?auto=format&fit=crop&w=1400&q=80",
        "questions": [
            {"prompt": "Which country is famous for the traditional tea ceremony called chanoyu?", "options": ["Japan", "Brazil", "Norway", "Egypt"], "answer": "Japan"},
            {"prompt": "Machu Picchu is located in which country?", "options": ["Peru", "Mexico", "India", "Italy"], "answer": "Peru"},
            {"prompt": "Which city is known as the Eternal City?", "options": ["Rome", "Tokyo", "Cairo", "Sydney"], "answer": "Rome"},
        ],
    },
    {
        "id": "q2",
        "title": "Python Basics Expedition",
        "category": "Coding",
        "level": "Easy",
        "description": "A beginner-friendly route through Python fundamentals.",
        "cover": "https://images.unsplash.com/photo-1515879218367-8466d910aaa4?auto=format&fit=crop&w=1400&q=80",
        "questions": [
            {"prompt": "Which keyword defines a function in Python?", "options": ["def", "func", "make", "lambdae"], "answer": "def"},
            {"prompt": "Which data type stores key-value pairs?", "options": ["Dictionary", "Tuple", "List", "String"], "answer": "Dictionary"},
            {"prompt": "What does len() return?", "options": ["Length", "Type", "Memory", "Index"], "answer": "Length"},
        ],
    },
]


@app.after_request
def add_no_cache_headers(response):
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


def default_store() -> dict:
    return {"users": {}, "quizzes": {}, "results": {}}


def load_store() -> dict:
    if not DATA_FILE.exists():
        return default_store()
    store = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    store.setdefault("users", {})
    store.setdefault("quizzes", {})
    store.setdefault("results", {})
    return store


def save_store(store: dict) -> None:
    DATA_FILE.parent.mkdir(exist_ok=True)
    DATA_FILE.write_text(json.dumps(store, indent=2), encoding="utf-8")


def password_hash(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def current_user() -> dict | None:
    user_id = session.get("user_id")
    if not user_id:
        return None
    return load_store()["users"].get(user_id)


def user_quizzes(user_id: str) -> list[dict]:
    store = load_store()
    if user_id not in store["quizzes"]:
        store["quizzes"][user_id] = json.loads(json.dumps(SEED_QUIZZES))
        save_store(store)
    return store["quizzes"][user_id]


def save_user_quizzes(user_id: str, quizzes: list[dict]) -> None:
    store = load_store()
    store["quizzes"][user_id] = quizzes
    save_store(store)


def user_results(user_id: str) -> list[dict]:
    store = load_store()
    store["results"].setdefault(user_id, [])
    save_store(store)
    return store["results"][user_id]


def save_user_results(user_id: str, results: list[dict]) -> None:
    store = load_store()
    store["results"][user_id] = results
    save_store(store)


def parse_questions(raw: str) -> list[dict]:
    questions = []
    blocks = [block.strip() for block in raw.split("\n\n") if block.strip()]
    for block in blocks:
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        if len(lines) < 3:
            continue
        prompt = lines[0]
        options = [item.strip(" -") for item in lines[1].split("|") if item.strip(" -")]
        answer = lines[2].replace("Answer:", "").strip()
        if prompt and len(options) >= 2 and answer:
            questions.append({"prompt": prompt, "options": options[:4], "answer": answer})
    return questions


@app.route("/", methods=["GET", "POST"])
def login():
    if current_user():
        return redirect(url_for("dashboard"))
    mode = request.form.get("mode") or request.args.get("mode", "login")
    message = ""
    if request.method == "POST":
        store = load_store()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        name = request.form.get("name", "").strip()
        if not email or not password:
            message = "Email and password are required."
        elif mode == "register":
            if not name:
                message = "Name is required."
            elif any(user["email"] == email for user in store["users"].values()):
                message = "That account already exists."
            else:
                user_id = uuid.uuid4().hex
                store["users"][user_id] = {"id": user_id, "name": name, "email": email, "password_hash": password_hash(password)}
                store["quizzes"][user_id] = json.loads(json.dumps(SEED_QUIZZES))
                store["results"][user_id] = []
                save_store(store)
                session["user_id"] = user_id
                return redirect(url_for("dashboard"))
        else:
            user = next((candidate for candidate in store["users"].values() if candidate["email"] == email), None)
            if not user or user["password_hash"] != password_hash(password):
                message = "Account not found. Create one first."
            else:
                session["user_id"] = user["id"]
                return redirect(url_for("dashboard"))
    return render_template("login.html", mode=mode, message=message, chapters=CHAPTERS, quizzes=SEED_QUIZZES)


@app.route("/dashboard")
def dashboard():
    user = current_user()
    if not user:
        return redirect(url_for("login"))
    quizzes = user_quizzes(user["id"])
    results = user_results(user["id"])
    total_questions = sum(len(quiz["questions"]) for quiz in quizzes)
    best_score = max([result["score"] for result in results], default=0)
    return render_template("dashboard.html", user=user, quizzes=quizzes, results=results, total_questions=total_questions, best_score=best_score, chapters=CHAPTERS)


@app.route("/quiz/create", methods=["POST"])
def create_quiz():
    user = current_user()
    if not user:
        return redirect(url_for("login"))
    quizzes = user_quizzes(user["id"])
    questions = parse_questions(request.form.get("questions", ""))
    if not questions:
        questions = [
            {"prompt": "What is the main idea of this quiz?", "options": ["Learning", "Guessing", "Skipping", "Copying"], "answer": "Learning"},
            {"prompt": "How many options should a strong MCQ have?", "options": ["Four", "One", "Zero", "Ten"], "answer": "Four"},
        ]
    quiz = {
        "id": uuid.uuid4().hex,
        "title": request.form.get("title", "Untitled Quiz").strip(),
        "category": request.form.get("category", "General").strip(),
        "level": request.form.get("level", "Medium"),
        "description": request.form.get("description", "An immersive quiz route.").strip(),
        "cover": request.form.get("cover", "").strip() or "https://images.unsplash.com/photo-1519681393784-d120267933ba?auto=format&fit=crop&w=1400&q=80",
        "questions": questions,
    }
    quizzes.insert(0, quiz)
    save_user_quizzes(user["id"], quizzes)
    return redirect(url_for("take_quiz", quiz_id=quiz["id"]))


@app.route("/quiz/<quiz_id>", methods=["GET", "POST"])
def take_quiz(quiz_id: str):
    user = current_user()
    if not user:
        return redirect(url_for("login"))
    quiz = next((item for item in user_quizzes(user["id"]) if item["id"] == quiz_id), None)
    if not quiz:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        correct = 0
        review = []
        for index, question in enumerate(quiz["questions"]):
            selected = request.form.get(f"q{index}", "")
            ok = selected == question["answer"]
            correct += 1 if ok else 0
            review.append({"prompt": question["prompt"], "selected": selected, "answer": question["answer"], "ok": ok})
        score = round((correct / max(1, len(quiz["questions"]))) * 100)
        result = {"id": uuid.uuid4().hex, "quiz": quiz["title"], "score": score, "correct": correct, "total": len(quiz["questions"]), "review": review}
        results = user_results(user["id"])
        results.insert(0, result)
        save_user_results(user["id"], results)
        return render_template("result.html", user=user, quiz=quiz, result=result)
    return render_template("take_quiz.html", user=user, quiz=quiz)


@app.route("/quiz/<quiz_id>/delete", methods=["POST"])
def delete_quiz(quiz_id: str):
    user = current_user()
    if not user:
        return redirect(url_for("login"))
    quizzes = [quiz for quiz in user_quizzes(user["id"]) if quiz["id"] != quiz_id]
    save_user_quizzes(user["id"], quizzes)
    return redirect(url_for("dashboard"))


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run(debug=True, port=5187)
