import sqlite3

DB_PATH = r"E:\ExpenseTracker\expenses.db"

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

print("Checking and upgrading database table structures...")

# 1. Safely inject monthly_budget column if missing
try:
    cursor.execute("ALTER TABLE users ADD COLUMN monthly_budget REAL DEFAULT 0.0")
    print("✅ Successfully added missing column: monthly_budget")
except sqlite3.OperationalError:
    print("ℹ️ Column already exists: monthly_budget")

# 2. Safely inject budget_threshold column if missing
try:
    cursor.execute("ALTER TABLE users ADD COLUMN budget_threshold INTEGER DEFAULT 80")
    print("✅ Successfully added missing column: budget_threshold")
except sqlite3.OperationalError:
    print("ℹ️ Column already exists: budget_threshold")

# 3. Safely inject currency column if missing
try:
    cursor.execute("ALTER TABLE users ADD COLUMN currency TEXT DEFAULT '₹'")
    print("✅ Successfully added missing column: currency")
except sqlite3.OperationalError:
    print("ℹ️ Column already exists: currency")

conn.commit()
conn.close()
print("\n🎉 Database structure update complete! Restart app.py now.")