import os
import sqlite3
import time
from flask import Flask, jsonify, request, send_from_directory

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "nexuscore.db")

app = Flask(__name__, static_folder=BASE_DIR)


def get_db_connection():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 10000;")
    return conn


def add_audit(cursor, event, table_name, actor, details):
    log_id = f"AUD-{int(time.time() * 1000) % 10000000}"
    cursor.execute(
        """
        INSERT INTO audit_logs (log_id, event, table_name, actor, details)
        VALUES (?, ?, ?, ?, ?)
        """,
        (log_id, event, table_name, actor, details),
    )


def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.executescript(
        """
        CREATE TABLE IF NOT EXISTS staff_users (
            staff_id TEXT PRIMARY KEY,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            full_name TEXT NOT NULL,
            role TEXT NOT NULL CHECK (role IN ('SYS_DBA', 'MANAGER', 'TELLER', 'AUDITOR')),
            branch_id TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS customers (
            customer_id TEXT PRIMARY KEY,
            full_name TEXT NOT NULL,
            cnic TEXT UNIQUE NOT NULL,
            phone TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS accounts (
            account_id TEXT PRIMARY KEY,
            customer_id TEXT NOT NULL,
            branch_id TEXT NOT NULL,
            account_type TEXT NOT NULL,
            balance REAL NOT NULL CHECK (balance >= 0),
            status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'FROZEN')),
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
        );

        CREATE TABLE IF NOT EXISTS transactions (
            txn_id TEXT PRIMARY KEY,
            txn_type TEXT NOT NULL,
            from_account TEXT,
            to_account TEXT,
            amount REAL NOT NULL,
            status TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS loans (
            loan_id TEXT PRIMARY KEY,
            account_id TEXT NOT NULL,
            loan_type TEXT NOT NULL,
            asset_info TEXT,
            principal REAL NOT NULL,
            remaining REAL NOT NULL,
            tenure_months INTEGER NOT NULL,
            FOREIGN KEY (account_id) REFERENCES accounts(account_id)
        );

        CREATE TABLE IF NOT EXISTS complaints (
            ticket_id TEXT PRIMARY KEY,
            account_id TEXT NOT NULL,
            category TEXT NOT NULL,
            priority TEXT NOT NULL,
            description TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'OPEN'
        );

        CREATE TABLE IF NOT EXISTS audit_logs (
            log_id TEXT PRIMARY KEY,
            event TEXT NOT NULL,
            table_name TEXT NOT NULL,
            actor TEXT NOT NULL,
            details TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS branches (
            branch_id TEXT PRIMARY KEY,
            branch_name TEXT NOT NULL,
            city TEXT NOT NULL,
            country TEXT NOT NULL DEFAULT 'Pakistan',
            address TEXT DEFAULT '',
            phone TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK(status IN ('ACTIVE','CLOSED'))
        );

        CREATE TABLE IF NOT EXISTS cards (
            card_id TEXT PRIMARY KEY,
            account_id TEXT NOT NULL,
            card_type TEXT NOT NULL CHECK(card_type IN ('DEBIT','PREPAID','CREDIT')),
            network TEXT NOT NULL CHECK(network IN ('VISA','MASTERCARD','PAYPAK')),
            masked_pan TEXT NOT NULL,
            expiry_month INTEGER NOT NULL,
            expiry_year INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK(status IN ('ACTIVE','BLOCKED','EXPIRED')),
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(account_id) REFERENCES accounts(account_id)
        );

        CREATE TABLE IF NOT EXISTS beneficiaries (
            beneficiary_id TEXT PRIMARY KEY,
            account_id TEXT NOT NULL,
            beneficiary_name TEXT NOT NULL,
            bank_name TEXT NOT NULL,
            iban TEXT NOT NULL,
            nickname TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK(status IN ('ACTIVE','DISABLED')),
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(account_id) REFERENCES accounts(account_id),
            UNIQUE(account_id, iban)
        );

        CREATE TABLE IF NOT EXISTS fixed_deposits (
            fd_id TEXT PRIMARY KEY,
            account_id TEXT NOT NULL,
            principal REAL NOT NULL CHECK(principal > 0),
            tenure_months INTEGER NOT NULL CHECK(tenure_months > 0),
            annual_rate REAL NOT NULL CHECK(annual_rate >= 0),
            maturity_date TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK(status IN ('ACTIVE','MATURED','CLOSED')),
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(account_id) REFERENCES accounts(account_id)
        );

        CREATE TABLE IF NOT EXISTS kyc_reviews (
            review_id TEXT PRIMARY KEY,
            customer_id TEXT NOT NULL UNIQUE,
            status TEXT NOT NULL DEFAULT 'PENDING' CHECK(status IN ('PENDING','VERIFIED','FLAGGED')),
            risk_level TEXT NOT NULL DEFAULT 'MEDIUM' CHECK(risk_level IN ('LOW','MEDIUM','HIGH')),
            notes TEXT DEFAULT '',
            reviewed_by TEXT DEFAULT '',
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(customer_id) REFERENCES customers(customer_id)
        );

        CREATE TABLE IF NOT EXISTS user_sessions (
            session_id TEXT PRIMARY KEY,
            staff_id TEXT NOT NULL,
            login_at TEXT DEFAULT CURRENT_TIMESTAMP,
            logout_at TEXT,
            ip_address TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK(status IN ('ACTIVE','ENDED','REVOKED')),
            FOREIGN KEY(staff_id) REFERENCES staff_users(staff_id)
        );
        """
    )

    cursor.execute("SELECT COUNT(*) AS cnt FROM staff_users WHERE email = ?", ("admin@dbms.pk",))
    if cursor.fetchone()["cnt"] == 0:
        cursor.execute(
            """
            INSERT INTO staff_users (staff_id, email, password, full_name, role, branch_id)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            ("STF-01", "admin@dbms.pk", "Admin@_123", "Chief System Admin", "SYS_DBA", "HQ-KHI"),
        )

    cursor.execute("SELECT COUNT(*) AS cnt FROM customers")
    if cursor.fetchone()["cnt"] == 0:
        cursor.execute(
            "INSERT INTO customers (customer_id, full_name, cnic, phone) VALUES (?, ?, ?, ?)",
            ("CUST-1001", "Zainab Tariq", "42101-8834912-4", "0300-8219401"),
        )
        cursor.execute(
            "INSERT INTO accounts (account_id, customer_id, branch_id, account_type, balance, status) VALUES (?, ?, ?, ?, ?, ?)",
            ("ACC-9001", "CUST-1001", "BR-KHI-01", "SAVINGS", 850000.0, "ACTIVE"),
        )

    # Backward-compatible schema migration for existing SQLite databases.
    customer_columns = {row["name"] for row in cursor.execute("PRAGMA table_info(customers)").fetchall()}
    if "kyc_status" not in customer_columns:
        cursor.execute("ALTER TABLE customers ADD COLUMN kyc_status TEXT NOT NULL DEFAULT 'PENDING'")
    if "created_at" not in customer_columns:
        cursor.execute("ALTER TABLE customers ADD COLUMN created_at TEXT")

    cursor.executemany(
        "INSERT OR IGNORE INTO branches (branch_id, branch_name, city, country) VALUES (?, ?, ?, ?)",
        [
            ("BR-KHI-01", "Karachi Main", "Karachi", "Pakistan"),
            ("BR-LHR-02", "Lahore Gulberg", "Lahore", "Pakistan"),
            ("BR-ISB-03", "Islamabad Blue Area", "Islamabad", "Pakistan"),
        ],
    )
    for customer in cursor.execute("SELECT customer_id FROM customers").fetchall():
        cursor.execute(
            "INSERT OR IGNORE INTO kyc_reviews (review_id, customer_id) VALUES (?, ?)",
            (f"KYC-{customer['customer_id']}", customer["customer_id"]),
        )

    conn.commit()
    conn.close()


@app.route("/")
def serve_index():
    html_file = "NexusCore.html" if os.path.exists(os.path.join(BASE_DIR, "NexusCore.html")) else "index.html"
    return send_from_directory(BASE_DIR, html_file)


@app.post("/api/login")
def api_login():
    data = request.get_json(force=True)
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    conn = get_db_connection()
    user = conn.execute(
        "SELECT staff_id, email, full_name, role, branch_id FROM staff_users WHERE lower(email) = ? AND password = ?",
        (email, password),
    ).fetchone()
    conn.close()

    if not user:
        return jsonify({"error": "Invalid Email or Password"}), 401

    return jsonify(dict(user))


@app.get("/api/state")
def api_state():
    conn = get_db_connection()
    state = {
        "staff_users": [dict(r) for r in conn.execute("SELECT staff_id, email, full_name, role, branch_id FROM staff_users").fetchall()],
        "customers": [dict(r) for r in conn.execute("SELECT * FROM customers").fetchall()],
        "accounts": [dict(r) for r in conn.execute("SELECT * FROM accounts").fetchall()],
        "transactions": [dict(r) for r in conn.execute("SELECT * FROM transactions ORDER BY rowid DESC").fetchall()],
        "loans": [dict(r) for r in conn.execute("SELECT * FROM loans").fetchall()],
        "complaints": [dict(r) for r in conn.execute("SELECT * FROM complaints ORDER BY rowid DESC").fetchall()],
        "audit_logs": [dict(r) for r in conn.execute("SELECT * FROM audit_logs ORDER BY rowid DESC LIMIT 100").fetchall()],
        "cards": [dict(r) for r in conn.execute("SELECT * FROM cards ORDER BY rowid DESC").fetchall()],
        "beneficiaries": [dict(r) for r in conn.execute("SELECT * FROM beneficiaries ORDER BY rowid DESC").fetchall()],
        "fixed_deposits": [dict(r) for r in conn.execute("SELECT * FROM fixed_deposits ORDER BY rowid DESC").fetchall()],
        "kyc_reviews": [dict(r) for r in conn.execute("SELECT k.*, c.full_name, c.cnic FROM kyc_reviews k JOIN customers c USING(customer_id) ORDER BY k.updated_at DESC").fetchall()],
        "branches": [dict(r) for r in conn.execute("SELECT b.*, (SELECT COUNT(*) FROM accounts a WHERE a.branch_id=b.branch_id) AS account_count, (SELECT COUNT(*) FROM staff_users s WHERE s.branch_id=b.branch_id) AS staff_count FROM branches b ORDER BY branch_name").fetchall()],
        "user_sessions": [dict(r) for r in conn.execute("SELECT * FROM user_sessions ORDER BY login_at DESC LIMIT 100").fetchall()],
    }
    conn.close()
    return jsonify(state)


@app.post("/api/staff")
def api_add_staff():
    data = request.get_json(force=True)
    full_name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    role = data.get("role") or "TELLER"
    branch_id = data.get("branch_id") or "BR-KHI-01"
    actor = data.get("actor") or "admin@dbms.pk"

    if not full_name or not email or not password:
        return jsonify({"error": "Name, email, and password are required."}), 400

    conn = get_db_connection()
    try:
        exists = conn.execute("SELECT 1 FROM staff_users WHERE lower(email) = ?", (email,)).fetchone()
        if exists:
            conn.close()
            return jsonify({"error": "Staff email already exists."}), 400

        cnt = conn.execute("SELECT COUNT(*) AS c FROM staff_users").fetchone()["c"]
        staff_id = f"STF-{cnt + 1:02d}"
        conn.execute(
            "INSERT INTO staff_users (staff_id, email, password, full_name, role, branch_id) VALUES (?, ?, ?, ?, ?, ?)",
            (staff_id, email, password, full_name, role, branch_id),
        )
        add_audit(conn.cursor(), "STAFF_ADDED", "staff_users", actor, f"Hired {full_name} ({email}) as {role}")
        conn.commit()
        conn.close()
        return jsonify({"success": True, "staff_id": staff_id})
    except Exception as exc:
        conn.rollback()
        conn.close()
        return jsonify({"error": str(exc)}), 400


@app.patch("/api/staff/<staff_id>")
def api_move_staff(staff_id):
    data = request.get_json(force=True)
    field = data.get("field")
    value = data.get("value")
    actor = data.get("actor") or "admin@dbms.pk"

    if field not in ("role", "branch_id"):
        return jsonify({"error": "Invalid field."}), 400

    conn = get_db_connection()
    staff = conn.execute("SELECT email, full_name FROM staff_users WHERE staff_id = ?", (staff_id,)).fetchone()
    if not staff:
        conn.close()
        return jsonify({"error": "Staff not found."}), 404
    if staff["email"] == "admin@dbms.pk" and field == "role":
        conn.close()
        return jsonify({"error": "Cannot modify root admin role."}), 400

    conn.execute(f"UPDATE staff_users SET {field} = ? WHERE staff_id = ?", (value, staff_id))
    add_audit(conn.cursor(), "STAFF_MOVED", "staff_users", actor, f"{staff['full_name']} {field} -> {value}")
    conn.commit()
    conn.close()
    return jsonify({"success": True})


@app.delete("/api/staff/<staff_id>")
def api_remove_staff(staff_id):
    actor = request.args.get("actor") or "admin@dbms.pk"
    conn = get_db_connection()
    staff = conn.execute("SELECT email, full_name FROM staff_users WHERE staff_id = ?", (staff_id,)).fetchone()
    if not staff:
        conn.close()
        return jsonify({"error": "Staff not found."}), 404
    if staff["email"] == "admin@dbms.pk":
        conn.close()
        return jsonify({"error": "Cannot delete root admin."}), 400

    conn.execute("DELETE FROM staff_users WHERE staff_id = ?", (staff_id,))
    add_audit(conn.cursor(), "STAFF_REMOVED", "staff_users", actor, f"Removed {staff['full_name']} ({staff['email']})")
    conn.commit()
    conn.close()
    return jsonify({"success": True})


@app.post("/api/accounts")
def api_create_account():
    data = request.get_json(force=True)
    full_name = (data.get("full_name") or "").strip()
    cnic = (data.get("cnic") or "").strip()
    phone = (data.get("phone") or "").strip()
    account_type = data.get("account_type") or "SAVINGS"
    branch_id = data.get("branch_id") or "BR-KHI-01"
    deposit = float(data.get("deposit") or 0)
    actor = data.get("actor") or "teller@dbms.pk"

    if deposit < 500:
        return jsonify({"error": "Minimum initial deposit is PKR 500."}), 400

    conn = get_db_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        existing = conn.execute("SELECT customer_id FROM customers WHERE cnic = ?", (cnic,)).fetchone()
        if existing:
            cust_id = existing["customer_id"]
        else:
            cust_id = f"CUST-{int(time.time() * 1000) % 9000 + 1000}"
            conn.execute(
                "INSERT INTO customers (customer_id, full_name, cnic, phone) VALUES (?, ?, ?, ?)",
                (cust_id, full_name, cnic, phone),
            )

        acc_id = f"ACC-{int(time.time() * 1000) % 9000 + 1000}"
        conn.execute(
            "INSERT INTO accounts (account_id, customer_id, branch_id, account_type, balance, status) VALUES (?, ?, ?, ?, ?, 'ACTIVE')",
            (acc_id, cust_id, branch_id, account_type, deposit),
        )
        txn_id = f"TXN-{int(time.time() * 1000) % 1000000}"
        conn.execute(
            "INSERT INTO transactions (txn_id, txn_type, from_account, to_account, amount, status) VALUES (?, 'DEPOSIT', 'VAULT', ?, ?, 'COMMITTED')",
            (txn_id, acc_id, deposit),
        )
        add_audit(conn.cursor(), "ACCOUNT_CREATED", "accounts", actor, f"Created {acc_id} for {full_name}")
        conn.commit()
        conn.close()
        return jsonify({"success": True, "account_id": acc_id})
    except Exception as exc:
        conn.rollback()
        conn.close()
        return jsonify({"error": str(exc)}), 400


@app.post("/api/loans")
def api_create_loan():
    data = request.get_json(force=True)
    account_id = data.get("account_id")
    loan_type = data.get("loan_type") or "AUTO_FINANCE"
    asset_info = data.get("asset_info") or ""
    principal = float(data.get("principal") or 0)
    tenure_months = int(data.get("tenure_months") or 48)

    conn = get_db_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        acc = conn.execute("SELECT balance FROM accounts WHERE account_id = ?", (account_id,)).fetchone()
        if not acc:
            raise ValueError("Account not found.")
        loan_id = f"LN-{int(time.time() * 1000) % 900 + 100}"
        conn.execute(
            "INSERT INTO loans (loan_id, account_id, loan_type, asset_info, principal, remaining, tenure_months) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (loan_id, account_id, loan_type, asset_info, principal, principal, tenure_months),
        )
        conn.execute("UPDATE accounts SET balance = balance + ? WHERE account_id = ?", (principal, account_id))
        conn.commit()
        conn.close()
        return jsonify({"success": True, "loan_id": loan_id})
    except Exception as exc:
        conn.rollback()
        conn.close()
        return jsonify({"error": str(exc)}), 400


@app.post("/api/complaints")
def api_create_complaint():
    data = request.get_json(force=True)
    ticket_id = f"CMP-{int(time.time() * 1000) % 900 + 100}"
    conn = get_db_connection()
    conn.execute(
        "INSERT INTO complaints (ticket_id, account_id, category, priority, description, status) VALUES (?, ?, ?, ?, ?, 'OPEN')",
        (
            ticket_id,
            data.get("account_id"),
            data.get("category") or "GENERAL",
            data.get("priority") or "MEDIUM",
            data.get("description") or "",
        ),
    )
    conn.commit()
    conn.close()
    return jsonify({"success": True, "ticket_id": ticket_id})


@app.post("/api/transfer")
def api_transfer():
    data = request.get_json(force=True)
    from_acc = data.get("from_account")
    to_acc = data.get("to_account")
    amount = float(data.get("amount") or 0)
    simulate_crash = bool(data.get("simulate_crash", False))

    txn_id = f"TXN-{int(time.time() * 1000) % 1000000}"
    conn = get_db_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        if amount <= 0:
            raise ValueError("Amount must be greater than 0.")
        if from_acc == to_acc:
            raise ValueError("Source and beneficiary accounts cannot be the same.")

        sender = conn.execute(
            "SELECT balance, status FROM accounts WHERE account_id = ?", (from_acc,)
        ).fetchone()
        receiver = conn.execute(
            "SELECT balance, status FROM accounts WHERE account_id = ?", (to_acc,)
        ).fetchone()

        if not sender or not receiver:
            raise ValueError("One or both accounts do not exist.")
        if sender["status"] != "ACTIVE" or receiver["status"] != "ACTIVE":
            raise ValueError("Account is FROZEN.")
        if sender["balance"] < amount:
            raise ValueError("Insufficient funds (CHECK balance >= 0).")

        conn.execute(
            "UPDATE accounts SET balance = balance - ? WHERE account_id = ?", (amount, from_acc)
        )

        if simulate_crash:
            raise RuntimeError("SIMULATED NETWORK CRASH MID-TRANSACTION!")

        conn.execute(
            "UPDATE accounts SET balance = balance + ? WHERE account_id = ?", (amount, to_acc)
        )

        conn.execute(
            """
            INSERT INTO transactions (txn_id, txn_type, from_account, to_account, amount, status)
            VALUES (?, 'TRANSFER', ?, ?, ?, 'COMMITTED')
            """,
            (txn_id, from_acc, to_acc, amount),
        )
        add_audit(conn.cursor(), "TXN_TRANSFER", "transactions", "SYSTEM", f"{txn_id}: {from_acc}->{to_acc} PKR {amount}")

        conn.commit()
        conn.close()
        return jsonify({"success": True, "txn_id": txn_id})

    except Exception as exc:
        conn.rollback()
        try:
            conn.execute(
                """
                INSERT INTO transactions (txn_id, txn_type, from_account, to_account, amount, status)
                VALUES (?, 'TRANSFER', ?, ?, ?, 'ROLLED_BACK')
                """,
                (txn_id, from_acc, to_acc, amount),
            )
            conn.commit()
        except Exception:
            pass
        conn.close()
        return jsonify({"success": False, "txn_id": txn_id, "error": str(exc)}), 400


# ---- Extended banking modules: cards, beneficiaries, term deposits, KYC, branches ----
def _new_id(prefix):
    return f"{prefix}-{int(time.time() * 1000)}-{int(time.time_ns() % 10000):04d}"


@app.post("/api/cards")
def api_issue_card():
    data = request.get_json(force=True)
    account_id = (data.get("account_id") or "").strip()
    card_type = (data.get("card_type") or "DEBIT").upper()
    network = (data.get("network") or "VISA").upper()
    if card_type not in ("DEBIT", "PREPAID", "CREDIT") or network not in ("VISA", "MASTERCARD", "PAYPAK"):
        return jsonify({"error": "Invalid card type or network."}), 400
    conn = get_db_connection()
    try:
        account = conn.execute("SELECT account_id FROM accounts WHERE account_id=?", (account_id,)).fetchone()
        if not account:
            return jsonify({"error": "Account not found."}), 404
        card_id = _new_id("CARD")
        # Demo token only: never store a real PAN or CVV in this application.
        masked_pan = f"**** **** **** {int(time.time_ns() % 10000):04d}"
        conn.execute(
            """INSERT INTO cards(card_id,account_id,card_type,network,masked_pan,expiry_month,expiry_year)
               VALUES(?,?,?,?,?,?,?)""",
            (card_id, account_id, card_type, network, masked_pan, 12, time.gmtime().tm_year + 4),
        )
        add_audit(conn.cursor(), "CARD_ISSUED", "cards", data.get("actor", "SYSTEM"), f"Issued {card_id} for {account_id}")
        conn.commit()
        return jsonify({"success": True, "card_id": card_id, "masked_pan": masked_pan})
    except Exception as exc:
        conn.rollback()
        return jsonify({"error": str(exc)}), 400
    finally:
        conn.close()


@app.patch("/api/cards/<card_id>")
def api_update_card(card_id):
    data = request.get_json(force=True)
    status = (data.get("status") or "").upper()
    if status not in ("ACTIVE", "BLOCKED"):
        return jsonify({"error": "Card status must be ACTIVE or BLOCKED."}), 400
    conn = get_db_connection()
    try:
        cur = conn.execute("UPDATE cards SET status=? WHERE card_id=?", (status, card_id))
        if not cur.rowcount:
            return jsonify({"error": "Card not found."}), 404
        add_audit(conn.cursor(), "CARD_STATUS_CHANGED", "cards", data.get("actor", "SYSTEM"), f"{card_id} -> {status}")
        conn.commit()
        return jsonify({"success": True})
    finally:
        conn.close()


@app.post("/api/beneficiaries")
def api_add_beneficiary():
    data = request.get_json(force=True)
    account_id = (data.get("account_id") or "").strip()
    name = (data.get("beneficiary_name") or "").strip()
    bank = (data.get("bank_name") or "").strip()
    iban = (data.get("iban") or "").replace(" ", "").upper()
    if not all((account_id, name, bank, iban)):
        return jsonify({"error": "Account, beneficiary name, bank and IBAN are required."}), 400
    if len(iban) < 15 or len(iban) > 34:
        return jsonify({"error": "IBAN length is invalid."}), 400
    conn = get_db_connection()
    try:
        bid = _new_id("BEN")
        conn.execute(
            """INSERT INTO beneficiaries(beneficiary_id,account_id,beneficiary_name,bank_name,iban,nickname)
               VALUES(?,?,?,?,?,?)""",
            (bid, account_id, name, bank, iban, (data.get("nickname") or "").strip()),
        )
        add_audit(conn.cursor(), "BENEFICIARY_ADDED", "beneficiaries", data.get("actor", "SYSTEM"), f"Added {name} for {account_id}")
        conn.commit()
        return jsonify({"success": True, "beneficiary_id": bid})
    except sqlite3.IntegrityError as exc:
        conn.rollback()
        return jsonify({"error": "Account not found or this IBAN is already saved for the account."}), 400
    finally:
        conn.close()


@app.patch("/api/beneficiaries/<beneficiary_id>")
def api_update_beneficiary(beneficiary_id):
    data = request.get_json(force=True)
    status = (data.get("status") or "").upper()
    if status not in ("ACTIVE", "DISABLED"):
        return jsonify({"error": "Status must be ACTIVE or DISABLED."}), 400
    conn = get_db_connection()
    try:
        cur = conn.execute("UPDATE beneficiaries SET status=? WHERE beneficiary_id=?", (status, beneficiary_id))
        if not cur.rowcount:
            return jsonify({"error": "Beneficiary not found."}), 404
        add_audit(conn.cursor(), "BENEFICIARY_STATUS_CHANGED", "beneficiaries", data.get("actor", "SYSTEM"), f"{beneficiary_id} -> {status}")
        conn.commit()
        return jsonify({"success": True})
    finally:
        conn.close()


@app.post("/api/fixed-deposits")
def api_create_fixed_deposit():
    data = request.get_json(force=True)
    account_id = (data.get("account_id") or "").strip()
    try:
        amount = float(data.get("principal") or 0)
        tenure = int(data.get("tenure_months") or 0)
        rate = float(data.get("annual_rate") or 0)
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid deposit amount, tenure or rate."}), 400
    if amount <= 0 or tenure <= 0 or rate < 0:
        return jsonify({"error": "Amount and tenure must be positive; rate cannot be negative."}), 400
    from datetime import date
    from calendar import monthrange
    today = date.today()
    month = today.month - 1 + tenure
    year = today.year + month // 12
    month = month % 12 + 1
    maturity_day = min(today.day, monthrange(year, month)[1])
    maturity = date(year, month, maturity_day).isoformat()
    conn = get_db_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        acc = conn.execute("SELECT balance,status FROM accounts WHERE account_id=?", (account_id,)).fetchone()
        if not acc:
            raise ValueError("Account not found.")
        if acc["status"] != "ACTIVE":
            raise ValueError("Account is not active.")
        if acc["balance"] < amount:
            raise ValueError("Insufficient funds.")
        fd_id = _new_id("FD")
        conn.execute("UPDATE accounts SET balance=balance-? WHERE account_id=?", (amount, account_id))
        conn.execute(
            """INSERT INTO fixed_deposits(fd_id,account_id,principal,tenure_months,annual_rate,maturity_date)
               VALUES(?,?,?,?,?,?)""",
            (fd_id, account_id, amount, tenure, rate, maturity),
        )
        txn_id = _new_id("TXN")
        conn.execute(
            """INSERT INTO transactions(txn_id,txn_type,from_account,to_account,amount,status)
               VALUES(?,'FIXED_DEPOSIT',?,NULL,?,'COMMITTED')""",
            (txn_id, account_id, amount),
        )
        add_audit(conn.cursor(), "FIXED_DEPOSIT_OPENED", "fixed_deposits", data.get("actor", "SYSTEM"), f"{fd_id}: PKR {amount}")
        conn.commit()
        return jsonify({"success": True, "fd_id": fd_id, "maturity_date": maturity})
    except Exception as exc:
        conn.rollback()
        return jsonify({"error": str(exc)}), 400
    finally:
        conn.close()


@app.patch("/api/fixed-deposits/<fd_id>")
def api_update_fixed_deposit(fd_id):
    data = request.get_json(force=True)
    status = (data.get("status") or "").upper()
    if status not in ("MATURED", "CLOSED"):
        return jsonify({"error": "Status must be MATURED or CLOSED."}), 400
    conn = get_db_connection()
    try:
        fd = conn.execute("SELECT * FROM fixed_deposits WHERE fd_id=?", (fd_id,)).fetchone()
        if not fd:
            return jsonify({"error": "Fixed deposit not found."}), 404
        if fd["status"] != "ACTIVE":
            return jsonify({"error": "Only active fixed deposits can be closed."}), 400
        conn.execute("UPDATE fixed_deposits SET status=? WHERE fd_id=?", (status, fd_id))
        if status == "CLOSED":
            conn.execute("UPDATE accounts SET balance=balance+? WHERE account_id=?", (fd["principal"], fd["account_id"]))
        add_audit(conn.cursor(), "FIXED_DEPOSIT_STATUS_CHANGED", "fixed_deposits", data.get("actor", "SYSTEM"), f"{fd_id} -> {status}")
        conn.commit()
        return jsonify({"success": True})
    except Exception as exc:
        conn.rollback()
        return jsonify({"error": str(exc)}), 400
    finally:
        conn.close()


@app.patch("/api/kyc/<customer_id>")
def api_update_kyc(customer_id):
    data = request.get_json(force=True)
    status = (data.get("status") or "").upper()
    risk = (data.get("risk_level") or "MEDIUM").upper()
    if status not in ("PENDING", "VERIFIED", "FLAGGED") or risk not in ("LOW", "MEDIUM", "HIGH"):
        return jsonify({"error": "Invalid KYC status or risk level."}), 400
    conn = get_db_connection()
    try:
        customer = conn.execute("SELECT customer_id FROM customers WHERE customer_id=?", (customer_id,)).fetchone()
        if not customer:
            return jsonify({"error": "Customer not found."}), 404
        conn.execute(
            """INSERT INTO kyc_reviews(review_id,customer_id,status,risk_level,notes,reviewed_by,updated_at)
               VALUES(?,?,?,?,?,?,CURRENT_TIMESTAMP)
               ON CONFLICT(customer_id) DO UPDATE SET status=excluded.status,risk_level=excluded.risk_level,
               notes=excluded.notes,reviewed_by=excluded.reviewed_by,updated_at=CURRENT_TIMESTAMP""",
            (_new_id("KYC"), customer_id, status, risk, data.get("notes", ""), data.get("actor", "")),
        )
        conn.execute("UPDATE customers SET kyc_status=? WHERE customer_id=?", (status, customer_id))
        add_audit(conn.cursor(), "KYC_STATUS_CHANGED", "kyc_reviews", data.get("actor", "SYSTEM"), f"{customer_id} -> {status}/{risk}")
        conn.commit()
        return jsonify({"success": True})
    finally:
        conn.close()


@app.get("/api/branches")
def api_branches():
    conn = get_db_connection()
    try:
        rows = conn.execute(
            """SELECT b.*,
               (SELECT COUNT(*) FROM accounts a WHERE a.branch_id=b.branch_id) AS account_count,
               (SELECT COUNT(*) FROM staff_users s WHERE s.branch_id=b.branch_id) AS staff_count
               FROM branches b ORDER BY branch_name"""
        ).fetchall()
        return jsonify([dict(row) for row in rows])
    finally:
        conn.close()


@app.post("/api/branches")
def api_add_branch():
    data = request.get_json(force=True)
    branch_id = (data.get("branch_id") or "").strip()
    name = (data.get("branch_name") or "").strip()
    city = (data.get("city") or "").strip()
    if not all((branch_id, name, city)):
        return jsonify({"error": "Branch ID, name and city are required."}), 400
    conn = get_db_connection()
    try:
        conn.execute(
            "INSERT INTO branches(branch_id,branch_name,city,country,address,phone) VALUES(?,?,?,?,?,?)",
            (branch_id, name, city, data.get("country", "Pakistan"), data.get("address", ""), data.get("phone", "")),
        )
        add_audit(conn.cursor(), "BRANCH_ADDED", "branches", data.get("actor", "SYSTEM"), f"Added {branch_id} - {name}")
        conn.commit()
        return jsonify({"success": True, "branch_id": branch_id})
    except sqlite3.IntegrityError:
        conn.rollback()
        return jsonify({"error": "Branch ID already exists."}), 400
    finally:
        conn.close()


@app.post("/api/sessions/<staff_id>/end")
def api_end_session(staff_id):
    conn = get_db_connection()
    try:
        cur = conn.execute(
            "UPDATE user_sessions SET status='ENDED', logout_at=CURRENT_TIMESTAMP WHERE staff_id=? AND status='ACTIVE'",
            (staff_id,),
        )
        conn.commit()
        return jsonify({"success": True, "ended_sessions": cur.rowcount})
    finally:
        conn.close()


if __name__ == "__main__":
    init_db()
    print("NexusCore Python + SQLite Server running at: http://127.0.0.1:5000")
    app.run(host="127.0.0.1", port=5000, debug=False)