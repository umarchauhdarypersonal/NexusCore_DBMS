NEXUSCORE BANKING DBMS — UI REFRESH BUILD

Included files
- app.py: Flask backend and SQLite initialization
- NexusCore.html: refreshed responsive banking dashboard UI
- nexuscore.db: supplied SQLite database snapshot
- NexusCore Schema.sql: SQL schema export

Run locally
1. Install Python 3.9 or newer.
2. Open PowerShell in this folder.
3. Install Flask:  python -m pip install flask
4. Start app:     python app.py
5. Open browser:  http://127.0.0.1:5000

Demo login (from the supplied project)
Email:    admin@dbms.pk
Password: Admin@_123

UI improvements
- Refined navy banking sidebar with clearer navigation hierarchy
- Updated login screen with a premium blue/teal visual theme
- More consistent cards, borders, spacing, forms, buttons and table styling
- Improved hover/focus states and responsive layout for smaller screens
- Kept existing page sections, API calls, database and application logic intact

Note
This is an educational/demo banking project, not a production banking system.
Do not use real customer data or deploy publicly without proper password hashing,
authorization checks, CSRF/session controls, encryption, audit hardening, backups,
monitoring and a security review.
