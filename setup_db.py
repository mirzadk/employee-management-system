"""Create the database, apply sql/schema.sql and load fictional demo data.

    python setup_db.py            # create + seed if empty
    python setup_db.py --reset    # DROP everything in the database and rebuild it (demo data returns)
"""
import sys
import psycopg
from psycopg import sql

from app import db
from app.config import db_params, SCHEMA_FILE
from app.seed import seed, DEFAULT_ADMIN


def main():
    reset = "--reset" in sys.argv
    p = db_params()
    print("Connecting to PostgreSQL at %s:%s as %s ..." % (p["host"], p["port"], p["user"]))
    try:
        admin = db.connect(dbname="postgres")
    except Exception as e:
        print("\nCould not connect:", str(e).strip().split("\n")[0])
        print("Check that PostgreSQL is running and DB_PASSWORD in .env is correct.")
        sys.exit(1)
    exists = admin.execute("SELECT 1 FROM pg_database WHERE datname=%s", (p["dbname"],)).fetchone()
    if not exists:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(p["dbname"])))
        print("Created database", p["dbname"])
    admin.close()

    conn = db.connect()
    if reset:
        conn.execute("DROP SCHEMA public CASCADE")
        conn.execute("CREATE SCHEMA public")
        print("Existing data removed.")
    has_tables = conn.execute("SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema='public' AND table_name='employees') AS t").fetchone()["t"]
    if not has_tables:
        script = "\n".join(l for l in SCHEMA_FILE.read_text(encoding="utf-8").splitlines() if not l.strip().startswith("--"))
        for stmt in script.split(";"):
            if stmt.strip():
                conn.execute(stmt)
        print("Schema created.")
    count = conn.execute("SELECT COUNT(*) AS n FROM employees").fetchone()["n"]
    if count == 0:
        with conn.transaction():
            with conn.cursor() as cur:
                info = seed(cur)
        print("Demo data loaded:", info)
    else:
        print("Database already contains %d employees - nothing seeded (use --reset to rebuild)." % count)
    conn.close()
    print("\nDone.  Start the app with:  python main.py")
    print("Login: %s / %s" % DEFAULT_ADMIN)


if __name__ == "__main__":
    main()
