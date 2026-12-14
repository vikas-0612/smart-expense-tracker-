"""
database.py
-----------
Database layer for the Smart Expense Tracker.

Every SQLite query for users, transactions and budgets lives in this
module. The Flask application (app.py) calls these small functions
instead of writing raw SQL everywhere. This keeps the code easy to
read and makes sure every query is parameterized (safe from SQL
injection).
"""

import os
import sqlite3
from datetime import datetime

from werkzeug.security import check_password_hash, generate_password_hash

# ---------------------------------------------------------------------------
# Path + connection helpers
# ---------------------------------------------------------------------------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_DIR = os.path.join(BASE_DIR, "database")
DB_PATH = os.path.join(DB_DIR, "expense_tracker.db")

# The category keys used everywhere. "Overall" is a special budget that
# limits total monthly spending.
OVERALL_BUDGET_KEY = "Overall"

EXPENSE_CATEGORIES = [
    "Food",
    "Transport",
    "Shopping",
    "Bills",
    "Entertainment",
    "Health",
    "Education",
    "Other",
]

INCOME_CATEGORIES = [
    "Salary",
    "Freelance",
    "Business",
    "Investments",
    "Gifts",
    "Other Income",
]

ALL_CATEGORIES = sorted(set(EXPENSE_CATEGORIES + INCOME_CATEGORIES))


def get_db():
    """Open a connection to the SQLite database file."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create the database folder and all tables (runs automatically on start)."""
    os.makedirs(DB_DIR, exist_ok=True)
    conn = get_db()
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                name          TEXT    NOT NULL,
                email         TEXT    NOT NULL UNIQUE,
                password_hash TEXT    NOT NULL,
                created_at    TEXT    NOT NULL
            );

            CREATE TABLE IF NOT EXISTS transactions (
                id               INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id          INTEGER NOT NULL,
                transaction_type TEXT    NOT NULL,   -- 'income' or 'expense'
                amount           REAL    NOT NULL,
                category         TEXT    NOT NULL,
                description      TEXT,
                transaction_date TEXT    NOT NULL,   -- stored as YYYY-MM-DD
                created_at       TEXT    NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_transactions_user
                ON transactions (user_id, transaction_date);

            CREATE TABLE IF NOT EXISTS budgets (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id    INTEGER NOT NULL,
                category   TEXT    NOT NULL,
                amount     REAL    NOT NULL,
                month      TEXT    NOT NULL,         -- stored as YYYY-MM
                created_at TEXT    NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
                UNIQUE (user_id, category, month)
            );
            """
        )
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

def create_user(name, email, password):
    """Insert a new user. Returns the new user id."""
    conn = get_db()
    try:
        cur = conn.execute(
            "INSERT INTO users (name, email, password_hash, created_at) "
            "VALUES (?, ?, ?, ?)",
            (
                name.strip(),
                email.strip().lower(),
                generate_password_hash(password),
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def get_user_by_email(email):
    """Fetch a single user by e-mail address (or None if not found)."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT * FROM users WHERE email = ?", (email.strip().lower(),)
        ).fetchone()
    finally:
        conn.close()


def get_user_by_id(user_id):
    """Fetch a single user by primary key (or None if not found)."""
    conn = get_db()
    try:
        return conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    finally:
        conn.close()


def verify_password(user, password):
    """Compare a plain-text password with the stored hash."""
    return check_password_hash(user["password_hash"], password)


def update_user_name(user_id, name):
    """Update the display name of a user."""
    conn = get_db()
    try:
        conn.execute("UPDATE users SET name = ? WHERE id = ?", (name.strip(), user_id))
        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Transactions
# ---------------------------------------------------------------------------

def add_transaction(user_id, ttype, amount, category, description, date_str):
    """Insert a new transaction and return its id."""
    conn = get_db()
    try:
        cur = conn.execute(
            "INSERT INTO transactions "
            "(user_id, transaction_type, amount, category, description, transaction_date, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                user_id,
                ttype,
                amount,
                category,
                description,
                date_str,
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def update_transaction(transaction_id, ttype, amount, category, description, date_str):
    """Update the editable fields of an existing transaction."""
    conn = get_db()
    try:
        conn.execute(
            "UPDATE transactions SET transaction_type = ?, amount = ?, category = ?, "
            "description = ?, transaction_date = ? WHERE id = ?",
            (ttype, amount, category, description, date_str, transaction_id),
        )
        conn.commit()
    finally:
        conn.close()


def delete_transaction(transaction_id):
    """Remove a transaction from the database."""
    conn = get_db()
    try:
        conn.execute("DELETE FROM transactions WHERE id = ?", (transaction_id,))
        conn.commit()
    finally:
        conn.close()


def get_transaction_by_id(transaction_id):
    """Fetch one transaction (used to verify ownership before edit/delete)."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT * FROM transactions WHERE id = ?", (transaction_id,)
        ).fetchone()
    finally:
        conn.close()


def get_user_transactions(user_id, search=None, ttype=None, category=None,
                          month=None, limit=None):
    """
    List a user's transactions sorted newest first, with optional
    search / type / category / month filters.
    """
    query = "SELECT * FROM transactions WHERE user_id = ?"
    params = [user_id]

    if search:
        pattern = f"%{search.strip().lower()}%"
        query += " AND (LOWER(description) LIKE ? OR LOWER(category) LIKE ?)"
        params += [pattern, pattern]

    if ttype in ("income", "expense"):
        query += " AND transaction_type = ?"
        params.append(ttype)

    if category:
        query += " AND category = ?"
        params.append(category)

    if month and len(month) == 7:
        query += " AND substr(transaction_date, 1, 7) = ?"
        params.append(month)

    query += " ORDER BY transaction_date DESC, id DESC"

    if limit:
        query += " LIMIT ?"
        params.append(limit)

    conn = get_db()
    try:
        return conn.execute(query, params).fetchall()
    finally:
        conn.close()


def count_transactions(user_id, month=None, ttype=None):
    """Count how many transactions a user has (optional month/type filters)."""
    query = "SELECT COUNT(*) AS n FROM transactions WHERE user_id = ?"
    params = [user_id]
    if month and len(month) == 7:
        query += " AND substr(transaction_date, 1, 7) = ?"
        params.append(month)
    if ttype in ("income", "expense"):
        query += " AND transaction_type = ?"
        params.append(ttype)
    conn = get_db()
    try:
        return conn.execute(query, params).fetchone()["n"]
    finally:
        conn.close()


def get_totals(user_id, month=None):
    """
    Return { 'income': float, 'expense': float } for a user.
    Pass a 'YYYY-MM' month to scope it to one month only.
    """
    query = (
        "SELECT transaction_type, COALESCE(SUM(amount), 0) AS total "
        "FROM transactions WHERE user_id = ?"
    )
    params = [user_id]
    if month and len(month) == 7:
        query += " AND substr(transaction_date, 1, 7) = ?"
        params.append(month)
    query += " GROUP BY transaction_type"

    conn = get_db()
    try:
        rows = conn.execute(query, params).fetchall()
    finally:
        conn.close()

    totals = {"income": 0.0, "expense": 0.0}
    for row in rows:
        totals[row["transaction_type"]] = round(row["total"], 2)
    return totals


def get_category_spending(user_id, month=None):
    """
    Return expense totals grouped by category, biggest first.
    Each row: { category, total }.
    """
    query = (
        "SELECT category, COALESCE(SUM(amount), 0) AS total "
        "FROM transactions WHERE user_id = ? AND transaction_type = 'expense'"
    )
    params = [user_id]
    if month and len(month) == 7:
        query += " AND substr(transaction_date, 1, 7) = ?"
        params.append(month)
    query += " GROUP BY category ORDER BY total DESC"

    conn = get_db()
    try:
        return conn.execute(query, params).fetchall()
    finally:
        conn.close()


def get_monthly_trend(user_id, months=6):
    """
    Return income + expense totals for the last `months` months.
    Result is a list of dicts ordered oldest -> newest:
      [ { 'month': 'YYYY-MM', 'income': x, 'expense': y }, ... ]
    """
    wanted = get_last_months(months)

    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT substr(transaction_date, 1, 7) AS month, transaction_type, "
            "COALESCE(SUM(amount), 0) AS total "
            "FROM transactions WHERE user_id = ? "
            "GROUP BY month, transaction_type",
            (user_id,),
        ).fetchall()
    finally:
        conn.close()

    lookup = {}
    for row in rows:
        lookup.setdefault(row["month"], {"income": 0.0, "expense": 0.0})[
            row["transaction_type"]
        ] = round(row["total"], 2)

    return [{"month": m, **lookup.get(m, {"income": 0.0, "expense": 0.0})} for m in wanted]


# ---------------------------------------------------------------------------
# Budgets
# ---------------------------------------------------------------------------

def set_budget(user_id, month, category, amount):
    """
    Save (or update) a budget for one category and month.
    A zero or negative amount deletes the budget instead.
    """
    if amount <= 0:
        delete_budget(user_id, month, category)
        return

    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO budgets (user_id, category, amount, month, created_at) "
            "VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(user_id, category, month) DO UPDATE SET amount = excluded.amount",
            (
                user_id,
                category,
                round(amount, 2),
                month,
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )
        conn.commit()
    finally:
        conn.close()


def delete_budget(user_id, month, category):
    conn = get_db()
    try:
        conn.execute(
            "DELETE FROM budgets WHERE user_id = ? AND month = ? AND category = ?",
            (user_id, month, category),
        )
        conn.commit()
    finally:
        conn.close()


def get_budget(user_id, month, category):
    """Fetch a single budget row (or None)."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT * FROM budgets WHERE user_id = ? AND month = ? AND category = ?",
            (user_id, month, category),
        ).fetchone()
    finally:
        conn.close()


def get_all_budgets(user_id, month):
    """Fetch every budget row a user set for a specific month."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT * FROM budgets WHERE user_id = ? AND month = ? ORDER BY category",
            (user_id, month),
        ).fetchall()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Tiny date helpers
# ---------------------------------------------------------------------------

def get_last_months(months=6):
    """Return the last `months` months as 'YYYY-MM' strings, oldest first."""
    now = datetime.now()
    result = []
    year, month = now.year, now.month
    for _ in range(months):
        result.append(f"{year:04d}-{month:02d}")
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    return list(reversed(result))


def previous_month(month):
    """Given 'YYYY-MM', return the previous 'YYYY-MM'."""
    year, month_num = int(month[:4]), int(month[5:7])
    month_num -= 1
    if month_num == 0:
        month_num = 12
        year -= 1
    return f"{year:04d}-{month_num:02d}"