# Employee Management System (EMS)

Desktop application — Python · Tkinter · PostgreSQL 15 · psycopg 3. English / বাংলা.
Fictional company **Apex Horizon Technologies** with 34 employees and ~3 months of live-looking data
(attendance, leave, payroll, reviews, documents, audit trail). *All data is fictional demonstration data.*

Login: **admin / Admin@12345** (change it in *System Settings → Security*).

## Option A — Run in PyCharm
1. Install **PostgreSQL 15** and make sure it is running (Postgres.app, EDB installer or Homebrew all work).
2. Install **Python 3.10–3.12 from python.org** (it includes Tk 8.6; the old Apple/system Python's Tk is not suitable).
3. PyCharm → *Open* this folder → Settings → Project → Python Interpreter → *Add interpreter → Virtualenv* (new `.venv`).
4. Terminal in PyCharm: `pip install -r requirements.txt`
5. Copy `.env.example` to `.env` and put your PostgreSQL password after `DB_PASSWORD=`.
6. Create the database and demo data: `python setup_db.py` (re-run with `--reset` to rebuild demo data).
7. Run `main.py`.

## Option B — Install an app folder on the Desktop
In Terminal: `cd` into this folder and run `bash install_to_desktop.sh`.
It copies everything to `~/Desktop/EmployeeManagementSystem`, creates the virtual environment, asks for the
database password, builds the database and creates **Employee Management System.app** on your Desktop
(first launch: right-click → Open). Errors are written to `data/app.log`.

## What is inside
Dashboard (cards + charts, click a card to jump to the module) · Employees (profile view with attendance, leave,
payroll, reviews, documents) · Departments · Positions · Reporting Structure (org tree, change manager) ·
Attendance (manual entry + automatic check-in/out clock) · Leave (approve/reject, balances) · Payroll (periods, generate,
adjust, pay, history, salary-slip PDF) · Salary Components · Performance · Documents (upload/open) ·
Reports & Analytics (7 reports, PDF/Excel) · Audit Logs · Backup & Restore (pg_dump/pg_restore) · System Settings.

Every table supports search, filters, column sorting, add / edit / delete (where history rules allow) and PDF/Excel export.
Net Salary = Basic + Allowances + Bonus − Deductions (PostgreSQL NUMERIC, USD).

## Notes
* Credentials are read only from `.env` (never in source code). `.env` is git-ignored.
* Passwords are hashed (PBKDF2-SHA256, salted); 5 failed logins lock the account for 5 minutes.
* All SQL uses parameters. Multi-row changes (payroll, leave approval, seeding) run in transactions.
* Employees are never deleted — set status to Resigned/Terminated so history is preserved.
* PDF exports use English headings (standard PDF fonts cannot shape Bengali); Excel exports and the whole UI follow the selected language.
* Backup needs `pg_dump`/`pg_restore`; they are found automatically for Postgres.app, EDB and Homebrew, otherwise set the folder in *System Settings → Preferences*.
* Database roles are ready for future HR Manager / Department Manager / Employee logins (`users.role`).
