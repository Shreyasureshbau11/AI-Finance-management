from flask import Flask, render_template, request, redirect, session, jsonify
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__, template_folder="templates")
app.secret_key = "1234567890."  # Change this for security
DATABASE = "expense_tracker.db"

# ✅ Database Manager for Handling SQLite
class DatabaseManager:
    def __init__(self, db_path: str):
        self.db_path = db_path

    def __enter__(self):
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        return self.conn.cursor()

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is None:
            self.conn.commit()
        self.conn.close()

# ✅ Create Tables (Users Table)
def create_tables():
    with DatabaseManager(DATABASE) as cursor:
        cursor.execute('''CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            address TEXT,
            phone TEXT NOT NULL
        )''')

# ✅ Register Route
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        email = request.form["email"]
        password = generate_password_hash(request.form["password"])  # Hashing password
        address = request.form["address"]
        phone = request.form["phone"]

        with DatabaseManager(DATABASE) as cursor:
            try:
                cursor.execute("""
                    INSERT INTO users (username, email, password, address, phone) 
                    VALUES (?, ?, ?, ?, ?)""",
                    (username, email, password, address, phone))
                return redirect("/login")  # ✅ Redirect to login after registration
            except sqlite3.IntegrityError:
                return "❌ Email already registered!", 400  # Prevent duplicate emails

    return render_template("register.html")  # ✅ Ensure `register.html` exists in `/templates`

# ✅ Login Route
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        with DatabaseManager(DATABASE) as cursor:
            cursor.execute("SELECT * FROM users WHERE email = ?", (email,))
            user = cursor.fetchone()
            
            if user and check_password_hash(user["password"], password):  # Check hashed password
                session["user_id"] = user["id"]
                session["username"] = user["username"]
                return redirect("/dashboard")  # ✅ Redirect after login
            else:
                return "❌ Invalid email or password!", 401

    return render_template("login.html")  # ✅ Ensure `login.html` exists in `/templates`

# ✅ Dashboard (Protected Route)
@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect("/login")  # ✅ Redirect if not logged in
    return f"Welcome, {session['username']}! 🎉 You are now logged in."

# ✅ Logout Route
@app.route("/logout")
def logout():
    session.clear()  # ✅ Clear session on logout
    return redirect("/login")

# ✅ Run Flask App
if __name__ == "__main__":
    create_tables()  # Ensure tables exist
    app.run(debug=True)
