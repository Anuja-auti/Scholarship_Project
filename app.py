from flask import Flask, render_template, request, redirect, session, url_for, flash
import sqlite3
import secrets
import hashlib
import re
import os
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash, check_password_hash

# ---------------- APP SETUP ----------------
app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "secret123")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.getenv("SQLITE_DB_PATH", os.path.join(BASE_DIR, "scholarship.db"))

# ---------------- DATABASE HELPER ----------------
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = lambda cursor, row: {
        cursor.description[idx][0]: row[idx] for idx in range(len(row))
    }
    cursor = conn.cursor()
    return conn, cursor


def close_db(db, cursor):
    if cursor:
        cursor.close()
    if db:
        db.close()


def normalize_text(value):
    return re.sub(r"[^a-z0-9]+", "", (value or "").strip().lower())


def normalize_course(value):
    key = normalize_text(value)
    mapping = {
        "engineering": "btech",
        "be": "btech",
        "btech": "btech",
        "bsc": "bsc",
        "bscit": "bsc",
        "bca": "bca",
        "bcom": "bcom",
        "mtech": "mtech",
        "mba": "mba",
        "any": "any",
        "all": "any",
    }
    return mapping.get(key, key)


def normalize_category(value):
    key = normalize_text(value)
    mapping = {
        "open": "general",
        "general": "general",
        "unreserved": "general",
        "sc": "sc",
        "st": "st",
        "scst": "scst",
        "obc": "obc",
        "ews": "ews",
        "minority": "minority",
        "any": "any",
        "all": "any",
    }
    return mapping.get(key, key)


def parse_multi_values(value):
    raw = (value or "Any").strip()
    tokens = [part.strip() for part in re.split(r"[,/|]", raw) if part.strip()]
    if not tokens:
        return ["any"]
    return tokens


def matches_generic_rule(user_value, rule_value, normalizer=normalize_text):
    user_norm = normalizer(user_value)
    rule_tokens = [normalizer(token) for token in parse_multi_values(rule_value)]
    if "any" in rule_tokens or "all" in rule_tokens:
        return True
    return user_norm in rule_tokens


def matches_category(user_category, rule_value):
    user_norm = normalize_category(user_category)
    rule_tokens = [normalize_category(token) for token in parse_multi_values(rule_value)]
    if "any" in rule_tokens:
        return True
    if "scst" in rule_tokens and user_norm in {"sc", "st"}:
        return True
    return user_norm in rule_tokens


def is_valid_email(email):
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email or ""))


def get_form_choice(form, key):
    selected = (form.get(key) or "").strip()
    if selected.lower() != "other":
        return selected
    return (form.get(f"other_{key}") or "").strip()


def get_valid_session_user_id():
    user_id = session.get("user_id")
    if not user_id:
        return None

    db, cursor = get_db()
    try:
        cursor.execute("SELECT id FROM users WHERE id=? LIMIT 1", (user_id,))
        user = cursor.fetchone()
        if not user:
            return None
        return user["id"]
    finally:
        close_db(db, cursor)


def now_utc_str():
    return datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")


def has_column(cursor, table_name, column_name):
    cursor.execute(f"PRAGMA table_info({table_name})")
    columns = cursor.fetchall()
    return any(col["name"] == column_name for col in columns)


def ensure_auth_schema():
    db, cursor = get_db()
    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE,
                password TEXT,
                password_hash TEXT
            )
        """)

        if not has_column(cursor, "users", "password_hash"):
            cursor.execute("ALTER TABLE users ADD COLUMN password_hash TEXT")

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS password_reset_tokens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                token_hash TEXT NOT NULL UNIQUE,
                expires_at TEXT NOT NULL,
                used_at TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                full_name TEXT,
                email TEXT,
                course TEXT,
                category TEXT,
                current_year TEXT,
                cgpa REAL,
                gender TEXT,
                family_income INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        if not has_column(cursor, "profiles", "family_income"):
            cursor.execute("ALTER TABLE profiles ADD COLUMN family_income INTEGER NOT NULL DEFAULT 0")

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS scholarships (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT,
                provider TEXT,
                description TEXT,
                website TEXT,
                min_cgpa REAL DEFAULT 0,
                max_income INTEGER,
                category TEXT DEFAULT 'Any',
                course TEXT DEFAULT 'Any',
                gender TEXT DEFAULT 'Any',
                level TEXT DEFAULT 'Any'
            )
        """)

        if not has_column(cursor, "scholarships", "provider"):
            cursor.execute("ALTER TABLE scholarships ADD COLUMN provider TEXT")

        if not has_column(cursor, "scholarships", "description"):
            cursor.execute("ALTER TABLE scholarships ADD COLUMN description TEXT")

        if not has_column(cursor, "scholarships", "website"):
            cursor.execute("ALTER TABLE scholarships ADD COLUMN website TEXT")

        if not has_column(cursor, "scholarships", "gender"):
            cursor.execute("ALTER TABLE scholarships ADD COLUMN gender TEXT DEFAULT 'Any'")

        if not has_column(cursor, "scholarships", "level"):
            cursor.execute("ALTER TABLE scholarships ADD COLUMN level TEXT DEFAULT 'Any'")

        seed_scholarships(cursor)
        db.commit()
    finally:
        close_db(db, cursor)


def seed_scholarships(cursor):
    known_scholarships = [
        {
            "name": "Central Sector Scheme of Scholarship (CSSS)",
            "provider": "Department of Higher Education, India",
            "description": "National Scholarship Portal scheme for meritorious college/university students from low-income families.",
            "website": "https://scholarships.gov.in/",
            "min_cgpa": 7.0,
            "max_income": 800000,
            "category": "Any",
            "course": "Any",
            "gender": "Any",
            "level": "UG",
        },
        {
            "name": "INSPIRE Scholarship for Higher Education (SHE)",
            "provider": "DST, Government of India",
            "description": "Supports top-performing science students pursuing basic and natural sciences.",
            "website": "https://online-inspire.gov.in/",
            "min_cgpa": 8.0,
            "max_income": None,
            "category": "Any",
            "course": "B.Sc",
            "gender": "Any",
            "level": "UG",
        },
        {
            "name": "AICTE Pragati Scholarship for Girls",
            "provider": "AICTE",
            "description": "Financial support for girls studying in AICTE-approved technical institutions.",
            "website": "https://www.aicte-india.org/",
            "min_cgpa": 6.5,
            "max_income": 800000,
            "category": "Any",
            "course": "Engineering/B.Tech",
            "gender": "Female",
            "level": "UG",
        },
        {
            "name": "AICTE Saksham Scholarship",
            "provider": "AICTE",
            "description": "Scholarship for specially-abled students in technical education.",
            "website": "https://www.aicte-india.org/",
            "min_cgpa": 6.0,
            "max_income": 800000,
            "category": "Any",
            "course": "Engineering/B.Tech",
            "gender": "Any",
            "level": "UG",
        },
        {
            "name": "Post Matric Scholarship for SC Students",
            "provider": "Government of India",
            "description": "Financial aid for SC students pursuing post-matric and higher education.",
            "website": "https://scholarships.gov.in/",
            "min_cgpa": 5.5,
            "max_income": 250000,
            "category": "SC",
            "course": "Any",
            "gender": "Any",
            "level": "UG/PG",
        },
        {
            "name": "Post Matric Scholarship for ST Students",
            "provider": "Government of India",
            "description": "Supports ST students to continue higher and professional studies.",
            "website": "https://scholarships.gov.in/",
            "min_cgpa": 5.5,
            "max_income": 250000,
            "category": "ST",
            "course": "Any",
            "gender": "Any",
            "level": "UG/PG",
        },
        {
            "name": "Merit Cum Means Scholarship for Minority Students",
            "provider": "Ministry of Minority Affairs",
            "description": "Supports professional and technical studies for minority community students.",
            "website": "https://scholarships.gov.in/",
            "min_cgpa": 6.5,
            "max_income": 250000,
            "category": "Minority",
            "course": "Any",
            "gender": "Any",
            "level": "UG/PG",
        },
        {
            "name": "Reliance Foundation Undergraduate Scholarship",
            "provider": "Reliance Foundation",
            "description": "Merit-based scholarship for first-year undergraduate students in India.",
            "website": "https://www.reliancefoundation.org/",
            "min_cgpa": 7.5,
            "max_income": 1500000,
            "category": "Any",
            "course": "Any",
            "gender": "Any",
            "level": "UG",
        },
        {
            "name": "Aditya Birla Scholarship",
            "provider": "Aditya Birla Group",
            "description": "Prestigious scholarship for high-performing students in top institutes.",
            "website": "https://www.adityabirla.com/",
            "min_cgpa": 8.5,
            "max_income": None,
            "category": "Any",
            "course": "Engineering/B.Tech",
            "gender": "Any",
            "level": "UG/PG",
        },
        {
            "name": "Foundation For Excellence Scholarship",
            "provider": "Foundation For Excellence",
            "description": "Need-based support for meritorious engineering and medical students.",
            "website": "https://ffe.org/",
            "min_cgpa": 7.0,
            "max_income": 300000,
            "category": "Any",
            "course": "Engineering/B.Tech",
            "gender": "Any",
            "level": "UG",
        },
    ]

    for scholarship in known_scholarships:
        cursor.execute("SELECT id FROM scholarships WHERE name=? LIMIT 1", (scholarship["name"],))
        exists = cursor.fetchone()
        if exists:
            continue

        cursor.execute(
            """
            INSERT INTO scholarships
            (name, provider, description, website, min_cgpa, max_income, category, course, gender, level)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                scholarship["name"],
                scholarship["provider"],
                scholarship["description"],
                scholarship["website"],
                scholarship["min_cgpa"],
                scholarship["max_income"],
                scholarship["category"],
                scholarship["course"],
                scholarship["gender"],
                scholarship["level"],
            ),
        )


def is_strong_password(password):
    if len(password) < 8:
        return False
    if not re.search(r"[A-Z]", password):
        return False
    if not re.search(r"[a-z]", password):
        return False
    if not re.search(r"\d", password):
        return False
    if not re.search(r"[^A-Za-z0-9]", password):
        return False
    return True


def verify_user_password(user, entered_password, db, cursor):
    password_hash = user.get("password_hash")
    legacy_password = user.get("password")

    if password_hash:
        return check_password_hash(password_hash, entered_password)

    if legacy_password and entered_password == legacy_password:
        upgraded_hash = generate_password_hash(entered_password)
        cursor.execute(
            "UPDATE users SET password_hash=?, password=NULL WHERE id=?",
            (upgraded_hash, user["id"])
        )
        db.commit()
        return True

    return False


def sha256_hex(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


ensure_auth_schema()


# ---------------- LOGIN ----------------
@app.route("/", methods=["GET", "POST"])
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        password = request.form["password"]

        if not is_valid_email(email):
            flash("Please enter a valid email address.", "error")
            return redirect(url_for("login"))

        db, cursor = get_db()

        cursor.execute("SELECT * FROM users WHERE email=?", (email,))
        user = cursor.fetchone()

        if user:
            if verify_user_password(user, password, db, cursor):
                session["user_id"] = user["id"]
            else:
                close_db(db, cursor)
                flash("Invalid email or password.", "error")
                return redirect(url_for("login"))
        else:
            if not is_strong_password(password):
                close_db(db, cursor)
                flash("Password must be at least 8 chars and include upper, lower, number, and symbol.", "error")
                return redirect(url_for("login"))

            password_hash = generate_password_hash(password)
            cursor.execute(
                "INSERT INTO users (email, password, password_hash) VALUES (?, ?, ?)",
                (email, None, password_hash)
            )
            db.commit()
            session["user_id"] = cursor.lastrowid

        close_db(db, cursor)

        return redirect("/profile")

    return render_template("login.html")


@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    dev_reset_link = None

    if request.method == "POST":
        email = request.form["email"].strip().lower()
        db, cursor = get_db()

        cursor.execute("SELECT id FROM users WHERE email=?", (email,))
        user = cursor.fetchone()

        if user:
            raw_token = secrets.token_urlsafe(32)
            token_hash = sha256_hex(raw_token)
            cursor.execute(
                """
                UPDATE password_reset_tokens
                SET used_at = ?
                WHERE user_id=? AND used_at IS NULL
                """,
                (now_utc_str(), user["id"])
            )
            cursor.execute(
                """
                INSERT INTO password_reset_tokens (user_id, token_hash, expires_at)
                VALUES (?, ?, ?)
                """,
                (user["id"], token_hash, (datetime.utcnow() + timedelta(minutes=30)).strftime("%Y-%m-%d %H:%M:%S"))
            )
            db.commit()

            if app.debug:
                dev_reset_link = url_for("reset_password", token=raw_token, _external=True)

        close_db(db, cursor)

        flash("If this email is registered, a password reset link has been generated.", "success")

    return render_template("forgot_password.html", dev_reset_link=dev_reset_link)


@app.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    token_hash = sha256_hex(token)
    db, cursor = get_db()

    cursor.execute(
        """
        SELECT id, user_id
        FROM password_reset_tokens
                WHERE token_hash=?
          AND used_at IS NULL
                    AND expires_at > ?
        LIMIT 1
        """,
                (token_hash, now_utc_str())
    )
    token_row = cursor.fetchone()

    if not token_row:
        close_db(db, cursor)
        flash("This reset link is invalid or has expired.", "error")
        return redirect(url_for("forgot_password"))

    if request.method == "POST":
        new_password = request.form["new_password"]
        confirm_password = request.form["confirm_password"]

        if new_password != confirm_password:
            close_db(db, cursor)
            flash("Passwords do not match.", "error")
            return redirect(url_for("reset_password", token=token))

        if not is_strong_password(new_password):
            close_db(db, cursor)
            flash("Password must be at least 8 chars and include upper, lower, number, and symbol.", "error")
            return redirect(url_for("reset_password", token=token))

        new_hash = generate_password_hash(new_password)
        cursor.execute(
                        "UPDATE users SET password_hash=?, password=NULL WHERE id=?",
            (new_hash, token_row["user_id"])
        )
        cursor.execute(
                        "UPDATE password_reset_tokens SET used_at=? WHERE id=?",
                        (now_utc_str(), token_row["id"])
        )
        cursor.execute(
            """
            UPDATE password_reset_tokens
                        SET used_at=?
                        WHERE user_id=?
              AND used_at IS NULL
                            AND id<>?
            """,
                        (now_utc_str(), token_row["user_id"], token_row["id"])
        )
        db.commit()

        close_db(db, cursor)
        flash("Password reset successful. Please log in.", "success")
        return redirect(url_for("login"))

    close_db(db, cursor)
    return render_template("reset_password.html", token=token)


# ---------------- PROFILE ----------------
@app.route("/profile", methods=["GET", "POST"])
def profile():
    user_id = get_valid_session_user_id()
    if not user_id:
        session.clear()
        flash("Session expired. Please log in again.", "error")
        return redirect(url_for("login"))

    if request.method == "POST":
        db, cursor = get_db()

        full_name = (request.form.get("name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        course = get_form_choice(request.form, "course")
        category = get_form_choice(request.form, "category")
        year = get_form_choice(request.form, "year")
        gender = get_form_choice(request.form, "gender")

        if not full_name or not is_valid_email(email) or not course or not category or not year or not gender:
            close_db(db, cursor)
            flash("Please complete all profile fields correctly.", "error")
            return redirect(url_for("profile"))

        try:
            cgpa = float((request.form.get("cgpa") or "").strip())
            income = int((request.form.get("income") or "").strip())
        except ValueError:
            close_db(db, cursor)
            flash("CGPA and family income must be valid numbers.", "error")
            return redirect(url_for("profile"))

        if cgpa < 0 or cgpa > 10:
            close_db(db, cursor)
            flash("CGPA must be between 0 and 10.", "error")
            return redirect(url_for("profile"))

        if income < 0:
            close_db(db, cursor)
            flash("Family income cannot be negative.", "error")
            return redirect(url_for("profile"))

        cursor.execute("SELECT id FROM profiles WHERE user_id=? LIMIT 1", (user_id,))
        existing_profile = cursor.fetchone()

        if existing_profile:
            cursor.execute(
                """
                UPDATE profiles
                SET full_name=?, email=?, course=?, category=?, current_year=?,
                    cgpa=?, gender=?, family_income=?
                WHERE user_id=?
                """,
                (full_name, email, course, category, year, cgpa, gender, income, user_id)
            )
        else:
            cursor.execute(
                """
                INSERT INTO profiles
                (user_id, full_name, email, course, category, current_year, cgpa, gender, family_income)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, full_name, email, course, category, year, cgpa, gender, income)
            )

        try:
            db.commit()
        except sqlite3.IntegrityError:
            close_db(db, cursor)
            session.clear()
            flash("Your login session is no longer valid. Please log in again.", "error")
            return redirect(url_for("login"))

        close_db(db, cursor)

        return redirect("/dashboard")

    return render_template("profile.html")


# ---------------- DASHBOARD ----------------
@app.route("/dashboard")
def dashboard():
    user_id = get_valid_session_user_id()
    if not user_id:
        session.clear()
        flash("Session expired. Please log in again.", "error")
        return redirect(url_for("login"))

    db, cursor = get_db()

    cursor.execute("SELECT * FROM profiles WHERE user_id=?", (user_id,))
    profile = cursor.fetchone()

    if not profile:
        close_db(db, cursor)
        return redirect("/profile")

    cursor.execute(
        """
        SELECT * FROM scholarships
                WHERE min_cgpa <= ?
                    AND (max_income IS NULL OR max_income >= ?)
        ORDER BY min_cgpa DESC, name ASC
        """,
        (profile["cgpa"], profile["family_income"])
    )

    candidates = cursor.fetchall()
    scholarships = []
    for scholarship in candidates:
        if not matches_category(profile["category"], scholarship.get("category")):
            continue
        if not matches_generic_rule(profile["course"], scholarship.get("course"), normalize_course):
            continue
        if not matches_generic_rule(profile["gender"], scholarship.get("gender"), normalize_text):
            continue
        scholarships.append(scholarship)

    close_db(db, cursor)

    return render_template(
        "dashboard.html",
        profile=profile,
        scholarships=scholarships
    )


# ---------------- LOGOUT ----------------
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


# ---------------- RUN APP ----------------
if __name__ == "__main__":
    app.run(debug=True)