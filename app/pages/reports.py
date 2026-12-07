import tkinter as tk
from tkinter import ttk
from datetime import date, datetime, timedelta

from .. import db
from ..errors import friendly
from ..i18n import t
from ..services import reports
from ..services.common import department_choices, employee_choices
from ..ui.crud import do_export
from ..ui.theme import C, font
from ..ui.widgets import BarChart, Card, DataTable, DonutChart, FlatButton, LineChart, ScrollFrame, display, show_error, show_info


class ReportsPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=C["bg"])
        sf = ScrollFrame(self)
        sf.pack(fill="both", expand=True)
        body = sf.body
        tk.Label(body, text=t("Reports & Analytics"), font=font(22, "bold"), bg=C["bg"], fg=C["text"]).pack(anchor="w", padx=24, pady=(18, 8))

        row = tk.Frame(body, bg=C["bg"])
        row.pack(fill="x", padx=24, pady=(0, 10))
        for i in range(3):
            row.grid_columnconfigure(i, weight=1, uniform="a")
        self.c1, self.c2, self.c3 = LineChart(row, height=210), BarChart(row, height=210), DonutChart(row, height=210)
        for i, (title, ch) in enumerate((("Monthly Net Payroll (USD)", self.c1), ("Average Performance Rating by Department", self.c2), ("Approved Leave Days by Type", self.c3))):
            card = Card(row)
            card.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 8, 0 if i == 2 else 0))
            tk.Label(card, text=t(title), bg=C["card"], fg=C["text"], font=font(11, "bold"), anchor="w").pack(fill="x", padx=14, pady=(10, 0))
            ch.pack(fill="both", expand=True, padx=8, pady=8)
        self.after(150, self.load_charts)

        ctl = Card(body)
        ctl.pack(fill="x", padx=24, pady=(0, 10))
        inner = tk.Frame(ctl, bg=C["card"])
        inner.pack(fill="x", padx=14, pady=12)
        self.rep_var = tk.StringVar(value=t(reports.REPORTS[0][0]))
        self.rep_map = {t(n): fn for n, fn in reports.REPORTS}
        self._lab(inner, "Report")
        ttk.Combobox(inner, textvariable=self.rep_var, values=list(self.rep_map), state="readonly", width=24).pack(side="left", padx=(0, 10))
        self.from_var = tk.StringVar(value=(date.today() - timedelta(days=92)).replace(day=1).isoformat())
        self.to_var = tk.StringVar(value=date.today().isoformat())
        self._lab(inner, "From")
        ttk.Entry(inner, textvariable=self.from_var, width=11).pack(side="left", padx=(0, 8))
        self._lab(inner, "To")
        ttk.Entry(inner, textvariable=self.to_var, width=11).pack(side="left", padx=(0, 10))
        self.dept_map = {t("All"): None}
        self.dept_map.update({lab: v for v, lab in department_choices()})
        self.dept_var = tk.StringVar(value=t("All"))
        self._lab(inner, "Department")
        ttk.Combobox(inner, textvariable=self.dept_var, values=list(self.dept_map), state="readonly", width=22).pack(side="left", padx=(0, 10))
        self.emp_map = {"—": None}
        self.emp_map.update({lab: v for v, lab in employee_choices(False)})
        self.emp_var = tk.StringVar(value="—")
        self._lab(inner, "Employee")
        ttk.Combobox(inner, textvariable=self.emp_var, values=list(self.emp_map), state="readonly", width=26).pack(side="left", padx=(0, 10))
        r2 = tk.Frame(ctl, bg=C["card"])
        r2.pack(fill="x", padx=14, pady=(0, 12))
        FlatButton(r2, t("Generate"), self.generate, "primary").pack(side="left")
        FlatButton(r2, t("Export Excel"), lambda: self.export("xlsx"), "outline").pack(side="left", padx=8)
        FlatButton(r2, t("Export PDF"), lambda: self.export("pdf"), "outline").pack(side="left")
        tk.Label(r2, text=t("Tip: 'Salary Statement' needs an employee; other reports can be filtered by department and dates."), bg=C["card"], fg=C["muted"], font=font(9)).pack(side="left", padx=14)

        self.holder = Card(body)
        self.holder.pack(fill="x", padx=24, pady=(0, 24))
        self.table = None
        self.title_lbl = tk.Label(self.holder, text="", bg=C["card"], fg=C["text"], font=font(13, "bold"), anchor="w")
        self.title_lbl.pack(fill="x", padx=14, pady=(10, 4))
        self.slot = tk.Frame(self.holder, bg=C["card"], height=360)
        self.slot.pack(fill="x", padx=4, pady=(0, 6))
        self.slot.pack_propagate(False)
        self.result = None
        self.generate()

    def _lab(self, parent, text):
        tk.Label(parent, text=t(text), bg=C["card"], fg=C["muted"], font=font(9, "bold")).pack(side="left", padx=(0, 4))

    def load_charts(self):
        try:
            pay = db.query("SELECT to_char(pp.period_month,'Mon') AS m, SUM(p.net_salary) AS total FROM payroll p JOIN payroll_periods pp ON pp.id=p.period_id "
                           "GROUP BY pp.period_month ORDER BY pp.period_month")
            self.c1.set_data([(r["m"], r["total"]) for r in pay])
            perf = db.query("SELECT d.name, ROUND(AVG(pf.rating),2) AS avg FROM performance pf JOIN employees e ON e.id=pf.employee_id "
                            "JOIN departments d ON d.id=e.department_id GROUP BY d.name ORDER BY d.name")
            self.c2.set_data([(r["name"].split(" ")[0], r["avg"]) for r in perf])
            lv = db.query("SELECT lt.name, SUM(lr.days) AS d FROM leave_requests lr JOIN leave_types lt ON lt.id=lr.leave_type_id WHERE lr.status='Approved' GROUP BY lt.name ORDER BY d DESC")
            self.c3.set_data([(r["name"], int(r["d"])) for r in lv])
        except Exception as e:
            show_error(friendly(e), self)

    def _params(self):
        def dt(v):
            try:
                return datetime.strptime(v.get().strip(), "%Y-%m-%d").date()
            except ValueError:
                return None
        return {"from": dt(self.from_var), "to": dt(self.to_var), "dept": self.dept_map.get(self.dept_var.get()), "employee": self.emp_map.get(self.emp_var.get())}

    def generate(self):
        fn = self.rep_map.get(self.rep_var.get())
        try:
            title, headers, rows = fn(self._params())
        except Exception as e:
            return show_error(friendly(e), self)
        self.result = (title, headers, rows)
        self.title_lbl.config(text="%s  —  %d %s" % (t(title.split(" - ")[0]) + (" - " + title.split(" - ", 1)[1] if " - " in title else ""), len(rows), t("records")))
        if self.table:
            self.table.destroy()
        cols = [("c%d" % i, h, max(70, min(200, len(h) * 10 + 20))) for i, h in enumerate(headers)]
        self.table = DataTable(self.slot, cols, height=12)
        self.table.pack(fill="both", expand=True)
        self.table.set_rows([{"c%d" % i: v for i, v in enumerate(r)} for r in rows])

    def export(self, kind):
        if not self.result:
            return
        title, headers, rows = self.result
        if kind == "xlsx":
            headers = [t(h) for h in headers]
        do_export(self, title, headers, [[display(v) if kind == "xlsx" and not isinstance(v, (int, float)) and hasattr(v, "isoformat") else v for v in r] for r in rows], kind)
