import tkinter as tk
from tkinter import ttk, filedialog
from datetime import date, datetime
from decimal import Decimal

from .. import db, session
from ..errors import friendly
from ..i18n import t
from ..services import exports
from ..services.common import get_setting
from ..services.payroll_calc import compute, money
from ..services.system import open_path
from ..ui.crud import CrudPage, do_export
from ..ui.theme import C, font
from ..ui.widgets import Card, DataTable, FlatButton, FormDialog, confirm, fmt_money, show_error, show_info

METHODS = [(m, m) for m in ("Bank Transfer", "Cash", "Cheque")]


class SalaryComponentsPage(CrudPage):
    title = "Salary Components"
    module = "Salary Components"
    table = "salary_components"
    add_label = "Add Component"
    columns = [("name", "Component", 240), ("component_type", "Type", 100), ("calc_type", "Calculation", 100),
               ("value", "Value", 90, "e"), ("is_active", "Active", 70, "center")]

    def fetch(self, search, f):
        w = db.Where()
        if search:
            w.add("name ILIKE %s", db.like(search))
        return db.query("SELECT * FROM salary_components %s ORDER BY component_type, name" % w.sql(), w.params)

    def fields(self, row=None):
        T = [(x, x) for x in ("Allowance", "Deduction", "Bonus")]
        return [{"name": "name", "label": "Component Name", "required": True, "maxlen": 80},
                {"name": "component_type", "label": "Type", "type": "choice", "choices": T, "required": True},
                {"name": "calc_type", "label": "Calculation", "type": "choice", "choices": [("Fixed", "Fixed"), ("Percent", "Percent")], "required": True},
                {"name": "value", "label": "Value (USD or %)", "type": "decimal", "required": True},
                {"name": "is_active", "label": "Active", "type": "check"}]

    def defaults(self):
        return {"is_active": True, "calc_type": "Fixed", "component_type": "Allowance"}

    def validate(self, data, row_id):
        if data["calc_type"] == "Percent" and data["value"] > 100:
            raise ValueError("A percentage cannot exceed 100.")


class PayrollPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=C["bg"])
        self.app = app
        self.mode = "payroll"
        head = tk.Frame(self, bg=C["bg"])
        head.pack(fill="x", padx=24, pady=(18, 8))
        tk.Label(head, text=t("Payroll Management"), font=font(22, "bold"), bg=C["bg"], fg=C["text"]).pack(side="left")
        r = tk.Frame(head, bg=C["bg"])
        r.pack(side="right")
        FlatButton(r, t("+ New Period"), self.new_period, "outline").pack(side="left", padx=4)
        FlatButton(r, t("Generate Payroll"), self.generate, "primary").pack(side="left", padx=4)

        bar = Card(self)
        bar.pack(fill="x", padx=24, pady=(0, 10))
        inner = tk.Frame(bar, bg=C["card"])
        inner.pack(fill="x", padx=12, pady=10)
        tk.Label(inner, text=t("Payroll Period"), bg=C["card"], fg=C["muted"], font=font(9, "bold")).pack(side="left", padx=(0, 6))
        self.period_var = tk.StringVar()
        self.period_cb = ttk.Combobox(inner, textvariable=self.period_var, state="readonly", width=26)
        self.period_cb.pack(side="left")
        self.period_cb.bind("<<ComboboxSelected>>", lambda e: self.refresh())
        self.summary = tk.Label(inner, text="", bg=C["card"], fg=C["text"], font=font(11, "bold"))
        self.summary.pack(side="left", padx=20)
        self.tab_pay = FlatButton(inner, t("Payroll"), lambda: self.set_mode("payroll"), "primary", pady=5)
        self.tab_hist = FlatButton(inner, t("Payment History"), lambda: self.set_mode("history"), "outline", pady=5)
        self.tab_hist.pack(side="right", padx=3)
        self.tab_pay.pack(side="right", padx=3)

        self.acts = tk.Frame(self, bg=C["bg"])
        self.acts.pack(fill="x", padx=24, pady=(0, 8))
        for label, kind, cb in (("Edit Adjustments", "secondary", self.adjust), ("Mark as Paid", "success", self.pay_one),
                                ("Pay All Pending", "success", self.pay_all), ("Salary Slip (PDF)", "outline", self.slip),
                                ("Export Excel", "outline", lambda: self.export("xlsx")), ("Export PDF", "outline", lambda: self.export("pdf"))):
            FlatButton(self.acts, t(label), cb, kind, pady=5).pack(side="left", padx=(0, 6))

        card = Card(self)
        card.pack(fill="both", expand=True, padx=24, pady=(0, 6))
        self.holder = tk.Frame(card, bg=C["card"])
        self.holder.pack(fill="both", expand=True, padx=2, pady=2)
        m = fmt_money
        self.pay_cols = [("employee_code", "ID", 75), ("name", "Employee", 160), ("department", "Department", 170),
                         ("basic_salary", "Basic", 95, "e", m), ("allowances", "Allowances", 95, "e", m), ("bonus", "Bonus", 85, "e", m),
                         ("deductions", "Deductions", 95, "e", m), ("net_salary", "Net Salary", 105, "e", m), ("payment_status", "Status", 80)]
        self.hist_cols = [("payment_date", "Payment Date", 100), ("employee_code", "ID", 75), ("name", "Employee", 160), ("period", "Period", 80),
                          ("amount", "Amount", 100, "e", m), ("method", "Method", 110), ("reference", "Reference", 160), ("paid_by", "Paid By", 80)]
        self.table = None
        self.count = tk.Label(self, text="", bg=C["bg"], fg=C["muted"], font=font(10), anchor="w")
        self.count.pack(fill="x", padx=26, pady=(0, 10))
        self.load_periods()

    # ---- periods -----------------------------------------------------------------
    def load_periods(self, select_id=None):
        rows = db.query("SELECT id, period_month, status FROM payroll_periods ORDER BY period_month DESC")
        self.periods = {"%s · %s" % (r["period_month"].strftime("%B %Y"), t(r["status"])): r for r in rows}
        labels = list(self.periods.keys())
        self.period_cb["values"] = labels
        if labels:
            pick = next((l for l, r in self.periods.items() if r["id"] == select_id), None)
            if not pick:   # default: newest period that already has payroll rows, else newest
                pick = next((l for l, r in self.periods.items() if db.scalar("SELECT COUNT(*) FROM payroll WHERE period_id=%s", (r["id"],))), labels[0])
            self.period_var.set(pick)
        self.set_mode(self.mode)

    def period(self):
        return self.periods.get(self.period_var.get())

    def set_mode(self, mode):
        self.mode = mode
        for w in self.holder.winfo_children():
            w.destroy()
        cols = self.pay_cols if mode == "payroll" else self.hist_cols
        self.table = DataTable(self.holder, cols, on_double=self.adjust if mode == "payroll" else None)
        self.table.pack(fill="both", expand=True)
        for b, on in ((self.tab_pay, mode == "payroll"), (self.tab_hist, mode == "history")):
            kind = "primary" if on else "outline"
            bg, fg, hov = FlatButton.STYLES[kind]
            b.config(bg=bg, fg=fg)
            b._bg, b._fg, b._hover = bg, fg, hov
        self.refresh()

    def refresh(self):
        p = self.period()
        if not p:
            self.table.set_rows([])
            self.summary.config(text=t("No payroll periods yet."))
            return
        try:
            if self.mode == "payroll":
                rows = db.query(
                    "SELECT p.id, e.employee_code, e.first_name || ' ' || e.last_name AS name, d.name AS department, p.basic_salary, p.allowances, "
                    "p.bonus, p.deductions, p.net_salary, p.payment_status FROM payroll p JOIN employees e ON e.id=p.employee_id "
                    "JOIN departments d ON d.id=e.department_id WHERE p.period_id=%s ORDER BY e.employee_code", (p["id"],))
            else:
                rows = db.query(
                    "SELECT sp.id, sp.payment_date, e.employee_code, e.first_name || ' ' || e.last_name AS name, to_char(pp.period_month,'YYYY-MM') AS period, "
                    "sp.amount, sp.method, sp.reference, COALESCE(u.username,'—') AS paid_by FROM salary_payments sp JOIN payroll py ON py.id=sp.payroll_id "
                    "JOIN employees e ON e.id=py.employee_id JOIN payroll_periods pp ON pp.id=py.period_id LEFT JOIN users u ON u.id=sp.paid_by "
                    "WHERE py.period_id=%s ORDER BY sp.payment_date DESC, e.employee_code", (p["id"],))
            self.table.set_rows(rows)
            self.rows = rows
            tot = db.query_one("SELECT COUNT(*) AS n, COALESCE(SUM(net_salary),0) AS total, COUNT(*) FILTER (WHERE payment_status='Paid') AS paid "
                               "FROM payroll WHERE period_id=%s", (p["id"],))
            self.summary.config(text="%s: %d   |   %s: %s   |   %s: %d / %d" % (t("Employees"), tot["n"], t("Total Net"), fmt_money(tot["total"]),
                                                                              t("Paid"), tot["paid"], tot["n"]))
            self.count.config(text="%d %s" % (len(rows), t("records")))
        except Exception as e:
            show_error(friendly(e), self)

    # ---- actions -------------------------------------------------------------------------
    def new_period(self):
        FormDialog(self, "New Payroll Period", [{"name": "month", "label": "Month (first day, YYYY-MM-DD)", "type": "date", "required": True}],
                   {"month": date.today().replace(day=1)}, self._create_period, columns=1)

    def _create_period(self, d):
        first = d["month"].replace(day=1)
        nxt = date(first.year + first.month // 12, first.month % 12 + 1, 1)
        last = date.fromordinal(nxt.toordinal() - 1)
        pid = db.execute("INSERT INTO payroll_periods (period_month, start_date, end_date, status) VALUES (%s,%s,%s,'Open') RETURNING id",
                         (first, first, last))[0]["id"]
        session.audit("CREATE", "Payroll Management", pid, "Payroll period %s" % first.strftime("%B %Y"))
        self.load_periods(pid)

    def generate(self):
        p = self.period()
        if not p:
            return show_info(t("Create a payroll period first."), self)
        if p["status"] == "Closed":
            return show_info(t("This period is closed."), self)
        if not confirm(t("Generate payroll for all eligible employees in this period?"), self):
            return
        per = db.query_one("SELECT * FROM payroll_periods WHERE id=%s", (p["id"],))
        comps = db.query("SELECT component_type, calc_type, value FROM salary_components WHERE is_active")
        emps = db.query("SELECT id, basic_salary FROM employees WHERE join_date <= %s AND (end_date IS NULL OR end_date >= %s) AND basic_salary > 0 "
                        "AND id NOT IN (SELECT employee_id FROM payroll WHERE period_id=%s)", (per["end_date"], per["start_date"], p["id"]))
        try:
            with db.transaction() as cur:
                for e in emps:
                    r = compute(e["basic_salary"], comps)
                    cur.execute("INSERT INTO payroll (period_id, employee_id, basic_salary, allowances, bonus, deductions, net_salary) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                                (p["id"], e["id"], r["basic"], r["allowances"], r["bonus"], r["deductions"], r["net"]))
                cur.execute("UPDATE payroll_periods SET status='Processed' WHERE id=%s AND status='Open'", (p["id"],))
            session.audit("PAYROLL", "Payroll Management", p["id"], "Generated %d payroll rows" % len(emps))
            show_info("%d %s" % (len(emps), t("payroll records generated.")), self)
        except Exception as e:
            show_error(friendly(e), self)
        self.load_periods(p["id"])

    def _sel(self):
        if self.mode != "payroll":
            show_info(t("Switch to the Payroll tab first."), self)
            return None
        row = self.table.selected_row()
        if not row:
            show_info(t("Please select a row first."), self)
        return row

    def adjust(self):
        row = self._sel()
        if not row:
            return
        if row["payment_status"] == "Paid":
            return show_info(t("Paid payroll cannot be changed."), self)
        FormDialog(self, "Edit Adjustments", [
            {"name": "allowances", "label": "Allowances", "type": "decimal", "required": True},
            {"name": "bonus", "label": "Bonus", "type": "decimal", "required": True},
            {"name": "deductions", "label": "Deductions", "type": "decimal", "required": True},
            {"name": "payment_status", "label": "Status", "type": "choice", "choices": [("Pending", "Pending"), ("On Hold", "On Hold")], "required": True}],
            row, lambda d: self._save_adjust(row, d), columns=1)

    def _save_adjust(self, row, d):
        net = money(row["basic_salary"] + d["allowances"] + d["bonus"] - d["deductions"])
        if net < 0:
            raise ValueError("Deductions cannot exceed total earnings.")
        db.execute("UPDATE payroll SET allowances=%s, bonus=%s, deductions=%s, net_salary=%s, payment_status=%s WHERE id=%s",
                   (money(d["allowances"]), money(d["bonus"]), money(d["deductions"]), net, d["payment_status"], row["id"]))
        session.audit("UPDATE", "Payroll Management", row["id"], "Adjusted payroll for %s" % row["employee_code"])
        self.refresh()

    def pay_one(self):
        row = self._sel()
        if not row:
            return
        if row["payment_status"] == "Paid":
            return show_info(t("Already paid."), self)
        FormDialog(self, "Record Salary Payment", [
            {"name": "method", "label": "Payment Method", "type": "choice", "choices": METHODS, "required": True},
            {"name": "reference", "label": "Reference", "maxlen": 60}], {"method": "Bank Transfer"},
            lambda d: self._pay([row["id"]], d["method"], d["reference"]), columns=1)

    def pay_all(self):
        p = self.period()
        if not p:
            return
        ids = [r["id"] for r in db.query("SELECT id FROM payroll WHERE period_id=%s AND payment_status='Pending'", (p["id"],))]
        if not ids:
            return show_info(t("There are no pending payments."), self)
        if confirm("%s %d %s" % (t("Pay"), len(ids), t("pending salaries by bank transfer?")), self):
            self._pay(ids, "Bank Transfer", None)

    def _pay(self, ids, method, ref):
        today = date.today()
        with db.transaction() as cur:
            for pid in ids:
                cur.execute("SELECT net_salary, employee_id FROM payroll WHERE id=%s AND payment_status <> 'Paid'", (pid,))
                row = cur.fetchone()
                if not row or row["net_salary"] <= 0:
                    continue
                cur.execute("INSERT INTO salary_payments (payroll_id, amount, payment_date, method, reference, paid_by) VALUES (%s,%s,%s,%s,%s,%s)",
                            (pid, row["net_salary"], today, method, ref or "PAY-%s-%d" % (today.strftime("%Y%m%d"), pid), session.user_id()))
                cur.execute("UPDATE payroll SET payment_status='Paid', paid_on=%s WHERE id=%s", (today, pid))
        session.audit("PAYMENT", "Payroll Management", None, "%d salary payment(s) recorded" % len(ids))
        self.refresh()

    def slip(self):
        row = self._sel()
        if not row:
            return
        d = db.query_one(
            "SELECT p.*, to_char(pp.period_month,'FMMonth YYYY') AS period, e.employee_code, e.first_name || ' ' || e.last_name AS name, e.email, "
            "d.name AS department, pos.title AS position FROM payroll p JOIN payroll_periods pp ON pp.id=p.period_id JOIN employees e ON e.id=p.employee_id "
            "JOIN departments d ON d.id=e.department_id JOIN positions pos ON pos.id=e.position_id WHERE p.id=%s", (row["id"],))
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".pdf", initialfile="Salary_Slip_%s_%s.pdf" % (d["employee_code"], d["period"].replace(" ", "_")),
                                            filetypes=[("PDF", "*.pdf")])
        if not path:
            return
        try:
            company = db.scalar("SELECT name FROM company", default="")
            exports.salary_slip_pdf(path, company, {"code": d["employee_code"], "name": d["name"], "department": d["department"], "position": d["position"]},
                                    {"period": d["period"], "status": d["payment_status"], "paid_on": d["paid_on"], "basic": d["basic_salary"],
                                     "allowances": d["allowances"], "bonus": d["bonus"], "deductions": d["deductions"], "net": d["net_salary"]})
            session.audit("EXPORT", "Payroll Management", row["id"], "Salary slip %s" % d["employee_code"])
            open_path(path)
        except Exception as e:
            show_error("%s: %s" % (t("Export failed"), e), self)

    def export(self, kind):
        cols = self.pay_cols if self.mode == "payroll" else self.hist_cols
        rows = [[CrudPage._export_cell(r, c, kind == "xlsx") for c in cols] for r in self.table.rows]
        do_export(self, "Payroll" if self.mode == "payroll" else "Payment History", [t(c[1]) if kind == "xlsx" else c[1] for c in cols], rows, kind)
