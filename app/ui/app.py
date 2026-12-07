import tkinter as tk
from tkinter import ttk
from datetime import datetime, timedelta

from .. import db, session
from ..config import APP_NAME
from ..i18n import t, set_language, get_language
from ..security import verify_password
from ..services.common import get_setting
from .theme import C, font, apply_style
from .widgets import FlatButton, show_error, MAC

NAV = [
    ("dashboard", "Dashboard", "▦"), ("employees", "Employees", "☺"), ("departments", "Departments", "▥"), ("positions", "Positions", "◈"),
    ("structure", "Reporting Structure", "⌬"), ("attendance", "Attendance", "◷"), ("leave", "Leave Management", "◐"),
    ("payroll", "Payroll", "$"), ("components", "Salary Components", "≡"), ("performance", "Performance", "★"),
    ("documents", "Documents", "❏"), ("reports", "Reports & Analytics", "▤"), ("audit", "Audit Logs", "☰"),
    ("backup", "Backup & Restore", "⬒"), ("settings", "System Settings", "⚙"),
]


def page_class(key):
    from ..pages.dashboard import DashboardPage
    from ..pages.employees import EmployeesPage
    from ..pages.org import DepartmentsPage, PositionsPage, StructurePage
    from ..pages.attendance import AttendancePage
    from ..pages.leave import LeavePage
    from ..pages.payroll import PayrollPage, SalaryComponentsPage
    from ..pages.performance import PerformancePage, DocumentsPage
    from ..pages.reports import ReportsPage
    from ..pages.system import AuditPage, BackupPage, SettingsPage
    return {"dashboard": DashboardPage, "employees": EmployeesPage, "departments": DepartmentsPage, "positions": PositionsPage,
            "structure": StructurePage, "attendance": AttendancePage, "leave": LeavePage, "payroll": PayrollPage,
            "components": SalaryComponentsPage, "performance": PerformancePage, "documents": DocumentsPage,
            "reports": ReportsPage, "audit": AuditPage, "backup": BackupPage, "settings": SettingsPage}[key]


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        self.geometry("1380x860")
        self.minsize(1120, 700)
        apply_style(self)
        self.user = None
        self.current = "dashboard"
        self.page = None
        self.nav_items = {}
        self.root_frame = None
        self.show_login()

    # ---- login ---------------------------------------------------------------------------
    def _reset(self):
        if self.root_frame is not None:
            self.root_frame.destroy()
        self.root_frame = tk.Frame(self, bg=C["bg"])
        self.root_frame.pack(fill="both", expand=True)
        return self.root_frame

    def show_login(self):
        session.state["user"] = None
        self.user = None
        root = self._reset()
        left = tk.Frame(root, bg=C["sidebar"], width=480)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        tk.Label(left, text="◆", fg="#818cf8", bg=C["sidebar"], font=font(46, "bold")).pack(pady=(150, 6))
        tk.Label(left, text=t(APP_NAME), fg="white", bg=C["sidebar"], font=font(24, "bold"), wraplength=380, justify="center").pack()
        tk.Label(left, text=t("Manage people, attendance, leave and payroll in one place."), fg="#94a3b8", bg=C["sidebar"], font=font(12), wraplength=340, justify="center").pack(pady=14)
        try:
            company = db.scalar("SELECT name FROM company", default="")
        except Exception:
            company = ""
        tk.Label(left, text=company, fg="#818cf8", bg=C["sidebar"], font=font(12, "bold")).pack(side="bottom", pady=30)

        right = tk.Frame(root, bg=C["bg"])
        right.pack(side="left", fill="both", expand=True)
        box = tk.Frame(right, bg=C["card"], highlightthickness=1, highlightbackground=C["border"])
        box.place(relx=0.5, rely=0.5, anchor="center", width=400)
        tk.Label(box, text=t("Welcome back"), font=font(22, "bold"), bg=C["card"], fg=C["text"]).pack(anchor="w", padx=32, pady=(32, 2))
        tk.Label(box, text=t("Sign in with your administrator account"), font=font(11), bg=C["card"], fg=C["muted"]).pack(anchor="w", padx=32, pady=(0, 18))
        self.u_var, self.p_var = tk.StringVar(value="admin"), tk.StringVar()
        for label, var, show in (("Username", self.u_var, ""), ("Password", self.p_var, "•")):
            tk.Label(box, text=t(label), font=font(10, "bold"), bg=C["card"], fg=C["muted"]).pack(anchor="w", padx=32)
            e = ttk.Entry(box, textvariable=var, show=show, font=font(12))
            e.pack(fill="x", padx=32, pady=(3, 12))
            e.bind("<Return>", lambda ev: self.do_login())
            if label == "Password":
                self.p_entry = e
        self.msg = tk.Label(box, text="", fg=C["danger"], bg=C["card"], font=font(10), wraplength=330, justify="left")
        self.msg.pack(anchor="w", padx=32)
        FlatButton(box, t("Sign In"), self.do_login, "primary", pady=10).pack(fill="x", padx=32, pady=(8, 6))
        lang = tk.Frame(box, bg=C["card"])
        lang.pack(pady=(4, 6))
        for code, name in (("en", "English"), ("bn", "বাংলা")):
            FlatButton(lang, name, lambda c=code: self.set_lang(c, login=True), "secondary" if get_language() == code else "outline", pady=4).pack(side="left", padx=4)
        self.hint = tk.Label(box, text="", fg=C["muted"], bg=C["card"], font=font(9), wraplength=330)
        self.hint.pack(pady=(4, 24))
        try:
            row = db.query_one("SELECT password_hash FROM users WHERE username='admin'")
            if row and verify_password("Admin@12345", row["password_hash"]):
                self.hint.config(text=t("Demo account: admin / Admin@12345 (change it in System Settings → Security)"))
        except Exception:
            pass
        self.p_entry.focus_set()

    def do_login(self):
        u, p = self.u_var.get().strip(), self.p_var.get()
        if not u or not p:
            return self.msg.config(text=t("Enter username and password."))
        try:
            row = db.query_one("SELECT * FROM users WHERE username=%s", (u,))
            now = datetime.now()
            if row and row["locked_until"] and row["locked_until"] > now:
                return self.msg.config(text=t("Account temporarily locked. Try again in a few minutes."))
            if not row or not row["is_active"] or not verify_password(p, row["password_hash"]):
                if row:
                    n = row["failed_attempts"] + 1
                    lock = now + timedelta(minutes=5) if n >= 5 else None
                    db.execute("UPDATE users SET failed_attempts=%s, locked_until=%s WHERE id=%s", (0 if lock else n, lock, row["id"]))
                    session.state["user"] = {"id": row["id"], "username": row["username"]}
                    session.audit("LOGIN_FAILED", "Authentication", row["id"], "Failed sign-in attempt")
                    session.state["user"] = None
                return self.msg.config(text=t("Invalid username or password."))
            db.execute("UPDATE users SET failed_attempts=0, locked_until=NULL, last_login=NOW() WHERE id=%s", (row["id"],))
            session.state["user"] = row
            self.user = row
            session.audit("LOGIN", "Authentication", row["id"], "Administrator signed in")
            set_language(row["language"])
            self.show_shell()
        except Exception as e:
            from ..errors import friendly
            self.msg.config(text=friendly(e))

    # ---- shell -----------------------------------------------------------------------------
    def show_shell(self):
        root = self._reset()
        side = tk.Frame(root, bg=C["sidebar"], width=250)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        logo = tk.Frame(side, bg=C["sidebar"])
        logo.pack(fill="x", padx=20, pady=(22, 16))
        tk.Label(logo, text="◆", fg="#818cf8", bg=C["sidebar"], font=font(20, "bold")).pack(side="left")
        tk.Label(logo, text="  EMS", fg="white", bg=C["sidebar"], font=font(17, "bold")).pack(side="left")
        tk.Label(logo, text=t("Employee Management"), fg="#64748b", bg=C["sidebar"], font=font(9)).pack(side="left", padx=8, pady=(6, 0))
        self.nav_items = {}
        for key, label, icon in NAV:
            row = tk.Frame(side, bg=C["sidebar"], cursor="pointinghand" if MAC else "hand2")
            row.pack(fill="x", padx=12, pady=1)
            ic = tk.Label(row, text=icon, bg=C["sidebar"], fg="#94a3b8", font=font(13), width=3)
            ic.pack(side="left", pady=7)
            tx = tk.Label(row, text=t(label), bg=C["sidebar"], fg="#cbd5e1", font=font(11, "bold" if False else "normal"), anchor="w")
            tx.pack(side="left", fill="x", expand=True)
            for w in (row, ic, tx):
                w.bind("<Button-1>", lambda e, k=key: self.navigate(k))
                w.bind("<Enter>", lambda e, k=key: self._hover(k, True))
                w.bind("<Leave>", lambda e, k=key: self._hover(k, False))
            self.nav_items[key] = (row, ic, tx)
        tk.Label(side, text="v1.0  •  Demo data", bg=C["sidebar"], fg="#475569", font=font(9)).pack(side="bottom", pady=12)

        main = tk.Frame(root, bg=C["bg"])
        main.pack(side="left", fill="both", expand=True)
        top = tk.Frame(main, bg=C["card"], highlightthickness=1, highlightbackground=C["border"])
        top.pack(fill="x")
        inner = tk.Frame(top, bg=C["card"])
        inner.pack(fill="x", padx=24, pady=10)
        self.top_title = tk.Label(inner, text="", bg=C["card"], fg=C["text"], font=font(13, "bold"))
        self.top_title.pack(side="left")
        right = tk.Frame(inner, bg=C["card"])
        right.pack(side="right")
        tk.Label(right, text="%s  •  %s" % (self.user["full_name"], self.user["role"]), bg=C["card"], fg=C["muted"], font=font(10)).pack(side="left", padx=(0, 14))
        for code, name in (("en", "EN"), ("bn", "বাংলা")):
            FlatButton(right, name, lambda c=code: self.set_lang(c), "primary" if get_language() == code else "outline", pady=4, padx=10).pack(side="left", padx=2)
        FlatButton(right, t("Sign Out"), self.sign_out, "danger", pady=4).pack(side="left", padx=(12, 0))
        self.content = tk.Frame(main, bg=C["bg"])
        self.content.pack(fill="both", expand=True)
        self.navigate(self.current)

    def _hover(self, key, on):
        if key == self.current:
            return
        bg = C["sidebar_hover"] if on else C["sidebar"]
        for w in self.nav_items[key]:
            w.config(bg=bg)

    def navigate(self, key):
        self.current = key
        for k, widgets in self.nav_items.items():
            active = k == key
            bg = C["sidebar_active"] if active else C["sidebar"]
            widgets[0].config(bg=bg)
            widgets[1].config(bg=bg, fg="white" if active else "#94a3b8")
            widgets[2].config(bg=bg, fg="white" if active else "#cbd5e1")
        if self.page is not None:
            self.page.destroy()
        label = next(l for k, l, _ in NAV if k == key)
        self.top_title.config(text=t(label))
        try:
            cls = page_class(key)
            self.page = cls(self.content, self)
            self.page.pack(fill="both", expand=True)
        except Exception as e:
            from ..errors import friendly
            show_error(friendly(e), self)

    def set_lang(self, code, login=False):
        set_language(code)
        if login:
            return self.show_login()
        try:
            db.execute("UPDATE users SET language=%s WHERE id=%s", (code, self.user["id"]))
        except Exception:
            pass
        self.page = None
        self.show_shell()

    def sign_out(self):
        session.audit("LOGOUT", "Authentication", self.user["id"], "Administrator signed out")
        self.page = None
        self.show_login()
