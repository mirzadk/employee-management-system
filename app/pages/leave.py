from datetime import date

from .. import db, session
from ..i18n import t
from ..services.common import employee_choices, leave_type_choices, work_days
from ..ui.crud import CrudPage
from ..ui.widgets import FormDialog, show_info, DataTable
import tkinter as tk
from ..ui.theme import C

STATUS = [(s, s) for s in ("Pending", "Approved", "Rejected", "Cancelled")]


class LeavePage(CrudPage):
    title = "Leave Management"
    module = "Leave Management"
    table = "leave_requests"
    add_label = "New Leave Request"
    columns = [("employee_code", "ID", 75), ("name", "Employee", 150), ("leave_type", "Leave Type", 120), ("start_date", "From", 90),
               ("end_date", "To", 90), ("days", "Days", 55, "e"), ("status", "Status", 85), ("reason", "Reason", 230),
               ("applied_on", "Applied", 90), ("reviewer", "Reviewed By", 90)]

    def filters(self):
        return [{"name": "status", "label": "Status", "choices": STATUS},
                {"name": "ltype", "label": "Leave Type", "choices": leave_type_choices()}]

    def fetch(self, search, f):
        w = db.Where()
        if search:
            p = db.like(search)
            w.add("(e.employee_code ILIKE %s OR e.first_name ILIKE %s OR e.last_name ILIKE %s OR lr.reason ILIKE %s)", p, p, p, p)
        if f.get("status"):
            w.add("lr.status = %s", f["status"])
        if f.get("ltype"):
            w.add("lr.leave_type_id = %s", f["ltype"])
        return db.query(
            "SELECT lr.id, e.employee_code, e.first_name || ' ' || e.last_name AS name, lt.name AS leave_type, lr.start_date, lr.end_date, lr.days, "
            "lr.status, lr.reason, lr.applied_on, COALESCE(u.username, '—') AS reviewer FROM leave_requests lr "
            "JOIN employees e ON e.id = lr.employee_id JOIN leave_types lt ON lt.id = lr.leave_type_id LEFT JOIN users u ON u.id = lr.reviewed_by "
            "%s ORDER BY (lr.status = 'Pending') DESC, lr.start_date DESC" % w.sql(), w.params)

    def fields(self, row=None):
        return [{"name": "employee_id", "label": "Employee", "type": "choice", "choices": employee_choices(False), "required": True},
                {"name": "leave_type_id", "label": "Leave Type", "type": "choice", "choices": leave_type_choices(), "required": True},
                {"name": "start_date", "label": "Start Date", "type": "date", "required": True},
                {"name": "end_date", "label": "End Date", "type": "date", "required": True},
                {"name": "reason", "label": "Reason", "type": "textarea", "maxlen": 255}]

    def defaults(self):
        return {"start_date": date.today(), "end_date": date.today()}

    def validate(self, data, row_id):
        if data["end_date"] < data["start_date"]:
            raise ValueError("End date cannot be before the start date.")
        days = len(work_days(data["start_date"], data["end_date"]))
        if days == 0:
            raise ValueError("The selected dates contain no working days.")
        data["days"] = days
        clash = db.query_one(
            "SELECT 1 FROM leave_requests WHERE employee_id=%s AND status IN ('Pending','Approved') AND start_date <= %s AND end_date >= %s AND id <> %s",
            (data["employee_id"], data["end_date"], data["start_date"], row_id or 0))
        if clash:
            raise ValueError("This employee already has a leave request in that period.")

    def can_edit(self, row):
        return row["status"] == "Pending"

    def can_delete(self, row):
        return row["status"] in ("Pending", "Cancelled")

    def extra_actions(self):
        return [("Approve", "success", lambda r: self.review(r, "Approved"), True),
                ("Reject", "danger", lambda r: self.review(r, "Rejected"), True),
                ("Balance", "outline", self.balance, True)]

    def review(self, row, status):
        if row["status"] != "Pending":
            return show_info(t("Only pending requests can be reviewed."), self)
        FormDialog(self, "Approve Leave Request" if status == "Approved" else "Reject Leave Request",
                   [{"name": "note", "label": "Review Note", "type": "textarea", "maxlen": 255}],
                   {}, lambda d: self._apply(row, status, d["note"]), columns=1, save_text=status[:-1] + "e" if False else "Confirm")

    def _apply(self, row, status, note):
        rid = row["id"]
        with db.transaction() as cur:
            cur.execute("UPDATE leave_requests SET status=%s, reviewed_by=%s, reviewed_on=CURRENT_DATE, review_note=%s WHERE id=%s",
                        (status, session.user_id(), note, rid))
            if status == "Approved":
                lr = db.query_one("SELECT employee_id, start_date, end_date FROM leave_requests WHERE id=%s", (rid,))
                last = min(lr["end_date"], date.today())
                if lr["start_date"] <= last:
                    for d in work_days(lr["start_date"], last):     # mark the days as 'Leave' in attendance
                        cur.execute(
                            "INSERT INTO attendance (employee_id, att_date, status, entry_method, entered_by, working_hours, overtime_hours) "
                            "VALUES (%s,%s,'Leave','Manual',%s,0,0) ON CONFLICT (employee_id, att_date) DO UPDATE SET status='Leave', "
                            "check_in=NULL, check_out=NULL, working_hours=0, overtime_hours=0", (lr["employee_id"], d, session.user_id()))
        session.audit("APPROVE" if status == "Approved" else "REJECT", self.module, rid,
                      "%s leave for %s: %s" % (row["leave_type"], row["employee_code"], status))
        self.refresh()

    def balance(self, row):
        eid = db.scalar("SELECT employee_id FROM leave_requests WHERE id=%s", (row["id"],))
        win = tk.Toplevel(self)
        win.title(t("Leave Balance") + " - " + row["name"])
        win.geometry("560x330")
        win.configure(bg=C["bg"])
        tbl = DataTable(win, [("name", "Leave Type", 170), ("days_per_year", "Entitlement", 100, "e"), ("used", "Used", 80, "e"), ("remaining", "Remaining", 90, "e")])
        tbl.pack(fill="both", expand=True, padx=14, pady=14)
        y = date.today().year
        tbl.set_rows(db.query(
            "SELECT lt.name, lt.days_per_year, COALESCE(SUM(lr.days) FILTER (WHERE lr.status='Approved' AND EXTRACT(YEAR FROM lr.start_date) = %s), 0) AS used, "
            "lt.days_per_year - COALESCE(SUM(lr.days) FILTER (WHERE lr.status='Approved' AND EXTRACT(YEAR FROM lr.start_date) = %s), 0) AS remaining "
            "FROM leave_types lt LEFT JOIN leave_requests lr ON lr.leave_type_id = lt.id AND lr.employee_id = %s "
            "GROUP BY lt.id, lt.name, lt.days_per_year ORDER BY lt.id", (y, y, eid)))
