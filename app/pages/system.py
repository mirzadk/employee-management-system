import tkinter as tk
from tkinter import ttk, filedialog
from datetime import date, datetime, timedelta

from .. import db, session
from ..config import BACKUP_DIR, db_params
from ..errors import friendly
from ..i18n import t, get_language
from ..security import hash_password, verify_password, password_problem
from ..services import backup
from ..services.common import get_setting, set_setting
from ..services.system import open_path
from ..ui.crud import CrudPage
from ..ui.theme import C, font
from ..ui.widgets import Card, DataTable, FlatButton, FormPanel, confirm, show_error, show_info


class AuditPage(CrudPage):
    title = "Audit Logs"
    module = "Audit Logs"
    allow_add = allow_edit = allow_delete = False
    date_range = (30, 0)
    columns = [("created_at", "Time", 130), ("username", "User", 80), ("action", "Action", 90), ("module", "Module", 160),
               ("record_id", "Record", 80), ("details", "Details", 420)]

    def filters(self):
        mods = [(r["module"], r["module"]) for r in db.query("SELECT DISTINCT module FROM audit_logs WHERE module IS NOT NULL ORDER BY 1")]
        acts = [(r["action"], r["action"]) for r in db.query("SELECT DISTINCT action FROM audit_logs ORDER BY 1")]
        return [{"name": "module", "label": "Module", "choices": mods}, {"name": "action", "label": "Action", "choices": acts}]

    def fetch(self, search, f):
        w = db.Where()
        if search:
            w.add("(details ILIKE %s OR username ILIKE %s OR record_id ILIKE %s)", db.like(search), db.like(search), db.like(search))
        if f.get("module"):
            w.add("module = %s", f["module"])
        if f.get("action"):
            w.add("action = %s", f["action"])
        if f.get("date_from"):
            w.add("created_at >= %s", datetime.combine(f["date_from"], datetime.min.time()))
        if f.get("date_to"):
            w.add("created_at < %s", datetime.combine(f["date_to"] + timedelta(days=1), datetime.min.time()))
        return db.query("SELECT id, created_at, username, action, module, record_id, details FROM audit_logs %s ORDER BY created_at DESC LIMIT 2000" % w.sql(), w.params)


class HolidaysPage(CrudPage):
    title = "Holidays"
    module = "System Settings"
    table = "holidays"
    add_label = "Add Holiday"
    columns = [("holiday_date", "Date", 110), ("weekday", "Day", 110), ("name", "Holiday", 300)]

    def fetch(self, search, f):
        w = db.Where()
        if search:
            w.add("name ILIKE %s", db.like(search))
        rows = db.query("SELECT id, holiday_date, name FROM holidays %s ORDER BY holiday_date" % w.sql(), w.params)
        for r in rows:
            r["weekday"] = r["holiday_date"].strftime("%A")
        return rows

    def fields(self, row=None):
        return [{"name": "holiday_date", "label": "Date", "type": "date", "required": True},
                {"name": "name", "label": "Holiday Name", "required": True, "maxlen": 100}]


class LeaveTypesPage(CrudPage):
    title = "Leave Types"
    module = "System Settings"
    table = "leave_types"
    add_label = "Add Leave Type"
    columns = [("name", "Leave Type", 220), ("days_per_year", "Days / Year", 100, "e"), ("is_paid", "Paid", 70, "center")]

    def fetch(self, search, f):
        w = db.Where()
        if search:
            w.add("name ILIKE %s", db.like(search))
        return db.query("SELECT * FROM leave_types %s ORDER BY id" % w.sql(), w.params)

    def fields(self, row=None):
        return [{"name": "name", "label": "Leave Type", "required": True, "maxlen": 60},
                {"name": "days_per_year", "label": "Days per Year", "type": "decimal", "required": True},
                {"name": "is_paid", "label": "Paid Leave", "type": "check"}]

    def defaults(self):
        return {"days_per_year": 0, "is_paid": True}


class BackupPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=C["bg"])
        self.app = app
        head = tk.Frame(self, bg=C["bg"])
        head.pack(fill="x", padx=24, pady=(18, 8))
        tk.Label(head, text=t("Backup & Restore"), font=font(22, "bold"), bg=C["bg"], fg=C["text"]).pack(side="left")
        r = tk.Frame(head, bg=C["bg"])
        r.pack(side="right")
        FlatButton(r, t("Open Backup Folder"), lambda: open_path(backup.backup_dir()), "outline").pack(side="left", padx=4)
        FlatButton(r, t("Restore from File…"), self.restore_file, "outline").pack(side="left", padx=4)
        FlatButton(r, "+  " + t("Create Backup Now"), self.create, "primary").pack(side="left", padx=(8, 0))
        info = Card(self)
        info.pack(fill="x", padx=24, pady=(0, 10))
        p = db_params()
        tk.Label(info, text="%s: %s   |   %s: %s:%s   |   %s: %s" % (t("Database"), p["dbname"], t("Server"), p["host"], p["port"], t("Backup folder"), backup.backup_dir()),
                 bg=C["card"], fg=C["muted"], font=font(10), anchor="w").pack(fill="x", padx=14, pady=12)
        bar = tk.Frame(self, bg=C["bg"])
        bar.pack(fill="x", padx=24, pady=(0, 8))
        FlatButton(bar, t("Restore Selected"), self.restore_selected, "danger", pady=5).pack(side="left", padx=(0, 6))
        FlatButton(bar, t("Delete Selected"), self.delete_selected, "outline", pady=5).pack(side="left")
        card = Card(self)
        card.pack(fill="both", expand=True, padx=24, pady=(0, 18))
        self.table = DataTable(card, [("name", "Backup File", 340), ("size", "Size", 100, "e"), ("created", "Created", 150)])
        self.table.pack(fill="both", expand=True, padx=2, pady=2)
        self.refresh()

    def refresh(self):
        self.table.set_rows(backup.list_backups())

    def create(self):
        try:
            path = backup.create_backup()
            session.audit("BACKUP", "Backup & Restore", None, path.name)
            show_info("%s\n%s" % (t("Backup created:"), path), self)
        except Exception as e:
            show_error(friendly(e), self)
        self.refresh()

    def _restore(self, path):
        if not confirm(t("Restoring replaces ALL current data with the backup. Continue?"), self):
            return
        try:
            backup.restore_backup(path)
            session.audit("RESTORE", "Backup & Restore", None, str(path.name if hasattr(path, "name") else path))
            show_info(t("Restore completed."), self)
        except Exception as e:
            show_error(friendly(e), self)
        self.refresh()

    def restore_selected(self):
        row = self.table.selected_row()
        if not row:
            return show_info(t("Please select a row first."), self)
        from pathlib import Path
        self._restore(Path(row["path"]))

    def restore_file(self):
        p = filedialog.askopenfilename(parent=self, filetypes=[("Backup", "*.dump"), ("All", "*.*")])
        if p:
            from pathlib import Path
            self._restore(Path(p))

    def delete_selected(self):
        row = self.table.selected_row()
        if row and confirm(t("Delete the selected record?"), self):
            from pathlib import Path
            Path(row["path"]).unlink(missing_ok=True)
            self.refresh()


class SettingsPage(tk.Frame):
    TABS = [("Company", "company"), ("Preferences", "prefs"), ("Holidays", "holidays"), ("Leave Types", "leave"), ("Security", "security")]

    def __init__(self, parent, app):
        super().__init__(parent, bg=C["bg"])
        self.app = app
        tk.Label(self, text=t("System Settings"), font=font(22, "bold"), bg=C["bg"], fg=C["text"]).pack(anchor="w", padx=24, pady=(18, 8))
        bar = tk.Frame(self, bg=C["bg"])
        bar.pack(fill="x", padx=24, pady=(0, 10))
        self.btns = {}
        for label, key in self.TABS:
            b = FlatButton(bar, t(label), lambda k=key: self.show(k), "outline", pady=6)
            b.pack(side="left", padx=(0, 6))
            self.btns[key] = b
        self.area = tk.Frame(self, bg=C["bg"])
        self.area.pack(fill="both", expand=True, padx=24, pady=(0, 18))
        self.show("company")

    def show(self, key):
        for k, b in self.btns.items():
            kind = "primary" if k == key else "outline"
            bg, fg, hov = FlatButton.STYLES[kind]
            b.config(bg=bg, fg=fg)
            b._bg, b._fg, b._hover = bg, fg, hov
        for w in self.area.winfo_children():
            w.destroy()
        getattr(self, "_" + key)(self.area)

    def _card_form(self, parent, title, fields, initial, on_save, columns=2, save="Save Changes"):
        card = Card(parent)
        card.pack(fill="x", anchor="n")
        tk.Label(card, text=t(title), font=font(14, "bold"), bg=C["card"], fg=C["text"]).pack(anchor="w", padx=18, pady=(14, 4))
        panel = FormPanel(card, fields, initial, columns=columns)
        panel.pack(fill="x", padx=10, pady=6)
        msg = tk.Label(card, text="", bg=C["card"], font=font(10), anchor="w")
        msg.pack(fill="x", padx=18)

        def go():
            data, err = panel.collect()
            if err:
                return msg.config(text=err, fg=C["danger"])
            try:
                on_save(data)
                msg.config(text=t("Saved."), fg=C["success"])
            except Exception as e:
                msg.config(text=friendly(e), fg=C["danger"])
        FlatButton(card, t(save), go, "primary").pack(anchor="e", padx=18, pady=(4, 16))

    def _company(self, parent):
        c = db.query_one("SELECT * FROM company") or {}
        fields = [{"name": "name", "label": "Company Name", "required": True, "maxlen": 150},
                  {"name": "legal_name", "label": "Legal Name", "maxlen": 200},
                  {"name": "industry", "label": "Industry", "maxlen": 100}, {"name": "tax_id", "label": "Tax ID", "maxlen": 50},
                  {"name": "address", "label": "Address", "maxlen": 255, "span": True},
                  {"name": "city", "label": "City", "maxlen": 100}, {"name": "country", "label": "Country", "maxlen": 100},
                  {"name": "phone", "label": "Phone", "maxlen": 40}, {"name": "email", "label": "E-mail", "maxlen": 150},
                  {"name": "website", "label": "Website", "maxlen": 150}, {"name": "founded_date", "label": "Founded", "type": "date"},
                  {"name": "currency", "label": "Currency", "readonly": True}]

        def save(d):
            cols = list(d)
            db.execute("UPDATE company SET %s, updated_at=NOW()" % ",".join("%s=%%s" % k for k in cols), [d[k] for k in cols])
            session.audit("UPDATE", "System Settings", None, "Company profile updated")
        self._card_form(parent, "Company Profile", fields, c, save)

    def _prefs(self, parent):
        init = {k: get_setting(k, "") for k in ("work_start", "late_after", "standard_hours", "lunch_break_hours", "default_language", "pg_bin_path", "backup_dir")}
        fields = [{"name": "work_start", "label": "Work Start Time", "type": "time", "required": True},
                  {"name": "late_after", "label": "Mark Late After", "type": "time", "required": True},
                  {"name": "standard_hours", "label": "Standard Hours per Day", "type": "decimal", "required": True},
                  {"name": "lunch_break_hours", "label": "Lunch Break (hours)", "type": "decimal", "required": True},
                  {"name": "default_language", "label": "Default Language", "type": "choice", "choices": [("en", "English"), ("bn", "বাংলা")], "required": True},
                  {"name": "backup_dir", "label": "Backup Folder (blank = default)", "maxlen": 300},
                  {"name": "pg_bin_path", "label": "PostgreSQL bin Folder (for backup)", "maxlen": 300, "span": True}]

        def save(d):
            for k, v in d.items():
                set_setting(k, v.strftime("%H:%M") if hasattr(v, "strftime") else str(v if v is not None else ""))
            session.audit("UPDATE", "System Settings", None, "Preferences updated")
        self._card_form(parent, "Preferences", fields, init, save)

    def _holidays(self, parent):
        HolidaysPage(parent, self.app, embedded=True).pack(fill="both", expand=True)

    def _leave(self, parent):
        LeaveTypesPage(parent, self.app, embedded=True).pack(fill="both", expand=True)

    def _security(self, parent):
        u = session.state["user"]
        fields = [{"name": "current", "label": "Current Password", "type": "password", "required": True, "span": True},
                  {"name": "new", "label": "New Password", "type": "password", "required": True},
                  {"name": "confirm", "label": "Confirm New Password", "type": "password", "required": True}]

        def save(d):
            row = db.query_one("SELECT password_hash FROM users WHERE id=%s", (u["id"],))
            if not verify_password(d["current"], row["password_hash"]):
                raise ValueError("Current password is incorrect.")
            if d["new"] != d["confirm"]:
                raise ValueError("The new passwords do not match.")
            prob = password_problem(d["new"])
            if prob:
                raise ValueError(prob)
            db.execute("UPDATE users SET password_hash=%s WHERE id=%s", (hash_password(d["new"]), u["id"]))
            session.audit("PASSWORD", "Authentication", u["id"], "Administrator password changed")
        self._card_form(parent, "Change Admin Password", fields, {}, save, save="Update Password")
        info = Card(parent)
        info.pack(fill="x", pady=(10, 0))
        tk.Label(info, text="%s: %s   |   %s: %s" % (t("Signed in as"), u["username"], t("Role"), u["role"]), bg=C["card"], fg=C["muted"], font=font(10)).pack(anchor="w", padx=18, pady=12)
