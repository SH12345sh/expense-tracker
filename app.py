from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
import os
import calendar
from datetime import datetime, date

app = Flask(__name__)
basedir = os.path.abspath(os.path.dirname(__file__))
DB_PATH = (
    os.path.join("/data", "expenses.db")
    if os.path.isdir("/data")
    else os.path.join(os.path.dirname(os.path.abspath(__file__)), "expenses.db")
)
app.secret_key = 'your_super_secret_session_passcode_here'

def validate_transaction_date(value):
    try:
        transaction_date = date.fromisoformat(value)
    except (ValueError, TypeError):
        return False

    return transaction_date <= date.today()

def init_db():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    cursor = conn.cursor()

    # 1. Users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    ''')

    # 2. Expenses table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            amount REAL NOT NULL,
            category TEXT NOT NULL,
            date TEXT NOT NULL,
            user_id INTEGER,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    ''')

    # 🌟 FIX: Add the missing Income table!
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS income (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            amount REAL NOT NULL,
            source TEXT NOT NULL,
            date TEXT NOT NULL,
            user_id INTEGER,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    ''')
    conn.commit()
    conn.close()

with app.app_context():
    init_db()

# --- 1. HOME / LANDING PAGE ---
@app.route('/')
def home():
    if 'user_id' in session:
        return redirect(url_for('dashboard')) # Redirect straight to app if already logged in
    return render_template('home.html')

# --- 2. SIGN UP ROUTE ---
@app.route('/signup', methods=['GET', 'POST'])
def signup():
    # If a real user is already active, don't let them sign up again
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
        
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        
        if not username or not password:
            return "Username and Password cannot be empty!", 400
            
        conn = sqlite3.connect(DB_PATH, timeout=10)
        cursor = conn.cursor()
        
        try:
            # STEP 1: Explicitly check if the username already exists
            cursor.execute("SELECT id FROM users WHERE username = ?", (username,))
            existing_user = cursor.fetchone()
            
            if existing_user:
                return "Username already exists! Try another one.", 400
                
            # STEP 2: Hash password and insert user
            # STEP 2: Hash password
            hashed_password = generate_password_hash(password)


# Insert user
            cursor.execute(
                "INSERT INTO users (username, password) VALUES (?, ?)",
                (username, hashed_password)
            )
            conn.commit()

            # Fetch the new user
            cursor.execute(
                "SELECT id, username, currency FROM users WHERE username = ?",
            (username,)
            )
            new_user = cursor.fetchone()
            
            if not new_user:
                return "Unable to create account. Please try again.", 500

            # 🌟 STEP 4: Clear any old ghost sessions and establish a fresh connection!
            session.clear()
            session['user_id'] = new_user[0]
            session['username'] = new_user[1]
            session['currency'] = new_user[2] if new_user[2] else '₹'
            
            # Redirect straight to the dashboard—completely logged in!
            return redirect(url_for('dashboard'))
            
        except sqlite3.IntegrityError:
            return "Username already exists! Try another one.", 400
            
        finally:
            conn.close()
            
    return render_template('signup.html')
    
# --- 3. SIGN IN / LOGIN ROUTE ---

@app.route('/login', methods=['GET', 'POST'])
def login():

    if 'user_id' in session:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':

        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()

        if not username or not password:
            return "Username and Password are required!", 400

        conn = sqlite3.connect(DB_PATH, timeout=10)
        cursor = conn.cursor()

        try:
            cursor.execute(
                "SELECT id, username, password, currency FROM users WHERE username=?",
                (username,)
            )

            user = cursor.fetchone()

        finally:
            conn.close()

        if user and check_password_hash(user[2], password):

            session.clear()

            session['user_id'] = user[0]
            session['username'] = user[1]
            session['currency'] = user[3] if user[3] else '₹'

            return redirect(url_for('dashboard'))

        else:
            return "Invalid Username or Password!", 401

    return render_template('login.html')

# --- 4. LOGOUT ROUTE ---
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login')) # Redirect straight back to sign-in screen
@app.route('/dashboard')
def dashboard():
    # 1. GATEKEEPER: If user is not logged in, boot them to the login screen
    if 'user_id' not in session:
        return redirect(url_for('login'))
    # Get the current logged-in user's ID from the active session
    current_user_id = session['user_id']
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # 2. Filter expenses count for just THIS user
    cursor.execute("SELECT * FROM expenses WHERE user_id = ?", (current_user_id,))
    expenses = cursor.fetchall()
    transaction_count = len(expenses)

    # 3. Filter total expense sum for just THIS user
    cursor.execute("SELECT SUM(CAST(amount AS INTEGER)) FROM expenses WHERE user_id = ?", (current_user_id,))
    total = cursor.fetchone()[0]                     
    if total is None:
        total = 0

    # 4. Filter total income sum for just THIS user
    cursor.execute("SELECT SUM(CAST(amount AS INTEGER)) FROM income WHERE user_id = ?", (current_user_id,))
    total_income = cursor.fetchone()[0]
    if total_income is None:
        total_income = 0
    balance = total_income - total

    # 5. Filter the 5 most recent expenses for just THIS user
    cursor.execute("""
        SELECT amount, category, date
        FROM expenses
        WHERE user_id = ?
        ORDER BY id DESC
        LIMIT 5
    """, (current_user_id,))
    recent_expenses = cursor.fetchall()

    # 6. Filter highest expense logic for just THIS user
    cursor.execute(
        "SELECT MAX(CAST(amount AS INTEGER)) FROM expenses WHERE user_id = ?",
        (current_user_id,)
    )
    highest_expense = cursor.fetchone()[0]
    if highest_expense is None:
        highest_expense = 0
    conn.close()
    return render_template(
        'index.html',
        total=total,
        total_income=total_income,
        balance=balance,
        transaction_count=transaction_count,
        recent_expenses=recent_expenses,
        highest_expense=highest_expense
    )

# --- 2. ADD EXPENSE ROUTE ---
@app.route('/add', methods=['GET', 'POST'])
def add_expense():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    today = date.today().isoformat()

    if request.method == 'POST':
        amount = request.form.get('amount', '').strip()
        category = request.form.get('category', '').strip()
        transaction_date = request.form.get('date', '').strip()

        if not validate_transaction_date(transaction_date):
            return "Invalid date. Please select today or an earlier date.", 400

        try:
            amount = float(amount)
            if amount <= 0:
                return "Amount must be greater than zero.", 400
        except ValueError:
            return "Please enter a valid amount.", 400

        if not category:
            return "Category is required.", 400

        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        cursor.execute(
            "INSERT INTO expenses (user_id, amount, category, date) VALUES (?, ?, ?, ?)",
            (session['user_id'], amount, category, transaction_date)
        )

        conn.commit()
        conn.close()

        return redirect(url_for('dashboard'))

    return render_template('add_expense.html', today=today)

# --- 3. INCOME ENTRY ROUTE ---
@app.route('/income', methods=['GET', 'POST'])
def income():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    today = date.today().isoformat()

    if request.method == 'POST':
        amount = request.form.get('amount', '').strip()
        source = request.form.get('source', '').strip()
        transaction_date = request.form.get('date', '').strip()

        if not validate_transaction_date(transaction_date):
            return "Invalid date. Please select today or an earlier date.", 400

        try:
            amount = float(amount)
            if amount <= 0:
                return "Amount must be greater than zero.", 400
        except ValueError:
            return "Please enter a valid amount.", 400

        if not source:
            return "Income source is required.", 400

        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        cursor.execute(
            "INSERT INTO income (user_id, amount, source, date) VALUES (?, ?, ?, ?)",
            (session['user_id'], amount, source, transaction_date)
        )

        conn.commit()
        conn.close()

        return redirect(url_for('dashboard'))

    return render_template('income.html', today=today)


@app.route("/history")
def history():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    current_user_id = session['user_id']

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    search_inc = request.args.get("search_income", "")
    search_exp = request.args.get("search_expense", "")

    # Only this user's income records
    cursor.execute("""
        SELECT * FROM income
        WHERE user_id = ? AND source LIKE ?
        ORDER BY date DESC, id DESC
    """, (current_user_id, "%" + search_inc + "%"))

    incomes = cursor.fetchall()

    # Only this user's expense records
    cursor.execute("""
        SELECT * FROM expenses
        WHERE user_id = ? AND category LIKE ?
        ORDER BY date DESC, id DESC
    """, (current_user_id, "%" + search_exp + "%"))

    expenses = cursor.fetchall()

    conn.close()

    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({
            "incomes": incomes,
            "expenses": expenses
        })

    return render_template(
        "history.html",
        incomes=incomes,
        expenses=expenses
    )

   

@app.route('/delete/<int:id>')
def delete(id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    current_user_id = session['user_id']

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        DELETE FROM expenses
        WHERE id = ? AND user_id = ?
    """, (id, current_user_id))

    conn.commit()
    conn.close()

    return redirect(url_for('history'))

# REPORTS HOME PAGE
@app.route('/reports')
def reports():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    return render_template('reports.html')


# MONTHLY REPORT
@app.route('/monthly-report')
def monthly_report():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user_id = session['user_id']

    selected_month = request.args.get(
        'month',
        datetime.now().strftime('%Y-%m')
    )

    # Validate month format
    try:
        datetime.strptime(selected_month, '%Y-%m')
    except ValueError:
        selected_month = datetime.now().strftime('%Y-%m')

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT COALESCE(SUM(CAST(amount AS REAL)), 0)
        FROM income
        WHERE user_id = ? AND strftime('%Y-%m', date) = ?
    """, (user_id, selected_month))
    total_income = cursor.fetchone()[0]

    cursor.execute("""
        SELECT COALESCE(SUM(CAST(amount AS REAL)), 0)
        FROM expenses
        WHERE user_id = ? AND strftime('%Y-%m', date) = ?
    """, (user_id, selected_month))
    total_expense = cursor.fetchone()[0]

    cursor.execute("""
        SELECT category, amount, date
        FROM expenses
        WHERE user_id = ? AND strftime('%Y-%m', date) = ?
        ORDER BY CAST(amount AS REAL) DESC
        LIMIT 1
    """, (user_id, selected_month))
    highest_expense = cursor.fetchone()

    cursor.execute("""
        SELECT COUNT(*) FROM expenses
        WHERE user_id = ? AND strftime('%Y-%m', date) = ?
    """, (user_id, selected_month))
    expense_count = cursor.fetchone()[0]

    cursor.execute("""
        SELECT COUNT(*) FROM income
        WHERE user_id = ? AND strftime('%Y-%m', date) = ?
    """, (user_id, selected_month))
    income_count = cursor.fetchone()[0]

    conn.close()

    balance = total_income - total_expense
    savings_percentage = (
        round((balance / total_income) * 100, 2)
        if total_income > 0 else 0
    )

    return render_template(
        'monthly_report.html',
        selected_month=selected_month,
        total_income=total_income,
        total_expense=total_expense,
        balance=balance,
        savings_percentage=savings_percentage,
        highest_expense=highest_expense,
        transaction_count=expense_count + income_count
    )


# YEARLY REPORT
@app.route('/yearly-report')
def yearly_report():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user_id = session['user_id']

    current_year = date.today().year

    try:
        selected_year = int(request.args.get(
            'year', current_year
        ))

        if not 1900 <= selected_year <= current_year:
            raise ValueError

    except (ValueError, TypeError):
        selected_year = current_year

    year_text = str(selected_year)

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT COALESCE(SUM(CAST(amount AS REAL)), 0)
        FROM income
        WHERE user_id = ? AND strftime('%Y', date) = ?
    """, (user_id, year_text))
    total_income = cursor.fetchone()[0]

    cursor.execute("""
        SELECT COALESCE(SUM(CAST(amount AS REAL)), 0)
        FROM expenses
        WHERE user_id = ? AND strftime('%Y', date) = ?
    """, (user_id, year_text))
    total_expense = cursor.fetchone()[0]

    cursor.execute("""
        SELECT strftime('%m', date),
               COALESCE(SUM(CAST(amount AS REAL)), 0)
        FROM income
        WHERE user_id = ? AND strftime('%Y', date) = ?
        GROUP BY strftime('%m', date)
    """, (user_id, year_text))
    income_by_month = dict(cursor.fetchall())

    cursor.execute("""
        SELECT strftime('%m', date),
               COALESCE(SUM(CAST(amount AS REAL)), 0)
        FROM expenses
        WHERE user_id = ? AND strftime('%Y', date) = ?
        GROUP BY strftime('%m', date)
    """, (user_id, year_text))
    expense_by_month = dict(cursor.fetchall())

    conn.close()

    monthly_data = []

    for month_number in range(1, 13):
        month_key = f'{month_number:02d}'
        month_income = income_by_month.get(month_key, 0) or 0
        month_expense = expense_by_month.get(month_key, 0) or 0

        monthly_data.append({
            'name': calendar.month_name[month_number],
            'income': month_income,
            'expense': month_expense,
            'balance': month_income - month_expense
        })

    balance = total_income - total_expense
    savings_percentage = (
        round((balance / total_income) * 100, 2)
        if total_income > 0 else 0
    )

    spending_months = [
        month for month in monthly_data
        if month['expense'] > 0
    ]

    highest_spending_month = (
        max(spending_months, key=lambda item: item['expense'])
        if spending_months else None
    )

    return render_template(
        'yearly_report.html',
        selected_year=selected_year,
        current_year=current_year,
        total_income=total_income,
        total_expense=total_expense,
        balance=balance,
        savings_percentage=savings_percentage,
        monthly_data=monthly_data,
        highest_spending_month=highest_spending_month
    )


# OVERALL REPORT
@app.route('/overall-report')
def overall_report():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user_id = session['user_id']

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT COALESCE(SUM(CAST(amount AS REAL)), 0),
               COUNT(*)
        FROM income
        WHERE user_id = ?
    """, (user_id,))
    total_income, income_count = cursor.fetchone()

    cursor.execute("""
        SELECT COALESCE(SUM(CAST(amount AS REAL)), 0),
               COUNT(*)
        FROM expenses
        WHERE user_id = ?
    """, (user_id,))
    total_expense, expense_count = cursor.fetchone()

    conn.close()

    balance = total_income - total_expense

    savings_percentage = (
        round((balance / total_income) * 100, 2)
        if total_income > 0 else 0
    )

    return render_template(
        'overall_report.html',
        total_income=total_income,
        total_expense=total_expense,
        balance=balance,
        savings_percentage=savings_percentage,
        transaction_count=income_count + expense_count
    )



@app.route('/edit/<int:id>', methods=['GET', 'POST'])
def edit_expense(id):
    # Security Gate: If not logged in, redirect to login screen
    if 'user_id' not in session:
        return redirect(url_for('login'))
    current_user_id = session['user_id']
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    today = date.today().isoformat()

    if request.method == 'POST':
        amount = request.form.get('amount', '').strip()
        category = request.form.get('category', '').strip()
        transaction_date = request.form.get('date', '').strip()

        if not validate_transaction_date(transaction_date):
            conn.close()
            return "Invalid date. Please select today or an earlier date.", 400

        try:
            amount = float(amount)
            if amount <= 0:
                conn.close()
                return "Amount must be greater than zero.", 400
        except ValueError:
            conn.close()
            return "Please enter a valid amount.", 400

        if not category:
            conn.close()
            return "Category is required.", 400

        cursor.execute("""
            UPDATE expenses
            SET amount=?, category=?, date=?
            WHERE id=? AND user_id=?
        """, (amount, category, transaction_date, id, current_user_id))

        conn.commit()
        conn.close()

        return redirect('/history')
    # Secure Select: Fetch data only if it belongs to this logged-in user
    cursor.execute(
        "SELECT * FROM expenses WHERE id=? AND user_id=?",
        (id, current_user_id)
    )
    expense = cursor.fetchone()
    conn.close()

    # Fallback if someone manually guesses an unauthorized ID in the URL
    if expense is None:
        return "Record not found or unauthorized!", 404
    return render_template(
        'edit_expense.html',
        expense=expense,
        today=today
    )


@app.route('/delete_income/<int:id>')
def delete_income(id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    current_user_id = session['user_id']

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        DELETE FROM income
        WHERE id = ? AND user_id = ?
    """, (id, current_user_id))

    conn.commit()
    conn.close()

    return redirect(url_for('history'))


@app.route('/edit_income/<int:id>', methods=['GET', 'POST'])
def edit_income(id):
    # Security Gate: If not logged in, redirect to login screen
    if 'user_id' not in session:
        return redirect(url_for('login'))
    current_user_id = session['user_id']
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    today = date.today().isoformat()

    if request.method == 'POST':
        amount = request.form.get('amount', '').strip()
        source = request.form.get('source', '').strip()
        transaction_date = request.form.get('date', '').strip()

        if not validate_transaction_date(transaction_date):
            conn.close()
            return "Invalid date. Please select today or an earlier date.", 400

        try:
            amount = float(amount)
            if amount <= 0:
                conn.close()
                return "Amount must be greater than zero.", 400
        except ValueError:
            conn.close()
            return "Please enter a valid amount.", 400

        if not source:
            conn.close()
            return "Income source is required.", 400

        cursor.execute("""
            UPDATE income
            SET amount=?, source=?, date=?
            WHERE id=? AND user_id=?
        """, (amount, source, transaction_date, id, current_user_id))

        conn.commit()
        conn.close()

        return redirect('/history')

    # Explicit Selection: Forces index array matching for [0: id, 1: amount, 2: source, 3: date]
    cursor.execute(
        "SELECT id, amount, source, date FROM income WHERE id=? AND user_id=?",
        (id, current_user_id)
    )
    income = cursor.fetchone()
    conn.close()

    # Fallback if someone manually guesses an unauthorized ID in the URL
    if income is None:
        return "Record not found or unauthorized!", 404
    return render_template(
        'edit_income.html',
        income=income,
        today=today
    )

@app.route('/settings', methods=['GET', 'POST'])
def settings():
    if 'user_id' not in session:
        return redirect('/login')
    user_id = session['user_id']
    db_path = os.path.join('/data', 'expenses.db') if os.path.isdir('/data') else 'expenses.db'
    conn = sqlite3.connect(DB_PATH, timeout=10)
    cursor = conn.cursor()

    # Safely verify that our columns exist in the database (migration check)
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN budget_threshold INTEGER DEFAULT 80")
        cursor.execute("ALTER TABLE users ADD COLUMN currency TEXT DEFAULT '₹'")
        conn.commit()
    except sqlite3.OperationalError:
        pass # Columns already exist
    if request.method == 'POST':
        action = request.form.get('action')

        # Action 1: Update financial constraints
        if action == 'update_finance':
            monthly_budget = request.form.get('monthly_budget', 0.0)
            threshold = request.form.get('budget_threshold', 80)
            currency = request.form.get('currency', '₹')
            cursor.execute("""
                UPDATE users
                SET monthly_budget = ?, budget_threshold = ?, currency = ?
                WHERE id = ?
            """, (monthly_budget, threshold, currency, user_id))
            conn.commit()

            # Save currency choice into session so other pages can use it instantly
            session['currency'] = currency
            flash("Financial rules and configurations updated successfully!", "success")

        # Action 2: Reset transaction ledger data only
        elif action == 'clear_history':
            cursor.execute("DELETE FROM expenses WHERE user_id = ?", (user_id,))
            cursor.execute("DELETE FROM income WHERE user_id = ?", (user_id,))
            conn.commit()
            flash("All expense and income records have been completely cleared!", "success")
        conn.close()
        return redirect('/settings')

    # GET Request: Fetch live user profile configurations
    cursor.execute("SELECT username, monthly_budget, budget_threshold, currency FROM users WHERE id = ?", (user_id,))
    user_data = cursor.fetchone()
    conn.close()
    return render_template('settings.html', user_data=user_data)

# Supplementary Log tracking layout route matching action option item 3
@app.route('/settings/activity')
def security_activity():
    if 'user_id' not in session:
        return redirect('/login')
    # Simple mockup routing page displaying isolated active instance access points
    return "<body style='font-family:sans-serif; padding:40px; background:#f1f5f9;'><div style='background:white; padding:30px; border-radius:8px; max-width:500px; margin:auto;'><h2>Login Activity Logs</h2><hr><p>🟢 Session Active now - Current Web Browser Instance Node</p><p style='color:#64748b;'>Last login authentication checklist verified successfully today.</p><br><a href='/settings' style='color:#3b82f6;'>&larr; Back to Settings</a></div></body>"

# This forces Render/Gunicorn to only use 1 worker process automatically
os.environ['WEB_CONCURRENCY'] = '1'

if __name__ == '__main__':
    # Run the database creator first!
    init_db()
    # Then start your app
    app.run(debug=True) 