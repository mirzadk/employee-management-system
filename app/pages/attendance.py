import tkinter as tk
from tkinter import ttk
from datetime import date, datetime

from .. import db, session
from ..errors import friendly
from ..i18n import t
from ..services.common import employee_choices, compute_hours, get_setting, parse_hhmm
from ..ui.crud import CrudPage
from ..ui.theme import C, font
from ..ui.widgets import Card, FlatButton, show_error, show_info

STATUS = [(s, s) for s in ("Present", "Late", "Half Day", "Absent", "Leave")]


class AttendancePage(CrudPage):
    title = "Attendance"
    module = "Attendance Management"
    table = "attendance"
    add_label = "Manual Entry"
    date_range = (29, 0)
    columns = [("att_date", "Date", 90), ("employee_code", "ID", 75), ("name", "Employee", 150), ("department", "Department", 160),
               ("check_in", "Check-in", 70, "center"), ("check_out", "Check-out", 75, "center"), ("working_hours", "Hours", 60, "e"),
               ("overtime_hours", "Overtime", 70, "e"), ("status", "Status", 80), ("entry_method", "Method", 80), ("entered_by", "Entered By", 90)]

    def _build(self):
        super()._build()
        # Automatic software-based time tracking panel
        panel = Card(self)
        panel.pack(fill="x", padx=24, pady=(0, 10), before=self.table.master)
        row = tk.Frame(panel, bg=C["card"])
        row.pack(fill="x", padx=14, pady=10)
        tk.Label(row, text=t("Automatic Time Tracking"), bg=C["card"], fg=C["text"], font=font(12, "bold")).pack(side="left", padx=(0, 14))
        self.clock = tk.Label(row, text="", bg=C["card"], fg=C["primary"], font=font(16, "bold"))
        self.clock.pack(side="left", padx=(0, 18))
        self.emp_var = tk.StringVar()
        self.emp_map = {lab: v for v, lab in employee_choices(True)}
        ttk.Combobox(row, textvariable=self.emp_var, values=list(self.emp_map.keys()), state="readonly", width=34).pack(side="left", padx=(0, 10))
        FlatButton(row, t("Check In"), self.check_in, "success").pack(side="left", padx=4)
        FlatButton(row, t("Check Out"), self.check_out, "danger").pack(side="left", padx=4)
        self._tick()

    def _tick(self):
        try:
            self.clock.config(text=datetime.now().strftime("%H:%M:%S"))
            self.after(1000, self._tick)
        except tk.TclError:
            pass

    def filters(self):
        from ..services.common import department_choices
        return [{"name": "dept", "label": "Department", "choices": department_choices()},
                {"name": "status", "label": "Status", "choices": STATUS},
                {"name": "method", "label": "Method", "choices": [("Manual", "Manual"), ("Automatic", "Automatic")]}]

    def fetch(self, search, f):
        w = db.Where()
        if search:
            p = db.like(search)
            w.add("(e.employee_code ILIKE %s OR e.first_name ILIKE %s OR e.last_name ILIKE %s)", p, p, p)
        if f.get("date_from"):
            w.add("a.att_date >= %s", f["date_from"])
        if f.get("date_to"):
            w.add("a.att_date <= %s", f["date_to"])
        if f.get("dept"):
            w.add("e.department_id = %s", f["dept"])
        if f.get("status"):
            w.add("a.status = %s", f["status"])
        if f.get("method"):
            w.add("a.entry_method = %s", f["method"])
        return db.query(
            "SELECT a.id, a.att_date, e.employee_code, e.first_name || ' ' || e.last_name AS name, d.name AS department, a.check_in, a.check_out, "
            "a.working_hours, a.overtime_hours, a.status, a.entry_method, COALESCE(u.username, '—') AS entered_by FROM attendance a "
            "JOIN employees e ON e.id = a.employee_id JOIN departments d ON d.id = e.department_id LEFT JOIN users u ON u.id = a.entered_by "
            "%s ORDER BY a.att_date DESC, e.employee_code LIMIT 3000" % w.sql(), w.params)

    def fields(self, row=None):
        return [{"name": "employee_id", "label": "Employee", "type": "choice", "choices": employee_choices(False), "required": True},
                {"name": "att_date", "label": "Date", "type": "date", "required": True},
                {"name": "status", "label": "Status", "type": "choice", "choices": STATUS, "required": True},
                {"name": "check_in", "label": "Check-in", "type": "time"},
                {"name": "check_out", "label": "Check-out", "type": "time"},
                {"name": "notes", "label": "Notes", "span": True, "maxlen": 255}]

    def defaults(self):
        return {"att_date": date.today(), "status": "Present", "check_in": parse_hhmm("09:00", None), "check_out": parse_hhmm("17:30", None)}

    def validate(self, data, row_id):
        if data["att_date"] > date.today():
            raise ValueError("Attendance cannot be recorded for a future date.")
        if data.get("check_in") and data.get("check_out") and data["check_out"] < data["check_in"]:
            raise ValueError("Check-out cannot be earlier than check-in.")
        if data["status"] in ("Absent", "Leave"):
            data["check_in"] = data["check_out"] = None
        hrs, ot = compute_hours(data.get("check_in"), data.get("check_out"))
        if data["status"] == "Half Day":
            hrs, ot = compute_hours(data.get("check_in"), data.get("check_out"))
        data["working_hours"], data["overtime_hours"] = hrs, ot
        data["entry_method"] = "Manual"
        data["entered_by"] = session.user_id()

    # ---- automatic tracking --------------------------------------------------------
    def _selected_emp(self):
        v = self.emp_map.get(self.emp_var.get())
        if not v:
            show_info(t("Choose an employee first."), self)
        return v

    def check_in(self):
        eid = self._selected_emp()
        if not eid:
            return
        now = datetime.now()
        late_after = parse_hhmm(get_setting("late_after", "09:15"), now.time())
        status = "Late" if now.time() > late_after else "Present"
        try:
            if db.query_one("SELECT 1 FROM attendance WHERE employee_id=%s AND att_date=%s", (eid, now.date())):
                return show_info(t("This employee already has an attendance record for today."), self)
            db.execute("INSERT INTO attendance (employee_id, att_date, check_in, status, entry_method) VALUES (%s,%s,%s,%s,'Automatic')",
                       (eid, now.date(), now.time().replace(microsecond=0), status))
            session.audit("CHECK_IN", self.module, eid, "Automatic check-in %s" % now.strftime("%H:%M"))
            self.refresh()
        except Exception as e:
            show_error(friendly(e), self)

    def check_out(self):
        eid = self._selected_emp()
        if not eid:
            return
        now = datetime.now()
        try:
            row = db.query_one("SELECT id, check_in, check_out FROM attendance WHERE employee_id=%s AND att_date=%s", (eid, now.date()))
            if not row or not row["check_in"]:
                return show_info(t("No check-in found for today."), self)
            if row["check_out"]:
                return show_info(t("Already checked out today."), self)
            out = now.time().replace(microsecond=0)
            if out < row["check_in"]:
                out = row["check_in"]
            hrs, ot = compute_hours(row["check_in"], out)
            db.execute("UPDATE attendance SET check_out=%s, working_hours=%s, overtime_hours=%s WHERE id=%s", (out, hrs, ot, row["id"]))
            session.audit("CHECK_OUT", self.module, eid, "Automatic check-out %s" % now.strftime("%H:%M"))
            self.refresh()
        except Exception as e:
            show_error(friendly(e), self)

    def describe(self, data):
        return "%s %s" % (data.get("att_date"), data.get("status"))
