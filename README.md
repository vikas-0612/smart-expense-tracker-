# Smart Expense Tracker

A personal finance web application built with **Python, Flask, and SQLite**. It helps users record income and expenses, set monthly budgets, and review their financial activity through a dashboard and analytics pages.

## Features

- **User accounts:** Register, log in, and log out.
- **Dashboard:** View overall and current-month income, expenses, balance, recent transactions, and budget progress.
- **Transaction management:** Add, edit, delete, search, and filter income and expense records.
- **Categories:** Organise expenses and income using predefined categories.
- **Monthly budgets:** Set an overall monthly budget and individual budgets for expense categories.
- **Analytics:** Review category-wise spending and monthly income/expense trends.
- **Spending insights:** See automatically generated summaries based on recorded transactions and budget usage. These insights use Python logic; the project does not use an AI model.
- **Profile:** Update the account display name.
- **Theme switcher:** Toggle between light and dark themes.

## Tech Stack

| Technology | Usage |
|---|---|
| Python | Application logic |
| Flask | Backend web framework and routing |
| SQLite | Store user accounts, transactions, and budgets |
| HTML / Jinja | Page structure and server-rendered templates |
| CSS | Styling and responsive layout |
| JavaScript | Browser-side interactions |
| Chart.js | Dashboard and analytics charts |

## Project Structure

```text
smart-expense-tracker-/
├── app.py                 # Flask application and routes
├── database.py            # SQLite setup and database operations
├── requirements.txt       # Python dependencies
├── .gitignore
├── README.md
├── database/
│   └── expense_tracker.db # Created automatically when the app starts
├── static/
│   ├── css/               # Stylesheets
│   └── js/                # Frontend JavaScript
└── templates/
    ├── base.html
    ├── login.html
    ├── register.html
    ├── dashboard.html
    ├── transactions.html
    ├── add_transaction.html
    ├── edit_transaction.html
    ├── budget.html
    ├── analytics.html
    ├── profile.html
    ├── error.html
    ├── icons/
    └── partials/
```

The SQLite database folder and database file are created automatically by `database.py` when the application starts. The database file is ignored by Git so that local financial data is not committed to the repository.

## Run Locally

### 1. Clone the repository

```bash
git clone https://github.com/vikas-0612/smart-expense-tracker-.git
cd smart-expense-tracker-
```

### 2. Create a virtual environment

**Windows (PowerShell):**

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, you can use Command Prompt instead:

```bat
venv\Scripts\activate.bat
```

**macOS / Linux:**

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Start the application

```bash
python app.py
```

### 5. Open it in your browser

Go to:

```text
http://127.0.0.1:5000
```

Create an account from the registration page to start using the tracker. Keep the terminal running while you use the local application.

## Database

The application uses SQLite. It stores:

- User account details and password hashes
- Income and expense transactions
- Monthly overall and category budgets

The database is created locally at `database/expense_tracker.db`. It is not included in Git because database files are excluded by `.gitignore`.

## Important Security Note

This repository is configured for local development. Before deploying it publicly:

1. Replace the development Flask secret key with a strong secret loaded from an environment variable.
2. Set Flask's debug mode to `False` in production.
3. Use HTTPS and configure the hosting environment securely.
4. Never commit passwords, secret keys, environment files, or personal database files.

## Current Scope

This project is a Flask + SQLite web application. It does **not** use the older `main.py` / `GUI.py` / CSV-based structure, and Matplotlib is not a listed dependency. The current dependency file lists Flask; browser-side charting is handled by the frontend.

## Author

GitHub: [@vikas-0612](https://github.com/vikas-0612)

---

If you find this project useful, feel free to star the repository or share feedback.
