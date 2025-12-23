from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3, os, json, pandas as pd
from datetime import timedelta
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "miniflix_secret_final"
app.config["SESSION_COOKIE_NAME"] = "miniflix_cookie_final"
app.permanent_session_lifetime = timedelta(minutes=5)  # auto-expire after 5 minutes
DB_PATH = "users.db"

# ---------------- DB ----------------
def init_db(force_seed=False):
    if force_seed and os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # Users table
    c.execute("""CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        first_name TEXT,
        last_name TEXT,
        email TEXT UNIQUE,
        phone TEXT,
        username TEXT UNIQUE,
        password_hash TEXT
    )""")

    # Movies table
    c.execute("""CREATE TABLE IF NOT EXISTS movies (
        id INTEGER PRIMARY KEY,
        title TEXT,
        genre TEXT,
        release_year INTEGER,
        popularity REAL
    )""")

    # Seed movies if empty
    c.execute("SELECT COUNT(*) FROM movies")
    if c.fetchone()[0] == 0:
        print("Seeding movies from CSV...")
        df = pd.read_csv("movies_metadata.csv", low_memory=False)

        def parse_genre(gstr):
            try:
                genres = json.loads(gstr.replace("'", '"')) if isinstance(gstr, str) else []
                if genres and "name" in genres[0]:
                    return genres[0]["name"]
            except:
                return None
        df["genre"] = df["genres"].apply(parse_genre)

        df = df.dropna(subset=["title", "genre", "release_date", "popularity"])
        df["release_year"] = pd.to_datetime(df["release_date"], errors="coerce").dt.year
        df = df.dropna(subset=["release_year"])
        df = df.head(500)  # limit

        for _, row in df.iterrows():
            try:
                c.execute("INSERT INTO movies (title, genre, release_year, popularity) VALUES (?,?,?,?)",
                          (str(row["title"]), str(row["genre"]),
                           int(row["release_year"]), float(row["popularity"])))
            except:
                pass

        conn.commit()
        print("✅ Movies seeded successfully!")

    conn.close()


def get_db():
    return sqlite3.connect(DB_PATH)

# ---------------- ROUTES ----------------
@app.route("/")
def index():
    if session.get("user_id"):
        return redirect(url_for("home"))
    return render_template("login.html", title="Login")

@app.route("/login", methods=["POST"])
def login():
    username = request.form.get("username")
    password = request.form.get("password")

    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id, password_hash FROM users WHERE username=?", (username,))
    row = c.fetchone()
    conn.close()

    if not row:
        flash("❌ User doesn't exist. Please register first.", "error")
        return render_template("login.html", title="Login")

    if check_password_hash(row[1], password):
        session.permanent = True
        session["user_id"] = row[0]
        flash("🎉 Logged in successfully! Redirecting to Home...", "success")
        return render_template("login.html", title="Login", redirect_to="home")
    else:
        flash("❌ Incorrect password.", "error")
        return render_template("login.html", title="Login")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        f, l, e, p, u, pw = (
            request.form["first_name"], request.form["last_name"],
            request.form["email"], request.form["phone"],
            request.form["username"], request.form["password"]
        )
        if not all([f, l, e, p, u, pw]):
            flash("All fields are required", "error")
            return render_template("register.html", title="Register")

        try:
            conn = get_db()
            c = conn.cursor()
            c.execute("""INSERT INTO users 
                        (first_name,last_name,email,phone,username,password_hash)
                        VALUES (?,?,?,?,?,?)""",
                        (f, l, e, p, u, generate_password_hash(pw)))
            conn.commit(); conn.close()
            flash("✅ Account created successfully! Redirecting to Login...", "success")
            return render_template("register.html", title="Register", redirect_to="index")
        except sqlite3.IntegrityError:
            flash("❌ Username or email already exists.", "error")
            return render_template("register.html", title="Register")

    return render_template("register.html", title="Register")

@app.route("/home")
def home():
    if "user_id" not in session:
        flash("Session expired or not logged in. Please login again.", "error")
        return redirect(url_for("index"))

    conn = get_db(); c = conn.cursor()
    c.execute("SELECT id, title, genre FROM movies ORDER BY RANDOM() LIMIT 5")
    rec = c.fetchall()
    c.execute("SELECT id, title, genre, release_year FROM movies ORDER BY release_year DESC LIMIT 5")
    recent = c.fetchall()
    c.execute("SELECT id, title, genre, popularity FROM movies ORDER BY popularity DESC LIMIT 5")
    popular = c.fetchall()
    conn.close()

    return render_template("home.html", recommendations=rec, recent=recent, popular=popular, title="Home")

@app.route("/movie/<int:movie_id>")
def movie_details(movie_id):
    conn = get_db(); c = conn.cursor()
    c.execute("SELECT id, title, genre, release_year, popularity FROM movies WHERE id=?", (movie_id,))
    movie = c.fetchone(); conn.close()
    if not movie:
        flash("Movie not found.", "error"); return redirect(url_for("home"))
    movie_data = {"id": movie[0], "title": movie[1], "genre": movie[2],
                  "release_year": movie[3], "popularity": round(movie[4],1)}
    return render_template("movie.html", movie=movie_data, title=movie_data["title"])

@app.route("/about")
def about():
    return render_template("about.html", title="About")

@app.route("/profile")
def profile():
    if "user_id" not in session:
        return redirect(url_for("index"))
    conn = get_db(); c = conn.cursor()
    c.execute("SELECT first_name,last_name,email,phone,username FROM users WHERE id=?", (session["user_id"],))
    row = c.fetchone(); conn.close()
    user = {"first_name": row[0], "last_name": row[1], "email": row[2],
            "phone": row[3], "username": row[4]}
    return render_template("profile.html", user=user, title="Profile")

@app.route("/logout")
def logout():
    session.pop("user_id", None)
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))

# ---------------- MAIN ----------------
if __name__ == "__main__":
    init_db()
    app.run(debug=False)
