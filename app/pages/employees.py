import tkinter as tk
from tkinter import ttk
from datetime import date

from .. import db
from ..i18n import t
from ..services.common import department_choices, position_choices, employee_choices, next_employee_code
from ..ui.crud import CrudPage
from ..ui.theme import C, font
from ..ui.widgets import Card, DataTable, FlatButton, fmt_money, show_error

GENDERS = [("Male", "Male"), ("Female", "Female"), ("Other", "Other")]
TYPES = [(x, x) for x in ("Full-time", "Part-time", "Contract", "Intern")]
STATUSES = [(x, x) for x in ("Active", "On Leave", "Resigned", "Terminated")]


class EmployeesPage(CrudPage):
    title = "Employees"
    module = "Employee Management"
    table = "employees"
    add_label = "Add Employee"
    allow_delete = False          # history is preserved: change status instead of deleting
    columns = [
        ("employee_code", "ID", 80), ("full_name", "Name", 160), ("department", "Department", 170),
        ("position", "Position", 190), ("manager", "Reports To", 140), ("employment_type", "Type", 85),
        ("status", "Status", 80), ("join_date", "Joined", 90), ("basic_salary", "Basic Salary", 95, "e", fmt_money),
        ("email", "E-mail", 220), ("phone", "Phone", 130),
    ]

    def filters(self):
        return [{"name": "dept", "label": "Department", "choices": department_choices()},
                {"name": "status", "label": "Status", "choices": STATUSES},
                {"name": "type", "label": "Type", "choices": TYPES}]

    def fetch(self, search, f):
        w = db.Where()
        if search:
            p = db.like(search)
            w.add("(e.employee_code ILIKE %s OR e.first_name ILIKE %s OR e.last_name ILIKE %s OR "
                  "(e.first_name || ' ' || e.last_name) ILIKE %s OR e.email ILIKE %s)", p, p, p, p, p)
        if f.get("dept"):
            w.add("e.department_id = %s", f["dept"])
        if f.get("status"):
            w.add("e.status = %s", f["status"])
        if f.get("type"):
            w.add("e.employment_type = %s", f["type"])
        return db.query(
            "SELECT e.id, e.employee_code, e.first_name || ' ' || e.last_name AS full_name, d.name AS department, "
            "p.title AS position, COALESCE(m.first_name || ' ' || m.last_name, '—') AS manager, e.employment_type, "
            "e.status, e.join_date, e.basic_salary, e.email, e.phone FROM employees e "
            "JOIN departments d ON d.id = e.department_id JOIN positions p ON p.id = e.position_id "
            "LEFT JOIN employees m ON m.id = e.manager_id %s ORDER BY e.employee_code" % w.sql(), w.params)

    def fields(self, row=None):
        me = row["id"] if row else None
        return [
            {"name": "employee_code", "label": "Employee ID", "required": True, "maxlen": 20},
            {"name": "first_name", "label": "First Name", "required": True, "maxlen": 60},
            {"name": "last_name", "label": "Last Name", "required": True, "maxlen": 60},
            {"name": "gender", "label": "Gender", "type": "choice", "choices": GENDERS},
            {"name": "date_of_birth", "label": "Date of Birth", "type": "date"},
            {"name": "email", "label": "E-mail", "maxlen": 150},
            {"name": "phone", "label": "Phone", "maxlen": 40},
            {"name": "emergency_contact", "label": "Emergency Contact", "maxlen": 150},
            {"name": "department_id", "label": "Department", "type": "choice", "choices": department_choices(), "required": True},
            {"name": "position_id", "label": "Position", "type": "choice", "choices": position_choices(), "required": True},
            {"name": "manager_id", "label": "Reporting Manager", "type": "choice", "choices": employee_choices(False, me)},
            {"name": "employment_type", "label": "Employment Type", "type": "choice", "choices": TYPES, "required": True},
            {"name": "status", "label": "Status", "type": "choice", "choices": STATUSES, "required": True},
            {"name": "join_date", "label": "Join Date", "type": "date", "required": True},
            {"name": "end_date", "label": "End Date", "type": "date"},
            {"name": "basic_salary", "label": "Basic Salary (USD)", "type": "decimal", "required": True},
            {"name": "address", "label": "Address", "span": True, "maxlen": 255},
        ]

    def defaults(self):
        return {"employee_code": next_employee_code(), "employment_type": "Full-time", "status": "Active",
                "join_date": date.today(), "basic_salary": 0}

    def validate(self, data, row_id):
        if data.get("end_date") and data["end_date"] < data["join_date"]:
            raise ValueError("End date cannot be before the join date.")
        mgr = data.get("manager_id")
        if row_id and mgr:
            if mgr == row_id:
                raise ValueError("An employee cannot report to themselves.")
            seen, cur = set(), mgr          # walk up the chain to prevent reporting loops
            while cur and cur not in seen:
                if cur == row_id:
                    raise ValueError("This would create a circular reporting line.")
                seen.add(cur)
                cur = db.scalar("SELECT manager_id FROM employees WHERE id=%s", (cur,))
        if data.get("email") and "@" not in data["email"]:
            raise ValueError("Enter a valid e-mail address.")
        if data["status"] in ("Resigned", "Terminated") and not data.get("end_date"):
            data["end_date"] = date.today()

    def update(self, row_id, data):
        db.execute("UPDATE employees SET " + ",".join("%s=%%s" % k for k in data) + ", updated_at=NOW() WHERE id=%s",
                   list(data.values()) + [row_id])

    def describe(self, data):
        return "%s %s (%s)" % (data.get("first_name"), data.get("last_name"), data.get("employee_code"))

    def view_row(self, row):
        EmployeeProfile(self, row["id"])


class EmployeeProfile(tk.Toplevel):
    def __init__(self, parent, emp_id):
        super().__init__(parent)
        self.configure(bg=C["bg"])
        e = db.query_one(
            "SELECT e.*, d.name AS department, p.title AS position, COALESCE(m.first_name || ' ' || m.last_name, '—') AS manager "
            "FROM employees e JOIN departments d ON d.id=e.department_id JOIN positions p ON p.id=e.position_id "
            "LEFT JOIN employees m ON m.id=e.manager_id WHERE e.id=%s", (emp_id,))
        self.title("%s %s" % (e["first_name"], e["last_name"]))
        self.geometry("960x680")
        head = Card(self)
        head.pack(fill="x", padx=18, pady=(18, 10))
        row = tk.Frame(head, bg=C["card"])
        row.pack(fill="x", padx=18, pady=16)
        ini = (e["first_name"][:1] + e["last_name"][:1]).upper()
        tk.Label(row, text=ini, bg=C["primary"], fg="white", font=font(20, "bold"), width=4, height=2).pack(side="left")
        txt = tk.Frame(row, bg=C["card"])
        txt.pack(side="left", padx=16)
        tk.Label(txt, text="%s %s" % (e["first_name"], e["last_name"]), font=font(18, "bold"), bg=C["card"], fg=C["text"], anchor="w").pack(fill="x")
        tk.Label(txt, text="%s  •  %s" % (t(e["position"]), t(e["department"])), font=font(11), bg=C["card"], fg=C["muted"], anchor="w").pack(fill="x")
        tk.Label(txt, text="%s  •  %s  •  %s" % (e["employee_code"], t(e["employment_type"]), t(e["status"])), font=font(10), bg=C["card"], fg=C["muted"], anchor="w").pack(fill="x")
        info = tk.Frame(head, bg=C["card"])
        info.pack(fill="x", padx=18, pady=(0, 14))
        items = [("Reports To", e["manager"]), ("Join Date", e["join_date"]), ("Basic Salary", fmt_money(e["basic_salary"])),
                 ("E-mail", e["email"]), ("Phone", e["phone"]), ("Date of Birth", e["date_of_birth"]),
                 ("Emergency Contact", e["emergency_contact"]), ("Address", e["address"])]
        for i, (k, v) in enumerate(items):
            cell = tk.Frame(info, bg=C["card"])
            cell.grid(row=i // 4, column=i % 4, sticky="w", padx=10, pady=4)
            tk.Label(cell, text=t(k), bg=C["card"], fg=C["muted"], font=font(9, "bold"), anchor="w").pack(fill="x")
            tk.Label(cell, text=str(v or "—"), bg=C["card"], fg=C["text"], font=font(10), anchor="w", wraplength=210, justify="left").pack(fill="x")

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=18, pady=(0, 18))
        self._tab(nb, "Attendance", [("month", "Month", 90), ("present", "Present", 70, "center"), ("late", "Late", 60, "center"),
                  ("half", "Half Day", 70, "center"), ("absent", "Absent", 70, "center"), ("leave", "Leave", 60, "center"),
                  ("hours", "Hours", 80, "e"), ("ot", "Overtime", 80, "e")],
                  "SELECT to_char(att_date,'YYYY-MM') AS month, COUNT(*) FILTER (WHERE status='Present') AS present, "
                  "COUNT(*) FILTER (WHERE status='Late') AS late, COUNT(*) FILTER (WHERE status='Half Day') AS half, "
                  "COUNT(*) FILTER (WHERE status='Absent') AS absent, COUNT(*) FILTER (WHERE status='Leave') AS leave, "
                  "SUM(working_hours) AS hours, SUM(overtime_hours) AS ot FROM attendance WHERE employee_id=%s GROUP BY 1 ORDER BY 1 DESC", (emp_id,))
        self._tab(nb, "Leave", [("name", "Leave Type", 140), ("start_date", "From", 95), ("end_date", "To", 95),
                  ("days", "Days", 60, "e"), ("status", "Status", 90), ("reason", "Reason", 260)],
                  "SELECT lt.name, lr.start_date, lr.end_date, lr.days, lr.status, lr.reason FROM leave_requests lr "
                  "JOIN leave_types lt ON lt.id=lr.leave_type_id WHERE lr.employee_id=%s ORDER BY lr.start_date DESC", (emp_id,))
        self._tab(nb, "Leave Balance", [("name", "Leave Type", 160), ("days_per_year", "Entitlement", 100, "e"),
                  ("used", "Used", 80, "e"), ("remaining", "Remaining", 90, "e")],
                  "SELECT lt.name, lt.days_per_year, COALESCE(SUM(lr.days) FILTER (WHERE lr.status='Approved' AND "
                  "EXTRACT(YEAR FROM lr.start_date) = %s), 0) AS used, lt.days_per_year - COALESCE(SUM(lr.days) FILTER "
                  "(WHERE lr.status='Approved' AND EXTRACT(YEAR FROM lr.start_date) = %s), 0) AS remaining FROM leave_types lt "
                  "LEFT JOIN leave_requests lr ON lr.leave_type_id=lt.id AND lr.employee_id=%s GROUP BY lt.id, lt.name, lt.days_per_year ORDER BY lt.id",
                  (date.today().year, date.today().year, emp_id))
        money = lambda v: fmt_money(v)
        self._tab(nb, "Payroll", [("period", "Period", 100), ("basic_salary", "Basic", 90, "e", money), ("allowances", "Allowances", 90, "e", money),
                  ("bonus", "Bonus", 80, "e", money), ("deductions", "Deductions", 90, "e", money),
                  ("net_salary", "Net Salary", 100, "e", money), ("payment_status", "Status", 80)],
                  "SELECT to_char(pp.period_month,'YYYY-MM') AS period, p.basic_salary, p.allowances, p.bonus, p.deductions, p.net_salary, "
                  "p.payment_status FROM payroll p JOIN payroll_periods pp ON pp.id=p.period_id WHERE p.employee_id=%s ORDER BY pp.period_month DESC", (emp_id,))
        self._tab(nb, "Performance", [("review_period", "Period", 90), ("review_date", "Date", 95), ("rating", "Rating", 60, "e"),
                  ("reviewer", "Reviewer", 150), ("comments", "Comments", 300)],
                  "SELECT pf.review_period, pf.review_date, pf.rating, COALESCE(r.first_name || ' ' || r.last_name,'—') AS reviewer, pf.comments "
                  "FROM performance pf LEFT JOIN employees r ON r.id=pf.reviewer_id WHERE pf.employee_id=%s ORDER BY pf.review_date DESC", (emp_id,))
        self._tab(nb, "Documents", [("doc_type", "Type", 150), ("title", "Title", 280), ("file_name", "File", 220), ("uploaded_at", "Uploaded", 130)],
                  "SELECT doc_type, title, file_name, uploaded_at FROM documents WHERE employee_id=%s ORDER BY uploaded_at DESC", (emp_id,))

    def _tab(self, nb, name, cols, sql, params):
        frame = tk.Frame(nb, bg=C["card"])
        nb.add(frame, text=t(name))
        tbl = DataTable(frame, cols)
        tbl.pack(fill="both", expand=True, padx=6, pady=6)
        try:
            tbl.set_rows(db.query(sql, params))
        except Exception as ex:
            show_error(str(ex), self)
