# 🏦 VaultCore Bank

A simple bank management web app built with **Python** and **Streamlit**. It started as a command-line script and was rebuilt as an interactive web app with better security, validation and a transaction history.

> ⚠️ **This is a learning project.** It stores data in a local JSON file and is not meant for real money or production use.

## Features

- **Create account** with name, age, email and a 4-digit PIN (must be 18+)
- **Log in** with account number and PIN
- **Deposit** money (up to ₹1,00,000 per transaction)
- **Withdraw** money (PIN confirmation and balance check)
- **Transaction history** with CSV statement download
- **Update details** (name, email) and **change PIN**
- **Delete account** with confirmation

## Security and reliability

- PINs are stored as **salted PBKDF2 hashes**, never in plain text
- Account **locks for 5 minutes** after 3 wrong PIN attempts
- Money is stored as **integer paise**, avoiding floating-point errors
- Data is written **atomically**, so a crash can't corrupt the file
- Input validation for email, age, PIN and amounts
- Accounts created with the old CLI version are **migrated automatically**

## Tech stack

- Python 3.10+
- [Streamlit](https://streamlit.io/)
- pandas

## Getting started

### 1. Clone the repository

```bash
git clone https://github.com/<your-username>/<your-repo-name>.git
cd <your-repo-name>
```

### 2. Install dependencies

With pip:

```bash
pip install -r requirements.txt
```

Or with uv:

```bash
uv pip install -r requirements.txt
```

### 3. Run the app

```bash
streamlit run bank_app.py
```

If you use uv: `uv run streamlit run bank_app.py`

The app opens in your browser at `http://localhost:8501`.

## Project structure

```
.
├── bank_app.py        # Streamlit application
├── requirements.txt   # Python dependencies
├── README.md
├── .gitignore
└── data.json          # Created automatically on first account (not tracked by git)
```

## How it works

| Layer | What it does |
|-------|--------------|
| Storage | Loads and saves accounts in `data.json` using atomic writes and a thread lock |
| Auth | Verifies the PIN hash and tracks failed attempts for lockout |
| UI | Login and create-account tabs, then a sidebar menu for banking actions |

## Known limitations

- A JSON file is not a real database. Use SQLite or PostgreSQL for anything serious.
- No transfers between accounts yet.
- A 4-digit PIN is weak by real-world standards.

## Ideas for future work

- Money transfer between accounts
- SQLite backend
- Email verification and password-based login
- Admin dashboard

## License

This project is for educational purposes. Add a license of your choice (for example MIT) before sharing it widely.
