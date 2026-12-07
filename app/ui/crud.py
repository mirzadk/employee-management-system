"""Generic list + search + filter + add/edit/delete page used by most modules."""
import tkinter as tk
from datetime import date, datetime, timedelta
from tkinter import ttk, filedialog

from .. import db, session
from ..errors import friendly
from ..i18n import t
from ..services import exports
from ..services.common import get_setting
from ..services.system import open_path
from .theme import C, font
from .widgets import Card, DataTable, FlatButton, FormDialog, confirm, display, show_error, show_info


class CrudPage(tk.Frame):
    title = ""
    module = ""
    table = ""
    columns = []
    add_label = "Add New"
    allow_add = allow_edit = allow_delete = True
    date_range = None            # (days_back_default_from, days_forward_default_to) -> shows From/To filters
    embedded = False

    def __init__(self, parent, app, embedded=False):
        super().__init__(parent, bg=C["bg"])
        self.app, self.embedded = app, embedded
        self.rows = []
        self.filter_vars, self.filter_maps = {}, {}
        self._after = None
        self._build()
        self.refresh()

    # ---- to override ---------------------------------------------------------
    def filters(self):
        return []                       # [{"name", "label", "choices": [(value, label)]}]

    def fetch(self, search, f):
        raise NotImplementedError

    def fields(self, row=None):
        return []

    def defaults(self):
        return {}

    def validate(self, data, row_id):
        pass

    def create(self, data):
        cols = list(data.keys())
        sql = "INSERT INTO %s (%s) VALUES (%s) RETURNING id" % (self.table, ",".join(cols), ",".join(["%s"] * len(cols)))
        return db.execute(sql, [data[c] for c in cols])[0]["id"]

    def update(self, row_id, data):
        cols = list(data.keys())
        sql = "UPDATE %s SET %s WHERE id=%%s" % (self.table, ",".join("%s=%%s" % c for c in cols))
        db.execute(sql, [data[c] for c in cols] + [row_id])

    def remove(self, row_id):
        db.execute("DELETE FROM %s WHERE id=%%s" % self.table, (row_id,))

    def load(self, row_id):
        return db.query_one("SELECT * FROM %s WHERE id=%%s" % self.table, (row_id,))

    def can_delete(self, row):
        return True

    def can_edit(self, row):
        return True

    def describe(self, data):
        return ", ".join("%s=%s" % (k, v) for k, v in list(data.items())[:4])

    def extra_actions(self):
        return []                       # [(label, kind, callback(row), needs_selection)]

    def view_row(self, row):
        pass

    # ---- UI ------------------------------------------------------------------------
    def _build(self):
        head = tk.Frame(self, bg=C["bg"])
        head.pack(fill="x", padx=24 if not self.embedded else 0, pady=(18 if not self.embedded else 6, 8))
        tk.Label(head, text=t(self.title), font=font(22 if not self.embedded else 14, "bold"), bg=C["bg"], fg=C["text"]).pack(side="left")
        right = tk.Frame(head, bg=C["bg"])
        right.pack(side="right")
        FlatButton(right, t("Export PDF"), lambda: self.export("pdf"), "outline").pack(side="left", padx=4)
        FlatButton(right, t("Export Excel"), lambda: self.export("xlsx"), "outline").pack(side="left", padx=4)
        if self.allow_add:
            FlatButton(right, "+  " + t(self.add_label), self.add, "primary").pack(side="left", padx=(8, 0))

        bar = Card(self)
        bar.pack(fill="x", padx=24 if not self.embedded else 0, pady=(0, 10))
        inner = tk.Frame(bar, bg=C["card"])
        inner.pack(fill="x", padx=12, pady=10)
        self.search_var = tk.StringVar()
        ttk.Entry(inner, textvariable=self.search_var, width=26, font=font(11)).pack(side="left", padx=(0, 10))
        self.search_var.trace_add("write", lambda *a: self._debounce())
        tk.Label(inner, text="🔍" if False else t("Search"), bg=C["card"], fg=C["muted"], font=font(9)).pack(side="left", padx=(0, 12))
        for f in self.filters():
            choices = [("", "All")] + list(f["choices"])
            labels = [t(l) for _, l in choices]
            self.filter_maps[f["name"]] = {labels[i]: choices[i][0] for i in range(len(labels))}
            var = tk.StringVar(value=labels[0])
            tk.Label(inner, text=t(f["label"]), bg=C["card"], fg=C["muted"], font=font(9, "bold")).pack(side="left", padx=(4, 4))
            cb = ttk.Combobox(inner, textvariable=var, values=labels, state="readonly", width=max(12, min(26, max(len(l) for l in labels) + 2)))
            cb.pack(side="left", padx=(0, 8))
            cb.bind("<<ComboboxSelected>>", lambda e: self.refresh())
            self.filter_vars[f["name"]] = var
        if self.date_range:
            back, fwd = self.date_range
            self.from_var = tk.StringVar(value=(date.today() - timedelta(days=back)).isoformat())
            self.to_var = tk.StringVar(value=(date.today() + timedelta(days=fwd)).isoformat())
            for lab, v in ((t("From"), self.from_var), (t("To"), self.to_var)):
                tk.Label(inner, text=lab, bg=C["card"], fg=C["muted"], font=font(9, "bold")).pack(side="left", padx=(4, 3))
                e = ttk.Entry(inner, textvariable=v, width=11, font=font(10))
                e.pack(side="left", padx=(0, 6))
                e.bind("<Return>", lambda ev: self.refresh())
            FlatButton(inner, t("Apply"), self.refresh, "secondary", pady=5).pack(side="left", padx=4)

        acts = tk.Frame(inner, bg=C["card"])
        acts.pack(side="right")
        for label, kind, cb, needs in self.extra_actions():
            FlatButton(acts, t(label), (lambda c=cb: self._with_row(c)) if needs else cb, kind, pady=5).pack(side="left", padx=3)
        if self.view_row.__func__ is not CrudPage.view_row:
            FlatButton(acts, t("View"), lambda: self._with_row(self.view_row), "secondary", pady=5).pack(side="left", padx=3)
        if self.allow_edit:
            FlatButton(acts, t("Edit"), self.edit, "secondary", pady=5).pack(side="left", padx=3)
        if self.allow_delete:
            FlatButton(acts, t("Delete"), self.delete, "danger", pady=5).pack(side="left", padx=3)

        card = Card(self)
        card.pack(fill="both", expand=True, padx=24 if not self.embedded else 0, pady=(0, 6))
        self.table = DataTable(card, self.columns, on_double=self._double)
        self.table.pack(fill="both", expand=True, padx=2, pady=2)
        self.count_lbl = tk.Label(self, text="", bg=C["bg"], fg=C["muted"], font=font(10), anchor="w")
        self.count_lbl.pack(fill="x", padx=26 if not self.embedded else 2, pady=(0, 10))

    def _double(self):
        row = self.table.selected_row()
        if row is None:
            return
        if self.allow_edit:
            self.edit()
        else:
            self._with_row(self.view_row)

    def _debounce(self):
        if self._after:
            self.after_cancel(self._after)
        self._after = self.after(300, self.refresh)

    def _with_row(self, cb):
        row = self.table.selected_row()
        if row is None:
            show_info(t("Please select a row first."), self)
            return
        cb(row)

    def filter_values(self):
        out = {}
        for name, var in self.filter_vars.items():
            out[name] = self.filter_maps[name].get(var.get()) or None
        if self.date_range:
            for key, v in (("date_from", self.from_var), ("date_to", self.to_var)):
                try:
                    out[key] = datetime.strptime(v.get().strip(), "%Y-%m-%d").date()
                except ValueError:
                    out[key] = None
        return out

    def refresh(self):
        self._after = None
        try:
            rows = self.fetch(self.search_var.get().strip(), self.filter_values())
        except Exception as e:
            show_error(friendly(e), self)
            rows = []
        self.rows = rows
        self.table.set_rows(rows)
        self.count_lbl.config(text="%d %s" % (len(rows), t("records")))

    # ---- actions ------------------------------------------------------------------------------
    def add(self):
        FormDialog(self, self.add_label, self.fields(None), self.defaults(), self._do_create)

    def _do_create(self, data):
        self.validate(data, None)
        new_id = self.create(data)
        session.audit("CREATE", self.module or self.title, new_id, self.describe(data))
        self.refresh()
        self.after_create(new_id)

    def after_create(self, new_id):
        pass

    def edit(self):
        row = self.table.selected_row()
        if row is None:
            return show_info(t("Please select a row first."), self)
        if not self.can_edit(row):
            return show_info(t("This record cannot be edited in its current state."), self)
        rid = row["id"]
        FormDialog(self, "Edit", self.fields(row), self.load(rid), lambda d: self._do_update(rid, d))

    def _do_update(self, rid, data):
        self.validate(data, rid)
        self.update(rid, data)
        session.audit("UPDATE", self.module or self.title, rid, self.describe(data))
        self.refresh()

    def delete(self):
        row = self.table.selected_row()
        if row is None:
            return show_info(t("Please select a row first."), self)
        if not self.can_delete(row):
            return show_info(t("This record cannot be deleted. History must be preserved."), self)
        if not confirm(t("Delete the selected record?"), self):
            return
        try:
            self.remove(row["id"])
            session.audit("DELETE", self.module or self.title, row["id"])
        except Exception as e:
            show_error(friendly(e), self)
        self.refresh()

    # ---- export ----------------------------------------------------------------------------------
    def export_data(self, translated):
        heads = [t(c[1]) if translated else c[1] for c in self.columns]
        rows = []
        for r in self.rows:
            rows.append([self._export_cell(r, c, translated) for c in self.columns])
        return heads, rows

    @staticmethod
    def _export_cell(r, c, translated):
        v = r.get(c[0])
        fmt = c[4] if len(c) > 4 else None
        if fmt:
            return fmt(v)
        if hasattr(v, "isoformat"):
            return v.strftime("%H:%M") if hasattr(v, "hour") and not hasattr(v, "year") else display(v)
        if isinstance(v, bool):
            return "Yes" if v else "No"
        return v if v is not None else ""

    def export(self, kind):
        do_export(self, self.title, *self.export_data(kind == "xlsx"), kind=kind)


def do_export(parent, title, headers, rows, kind):
    from ..db import scalar
    try:
        company = scalar("SELECT name FROM company", default="")
    except Exception:
        company = ""
    ext = ".xlsx" if kind == "xlsx" else ".pdf"
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    base = "".join(ch if ch.isalnum() else "_" for ch in title).strip("_")
    path = filedialog.asksaveasfilename(parent=parent, defaultextension=ext, initialfile="%s_%s%s" % (base, stamp, ext),
                                        filetypes=[("Excel" if kind == "xlsx" else "PDF", "*" + ext)])
    if not path:
        return None
    try:
        (exports.to_excel if kind == "xlsx" else exports.to_pdf)(path, title, headers, rows, company)
    except Exception as e:
        show_error("%s: %s" % (t("Export failed"), e), parent)
        return None
    session.audit("EXPORT", "Reports & Analytics", None, "%s -> %s" % (title, ext))
    open_path(path)
    return path
