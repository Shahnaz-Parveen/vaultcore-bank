"""
VaultCore Banking App
---------------------
Run with:  streamlit run bank_app.py
Needs:     pip install streamlit pandas
"""

import hashlib
import hmac
import json
import os
import re
import secrets
import string
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

# --------------------------------------------------------------------------- #
# Configuration
# --------------------------------------------------------------------------- #
DB_PATH = Path("data.json")          # same file name as the original script
MIN_AGE = 18
MAX_DEPOSIT = 100_000                # per transaction, in rupees
MAX_FAILED_ATTEMPTS = 3
LOCK_SECONDS = 5 * 60
PBKDF2_ROUNDS = 200_000
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PIN_RE = re.compile(r"^\d{4}$")


@st.cache_resource
def _lock() -> threading.RLock:
    """One process-wide lock so two browser sessions can't corrupt the file."""
    return threading.RLock()


LOCK = _lock()


# --------------------------------------------------------------------------- #
# Helpers: money, security
# --------------------------------------------------------------------------- #
def to_paise(amount: float) -> int:
    """Store money as integers (paise) to avoid floating-point errors."""
    return int(round(amount * 100))


def fmt(paise: int) -> str:
    return f"₹{paise // 100:,}.{paise % 100:02d}"


def hash_pin(pin: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac(
        "sha256", pin.encode(), bytes.fromhex(salt), PBKDF2_ROUNDS
    ).hex()


def verify_pin(pin: str, acc: dict) -> bool:
    return hmac.compare_digest(hash_pin(pin, acc["salt"]), acc["pin_hash"])


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# --------------------------------------------------------------------------- #
# Storage layer
# --------------------------------------------------------------------------- #
def _normalise(rec: dict) -> dict:
    """Upgrade records written by the old CLI script (plain-text PINs)."""
    if "account no." not in rec:
        return rec
    salt = secrets.token_hex(16)
    return {
        "account_no": rec["account no."],
        "name": rec["name"],
        "age": rec["age"],
        "email": rec["email"],
        "salt": salt,
        "pin_hash": hash_pin(str(rec["pin"]).zfill(4), salt),
        "balance_paise": to_paise(float(rec.get("balance", 0))),
        "created_at": now_str(),
        "failed_attempts": 0,
        "locked_until": 0,
        "transactions": [],
    }


def load_accounts() -> list[dict]:
    if not DB_PATH.exists():
        return []
    try:
        data = json.loads(DB_PATH.read_text() or "[]")
    except json.JSONDecodeError:
        st.error("Database file is corrupted. Please restore it from a backup.")
        st.stop()
    return [_normalise(r) for r in data]


def save_accounts(accounts: list[dict]) -> None:
    """Atomic write: a crash mid-save can never leave a half-written file."""
    fd, tmp = tempfile.mkstemp(dir=DB_PATH.parent or ".", suffix=".tmp")
    with os.fdopen(fd, "w") as fh:
        json.dump(accounts, fh, indent=2)
    os.replace(tmp, DB_PATH)


def find(accounts: list[dict], acc_no: str) -> dict | None:
    return next((a for a in accounts if a["account_no"] == acc_no), None)


def new_account_no(accounts: list[dict]) -> str:
    existing = {a["account_no"] for a in accounts}
    while True:
        num = "".join(secrets.choice(string.digits) for _ in range(10))
        if num not in existing:
            return num


def add_txn(acc: dict, kind: str, amount: int, note: str = "") -> None:
    acc["transactions"].append(
        {
            "time": now_str(),
            "type": kind,
            "amount_paise": amount,
            "balance_after_paise": acc["balance_paise"],
            "note": note,
        }
    )


# --------------------------------------------------------------------------- #
# Authentication (with brute-force lockout)
# --------------------------------------------------------------------------- #
def authenticate(accounts, acc_no: str, pin: str):
    """Returns (account, error). Mutates attempt counters; caller must save."""
    acc = find(accounts, acc_no.strip())
    generic = "Account number or PIN is incorrect."
    if acc is None or not PIN_RE.match(pin or ""):
        return None, generic

    now = time.time()
    if acc["locked_until"] > now:
        mins = int((acc["locked_until"] - now) // 60) + 1
        return None, f"Account temporarily locked. Try again in ~{mins} minute(s)."

    if verify_pin(pin, acc):
        acc["failed_attempts"] = 0
        return acc, None

    acc["failed_attempts"] += 1
    if acc["failed_attempts"] >= MAX_FAILED_ATTEMPTS:
        acc["failed_attempts"] = 0
        acc["locked_until"] = now + LOCK_SECONDS
        return None, "Too many wrong attempts. Account locked for 5 minutes."
    left = MAX_FAILED_ATTEMPTS - acc["failed_attempts"]
    return None, f"{generic} {left} attempt(s) left."


def verified(acc_no: str, pin: str):
    """Load, authenticate, persist attempt counters. -> (accounts, acc, err)."""
    accounts = load_accounts()
    acc, err = authenticate(accounts, acc_no, pin)
    save_accounts(accounts)  # persists failed-attempt counters / resets
    return accounts, acc, err


# --------------------------------------------------------------------------- #
# UI utilities
# --------------------------------------------------------------------------- #
def flash(msg: str, kind: str = "success") -> None:
    st.session_state["flash"] = (kind, msg)


def show_flash() -> None:
    if "flash" in st.session_state:
        kind, msg = st.session_state.pop("flash")
        getattr(st, kind)(msg)


def amount_input(label: str, key: str) -> float:
    return st.number_input(
        label,
        min_value=0.0,
        max_value=float(MAX_DEPOSIT),
        value=0.0,
        step=100.0,
        format="%.2f",
        key=key,
    )


# --------------------------------------------------------------------------- #
# Logged-out screens
# --------------------------------------------------------------------------- #
def page_create_account() -> None:
    st.subheader("Open a new account")
    with st.form("create_form", clear_on_submit=False):
        name = st.text_input("Full name")
        age = st.number_input("Age", min_value=1, max_value=120, value=18, step=1)
        email = st.text_input("Email")
        c1, c2 = st.columns(2)
        pin = c1.text_input("4-digit PIN", type="password", max_chars=4)
        pin2 = c2.text_input("Confirm PIN", type="password", max_chars=4)
        submitted = st.form_submit_button("Create account", type="primary")

    if not submitted:
        return

    errors = []
    if not name.strip():
        errors.append("Name is required.")
    if age < MIN_AGE:
        errors.append(f"You must be at least {MIN_AGE} years old.")
    if not EMAIL_RE.match(email.strip()):
        errors.append("Enter a valid email address.")
    if not PIN_RE.match(pin):
        errors.append("PIN must be exactly 4 digits.")
    elif pin != pin2:
        errors.append("PINs do not match.")
    if errors:
        for e in errors:
            st.error(e)
        return

    with LOCK:
        accounts = load_accounts()
        if any(a["email"].lower() == email.strip().lower() for a in accounts):
            st.error("An account with this email already exists.")
            return
        salt = secrets.token_hex(16)
        acc = {
            "account_no": new_account_no(accounts),
            "name": name.strip(),
            "age": int(age),
            "email": email.strip(),
            "salt": salt,
            "pin_hash": hash_pin(pin, salt),
            "balance_paise": 0,
            "created_at": now_str(),
            "failed_attempts": 0,
            "locked_until": 0,
            "transactions": [],
        }
        accounts.append(acc)
        save_accounts(accounts)

    st.success("Account created successfully! 🎉")
    st.code(acc["account_no"], language=None)
    st.warning("Please note down your account number — you need it to log in.")


def page_login() -> None:
    st.subheader("Log in")
    with st.form("login_form"):
        acc_no = st.text_input("Account number")
        pin = st.text_input("PIN", type="password", max_chars=4)
        submitted = st.form_submit_button("Log in", type="primary")

    if submitted:
        with LOCK:
            _, acc, err = verified(acc_no, pin)
        if err:
            st.error(err)
        else:
            st.session_state["acc_no"] = acc["account_no"]
            flash(f"Welcome back, {acc['name']}!")
            st.rerun()


def auth_screen() -> None:
    st.title("🏦 VaultCore Bank")
    tab_login, tab_create = st.tabs(["🔑 Log in", "➕ Create account"])
    with tab_login:
        page_login()
    with tab_create:
        page_create_account()


# --------------------------------------------------------------------------- #
# Logged-in screens
# --------------------------------------------------------------------------- #
def page_overview(acc: dict) -> None:
    st.subheader("Account overview")
    c1, c2 = st.columns(2)
    c1.metric("Current balance", fmt(acc["balance_paise"]))
    c2.metric("Transactions", len(acc["transactions"]))
    st.divider()
    st.markdown(
        f"""
**Name:** {acc['name']}  
**Email:** {acc['email']}  
**Age:** {acc['age']}  
**Account number:** `{acc['account_no']}`  
**Opened on:** {acc['created_at']}
"""
    )


def page_deposit(acc: dict) -> None:
    st.subheader("Deposit money")
    st.caption(f"Maximum per deposit: {fmt(MAX_DEPOSIT * 100)}")
    with st.form("deposit_form", clear_on_submit=True):
        amount = amount_input("Amount (₹)", "dep_amt")
        go = st.form_submit_button("Deposit", type="primary")
    if not go:
        return
    if amount <= 0:
        st.error("Enter an amount greater than zero.")
        return

    with LOCK:
        accounts = load_accounts()
        live = find(accounts, acc["account_no"])
        live["balance_paise"] += to_paise(amount)
        add_txn(live, "Deposit", to_paise(amount))
        save_accounts(accounts)
    flash(f"Deposited {fmt(to_paise(amount))}. New balance: {fmt(live['balance_paise'])}")
    st.rerun()


def page_withdraw(acc: dict) -> None:
    st.subheader("Withdraw money")
    with st.form("withdraw_form", clear_on_submit=True):
        amount = amount_input("Amount (₹)", "wd_amt")
        pin = st.text_input("Confirm with PIN", type="password", max_chars=4)
        go = st.form_submit_button("Withdraw", type="primary")
    if not go:
        return
    if amount <= 0:
        st.error("Enter an amount greater than zero.")
        return

    with LOCK:
        accounts, live, err = verified(acc["account_no"], pin)
        if err:
            st.error(err)
            return
        paise = to_paise(amount)
        if paise > live["balance_paise"]:
            st.error(f"Insufficient balance. You have {fmt(live['balance_paise'])}.")
            return
        live["balance_paise"] -= paise
        add_txn(live, "Withdrawal", paise)
        save_accounts(accounts)
    flash(f"Withdrew {fmt(paise)}. New balance: {fmt(live['balance_paise'])}")
    st.rerun()


def page_history(acc: dict) -> None:
    st.subheader("Transaction history")
    if not acc["transactions"]:
        st.info("No transactions yet.")
        return
    df = pd.DataFrame(acc["transactions"])
    df["Amount"] = df["amount_paise"].map(fmt)
    df["Balance after"] = df["balance_after_paise"].map(fmt)
    df = df.rename(columns={"time": "Time", "type": "Type", "note": "Note"})
    df = df[["Time", "Type", "Amount", "Balance after", "Note"]].iloc[::-1]
    st.dataframe(df, width="stretch", hide_index=True)
    st.download_button(
        "⬇️ Download CSV",
        df.to_csv(index=False).encode(),
        file_name=f"statement_{acc['account_no']}.csv",
        mime="text/csv",
    )


def page_update(acc: dict) -> None:
    st.subheader("Update details")
    st.caption("Age, account number and balance cannot be changed.")

    with st.form("profile_form"):
        name = st.text_input("Name", value=acc["name"])
        email = st.text_input("Email", value=acc["email"])
        go = st.form_submit_button("Save changes", type="primary")
    if go:
        if not name.strip():
            st.error("Name cannot be empty.")
        elif not EMAIL_RE.match(email.strip()):
            st.error("Enter a valid email address.")
        else:
            with LOCK:
                accounts = load_accounts()
                live = find(accounts, acc["account_no"])
                taken = any(
                    a["email"].lower() == email.strip().lower()
                    and a["account_no"] != live["account_no"]
                    for a in accounts
                )
                if taken:
                    st.error("That email is used by another account.")
                    return
                live["name"], live["email"] = name.strip(), email.strip()
                save_accounts(accounts)
            flash("Details updated successfully.")
            st.rerun()

    with st.expander("🔒 Change PIN"):
        with st.form("pin_form", clear_on_submit=True):
            old = st.text_input("Current PIN", type="password", max_chars=4)
            new = st.text_input("New PIN", type="password", max_chars=4)
            new2 = st.text_input("Confirm new PIN", type="password", max_chars=4)
            go = st.form_submit_button("Change PIN")
        if go:
            if not PIN_RE.match(new):
                st.error("New PIN must be exactly 4 digits.")
            elif new != new2:
                st.error("New PINs do not match.")
            else:
                with LOCK:
                    accounts, live, err = verified(acc["account_no"], old)
                    if err:
                        st.error(err)
                        return
                    live["salt"] = secrets.token_hex(16)
                    live["pin_hash"] = hash_pin(new, live["salt"])
                    save_accounts(accounts)
                flash("PIN changed successfully.")
                st.rerun()


def page_delete(acc: dict) -> None:
    st.subheader("Delete account")
    st.error("This action is permanent and cannot be undone.")
    if acc["balance_paise"] > 0:
        st.warning(
            f"You still have {fmt(acc['balance_paise'])} in this account. "
            "Withdraw it first, or it will be lost."
        )
    with st.form("delete_form"):
        sure = st.checkbox("I understand and want to delete my account")
        pin = st.text_input("Confirm with PIN", type="password", max_chars=4)
        go = st.form_submit_button("Delete my account")
    if not go:
        return
    if not sure:
        st.error("Please tick the confirmation box.")
        return

    with LOCK:
        accounts, live, err = verified(acc["account_no"], pin)
        if err:
            st.error(err)
            return
        accounts.remove(live)
        save_accounts(accounts)
    st.session_state.pop("acc_no", None)
    flash("Your account has been deleted.")
    st.rerun()


PAGES = {
    "🏠 Overview": page_overview,
    "💰 Deposit": page_deposit,
    "💸 Withdraw": page_withdraw,
    "📜 History": page_history,
    "✏️ Update details": page_update,
    "🗑️ Delete account": page_delete,
}


def app_screen() -> None:
    acc = find(load_accounts(), st.session_state["acc_no"])
    if acc is None:  # deleted elsewhere
        st.session_state.pop("acc_no", None)
        st.rerun()

    with st.sidebar:
        st.title("🏦 VaultCore Bank")
        st.write(f"**{acc['name']}**")
        st.caption(f"A/C {acc['account_no']}")
        st.metric("Balance", fmt(acc["balance_paise"]))
        choice = st.radio("Menu", list(PAGES), label_visibility="collapsed")
        st.divider()
        if st.button("Log out", width="stretch"):
            st.session_state.pop("acc_no", None)
            flash("You have been logged out.", "info")
            st.rerun()

    PAGES[choice](acc)


# --------------------------------------------------------------------------- #
def main() -> None:
    st.set_page_config(page_title="VaultCore Bank", page_icon="🏦", layout="centered")
    show_flash()
    if "acc_no" in st.session_state:
        app_screen()
    else:
        auth_screen()


main()