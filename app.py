"""
app.py
------
Main Flask application for the Smart Expense Tracker.

Routes included:
  - Authentication   : register / login / logout
  - Dashboard        : summary cards, charts, budgets, recent activity
  - Transactions     : list, search, filter, add, edit, delete
  - Budgets          : monthly overall + per-category budgets
  - Analytics        : month-by-month deep dive
  - Profile          : update name
  - Theme            : light / dark toggle (stored in the session)
"""

import os
import calendar
import re
from datetime import date, datetime

from flask import (
    Flask,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from functools import wraps

import database as db

app = Flask(__name__)
app.config["SECRET_KEY"] = "smart-expense-tracker-secret-change-me-in-production"

# Automatically create the SQLite database + tables on first run.
db.init_db()

# Colours used for categories in charts (kept consistent app-wide).
CATEGORY_COLORS = {
    "Food": "#f97316",
    "Transport": "#3b82f6",
    "Shopping": "#a855f7",
    "Bills": "#ef4444",
    "Entertainment": "#14b8a6",
    "Health": "#ec4899",
    "Education": "#eab308",
    "Other": "#94a3b8",
    "Salary": "#22c55e",
    "Freelance": "#06b6d4",
    "Business": "#6366f1",
    "Investments": "#10b981",
    "Gifts": "#f43f5e",
    "Other Income": "#94a3b8",
}

# ---------------------------------------------------------------------------
# Template helpers (filters + shared context)
# ---------------------------------------------------------------------------

def indian_format(value):
    """Format a number using Indian digit grouping, e.g. 125000 -> 1,25,000."""
    value = round(float(value), 2)
    sign = "-" if value < 0 else ""
    value = abs(value)
    s = f"{value:.2f}"
    num, dec = s.split(".")
    if len(num) <= 3:
        return f"{sign}{num}.{dec}"
    last3 = num[-3:]
    rest = num[:-3]
    groups = []
    while len(rest) > 2:
        groups.insert(0, rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.insert(0, rest)
    return f"{sign}{','.join(groups)},{last3}.{dec}"


def format_rupees(value):
    """Python-side currency formatting: 45250 -> ₹45,250.00"""
    return "₹" + indian_format(value)


def month_label(month):
    """Python-side month label: '2026-09' -> 'September 2026'."""
    try:
        year, m = int(month[:4]), int(month[5:7])
        return f"{calendar.month_name[m]} {year}"
    except (ValueError, IndexError):
        return month


@app.template_filter("rupees")
def rupees_filter(value):
    """Filter used in templates: {{ 45250 | rupees }} -> ₹45,250.00"""
    return format_rupees(value)


@app.template_filter("month_name")
def month_name_filter(value):
    """Filter used in templates: '2026-09' -> 'September 2026'"""
    try:
        year, month = int(value[:4]), int(value[5:7])
        return f"{calendar.month_name[month]} {year}"
    except (ValueError, IndexError):
        return value


@app.context_processor
def inject_globals():
    """Make shared values available in every template."""
    user = None
    user_id = session.get("user_id")
    if user_id:
        user = db.get_user_by_id(user_id)
    return {
        "current_user": user,
        "theme": session.get("theme", "dark"),
        "expense_categories": db.EXPENSE_CATEGORIES,
        "income_categories": db.INCOME_CATEGORIES,
        "category_colors": CATEGORY_COLORS,
        "current_month": datetime.now().strftime("%Y-%m"),
    }


# ---------------------------------------------------------------------------
# Authentication helpers
# ---------------------------------------------------------------------------

def login_required(view):
    """Decorator that redirects anonymous users to the login page."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def current_user_id():
    """Shortcut for the logged-in user id."""
    return session["user_id"]


def validate_month_param(value):
    """Accept 'YYYY-MM' values only. Anything else falls back to the current month."""
    if value and re.fullmatch(r"\d{4}-\d{2}", value):
        try:
            year, month = int(value[:4]), int(value[5:7])
            if 1 <= month <= 12 and 2000 <= year <= 2100:
                return value
        except ValueError:
            pass
    return datetime.now().strftime("%Y-%m")


def today_month():
    """Current month as a 'YYYY-MM' string."""
    return datetime.now().strftime("%Y-%m")


# ---------------------------------------------------------------------------
# Smart insights (plain Python logic + real SQLite data, no AI)
# ---------------------------------------------------------------------------

def generate_insights(user_id, month):
    """Analyse real transaction data and return a list of human-readable insights."""
    insights = []
    totals = db.get_totals(user_id, month)
    before = db.get_totals(user_id, db.previous_month(month))
    categories = db.get_category_spending(user_id, month)
    transactions_count = db.count_transactions(user_id, month)
    overall_budget = db.get_budget(user_id, month, db.OVERALL_BUDGET_KEY)

    spent = totals["expense"]
    earned = totals["income"]

    if spent > 0:
        label = month_label(month)
        insights.append(f"You spent {format_rupees(spent)} in {label}.")

    if categories:
        top = categories[0]
        insights.append(
            f"{top['category']} is your largest expense category this month "
            f"at {format_rupees(top['total'])}."
        )

    if transactions_count > 0:
        insights.append(f"You recorded {transactions_count} transactions in {month_label(month)}.")

    # Compare this month against the previous month.
    if before["expense"] > 0 and spent > 0:
        diff_pct = ((spent - before["expense"]) / before["expense"]) * 100
        if diff_pct > 0:
            insights.append(
                f"Your expenses increased by {abs(diff_pct):.0f}% compared with last month."
            )
        elif diff_pct < 0:
            insights.append(
                f"Great job — your expenses dropped by {abs(diff_pct):.0f}% compared with last month."
            )
        else:
            insights.append("Your spending matched last month exactly.")

    # Budget usage.
    if overall_budget and overall_budget["amount"] > 0:
        usage = (spent / overall_budget["amount"]) * 100
        if usage <= 0:
            insights.append(
                f"You have not spent anything yet against your "
                f"{format_rupees(overall_budget['amount'])} monthly budget."
            )
        elif usage < 75:
            insights.append(f"You have used {usage:.0f}% of your monthly budget.")
        elif usage <= 100:
            insights.append(
                f"You have used {usage:.0f}% of your monthly budget — you're close to the limit."
            )
        else:
            insights.append(f"You have exceeded your monthly budget by {format_rupees(spent - overall_budget['amount'])}.")

    # Daily average.
    if spent > 0:
        label = month_label(month)
        try:
            year, month_num = int(month[:4]), int(month[5:7])
            days = calendar.monthrange(year, month_num)[1]
        except ValueError:
            days = 30
        insights.append(f"Your daily average spending in {label} is {format_rupees(spent / days)}.")

    # Savings rate.
    if earned > 0 and spent > 0:
        rate = ((earned - spent) / earned) * 100
        if rate > 0:
            insights.append(f"Your savings rate this month is {rate:.0f}%.")
        else:
            insights.append("You spent more than you earned this month — watch your balance.")

    if not insights and (totals["income"] > 0 or totals["expense"] > 0):
        insights.append("No significant activity to analyse this month yet.")

    return insights


# ---------------------------------------------------------------------------
# Auth routes
# ---------------------------------------------------------------------------

@app.route("/")
def home():
    """Landing page: redirect logged-out users to login, others to the dashboard."""
    if session.get("user_id"):
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        # --- Validation -----------------------------------------------------
        if not name or not email or not password:
            flash("All fields are required.", "error")
        elif len(name) < 2:
            flash("Please enter your full name.", "error")
        elif not re.match(r"[^@]+@[^@]+\.[^@]+", email):
            flash("Please enter a valid e-mail address.", "error")
        elif len(password) < 6:
            flash("Password must be at least 6 characters long.", "error")
        elif password != confirm:
            flash("Passwords do not match.", "error")
        elif db.get_user_by_email(email):
            flash("An account with that e-mail already exists. Try logging in.", "error")
        else:
            db.create_user(name, email, password)
            user = db.get_user_by_email(email)
            session.clear()
            session["user_id"] = user["id"]
            flash(f"Welcome to Smart Expense Tracker, {user['name']}!", "success")
            return redirect(url_for("dashboard"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = db.get_user_by_email(email) if email else None
        if user and db.verify_password(user, password):
            session.clear()
            session["user_id"] = user["id"]
            session["theme"] = session.get("theme", "dark")
            flash(f"Welcome back, {user['name']}!", "success")
            return redirect(url_for("dashboard"))
        flash("Invalid e-mail or password. Please try again.", "error")

    return render_template("login.html")


@app.post("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


@app.post("/toggle-theme")
def toggle_theme():
    """Flip between 'light' and 'dark'. Called from the theme switcher button."""
    session["theme"] = "light" if session.get("theme", "dark") == "dark" else "dark"
    return jsonify({"theme": session["theme"]})


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

@app.route("/dashboard")
@login_required
def dashboard():
    user_id = current_user_id()
    month = today_month()

    totals_all = db.get_totals(user_id)
    totals_month = db.get_totals(user_id, month)
    balance = totals_all["income"] - totals_all["expense"]

    overall_budget = db.get_budget(user_id, month, db.OVERALL_BUDGET_KEY)
    category_budgets = [b for b in db.get_all_budgets(user_id, month) if b["category"] != db.OVERALL_BUDGET_KEY]

    # Total budget = overall budget if set, otherwise the sum of category budgets.
    monthly_budget = overall_budget["amount"] if overall_budget else sum(b["amount"] for b in category_budgets)
    budget_used = (totals_month["expense"] / monthly_budget * 100) if monthly_budget > 0 else 0

    category_spending = db.get_category_spending(user_id, month)
    trend = db.get_monthly_trend(user_id, 6)
    recent = db.get_user_transactions(user_id, limit=6)
    has_any = db.count_transactions(user_id) > 0

    insights = generate_insights(user_id, month)

    # Data for Chart.js (serialized to JSON inside the template).
    pie_labels = [row["category"] for row in category_spending]
    pie_values = [row["total"] for row in category_spending]
    pie_colors = [CATEGORY_COLORS.get(label, "#94a3b8") for label in pie_labels]

    chart_data = {
        "pie": {
            "labels": pie_labels,
            "values": pie_values,
            "colors": pie_colors,
        },
        "trend": {
            "labels": [calendar.month_abbr[int(m["month"][5:7])] + " " + m["month"][2:4] for m in trend],
            "income": [m["income"] for m in trend],
            "expense": [m["expense"] for m in trend],
        },
    }

    # Budget progress bars (dashboard shows a compact overview).
    budget_progress = []
    for b in category_budgets:
        spent = next((row["total"] for row in category_spending if row["category"] == b["category"]), 0)
        budget_progress.append({
            "category": b["category"],
            "amount": b["amount"],
            "spent": spent,
            "percent": min(100, (spent / b["amount"] * 100)) if b["amount"] > 0 else 0,
            "exceeded": spent > b["amount"],
        })

    greeting = greeting_for_hour(datetime.now().hour)

    return render_template(
        "dashboard.html",
        greeting=greeting,
        totals_all=totals_all,
        totals_month=totals_month,
        balance=balance,
        monthly_budget=monthly_budget,
        budget_used=budget_used,
        overall_budget=overall_budget,
        category_spending=category_spending,
        recent_transactions=recent,
        has_any=has_any,
        insights=insights,
        chart_data=chart_data,
        budget_progress=budget_progress,
        category_budgets=category_budgets,
        selected_month=month,
    )


def greeting_for_hour(hour):
    """Pick a greeting based on the time of day."""
    if hour < 12:
        return "Good morning"
    if hour < 17:
        return "Good afternoon"
    return "Good evening"


# ---------------------------------------------------------------------------
# Transactions
# ---------------------------------------------------------------------------

@app.route("/transactions")
@login_required
def transactions():
    user_id = current_user_id()
    q = request.args.get("q", "").strip()
    ftype = request.args.get("type", "").strip()
    fcategory = request.args.get("category", "").strip()
    fmonth = request.args.get("month", "").strip()

    rows = db.get_user_transactions(
        user_id,
        search=q or None,
        ttype=ftype or None,
        category=fcategory or None,
        month=fmonth if re.fullmatch(r"\d{4}-\d{2}", fmonth) else None,
    )

    totals = {"income": 0.0, "expense": 0.0}
    for row in rows:
        totals[row["transaction_type"]] += row["amount"]

    return render_template(
        "transactions.html",
        transactions=rows,
        totals=totals,
        filters={"q": q, "type": ftype, "category": fcategory, "month": fmonth},
    )


# ---------------------------------------------------------------------------
# Add / edit / delete transactions
# ---------------------------------------------------------------------------

def parse_transaction_form(prefix="None"):
    """
    Validate the add/edit form. Returns (data, error_message).
    data is a dict suitable for database inserts.
    """
    ttype = request.form.get("type", "").strip()
    amount_raw = request.form.get("amount", "").strip()
    category = request.form.get("category", "").strip()
    description = request.form.get("description", "").strip()
    date_raw = request.form.get("date", "").strip()

    if ttype not in ("income", "expense"):
        return None, "Please choose a transaction type."

    try:
        amount = round(float(amount_raw), 2)
    except ValueError:
        return None, "Amount must be a valid number."
    if amount <= 0:
        return None, "Amount must be greater than zero."

    if ttype == "expense" and category not in db.EXPENSE_CATEGORIES:
        return None, "Please choose a valid expense category."
    if ttype == "income" and category not in db.INCOME_CATEGORIES:
        return None, "Please choose a valid income category."

    if not date_raw:
        return None, "Please pick a date."
    try:
        datetime.strptime(date_raw, "%Y-%m-%d")
    except ValueError:
        return None, "Please enter a valid date."

    return {
        "type": ttype,
        "amount": amount,
        "category": category,
        "description": description[:200],
        "date": date_raw,
    }, None


@app.route("/add", methods=["GET", "POST"])
@login_required
def add_transaction():
    if request.method == "POST":
        data, error = parse_transaction_form()
        if error:
            flash(error, "error")
        else:
            db.add_transaction(
                current_user_id(),
                data["type"],
                data["amount"],
                data["category"],
                data["description"],
                data["date"],
            )
            flash(
                f"Added {data['category']} {data['type']} of {format_rupees(data['amount'])}."
                if data["type"] == "expense"
                else f"Added income of {format_rupees(data['amount'])} from {data['category']}.",
                "success",
            )
            return redirect(url_for("dashboard"))

    return render_template(
        "add_transaction.html",
        today=date.today().isoformat(),
        form_data=request.form,
        is_edit=False,
    )


@app.route("/edit/<int:transaction_id>", methods=["GET", "POST"])
@login_required
def edit_transaction(transaction_id):
    user_id = current_user_id()
    transaction = db.get_transaction_by_id(transaction_id)

    # Never trust an id from the browser — make sure it belongs to this user.
    if transaction is None or transaction["user_id"] != user_id:
        flash("Transaction not found.", "error")
        return redirect(url_for("transactions"))

    if request.method == "POST":
        data, error = parse_transaction_form()
        if error:
            flash(error, "error")
        else:
            db.update_transaction(
                transaction_id,
                data["type"],
                data["amount"],
                data["category"],
                data["description"],
                data["date"],
            )
            flash("Transaction updated successfully.", "success")
            return redirect(url_for("transactions"))

    return render_template(
        "edit_transaction.html",
        transaction=transaction,
        today=date.today().isoformat(),
        is_edit=True,
    )


@app.post("/delete/<int:transaction_id>")
@login_required
def delete_transaction(transaction_id):
    user_id = current_user_id()
    transaction = db.get_transaction_by_id(transaction_id)

    if transaction is None or transaction["user_id"] != user_id:
        flash("Transaction not found.", "error")
        return redirect(url_for("transactions"))

    db.delete_transaction(transaction_id)
    flash("Transaction deleted.", "info")
    return redirect(request.referrer or url_for("dashboard"))


# ---------------------------------------------------------------------------
# Budgets
# ---------------------------------------------------------------------------

@app.route("/budget", methods=["GET", "POST"])
@login_required
def budget():
    user_id = current_user_id()
    month = validate_month_param(request.form.get("month") or request.args.get("month"))

    if request.method == "POST":
        # One form saves the overall budget + every expense category.
        overall_raw = request.form.get("overall", "").strip()
        if overall_raw:
            try:
                value = round(float(overall_raw), 2)
                if value > 0:
                    db.set_budget(user_id, month, db.OVERALL_BUDGET_KEY, value)
                elif value == 0:
                    db.delete_budget(user_id, month, db.OVERALL_BUDGET_KEY)
            except ValueError:
                flash("Overall budget must be a number.", "error")

        for category in db.EXPENSE_CATEGORIES:
            raw = request.form.get(f"cat_{category}", "").strip()
            if not raw:
                continue
            try:
                value = round(float(raw), 2)
                if value > 0:
                    db.set_budget(user_id, month, category, value)
                elif value == 0:
                    db.delete_budget(user_id, month, category)
            except ValueError:
                flash(f"Budget for {category} must be a number.", "error")

        flash("Budgets saved for " + month_label(month) + ".", "success")
        return redirect(url_for("budget", month=month))

    overall = db.get_budget(user_id, month, db.OVERALL_BUDGET_KEY)
    category_budgets = [b for b in db.get_all_budgets(user_id, month) if b["category"] != db.OVERALL_BUDGET_KEY]
    category_spending = db.get_category_spending(user_id, month)
    month_totals = db.get_totals(user_id, month)
    spent_total = month_totals["expense"]

    # Build full progress list including categories without a budget set.
    progress = []
    for cat in db.EXPENSE_CATEGORIES:
        budget_row = next((b for b in category_budgets if b["category"] == cat), None)
        spent = next((row["total"] for row in category_spending if row["category"] == cat), 0)
        budget_amount = budget_row["amount"] if budget_row else None
        percent = (spent / budget_amount * 100) if budget_amount and budget_amount > 0 else None
        progress.append({
            "category": cat,
            "budget": budget_amount,
            "spent": spent,
            "percent": min(100, percent) if percent is not None else None,
            "exceeded": budget_amount is not None and spent > budget_amount,
            "near": budget_amount is not None and 75 <= percent < 100 if percent is not None else False,
        })

    overall_usage = (spent_total / overall["amount"] * 100) if overall and overall["amount"] > 0 else None

    return render_template(
        "budget.html",
        selected_month=month,
        overall=overall["amount"] if overall else None,
        overall_usage=overall_usage,
        categories_progress=progress,
        remaining=((overall["amount"] - spent_total) if overall and overall["amount"] > 0 else None),
    )


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------

@app.route("/analytics")
@login_required
def analytics():
    user_id = current_user_id()
    month = validate_month_param(request.args.get("month"))
    previous = db.previous_month(month)

    totals = db.get_totals(user_id, month)
    prev_totals = db.get_totals(user_id, previous)
    all_totals = db.get_totals(user_id)
    balance = totals["income"] - totals["expense"]

    category_spending = db.get_category_spending(user_id, month)
    trend = db.get_monthly_trend(user_id, 12)

    # Month-over-month change for income and expenses.
    def change(current, before):
        if before <= 0:
            return None
        return ((current - before) / before) * 100

    income_change = change(totals["income"], prev_totals["income"])
    expense_change = change(totals["expense"], prev_totals["expense"])

    pie_labels = [row["category"] for row in category_spending]
    pie_values = [row["total"] for row in category_spending]
    pie_colors = [CATEGORY_COLORS.get(label, "#94a3b8") for label in pie_labels]

    chart_data = {
        "pie": {"labels": pie_labels, "values": pie_values, "colors": pie_colors},
        "trend": {
            "labels": [calendar.month_abbr[int(m["month"][5:7])] + " " + m["month"][2:4] for m in trend],
            "income": [m["income"] for m in trend],
            "expense": [m["expense"] for m in trend],
        },
    }

    insights = generate_insights(user_id, month)

    return render_template(
        "analytics.html",
        selected_month=month,
        selected_month_label=month_name_filter(month),
        totals=totals,
        balance=balance,
        all_totals=all_totals,
        income_change=income_change,
        expense_change=expense_change,
        category_spending=category_spending,
        insights=insights,
        chart_data=chart_data,
        has_month_data=(totals["income"] > 0 or totals["expense"] > 0),
    )


# ---------------------------------------------------------------------------
# Profile
# ---------------------------------------------------------------------------

@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    user_id = current_user_id()
    user = db.get_user_by_id(user_id)
    month = today_month()
    totals_all = db.get_totals(user_id)
    trend = db.get_monthly_trend(user_id, 6)

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if not name or len(name) < 2:
            flash("Please enter a valid name.", "error")
        else:
            db.update_user_name(user_id, name)
            flash("Profile updated successfully.", "success")
            return redirect(url_for("profile"))

    return render_template(
        "profile.html",
        user=user,
        totals_all=totals_all,
        month_totals=db.get_totals(user_id, month),
        last6=trend,
    )


# ---------------------------------------------------------------------------
# Error pages (friendly, no raw Python tracebacks)
# ---------------------------------------------------------------------------

@app.errorhandler(404)
def not_found(_e):
    return render_template("error.html", code=404, title="Page not found"), 404


@app.errorhandler(500)
def server_error(_e):
    return render_template("error.html", code=500, title="Something went wrong"), 500


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(
        debug=False,
        host="0.0.0.0",
        port=port
    )
