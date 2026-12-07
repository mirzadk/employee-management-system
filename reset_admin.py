"""Reset (or create) the administrator login.   Usage:  python reset_admin.py
Result: username  admin   password  Admin@12345"""
from app import db
from app.config import db_params
from app.security import hash_password

USER, PASSWORD = "admin", "Admin@12345"

p = db_params()
print("Database: %s on %s:%s (user %s)" % (p["dbname"], p["host"], p["port"], p["user"]))
try:
    conn = db.connect()
    users = conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"]
    emps = conn.execute("SELECT COUNT(*) AS n FROM employees").fetchone()["n"]
except Exception as e:
    print("\nProblem:", str(e).strip().split("\n")[0])
    print("If it says a table does not exist, run:  python setup_db.py   (check DB_NAME and DB_PASSWORD in .env first)")
    raise SystemExit(1)
print("Found %d user(s) and %d employee(s)." % (users, emps))
h = hash_password(PASSWORD)
cur = conn.execute("UPDATE users SET password_hash=%s, failed_attempts=0, locked_until=NULL, is_active=TRUE, role='Admin' WHERE username=%s", (h, USER))
if cur.rowcount == 0:
    conn.execute("INSERT INTO users (username, password_hash, full_name, role, language) VALUES (%s,%s,'System Administrator','Admin','en')", (USER, h))
    print("Admin user was missing - created.")
else:
    print("Admin password reset.")
print("\nLogin now with:  %s / %s" % (USER, PASSWORD))
