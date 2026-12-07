"""Employee Management System - entry point."""
import sys
import tkinter as tk
from tkinter import messagebox


def check_database():
    from app import db
    try:
        db.query("SELECT 1 FROM users LIMIT 1")
        return None
    except Exception as e:
        return str(e).strip().split("\n")[0]


def main():
    err = check_database()
    if err:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(
            "Database not ready",
            "Could not open the database:\n\n%s\n\nChecklist:\n1. PostgreSQL is running\n2. DB_PASSWORD is set in the .env file\n"
            "3. You ran:  python setup_db.py" % err)
        sys.exit(1)
    from app.ui.app import App
    from app.i18n import set_language
    from app.services.common import get_setting
    try:
        set_language(get_setting("default_language", "en"))
    except Exception:
        pass
    App().mainloop()


if __name__ == "__main__":
    main()
