BEGIN TRANSACTION;
CREATE TABLE accounts (
            account_id TEXT PRIMARY KEY,
            customer_id TEXT NOT NULL,
            branch_id TEXT NOT NULL,
            account_type TEXT NOT NULL,
            balance REAL NOT NULL CHECK (balance >= 0),
            status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'FROZEN')),
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
        );
INSERT INTO "accounts" VALUES('ACC-9001','CUST-1001','BR-KHI-01','SAVINGS',850000.0,'ACTIVE');
CREATE TABLE audit_logs (
            log_id TEXT PRIMARY KEY,
            event TEXT NOT NULL,
            table_name TEXT NOT NULL,
            actor TEXT NOT NULL,
            details TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
CREATE TABLE beneficiaries (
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
CREATE TABLE branches (
            branch_id TEXT PRIMARY KEY,
            branch_name TEXT NOT NULL,
            city TEXT NOT NULL,
            country TEXT NOT NULL DEFAULT 'Pakistan',
            address TEXT DEFAULT '',
            phone TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK(status IN ('ACTIVE','CLOSED'))
        );
INSERT INTO "branches" VALUES('BR-KHI-01','Karachi Main','Karachi','Pakistan','','','ACTIVE');
INSERT INTO "branches" VALUES('BR-LHR-02','Lahore Gulberg','Lahore','Pakistan','','','ACTIVE');
INSERT INTO "branches" VALUES('BR-ISB-03','Islamabad Blue Area','Islamabad','Pakistan','','','ACTIVE');
CREATE TABLE cards (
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
CREATE TABLE complaints (
            ticket_id TEXT PRIMARY KEY,
            account_id TEXT NOT NULL,
            category TEXT NOT NULL,
            priority TEXT NOT NULL,
            description TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'OPEN'
        );
CREATE TABLE customers (
            customer_id TEXT PRIMARY KEY,
            full_name TEXT NOT NULL,
            cnic TEXT UNIQUE NOT NULL,
            phone TEXT NOT NULL
        , kyc_status TEXT NOT NULL DEFAULT 'PENDING', created_at TEXT);
INSERT INTO "customers" VALUES('CUST-1001','Zainab Tariq','42101-8834912-4','0300-8219401','PENDING',NULL);
CREATE TABLE fixed_deposits (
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
CREATE TABLE kyc_reviews (
            review_id TEXT PRIMARY KEY,
            customer_id TEXT NOT NULL UNIQUE,
            status TEXT NOT NULL DEFAULT 'PENDING' CHECK(status IN ('PENDING','VERIFIED','FLAGGED')),
            risk_level TEXT NOT NULL DEFAULT 'MEDIUM' CHECK(risk_level IN ('LOW','MEDIUM','HIGH')),
            notes TEXT DEFAULT '',
            reviewed_by TEXT DEFAULT '',
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(customer_id) REFERENCES customers(customer_id)
        );
INSERT INTO "kyc_reviews" VALUES('KYC-CUST-1001','CUST-1001','PENDING','MEDIUM','','','2026-11-30 12:23:02');
CREATE TABLE loans (
            loan_id TEXT PRIMARY KEY,
            account_id TEXT NOT NULL,
            loan_type TEXT NOT NULL,
            asset_info TEXT,
            principal REAL NOT NULL,
            remaining REAL NOT NULL,
            tenure_months INTEGER NOT NULL,
            FOREIGN KEY (account_id) REFERENCES accounts(account_id)
        );
CREATE TABLE staff_users (
            staff_id TEXT PRIMARY KEY,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            full_name TEXT NOT NULL,
            role TEXT NOT NULL CHECK (role IN ('SYS_DBA', 'MANAGER', 'TELLER', 'AUDITOR')),
            branch_id TEXT NOT NULL
        );
INSERT INTO "staff_users" VALUES('STF-01','admin@dbms.pk','Admin@_123','Chief System Admin','SYS_DBA','HQ-KHI');
CREATE TABLE transactions (
            txn_id TEXT PRIMARY KEY,
            txn_type TEXT NOT NULL,
            from_account TEXT,
            to_account TEXT,
            amount REAL NOT NULL,
            status TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
CREATE TABLE user_sessions (
            session_id TEXT PRIMARY KEY,
            staff_id TEXT NOT NULL,
            login_at TEXT DEFAULT CURRENT_TIMESTAMP,
            logout_at TEXT,
            ip_address TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK(status IN ('ACTIVE','ENDED','REVOKED')),
            FOREIGN KEY(staff_id) REFERENCES staff_users(staff_id)
        );
COMMIT;