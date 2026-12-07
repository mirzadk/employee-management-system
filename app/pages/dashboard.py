import tkinter as tk
from datetime import date, datetime, timedelta

from .. import db
from ..errors import friendly
from ..i18n import t
from ..ui.theme import C, font
from ..ui.widgets import BarChart, Card, DonutChart, FlatButton, LineChart, ScrollFrame, StatCard, fmt_money, fmt_money0, show_error


class DashboardPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=C["bg"])
        self.app = app
        sf = ScrollFrame(self)
        sf.pack(fill="both", expand=True)
        self.body = sf.body
        try:
            self.build()
        except Exception as e:
            show_error(friendly(e), self)

    def build(self):
        b = self.body
        q = db.query_one
        total = q("SELECT COUNT(*) AS n FROM employees")["n"]
        active = q("SELECT COUNT(*) AS n FROM employees WHERE status='Active'")["n"]
        depts = q("SELECT COUNT(*) AS n FROM departments WHERE is_active")["n"]
        ref = q("SELECT MAX(att_date) AS d FROM attendance WHERE att_date <= CURRENT_DATE")["d"] or date.today()
        att = {r["status"]: r["n"] for r in db.query("SELECT status, COUNT(*) AS n FROM attendance WHERE att_date=%s GROUP BY status", (ref,))}
        expected = q("SELECT COUNT(*) AS n FROM employees WHERE status IN ('Active','On Leave') AND join_date <= %s AND (end_date IS NULL OR end_date >= %s)", (ref, ref))["n"]
        present = att.get("Present", 0) + att.get("Late", 0) + att.get("Half Day", 0)
        absent = att.get("Absent", 0) + max(0, expected - sum(att.values()))
        late = att.get("Late", 0)
        pending = q("SELECT COUNT(*) AS n FROM leave_requests WHERE status='Pending'")["n"]
        pay = db.query("SELECT pp.period_month, SUM(p.net_salary) AS total, COUNT(*) AS n, COUNT(*) FILTER (WHERE p.payment_status='Paid') AS paid "
                       "FROM payroll_periods pp JOIN payroll p ON p.period_id=pp.id GROUP BY pp.id ORDER BY pp.period_month DESC LIMIT 6")
        latest = pay[0] if pay else None
        user = self.app.user["full_name"]

        head = tk.Frame(b, bg=C["bg"])
        head.pack(fill="x", padx=24, pady=(20, 4))
        tk.Label(head, text=t("Dashboard"), font=font(24, "bold"), bg=C["bg"], fg=C["text"]).pack(anchor="w")
        company = db.scalar("SELECT name FROM company", default="")
        tk.Label(head, text="%s  •  %s" % (company, datetime.now().strftime("%A, %B %d, %Y")), font=font(11), bg=C["bg"], fg=C["muted"]).pack(anchor="w")

        grid = tk.Frame(b, bg=C["bg"])
        grid.pack(fill="x", padx=24, pady=12)
        for i in range(4):
            grid.grid_columnconfigure(i, weight=1, uniform="s")
        dstr = ref.strftime("%a, %b %d")
        cards = [
            (t("Total Employees"), str(total), t("All records"), C["primary"], "☺", "employees"),
            (t("Active Employees"), str(active), "%d %s" % (total - active, t("inactive / on leave")), C["success"], "✓", "employees"),
            (t("Departments"), str(depts), t("Active departments"), C["info"], "▥", "departments"),
            (t("Pending Leave Requests"), str(pending), t("Awaiting review"), C["warning"], "◐", "leave"),
            (t("Present Employees"), str(present), dstr, C["teal"], "◷", "attendance"),
            (t("Absent Employees"), str(absent), dstr, C["danger"], "✕", "attendance"),
            (t("Late Employees"), str(late), dstr, C["pink"], "!", "attendance"),
            (t("Monthly Payroll"), fmt_money0(latest["total"]) if latest else "$0", latest["period_month"].strftime("%B %Y") if latest else "—", C["violet"], "$", "payroll"),
        ]
        for i, (ti, v, sub, col, sym, page) in enumerate(cards):
            StatCard(grid, ti, v, sub, col, sym, lambda p=page: self.app.navigate(p)).grid(row=i // 4, column=i % 4, sticky="nsew", padx=6, pady=6)

        r1 = tk.Frame(b, bg=C["bg"])
        r1.pack(fill="x", padx=24, pady=4)
        r1.grid_columnconfigure(0, weight=3, uniform="c")
        r1.grid_columnconfigure(1, weight=2, uniform="c")
        self._chart(r1, 0, "Employees by Department", lambda c: BarChart(c, height=250),
                    [(r["name"].split(" ")[0], r["cnt"]) for r in db.query(
                        "SELECT d.name, COUNT(e.id) AS cnt FROM departments d LEFT JOIN employees e ON e.department_id=d.id AND e.status IN ('Active','On Leave') "
                        "WHERE d.is_active GROUP BY d.id ORDER BY cnt DESC")])
        self._chart(r1, 1, "Attendance Today (%s)" % dstr, lambda c: DonutChart(c, height=250),
                    [(k, v) for k, v in (("Present", att.get("Present", 0)), ("Late", late), ("Half Day", att.get("Half Day", 0)), ("Leave", att.get("Leave", 0)), ("Absent", absent)) if v])

        r2 = tk.Frame(b, bg=C["bg"])
        r2.pack(fill="x", padx=24, pady=4)
        r2.grid_columnconfigure(0, weight=1, uniform="d")
        r2.grid_columnconfigure(1, weight=1, uniform="d")
        trend = db.query("SELECT att_date, COUNT(*) FILTER (WHERE status IN ('Present','Late','Half Day')) * 100.0 / COUNT(*) AS pct FROM attendance "
                         "WHERE att_date >= %s GROUP BY att_date ORDER BY att_date", (ref - timedelta(days=20),))
        self._chart(r2, 0, "Attendance Rate – Last Working Days (%)", lambda c: LineChart(c, height=240, ymin=0, suffix="%"),
                    [(r["att_date"].strftime("%d %b"), round(float(r["pct"]), 1)) for r in trend])
        self._chart(r2, 1, "Monthly Payroll Summary (USD)", lambda c: BarChart(c, height=240, money=True, color=C["violet"]),
                    [(r["period_month"].strftime("%b %Y"), r["total"]) for r in reversed(pay)])

        r3 = tk.Frame(b, bg=C["bg"])
        r3.pack(fill="x", padx=24, pady=(4, 24))
        r3.grid_columnconfigure(0, weight=1, uniform="e")
        r3.grid_columnconfigure(1, weight=1, uniform="e")
        self._list(r3, 0, "Pending Leave Requests", db.query(
            "SELECT e.first_name || ' ' || e.last_name AS a, lt.name || ' · ' || to_char(lr.start_date,'Mon DD') || ' – ' || to_char(lr.end_date,'Mon DD') AS b "
            "FROM leave_requests lr JOIN employees e ON e.id=lr.employee_id JOIN leave_types lt ON lt.id=lr.leave_type_id WHERE lr.status='Pending' ORDER BY lr.start_date LIMIT 6"),
            "leave", C["warning"])
        self._list(r3, 1, "Recent Activities", db.query(
            "SELECT COALESCE(details, action) AS a, to_char(created_at,'Mon DD HH24:MI') || ' · ' || username || ' · ' || COALESCE(module,'') AS b FROM audit_logs "
            "ORDER BY created_at DESC LIMIT 6"), "audit", C["primary"])

    def _chart(self, parent, col, title, factory, data):
        card = Card(parent)
        card.grid(row=0, column=col, sticky="nsew", padx=6, pady=6)
        head = t(title.split(" (")[0]) + ("" if " (" not in title else " (" + title.split(" (", 1)[1])
        tk.Label(card, text=head, bg=C["card"], fg=C["text"], font=font(12, "bold"), anchor="w").pack(fill="x", padx=16, pady=(12, 0))
        ch = factory(card)
        ch.pack(fill="both", expand=True, padx=10, pady=10)
        ch.set_data(data)

    def _list(self, parent, col, title, rows, page, color):
        card = Card(parent)
        card.grid(row=0, column=col, sticky="nsew", padx=6, pady=6)
        top = tk.Frame(card, bg=C["card"])
        top.pack(fill="x", padx=16, pady=(12, 4))
        tk.Label(top, text=t(title), bg=C["card"], fg=C["text"], font=font(12, "bold")).pack(side="left")
        FlatButton(top, t("View all"), lambda: self.app.navigate(page), "secondary", pady=3).pack(side="right")
        if not rows:
            tk.Label(card, text=t("Nothing to show."), bg=C["card"], fg=C["muted"], font=font(10)).pack(padx=16, pady=16)
        for r in rows:
            row = tk.Frame(card, bg=C["card"])
            row.pack(fill="x", padx=16, pady=5)
            tk.Label(row, text="●", fg=color, bg=C["card"], font=font(9)).pack(side="left", padx=(0, 8))
            col_ = tk.Frame(row, bg=C["card"])
            col_.pack(side="left", fill="x", expand=True)
            tk.Label(col_, text=str(r["a"]), bg=C["card"], fg=C["text"], font=font(10, "bold"), anchor="w", wraplength=420, justify="left").pack(fill="x")
            tk.Label(col_, text=str(r["b"]), bg=C["card"], fg=C["muted"], font=font(9), anchor="w").pack(fill="x")
        tk.Frame(card, bg=C["card"], height=8).pack()
