from datetime import datetime
import pandas as pd
from flask import Flask, render_template, request, redirect, url_for, session, jsonify
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
from flask import send_file
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

import numpy as np
import pickle

app = Flask(__name__, template_folder="templates")
app.secret_key = "1234567890."  
DATABASE = "expense_tracker.db"
BUDGET_THRESHOLDS = {
    "WARNING": 0.8,  # 80% of budget
    "CRITICAL": 0.9  # 90% of budget
}
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# ✅ Secure Email Configuration (Use an App Password!)
SENDER_EMAIL = "malarvizhi.ramu1986@gmail.com"
SENDER_PASSWORD = "yazyisjpzfsiqwes"  # 🔹 Use Google App Password
#RECEIVER_EMAIL = "logithkumar.cd23@bitsathy.ac.in"
RECEIVER_EMAIL = "shreyasureshbabu11@gmail.com"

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

# ✅ Define Custom Objects (Needed for Loading the Model)
MODEL_PATH = "expense_prediction_model.pkl"

with open(MODEL_PATH, "rb") as f:
    model, expected_features = pickle.load(f)  

def create_tables():
    with DatabaseManager(DATABASE) as cursor:
        # ✅ Create users table
        cursor.execute('''CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            address TEXT,
            phone TEXT NOT NULL)''')


        # ✅ Create expenses table (with user-specific data)
        cursor.execute('''CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL,  -- ✅ Stores User Email
            month TEXT NOT NULL,
            year INTEGER NOT NULL,
            amount REAL DEFAULT 0,
            description TEXT,
            date_added TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(email) REFERENCES users(email) ON DELETE CASCADE
        )''')

        # ✅ Create budget table (with user-specific data)
          # ✅ Create budget table (Existing)
        cursor.execute('''CREATE TABLE IF NOT EXISTS budget (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL,  
            month TEXT NOT NULL,
            year INTEGER NOT NULL,
            amount REAL DEFAULT 0,
            income REAL DEFAULT 0,  
            date_added TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(email, month, year),  -- ✅ Ensures each user has a unique budget per month/year
            FOREIGN KEY(email) REFERENCES users(email) ON DELETE CASCADE
        )''')
        

        # ✅ Create goals table (with user-specific data)
        cursor.execute('''CREATE TABLE IF NOT EXISTS goals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL,  
            name TEXT NOT NULL,
            target_amount REAL NOT NULL,
            achieved_amount REAL DEFAULT 0,
            FOREIGN KEY(email) REFERENCES users(email) ON DELETE CASCADE
        )''')

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        with DatabaseManager(DATABASE) as cursor:
            cursor.execute("SELECT * FROM users WHERE email = ?", (email,))
            user = cursor.fetchone()
            
            if user and check_password_hash(user["password"], password):
                session["user_id"] = user["id"]
                session["email"] = user["email"]  # ✅ Store email in session
                session["username"] = user["username"]
                return redirect("/index")  
            else:
                return "Invalid email or password!", 401  

    return render_template("login.html") 
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        email = request.form["email"]
        password = generate_password_hash(request.form["password"])
        address = request.form["address"]
        phone = request.form["phone"]

        with DatabaseManager(DATABASE) as cursor:
            try:
                cursor.execute("""
                    INSERT INTO users (username, email, password, address, phone) 
                    VALUES (?, ?, ?, ?, ?)""",
                    (username, email, password, address, phone))
                return redirect("/login")  # ✅ Direct Path
            except sqlite3.IntegrityError:
                return "Email already registered!", 400  # Show error if email exists

    return render_template("register.html")  # ✅ Ensure register.html exists in /templates



@app.route("/index")
def index():
    if "user_id" not in session:
        return redirect("/login")  # ✅ Redirect to login if not authenticated
    return render_template("index.html", username=session["username"])


@app.route("/logout")
def logout():
    session.clear()  # ✅ Correct way to clear session
    return redirect("/login")  # ✅ Direct Path to Login Page



@app.route('/predict')
def predict_page():
    return render_template('predict.html')

@app.route('/goals')
def goals():
    return render_template('goals.html')

@app.route('/transactions')
def transactions():
    return render_template('transactions.html')

@app.route('/')
def home():
    return render_template('home.html') 

# ✅ Function to Send Email Alert
def send_budget_alert(month, total_expense, budget):
    subject = f"⚠️ Budget Alert for {month} - Expense Exceeded!"
    body = f"""
    Dear User,

    Your total expense for {month} is RS.{total_expense}, which **exceeds your budget of RS.{budget}**.

    Please review your expenses and adjust your budget accordingly.

    Regards,  
    Expense Tracker System  
    """

    msg = MIMEMultipart()
    msg["From"] = SENDER_EMAIL
    msg["To"] = RECEIVER_EMAIL
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain"))

    try:
        server = smtplib.SMTP_SSL("smtp.gmail.com", 465)  # Connect to Gmail SMTP
        server.login(SENDER_EMAIL, SENDER_PASSWORD)  # Login securely
        server.sendmail(SENDER_EMAIL, RECEIVER_EMAIL, msg.as_string())  # Send Email
        server.quit()
        print(f"✅ Email sent successfully to {RECEIVER_EMAIL}")
    except Exception as e:
        print(f"❌ Error sending email: {e}")

# ✅ Modify the `/get_monthly_budget` Route to Send Email if Expense > Budget
@app.route("/get_monthly_budget/<month>/<int:year>")
def get_monthly_budget(month, year):
    try:
        if "email" not in session:
            return jsonify({"status": "error", "message": "Unauthorized"}), 403

        email = session["email"]  # ✅ Get logged-in user's email
        print(f"Fetching budget for: {month} {year} for user {email}")  # Debug log

        with DatabaseManager(DATABASE) as cursor:
            # 🔹 Fetch SUM of budget amount & income for the logged-in user
            cursor.execute("""
                SELECT COALESCE(SUM(amount), 0) as total_budget, 
                       COALESCE(SUM(income), 0) as total_income 
                FROM budget 
                WHERE email = ? AND month = ? AND year = ? 
            """, (email, month, year))
            budget_result = cursor.fetchone() or {"total_budget": 0, "total_income": 0}

            budget_amount = float(budget_result["total_budget"])
            income_amount = float(budget_result["total_income"])

            # 🔹 Fetch SUM of expenses for the logged-in user
            cursor.execute(""" 
                SELECT COALESCE(SUM(amount), 0) as total_expenses 
                FROM expenses 
                WHERE email = ? AND month = ? AND year = ? 
            """, (email, month, year))
            expense_result = cursor.fetchone() or {"total_expenses": 0}

            total_expenses = float(expense_result["total_expenses"])

            # 🔹 Calculate remaining balance (budget - expenses)
            remaining = budget_amount - total_expenses  

            # 🔹 Budget Warning System (Same as before)
            warning_message = None
            if budget_amount > 0:  # Only show warnings if a budget is set
                usage_ratio = total_expenses / budget_amount if budget_amount > 0 else 0
                if usage_ratio >= BUDGET_THRESHOLDS["CRITICAL"]:
                    warning_message = f"⚠️ Critical: You've used 90% or more of your budget for {month} {year}!"
                    send_budget_alert(f"{month} {year}", total_expenses, budget_amount)  # ✅ Email Alert System
                elif usage_ratio >= BUDGET_THRESHOLDS["WARNING"]:
                    warning_message = f"⚠️ Warning: You've used 80% or more of your budget for {month} {year}!"

            response_data = {
                "status": "success",
                "budget": budget_amount,  # 🔹 User's budget for the month
                "income": income_amount,  # 🔹 User's income for the month
                "total_expenses": total_expenses,  # 🔹 User's total expenses
                "remaining": remaining,  # 🔹 User's remaining balance
                "warning_message": warning_message  # 🔹 Warning if needed
            }

            print("Response Data:", response_data)  # Debug log
            return jsonify(response_data)

    except Exception as e:
        print(f"Error in get_monthly_budget: {e}")  # Detailed error logging
        return jsonify({"status": "error", "message": str(e)}), 500

# ✅ Ensure the 'goals' table exists in the database
def create_goals_table():
    with sqlite3.connect(DATABASE) as conn:
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS goals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL,  -- ✅ Stores User Email
                name TEXT NOT NULL,
                target_amount REAL NOT NULL,
                achieved_amount REAL DEFAULT 0,
                FOREIGN KEY(email) REFERENCES users(email) ON DELETE CASCADE
            )
        ''')
        conn.commit()

@app.route("/add_goal", methods=["POST"])
def add_goal():
    try:
        if "email" not in session:
            return jsonify({"status": "error", "message": "Unauthorized"}), 403

        data = request.json
        email = session["email"]  # ✅ Get logged-in user's email
        goal_name = data.get("name")
        target_amount = data.get("target")

        if not goal_name or not target_amount:
            return jsonify({"status": "error", "message": "Goal name and target amount are required"}), 400

        print(f"Adding Goal: {goal_name}, Target: {target_amount}, User: {email}")  # ✅ Debug Log

        with sqlite3.connect(DATABASE) as conn:
            cursor = conn.cursor()
            cursor.execute("INSERT INTO goals (email, name, target_amount) VALUES (?, ?, ?)", 
                           (email, goal_name, target_amount))
            conn.commit()

        print("✅ Goal added successfully!")  # ✅ Debug Log
        return jsonify({"status": "success", "message": "Goal added successfully"}), 201

    except Exception as e:
        print(f"❌ Error in add_goal: {e}")  # ✅ Debug Log
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/update_goal", methods=["POST"])
def update_goal():
    try:
        if "email" not in session:
            return jsonify({"status": "error", "message": "Unauthorized"}), 403

        data = request.json
        email = session["email"]  # ✅ Get logged-in user's email
        goal_name = data.get("name")
        amount = data.get("amount")

        if not goal_name or amount is None:
            return jsonify({"status": "error", "message": "Goal name and amount are required"}), 400

        with sqlite3.connect(DATABASE) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE goals 
                SET achieved_amount = achieved_amount + ? 
                WHERE email = ? AND name = ?
            """, (amount, email, goal_name))
            conn.commit()

        return jsonify({"status": "success", "message": "Goal updated successfully"}), 200

    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

# ✅ Call this function to ensure the table is created at startup
@app.route("/get_goals", methods=["GET"])
def get_goals():
    try:
        if "email" not in session:
            return jsonify({"status": "error", "message": "Unauthorized"}), 403

        email = session["email"]  # ✅ Get logged-in user's email

        with sqlite3.connect(DATABASE) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT name, target_amount, achieved_amount FROM goals WHERE email = ?", (email,))
            goals = cursor.fetchall()

        goal_list = [
            {
                "name": row[0],
                "target": row[1],
                "achieved": row[2],
                "remaining": row[1] - row[2]
            }
            for row in goals
        ]

        return jsonify(goal_list), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500




@app.route("/set_income", methods=["POST"])
def set_income():
    try:
        if "email" not in session:
            return jsonify({"status": "error", "message": "Unauthorized"}), 403

        data = request.get_json()
        email = session["email"]  # ✅ Get the logged-in user's email
        month = data.get("month")
        year = int(data.get("year"))
        income = float(data.get("income", 0))

        if not month or not year or income < 0:
            return jsonify({"status": "error", "message": "Invalid data"}), 400

        with DatabaseManager(DATABASE) as cursor:
            # ✅ Use INSERT OR UPDATE to add the new income to the existing one
            cursor.execute("""
                INSERT INTO budget (email, month, year, income, date_added)
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(email, month, year) 
                DO UPDATE SET income = budget.income + excluded.income, date_added = CURRENT_TIMESTAMP
            """, (email, month, year, income))

        return jsonify({"status": "success", "message": "Income updated successfully!"})
    
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400



@app.route("/delete_income/<month>/<int:year>", methods=["DELETE"])
def delete_income(month, year):
    try:
        with DatabaseManager(DATABASE) as cursor:
            cursor.execute("UPDATE budget SET income = 0 WHERE month = ? AND year = ?", (month, year))
        return jsonify({"status": "success", "message": f"Income for {month} {year} deleted successfully"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400


from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet

@app.route("/download_db_pdf")
def download_db_pdf():
    try:
        if "email" not in session:
            return jsonify({"status": "error", "message": "Unauthorized"}), 403

        email = session["email"]  # ✅ Get logged-in user's email
        print(f"Generating PDF report for user: {email}")  # Debug log

        # Define PDF file path
        pdf_path = f"{email}_database_report.pdf"  # ✅ Unique filename per user

        # Create a PDF document
        doc = SimpleDocTemplate(pdf_path, pagesize=letter)
        elements = []  # Stores elements to be added to the PDF

        styles = getSampleStyleSheet()

        # ✅ Title
        title = Paragraph(f"<b>Monthly Budget & Expenses Report</b><br/><i>User: {email}</i>", styles["Title"])
        elements.append(title)
        elements.append(Spacer(1, 12))

        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()

        # ✅ Fetch Budget Data
        cursor.execute("SELECT month, year, amount, income FROM budget WHERE email = ? ORDER BY year DESC, month DESC", (email,))
        budgets = cursor.fetchall()

        if budgets:
            elements.append(Paragraph("<b>Budget Summary</b>", styles["Heading2"]))
            budget_data = [["Month", "Year", "Budget (RS)", "Income (RS)"]]

            for row in budgets:
                month, year, amount, income = row
                budget_data.append([month, year, f"RS.{amount}", f"RS.{income}"])

            budget_table = Table(budget_data, colWidths=[100, 60, 80, 80, 80])
            budget_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.red),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
                ('GRID', (0, 0), (-1, -1), 1, colors.black)
            ]))
            elements.append(budget_table)
            elements.append(Spacer(1, 12))

        # ✅ Fetch Expenses Data
        cursor.execute("SELECT month, year, amount, description FROM expenses WHERE email = ? ORDER BY year DESC, month DESC", (email,))
        expenses = cursor.fetchall()

        if expenses:
            elements.append(Paragraph("<b>Expenses Summary</b>", styles["Heading2"]))
            expense_data = [["Month", "Year", "Expense (RS)", "Description"]]

            for row in expenses:
                month, year, amount, description = row
                expense_data.append([month, year, f"RS.{amount}", description])

            expense_table = Table(expense_data, colWidths=[100, 60, 80, 200])
            expense_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.red),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
                ('GRID', (0, 0), (-1, -1), 1, colors.black)
            ]))
            elements.append(expense_table)
            elements.append(Spacer(1, 12))

        conn.close()

        # ✅ Generate PDF
        doc.build(elements)

        # ✅ Send the PDF file as a response
        return send_file(pdf_path, as_attachment=True, mimetype="application/pdf")

    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500



@app.route("/get_expense_history/<month>/<int:year>")
def get_expense_history(month, year):
    try:
        if "email" not in session:
            return jsonify({"status": "error", "message": "Unauthorized"}), 403

        email = session["email"]  # ✅ Get logged-in user's email

        with DatabaseManager(DATABASE) as cursor:
            cursor.execute("""
                SELECT id, amount, description, date_added 
                FROM expenses 
                WHERE email = ? AND month = ? AND year = ? 
                ORDER BY date_added DESC""", (email, month, year))
            entries = [dict(row) for row in cursor.fetchall()]
            
        return jsonify({"entries": entries})

    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400
    
@app.route("/predict_expense/<month>")
def predict_expense(month):
    try:
        with DatabaseManager(DATABASE) as cursor:
            # ✅ Ensure we fetch month names dynamically
            months = expected_features  # ✅ Uses same order as training

            if month not in months:
                return jsonify({"status": "error", "message": "Invalid month"}), 400

            # ✅ Fetch past expenses from the database
            cursor.execute("SELECT month, SUM(amount) as total FROM expenses GROUP BY month")
            expenses_data = {row[0]: row[1] for row in cursor.fetchall()}
            print("Fetched Expenses:", expenses_data)

            # ✅ Ensure all months are present in correct order
            expenses = [expenses_data.get(m, 0) for m in months]

            # ✅ Find index of target month
            target_month_index = months.index(month)

            # ✅ Use a variable number of past months (1-11)
            past_expenses = expenses[:target_month_index]

            # ✅ Handle January case
            if target_month_index == 0:
                return jsonify({"status": "error", "message": "Cannot predict for January, not enough data"}), 400

            # ✅ Ensure past_expenses has at least one valid month
            if not any(past_expenses):
                return jsonify({"status": "error", "message": "Not enough past data to predict"}), 400

            # ✅ Fill missing months with the last known value to maintain 12 feature consistency
            last_known_value = past_expenses[-1] if past_expenses else 0
            past_expenses += [last_known_value] * (12 - len(past_expenses))

            # ✅ Convert to DataFrame with correct feature names
            expenses_df = pd.DataFrame([past_expenses], columns=expected_features)

            # ✅ Use the trained `.pkl` model to predict the next month's expense
            predicted_expense = model.predict(expenses_df)[0]

            print(f"Predicted Expense for {month}: RS.{predicted_expense:.2f}")
            return jsonify({
                "status": "success",
                "requested_month": month,
                "predicted_expense": float(predicted_expense),
                "all_expenses": past_expenses
            })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500  # ✅ Changed to 500 for server error




@app.route("/add_expense", methods=["POST"])
def add_expense():
    try:
        if "email" not in session:
            return jsonify({"status": "error", "message": "Unauthorized"}), 403

        data = request.get_json()
        email = session["email"]  # ✅ Use logged-in user email
        month = data.get("month")
        year = int(data.get("year"))
        amount = float(data.get("amount", 0))
        description = data.get("description", "")

        if not month or not year or amount <= 0:
            return jsonify({"status": "error", "message": "Invalid data"}), 400

        with DatabaseManager(DATABASE) as cursor:
            cursor.execute("""
                INSERT INTO expenses (email, month, year, amount, description) 
                VALUES (?, ?, ?, ?, ?)""", (email, month, year, amount, description))
        
        return jsonify({"status": "success", "message": "Expense added successfully"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400

    

@app.route("/delete_expense/<int:expense_id>", methods=["DELETE"])
def delete_expense(expense_id):
    try:
        if "email" not in session:
            return jsonify({"status": "error", "message": "Unauthorized"}), 403

        email = session["email"]  # ✅ Get logged-in user's email

        with DatabaseManager(DATABASE) as cursor:
            cursor.execute("DELETE FROM expenses WHERE id = ? AND email = ?", (expense_id, email))
        
        return jsonify({"status": "success", "message": "Expense deleted successfully"})
    
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400
    


    

@app.route("/set_budget", methods=["POST"])
def set_budget():
    try:
        if "email" not in session:
            return jsonify({"status": "error", "message": "Unauthorized"}), 403

        data = request.get_json()
        email = session["email"]  # ✅ Get the logged-in user's email
        month = data.get("month")
        year = int(data.get("year"))
        amount = float(data.get("amount", 0))

        if not month or not year or amount <= 0:
            return jsonify({"status": "error", "message": "Invalid data"}), 400

        with DatabaseManager(DATABASE) as cursor:
            cursor.execute("""
                INSERT INTO budget (email, month, year, amount, date_added)
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(email, month, year) 
                DO UPDATE SET amount = excluded.amount, date_added = CURRENT_TIMESTAMP
            """, (email, month, year, amount))

        return jsonify({"status": "success", "message": "Budget updated successfully"})
    
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400



@app.route("/delete_budget/<month>/<int:year>", methods=["DELETE"])
def delete_budget(month, year):
    try:
        if "email" not in session:
            return jsonify({"status": "error", "message": "Unauthorized"}), 403

        email = session["email"]  # ✅ Get logged-in user's email

        with DatabaseManager(DATABASE) as cursor:
            # ✅ Ensure only the user's budget is deleted
            cursor.execute("DELETE FROM budget WHERE email = ? AND month = ? AND year = ?", (email, month, year))
        
        return jsonify({"status": "success", "message": f"Budget for {month} {year} deleted successfully"})
    
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400
    

@app.route("/get_chart_data")
def get_chart_data():
    try:
        if "email" not in session:
            return jsonify({"status": "error", "message": "Unauthorized"}), 403

        email = session["email"]
        with DatabaseManager(DATABASE) as cursor:
            current_year = datetime.now().year

            months_list = [
                "January", "February", "March", "April", "May", "June",
                "July", "August", "September", "October", "November", "December"
            ]

            budgets = []
            expenses = []
            incomes = []

            for month in months_list:
                # ✅ Fetch expenses
                cursor.execute("""
                    SELECT COALESCE(SUM(amount), 0) as total 
                    FROM expenses 
                    WHERE month = ? AND year = ? AND email = ?
                """, (month, current_year, email))
                expense_result = cursor.fetchone()
                total_expense = float(expense_result["total"]) if expense_result and expense_result["total"] else 0

                # ✅ Fetch budget
                cursor.execute("""
                    SELECT COALESCE(amount, 0) as total 
                    FROM budget 
                    WHERE month = ? AND year = ? AND email = ?
                """, (month, current_year, email))
                budget_result = cursor.fetchone()
                total_budget = float(budget_result["total"]) if budget_result and budget_result["total"] else 0

                # ✅ Fetch income
                cursor.execute("""
                    SELECT COALESCE(SUM(income), 0) as total_income
                    FROM budget
                    WHERE month = ? AND year = ? AND email = ?
                """, (month, current_year, email))
                income_result = cursor.fetchone()
                total_income = float(income_result["total_income"]) if income_result and income_result["total_income"] else 0

                budgets.append(total_budget)
                expenses.append(total_expense)
                incomes.append(total_income)

        return jsonify({
            "months": months_list,
            "budgets": budgets,
            "expenses": expenses,
            "income": incomes
        })

    except Exception as e:
        print(f"❌ Error in get_chart_data: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500



if __name__ == "__main__":
    create_tables()
    create_goals_table()
    app.run(debug=True)