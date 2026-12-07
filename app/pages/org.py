import tkinter as tk
from tkinter import ttk

from .. import db, session
from ..i18n import t
from ..services.common import employee_choices
from ..ui.crud import CrudPage
from ..ui.theme import C, font
from ..ui.widgets import Card, FlatButton, FormDialog, fmt_money, show_error, show_info


class DepartmentsPage(CrudPage):
    title = "Departments"
    module = "Department Management"
    table = "departments"
    add_label = "Add Department"
    columns = [("code", "Code", 70), ("name", "Department", 220), ("manager", "Manager", 170), ("headcount", "Active Staff", 90, "center"),
               ("total_salary", "Monthly Payroll Base", 140, "e", fmt_money), ("description", "Description", 330), ("is_active", "Active", 70, "center")]

    def fetch(self, search, f):
        w = db.Where()
        if search:
            w.add("(d.name ILIKE %s OR d.code ILIKE %s)", db.like(search), db.like(search))
        return db.query(
            "SELECT d.id, d.code, d.name, d.description, d.is_active, COALESCE(m.first_name || ' ' || m.last_name, '—') AS manager, "
            "COUNT(e.id) FILTER (WHERE e.status IN ('Active','On Leave')) AS headcount, "
            "COALESCE(SUM(e.basic_salary) FILTER (WHERE e.status IN ('Active','On Leave')), 0) AS total_salary "
            "FROM departments d LEFT JOIN employees m ON m.id = d.manager_id LEFT JOIN employees e ON e.department_id = d.id "
            "%s GROUP BY d.id, m.first_name, m.last_name ORDER BY d.name" % w.sql(), w.params)

    def fields(self, row=None):
        return [{"name": "code", "label": "Code", "required": True, "maxlen": 10},
                {"name": "name", "label": "Department Name", "required": True, "maxlen": 100},
                {"name": "manager_id", "label": "Department Manager", "type": "choice", "choices": employee_choices(True)},
                {"name": "is_active", "label": "Active", "type": "check"},
                {"name": "description", "label": "Description", "type": "textarea", "maxlen": 255}]

    def defaults(self):
        return {"is_active": True}

    def can_delete(self, row):
        return row["headcount"] == 0


class PositionsPage(CrudPage):
    title = "Positions"
    module = "Position Management"
    table = "positions"
    add_label = "Add Position"
    columns = [("title", "Job Title", 260), ("level", "Level", 60, "center"), ("min_salary", "Min Salary", 100, "e", fmt_money),
               ("max_salary", "Max Salary", 100, "e", fmt_money), ("holders", "Employees", 80, "center"),
               ("description", "Description", 280), ("is_active", "Active", 70, "center")]

    def fetch(self, search, f):
        w = db.Where()
        if search:
            w.add("p.title ILIKE %s", db.like(search))
        return db.query("SELECT p.*, COUNT(e.id) FILTER (WHERE e.status IN ('Active','On Leave')) AS holders FROM positions p "
                        "LEFT JOIN employees e ON e.position_id = p.id %s GROUP BY p.id ORDER BY p.level DESC, p.title" % w.sql(), w.params)

    def fields(self, row=None):
        return [{"name": "title", "label": "Job Title", "required": True, "maxlen": 100},
                {"name": "level", "label": "Level (1-6)", "type": "int", "required": True},
                {"name": "min_salary", "label": "Minimum Salary", "type": "decimal", "required": True},
                {"name": "max_salary", "label": "Maximum Salary", "type": "decimal", "required": True},
                {"name": "is_active", "label": "Active", "type": "check"},
                {"name": "description", "label": "Description", "type": "textarea", "maxlen": 255}]

    def defaults(self):
        return {"level": 1, "min_salary": 0, "max_salary": 0, "is_active": True}

    def validate(self, data, row_id):
        if not 1 <= data["level"] <= 6:
            raise ValueError("Level must be between 1 and 6.")
        if data["max_salary"] < data["min_salary"]:
            raise ValueError("Maximum salary cannot be lower than minimum salary.")

    def can_delete(self, row):
        return row["holders"] == 0


class StructurePage(tk.Frame):
    """Organisation chart: hierarchical tree of reporting lines."""

    def __init__(self, parent, app):
        super().__init__(parent, bg=C["bg"])
        self.app = app
        head = tk.Frame(self, bg=C["bg"])
        head.pack(fill="x", padx=24, pady=(18, 8))
        tk.Label(head, text=t("Manager & Reporting Structure"), font=font(22, "bold"), bg=C["bg"], fg=C["text"]).pack(side="left")
        r = tk.Frame(head, bg=C["bg"])
        r.pack(side="right")
        FlatButton(r, t("Expand All"), lambda: self._toggle(True), "outline").pack(side="left", padx=4)
        FlatButton(r, t("Collapse All"), lambda: self._toggle(False), "outline").pack(side="left", padx=4)
        FlatButton(r, t("Change Reporting Manager"), self.change_manager, "primary").pack(side="left", padx=(8, 0))
        card = Card(self)
        card.pack(fill="both", expand=True, padx=24, pady=(0, 18))
        cols = ("position", "department", "reports", "status")
        self.tree = ttk.Treeview(card, columns=cols, show="tree headings", selectmode="browse")
        self.tree.heading("#0", text=t("Employee"))
        self.tree.column("#0", width=320)
        for c, h, w in (("position", "Position", 220), ("department", "Department", 200), ("reports", "Direct Reports", 110), ("status", "Status", 90)):
            self.tree.heading(c, text=t(h))
            self.tree.column(c, width=w, anchor="w" if c in ("position", "department") else "center")
        vsb = ttk.Scrollbar(card, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True, padx=2, pady=2)
        vsb.pack(side="right", fill="y")
        self.load()

    def load(self):
        self.tree.delete(*self.tree.get_children())
        rows = db.query(
            "SELECT e.id, e.manager_id, e.employee_code, e.first_name || ' ' || e.last_name AS name, p.title, d.name AS dept, e.status, "
            "(SELECT COUNT(*) FROM employees x WHERE x.manager_id = e.id AND x.status IN ('Active','On Leave')) AS reports "
            "FROM employees e JOIN positions p ON p.id=e.position_id JOIN departments d ON d.id=e.department_id "
            "WHERE e.status IN ('Active','On Leave') ORDER BY p.level DESC, e.first_name")
        ids = {r["id"] for r in rows}
        pending = list(rows)
        for _ in range(8):                         # insert parents before children
            rest = []
            for r in pending:
                parent = r["manager_id"] if r["manager_id"] in ids else ""
                if parent != "" and not self.tree.exists(str(parent)):
                    rest.append(r)
                    continue
                self.tree.insert(str(parent), "end", iid=str(r["id"]), open=True,
                                 text="  %s  (%s)" % (r["name"], r["employee_code"]),
                                 values=(t(r["title"]), t(r["dept"]), r["reports"], t(r["status"])))
            pending = rest
            if not pending:
                break

    def _toggle(self, state):
        def walk(node):
            for c in self.tree.get_children(node):
                self.tree.item(c, open=state)
                walk(c)
        walk("")

    def change_manager(self):
        sel = self.tree.selection()
        if not sel:
            return show_info(t("Please select an employee in the chart first."), self)
        eid = int(sel[0])
        cur = db.scalar("SELECT manager_id FROM employees WHERE id=%s", (eid,))
        name = self.tree.item(sel[0], "text").strip()
        FormDialog(self, "Change Reporting Manager", [
            {"name": "manager_id", "label": "Reports To", "type": "choice", "choices": employee_choices(True, eid)}],
            {"manager_id": cur}, lambda d: self._save(eid, d["manager_id"], name), columns=1)

    def _save(self, eid, mid, name):
        cur = mid
        seen = set()
        while cur and cur not in seen:
            if cur == eid:
                raise ValueError("This would create a circular reporting line.")
            seen.add(cur)
            cur = db.scalar("SELECT manager_id FROM employees WHERE id=%s", (cur,))
        db.execute("UPDATE employees SET manager_id=%s, updated_at=NOW() WHERE id=%s", (mid, eid))
        session.audit("UPDATE", "Reporting Structure", eid, "Reporting manager changed for %s" % name)
        self.load()
