from flask import Flask, render_template, request, redirect, session, url_for, flash
import mysql.connector
import secrets
import hashlib
import re
from werkzeug.security import generate_password_hash, check_password_hash

# ---------------- APP SETUP ----------------
app = Flask(__name__)
app.secret_key = "secret123"

# ---------------- DATABASE HELPER ----------------
def get_db():
    conn = mysql.connector.connect(
        host="localhost",
        user="root",
        password="Anuja_1519",
        database="scholarship_db"
    )
    cursor = conn.cursor(dictionary=True, buffered=True)
    return conn, cursor


def ensure_auth_schema():
    db, cursor = get_db()
    try:
        cursor.execute("SHOW COLUMNS FROM users LIKE 'password_hash'")
        if not cursor.fetchone():
            cursor.execute("ALTER TABLE users ADD COLUMN password_hash VARCHAR(255) NULL")

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS password_reset_tokens (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT NOT NULL,
                token_hash CHAR(64) NOT NULL UNIQUE,
                expires_at DATETIME NOT NULL,
                used_at DATETIME NULL,
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)
        db.commit()
    finally:
        cursor.close()
        db.close()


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
            "UPDATE users SET password_hash=%s, password=NULL WHERE id=%s",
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

        db, cursor = get_db()

        cursor.execute("SELECT * FROM users WHERE email=%s", (email,))
        user = cursor.fetchone()

        if user:
            if verify_user_password(user, password, db, cursor):
                session["user_id"] = user["id"]
            else:
                cursor.close()
                db.close()
                flash("Invalid email or password.", "error")
                return redirect(url_for("login"))
        else:
            password_hash = generate_password_hash(password)
            cursor.execute(
                "INSERT INTO users (email, password, password_hash) VALUES (%s, %s, %s)",
                (email, None, password_hash)
            )
            db.commit()
            session["user_id"] = cursor.lastrowid

        cursor.close()
        db.close()

        return redirect("/profile")

    return render_template("login.html")


@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    dev_reset_link = None

    if request.method == "POST":
        email = request.form["email"].strip().lower()
        db, cursor = get_db()

        cursor.execute("SELECT id FROM users WHERE email=%s", (email,))
        user = cursor.fetchone()

        if user:
            raw_token = secrets.token_urlsafe(32)
            token_hash = sha256_hex(raw_token)
            cursor.execute(
                """
                INSERT INTO password_reset_tokens (user_id, token_hash, expires_at)
                VALUES (%s, %s, DATE_ADD(UTC_TIMESTAMP(), INTERVAL 30 MINUTE))
                """,
                (user["id"], token_hash)
            )
            db.commit()

            if app.debug:
                dev_reset_link = url_for("reset_password", token=raw_token, _external=True)

        cursor.close()
        db.close()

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
        WHERE token_hash=%s
          AND used_at IS NULL
          AND expires_at > UTC_TIMESTAMP()
        LIMIT 1
        """,
        (token_hash,)
    )
    token_row = cursor.fetchone()

    if not token_row:
        cursor.close()
        db.close()
        flash("This reset link is invalid or has expired.", "error")
        return redirect(url_for("forgot_password"))

    if request.method == "POST":
        new_password = request.form["new_password"]
        confirm_password = request.form["confirm_password"]

        if new_password != confirm_password:
            cursor.close()
            db.close()
            flash("Passwords do not match.", "error")
            return redirect(url_for("reset_password", token=token))

        if not is_strong_password(new_password):
            cursor.close()
            db.close()
            flash("Password must be at least 8 chars and include upper, lower, number, and symbol.", "error")
            return redirect(url_for("reset_password", token=token))

        new_hash = generate_password_hash(new_password)
        cursor.execute(
            "UPDATE users SET password_hash=%s, password=NULL WHERE id=%s",
            (new_hash, token_row["user_id"])
        )
        cursor.execute(
            "UPDATE password_reset_tokens SET used_at=UTC_TIMESTAMP() WHERE id=%s",
            (token_row["id"],)
        )
        cursor.execute(
            """
            UPDATE password_reset_tokens
            SET used_at=UTC_TIMESTAMP()
            WHERE user_id=%s
              AND used_at IS NULL
              AND id<>%s
            """,
            (token_row["user_id"], token_row["id"])
        )
        db.commit()

        cursor.close()
        db.close()
        flash("Password reset successful. Please log in.", "success")
        return redirect(url_for("login"))

    cursor.close()
    db.close()
    return render_template("reset_password.html", token=token)


# ---------------- PROFILE ----------------
@app.route("/profile", methods=["GET", "POST"])
def profile():
    if "user_id" not in session:
        return redirect("/login")

    if request.method == "POST":
        db, cursor = get_db()
        user_id = session["user_id"]

        course = request.form["course"]
        if course == "Other":
            course = request.form.get("other_course")

        category = request.form["category"]
        if category == "Other":
            category = request.form.get("other_category")

        year = request.form["year"]
        if year == "Other":
            year = request.form.get("other_year")

        gender = request.form["gender"]
        if gender == "Other":
            gender = request.form.get("other_gender")

        cursor.execute("""
            INSERT INTO profiles
            (user_id, full_name, email, course, category, current_year, cgpa, gender, family_income)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            user_id,
            request.form["name"],
            request.form["email"],
            course,
            category,
            year,
            request.form["cgpa"],
            gender,
            request.form["income"]
        ))

        db.commit()
        cursor.close()
        db.close()

        return redirect("/dashboard")

    return render_template("profile.html")


# ---------------- DASHBOARD ----------------
@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect("/login")

    db, cursor = get_db()
    user_id = session["user_id"]

    cursor.execute("SELECT * FROM profiles WHERE user_id=%s", (user_id,))
    profile = cursor.fetchone()

    if not profile:
        cursor.close()
        db.close()
        return redirect("/profile")

    cursor.execute("""
        SELECT * FROM scholarships
        WHERE min_cgpa <= %s
        AND max_income >= %s
        AND category = %s
        AND course = %s
    """, (
        profile["cgpa"],
        profile["family_income"],
        profile["category"],
        profile["course"]
    ))

    scholarships = cursor.fetchall()

    cursor.close()
    db.close()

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