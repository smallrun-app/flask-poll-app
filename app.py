"""A small poll app: Flask, SQLite and SmallRun's sign-in."""

import hashlib
import hmac
import os
import secrets
import sqlite3
from pathlib import Path
from urllib.parse import quote

from flask import Flask, abort, g, redirect, render_template, request, url_for
from werkzeug.exceptions import HTTPException

MIN_OPTIONS, MAX_OPTIONS = 2, 6
MAX_QUESTION_LENGTH, MAX_OPTION_LENGTH = 200, 100
POLL_URL = "/polls/<int(max=9223372036854775807):poll_id>"  # SQLite's largest integer

ROOT = Path(__file__).parent
app = Flask(__name__)
app.config["DATABASE"] = os.environ.get("DATABASE_PATH", str(ROOT / "data" / "polls.db"))
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024


# Database


def connect():
    db = sqlite3.connect(app.config["DATABASE"])
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def init_db():
    """Create the tables, and the key that signs CSRF tokens, on the first start."""
    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
    db = connect()
    db.executescript((ROOT / "schema.sql").read_text())
    with db:
        db.execute(
            "INSERT OR IGNORE INTO settings (name, value) VALUES ('secret_key', ?)",
            (secrets.token_hex(32),),
        )
    row = db.execute("SELECT value FROM settings WHERE name = 'secret_key'").fetchone()
    app.config["SECRET_KEY"] = row["value"]
    db.close()


def get_db():
    if "db" not in g:
        g.db = connect()
    return g.db


@app.teardown_appcontext
def close_db(_error):
    if "db" in g:
        g.db.close()


# Sign-in and CSRF


def user_header(name):
    # WSGI decodes headers as Latin-1; names can hold any UTF-8 character.
    value = request.headers.get(f"X-SmallRun-User-{name}", "")
    return value.encode("latin-1", "replace").decode("utf-8", "replace").strip()


def csrf_token():
    """A token that only pages shown to this person contain."""
    key = app.config["SECRET_KEY"].encode()
    return hmac.new(key, g.user["id"].encode(), hashlib.sha256).hexdigest()


@app.before_request
def load_user():
    """SmallRun signs people in and sends who they are in the request headers."""
    user_id = user_header("Id")
    name = user_header("Name") or user_header("Email") or "Signed in"
    g.user = {"id": user_id, "name": name} if user_id else None


@app.before_request
def protect_forms():
    """Every form needs a signed-in person and that person's CSRF token."""
    if request.method == "POST":
        if not g.user:
            abort(401)
        sent = request.form.get("csrf_token", "")
        if not hmac.compare_digest(sent.encode(), csrf_token().encode()):
            abort(400, "The form has expired. Go back, reload the page and try again.")


@app.context_processor
def template_globals():
    next_path = request.path if request.method == "GET" else url_for("home")
    return {
        "user": g.user,
        "csrf_token": csrf_token,
        "login_url": "/.smallrun/login?next=" + quote(next_path, safe="/"),
    }


@app.after_request
def security_headers(response):
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.errorhandler(HTTPException)
def show_error(error):
    return render_template("error.html", error=error), error.code


# Polls


def find_poll(poll_id):
    poll = get_db().execute("SELECT * FROM polls WHERE id = ?", (poll_id,)).fetchone()
    return poll or abort(404, "This poll does not exist.")


def poll_results(poll_id):
    rows = get_db().execute(
        """SELECT options.id, options.text, COUNT(votes.user_id) AS votes
           FROM options LEFT JOIN votes ON votes.option_id = options.id
           WHERE options.poll_id = ? GROUP BY options.id ORDER BY options.id""",
        (poll_id,),
    ).fetchall()
    total = sum(row["votes"] for row in rows)
    return total, [
        {**row, "percent": round(100 * row["votes"] / total) if total else 0} for row in rows
    ]


def show_poll(poll, error=None):
    total, options = poll_results(poll["id"])
    vote = None
    if g.user:
        vote = get_db().execute(
            "SELECT option_id FROM votes WHERE poll_id = ? AND user_id = ?",
            (poll["id"], g.user["id"]),
        ).fetchone()
    return render_template(
        "poll.html",
        poll=poll,
        options=options,
        total=total,
        voted_for=vote["option_id"] if vote else None,
        error=error,
    )


def check_poll(question, options):
    """Return what is wrong with a new poll, or None."""
    if not question:
        return "Write a question."
    if len(question) > MAX_QUESTION_LENGTH:
        return f"The question can have at most {MAX_QUESTION_LENGTH} characters."
    if not MIN_OPTIONS <= len(options) <= MAX_OPTIONS:
        return f"Give {MIN_OPTIONS} to {MAX_OPTIONS} options."
    if any(len(option) > MAX_OPTION_LENGTH for option in options):
        return f"An option can have at most {MAX_OPTION_LENGTH} characters."
    if len({option.casefold() for option in options}) < len(options):
        return "Every option must be different."
    return None


@app.get("/")
def home():
    polls = get_db().execute(
        """SELECT polls.*, COUNT(votes.user_id) AS votes
           FROM polls LEFT JOIN votes ON votes.poll_id = polls.id
           GROUP BY polls.id ORDER BY polls.id DESC"""
    ).fetchall()
    return render_template("home.html", polls=polls)


@app.route("/polls/new", methods=["GET", "POST"])
def new_poll():
    if not g.user:
        abort(401)
    question, options, error = "", [], None
    if request.method == "POST":
        # Trim the texts, join repeated spaces, and skip the options left empty.
        question = " ".join(request.form.get("question", "").split())
        options = [" ".join(text.split()) for text in request.form.getlist("option")]
        options = [text for text in options if text]
        error = check_poll(question, options)
        if not error:
            with get_db() as db:
                poll_id = db.execute(
                    "INSERT INTO polls (question, owner_id) VALUES (?, ?)",
                    (question, g.user["id"]),
                ).lastrowid
                db.executemany(
                    "INSERT INTO options (poll_id, text) VALUES (?, ?)",
                    [(poll_id, text) for text in options],
                )
            return redirect(url_for("poll", poll_id=poll_id), 303)
    page = render_template(
        "new.html",
        question=question,
        options=(options + [""] * MAX_OPTIONS)[:MAX_OPTIONS],
        error=error,
        min_options=MIN_OPTIONS,
        max_question=MAX_QUESTION_LENGTH,
        max_option=MAX_OPTION_LENGTH,
    )
    return page, 400 if error else 200


@app.get(POLL_URL)
def poll(poll_id):
    return show_poll(find_poll(poll_id))


@app.post(POLL_URL + "/vote")
def vote(poll_id):
    poll = find_poll(poll_id)
    choice = request.form.get("option", "")
    _total, options = poll_results(poll_id)
    if choice not in [str(option["id"]) for option in options]:
        return show_poll(poll, error="Choose one of the options."), 400
    with get_db() as db:
        # One statement, so a poll that closes at this moment takes no vote.
        saved = db.execute(
            """INSERT INTO votes (poll_id, user_id, option_id)
               SELECT id, ?, ? FROM polls WHERE id = ? AND closed = 0
               ON CONFLICT (poll_id, user_id) DO UPDATE SET option_id = excluded.option_id""",
            (g.user["id"], int(choice), poll_id),
        ).rowcount
    if not saved:
        abort(409, "This poll is closed and takes no more votes.")
    return redirect(url_for("poll", poll_id=poll_id), 303)


@app.post(POLL_URL + "/close")
def close(poll_id):
    if find_poll(poll_id)["owner_id"] != g.user["id"]:
        abort(403, "Only the person who created a poll can close it.")
    with get_db() as db:
        db.execute("UPDATE polls SET closed = 1 WHERE id = ?", (poll_id,))
    return redirect(url_for("poll", poll_id=poll_id), 303)


@app.get("/healthz")
def healthz():
    get_db().execute("SELECT 1 FROM polls LIMIT 1")
    return {"status": "ok"}


init_db()

if __name__ == "__main__":
    app.run(port=int(os.environ.get("PORT", 8080)))
