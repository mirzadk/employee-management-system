"""Reusable modern-looking widgets built on plain Tk/ttk (works on macOS Aqua without custom themes)."""
import math
import sys
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation

from .theme import C, PALETTE, font
from ..i18n import t

MAC = sys.platform == "darwin"


# ---- formatting ---------------------------------------------------------------
def fmt_money(v):
    try:
        return "${:,.2f}".format(Decimal(v))
    except Exception:
        return ""


def fmt_money0(v):
    try:
        return "${:,.0f}".format(Decimal(v))
    except Exception:
        return ""


def display(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return t("Yes") if v else t("No")
    if isinstance(v, (Decimal, float)):
        return "{:,.2f}".format(v)
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d %H:%M")
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, time):
        return v.strftime("%H:%M")
    if isinstance(v, str):
        return t(v)
    return str(v)


def short_num(v):
    v = float(v)
    if abs(v) >= 1_000_000:
        return "%.1fM" % (v / 1_000_000)
    if abs(v) >= 1000:
        return "%.0fk" % (v / 1000) if v % 1000 == 0 else "%.1fk" % (v / 1000)
    return "%g" % v


# ---- message helpers -----------------------------------------------------------
def show_info(msg, parent=None):
    messagebox.showinfo(t("Information"), msg, parent=parent)


def show_error(msg, parent=None):
    messagebox.showerror(t("Error"), msg, parent=parent)


def confirm(msg, parent=None):
    return messagebox.askyesno(t("Please confirm"), msg, parent=parent)


# ---- basic widgets -------------------------------------------------------------
class FlatButton(tk.Label):
    STYLES = {
        "primary": (C["primary"], "white", C["primary_dark"]),
        "secondary": ("#eef2ff", C["primary"], "#e0e7ff"),
        "danger": ("#fee2e2", C["danger"], "#fecaca"),
        "success": ("#dcfce7", "#15803d", "#bbf7d0"),
        "outline": ("white", C["text"], "#f1f5f9"),
        "dark": (C["sidebar"], "white", C["sidebar_hover"]),
    }

    def __init__(self, parent, text, command=None, kind="primary", padx=14, pady=7, **kw):
        bg, fg, hover = self.STYLES[kind]
        extra = {}
        if kind == "outline":
            extra = dict(highlightthickness=1, highlightbackground=C["border"], highlightcolor=C["border"])
        super().__init__(parent, text=text, bg=bg, fg=fg, font=font(10, "bold"), padx=padx, pady=pady,
                         cursor="pointinghand" if MAC else "hand2", **extra, **kw)
        self._bg, self._fg, self._hover, self._cmd, self._enabled = bg, fg, hover, command, True
        self.bind("<Enter>", lambda e: self._enabled and self.config(bg=self._hover))
        self.bind("<Leave>", lambda e: self.config(bg=self._bg))
        self.bind("<ButtonRelease-1>", self._click)

    def _click(self, e):
        if self._enabled and self._cmd and 0 <= e.x <= self.winfo_width() and 0 <= e.y <= self.winfo_height():
            self._cmd()

    def set_enabled(self, on):
        self._enabled = on
        self.config(fg=self._fg if on else "#94a3b8")


class Card(tk.Frame):
    def __init__(self, parent, **kw):
        super().__init__(parent, bg=C["card"], highlightthickness=1, highlightbackground=C["border"],
                         highlightcolor=C["border"], **kw)


class ScrollFrame(tk.Frame):
    def __init__(self, parent, bg=None, **kw):
        bg = bg or C["bg"]
        super().__init__(parent, bg=bg, **kw)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.vsb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.vsb.set)
        self.vsb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.body = tk.Frame(self.canvas, bg=bg)
        self._win = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.body.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._win, width=e.width))
        self.canvas.bind("<Enter>", self._bind_wheel)
        self.canvas.bind("<Leave>", self._unbind_wheel)
        self.body.bind("<Enter>", self._bind_wheel)

    def _bind_wheel(self, _e=None):
        self.canvas.bind_all("<MouseWheel>", self._on_wheel)

    def _unbind_wheel(self, _e=None):
        self.canvas.unbind_all("<MouseWheel>")

    def _on_wheel(self, e):
        if self.body.winfo_reqheight() <= self.canvas.winfo_height():
            return
        step = -e.delta if MAC else -int(e.delta / 120)
        self.canvas.yview_scroll(step, "units")


class StatCard(Card):
    def __init__(self, parent, title, value, subtitle="", color=C["primary"], symbol="●", command=None):
        super().__init__(parent)
        inner = tk.Frame(self, bg=C["card"])
        inner.pack(fill="both", expand=True, padx=16, pady=14)
        icon = tk.Label(inner, text=symbol, bg=color, fg="white", font=font(14, "bold"), width=3, height=1)
        icon.pack(side="right", anchor="n")
        txt = tk.Frame(inner, bg=C["card"])
        txt.pack(side="left", fill="both", expand=True)
        tk.Label(txt, text=title, bg=C["card"], fg=C["muted"], font=font(10), anchor="w").pack(fill="x")
        self.value_lbl = tk.Label(txt, text=value, bg=C["card"], fg=C["text"], font=font(22, "bold"), anchor="w")
        self.value_lbl.pack(fill="x")
        tk.Label(txt, text=subtitle, bg=C["card"], fg=C["muted"], font=font(9), anchor="w").pack(fill="x")
        if command:
            for w in [self, inner, icon, txt] + list(txt.winfo_children()):
                w.configure(cursor="pointinghand" if MAC else "hand2")
                w.bind("<Button-1>", lambda e: command())


# ---- charts (drawn on Canvas, no extra dependencies) ----------------------------------
def nice_max(v):
    if v <= 0:
        return 1
    exp = 10 ** math.floor(math.log10(v))
    f = v / exp
    for m in (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if f <= m:
            return m * exp
    return 10 * exp


class _Chart(tk.Canvas):
    def __init__(self, parent, height=240, **kw):
        super().__init__(parent, height=height, bg=C["card"], highlightthickness=0, **kw)
        self.data = []
        self.bind("<Configure>", lambda e: self.draw())

    def set_data(self, data):
        self.data = data
        self.draw()

    def _empty(self, w, h):
        self.create_text(w / 2, h / 2, text=t("No data"), fill=C["muted"], font=font(11))


class BarChart(_Chart):
    def __init__(self, parent, color=None, money=False, **kw):
        super().__init__(parent, **kw)
        self.color, self.money = color, money

    def draw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 60 or h < 60:
            return
        if not self.data:
            return self._empty(w, h)
        ml, mr, mt, mb = 48, 12, 16, 40
        top = nice_max(max(float(v) for _, v in self.data) or 1)
        ph = h - mt - mb
        for i in range(5):
            y = mt + ph * (1 - i / 4.0)
            self.create_line(ml, y, w - mr, y, fill="#eef1f6")
            lab = short_num(top * i / 4.0)
            self.create_text(ml - 6, y, text=("$" + lab) if self.money else lab, anchor="e", fill=C["muted"], font=font(9))
        slot = (w - ml - mr) / len(self.data)
        bw = min(52, slot * 0.58)
        for i, (lab, v) in enumerate(self.data):
            v = float(v)
            x0 = ml + slot * i + (slot - bw) / 2
            y1 = mt + ph
            y0 = y1 - ph * v / top
            col = self.color or PALETTE[i % len(PALETTE)]
            self.create_rectangle(x0, y0, x0 + bw, y1, fill=col, outline="")
            self.create_text(x0 + bw / 2, y0 - 8, text=short_num(v), fill=C["text"], font=font(9, "bold"))
            lab = t(lab)
            self.create_text(x0 + bw / 2, y1 + 14, text=lab if len(lab) <= 12 else lab[:11] + "…", fill=C["muted"], font=font(9))


class DonutChart(_Chart):
    def draw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 80 or h < 80:
            return
        total = sum(float(v) for _, v in self.data)
        if not self.data or total <= 0:
            return self._empty(w, h)
        size = min(h - 24, w * 0.5)
        cx, cy = 14 + size / 2, h / 2
        th = size * 0.2
        box = (cx - size / 2 + th / 2, cy - size / 2 + th / 2, cx + size / 2 - th / 2, cy + size / 2 - th / 2)
        start = 90.0
        for i, (lab, v) in enumerate(self.data):
            ext = -360.0 * float(v) / total
            if len(self.data) == 1:
                ext = -359.99
            self.create_arc(*box, start=start, extent=ext, style="arc", width=th, outline=PALETTE[i % len(PALETTE)])
            start += ext
        self.create_text(cx, cy - 8, text="%d" % total, font=font(20, "bold"), fill=C["text"])
        self.create_text(cx, cy + 14, text=t("Total"), font=font(9), fill=C["muted"])
        lx, ly = cx + size / 2 + 26, max(14, cy - len(self.data) * 12)
        for i, (lab, v) in enumerate(self.data):
            self.create_rectangle(lx, ly + 3, lx + 10, ly + 13, fill=PALETTE[i % len(PALETTE)], outline="")
            self.create_text(lx + 16, ly + 8, anchor="w", text="%s  (%d)" % (t(lab), v), fill=C["text"], font=font(10))
            ly += 24


class LineChart(_Chart):
    def __init__(self, parent, color=None, ymin=0, suffix="", **kw):
        super().__init__(parent, **kw)
        self.color, self.ymin, self.suffix = color or C["primary"], ymin, suffix

    def draw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 60 or h < 60:
            return
        if len(self.data) < 2:
            return self._empty(w, h)
        ml, mr, mt, mb = 46, 14, 16, 34
        vals = [float(v) for _, v in self.data]
        top = max(vals)
        top = nice_max(top) if self.ymin == 0 else min(100, math.ceil(top / 5.0) * 5 + 5)
        lo = self.ymin
        ph, pw = h - mt - mb, w - ml - mr
        for i in range(5):
            y = mt + ph * (1 - i / 4.0)
            self.create_line(ml, y, w - mr, y, fill="#eef1f6")
            self.create_text(ml - 6, y, text="%s%s" % (short_num(lo + (top - lo) * i / 4.0), self.suffix), anchor="e", fill=C["muted"], font=font(9))
        pts = []
        for i, (lab, v) in enumerate(self.data):
            x = ml + pw * i / (len(self.data) - 1)
            y = mt + ph * (1 - (float(v) - lo) / (top - lo))
            pts.append((x, y, lab, v))
        poly = [ml, mt + ph] + [c for p in pts for c in p[:2]] + [pts[-1][0], mt + ph]
        self.create_polygon(*poly, fill="#e0e7ff", outline="")
        self.create_line(*[c for p in pts for c in p[:2]], fill=self.color, width=2.5, smooth=True)
        step = max(1, len(pts) // 7)
        for i, (x, y, lab, v) in enumerate(pts):
            self.create_oval(x - 3, y - 3, x + 3, y + 3, fill="white", outline=self.color, width=2)
            if i % step == 0 or i == len(pts) - 1:
                self.create_text(x, mt + ph + 14, text=lab, fill=C["muted"], font=font(9))


# ---- table ----------------------------------------------------------------------------
_RED = {"Absent", "Rejected", "Resigned", "Terminated", "Failed"}
_AMBER = {"Pending", "Late", "Half Day", "On Hold", "Draft"}


class DataTable(tk.Frame):
    """columns: (key, heading, width, anchor, formatter?)  - rows are dicts."""

    def __init__(self, parent, columns, on_double=None, on_select=None, height=14):
        super().__init__(parent, bg=C["card"])
        self.columns, self.rows = columns, []
        self.keys = [c[0] for c in columns]
        self._sort_key, self._sort_rev = None, False
        self.tree = ttk.Treeview(self, columns=self.keys, show="headings", selectmode="browse", height=height)
        for col in columns:
            self.tree.heading(col[0], text=t(col[1]), command=lambda k=col[0]: self.sort_by(k))
            self.tree.column(col[0], width=col[2], minwidth=50, anchor=col[3] if len(col) > 3 else "w", stretch=True)
        vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self.tree.tag_configure("odd", background="#f8fafc")
        self.tree.tag_configure("even", background="white")
        self.tree.tag_configure("red", foreground=C["danger"])
        self.tree.tag_configure("amber", foreground="#b45309")
        if on_double:
            self.tree.bind("<Double-1>", lambda e: on_double())
        if on_select:
            self.tree.bind("<<TreeviewSelect>>", lambda e: on_select())

    def cell(self, row, col):
        v = row.get(col[0])
        fmt = col[4] if len(col) > 4 else None
        return fmt(v) if fmt else display(v)

    def set_rows(self, rows):
        self.rows = list(rows)
        self._render()

    def _render(self):
        self.tree.delete(*self.tree.get_children())
        for i, r in enumerate(self.rows):
            tags = ["odd" if i % 2 else "even"]
            st = r.get("status") or r.get("payment_status")
            if st in _RED:
                tags.append("red")
            elif st in _AMBER:
                tags.append("amber")
            self.tree.insert("", "end", iid=str(i), values=[self.cell(r, c) for c in self.columns], tags=tags)

    def sort_by(self, key):
        self._sort_rev = (not self._sort_rev) if self._sort_key == key else False
        self._sort_key = key

        def k(r):
            v = r.get(key)
            return (v is None, v if isinstance(v, (int, float, Decimal, date, datetime, time)) else str(v or "").lower())
        try:
            self.rows.sort(key=k, reverse=self._sort_rev)
        except TypeError:
            self.rows.sort(key=lambda r: str(r.get(key)), reverse=self._sort_rev)
        self._render()

    def selected_row(self):
        sel = self.tree.selection()
        return self.rows[int(sel[0])] if sel else None


# ---- forms ----------------------------------------------------------------------------------
class FormPanel(tk.Frame):
    """Field spec: name, label, type(text|int|decimal|date|time|choice|textarea|file|password|check),
    required, choices [(value,label)], readonly, span."""

    def __init__(self, parent, fields, initial=None, columns=2, bg=None):
        bg = bg or C["card"]
        super().__init__(parent, bg=bg)
        self.fields, self.initial, self.bg = fields, initial or {}, bg
        self.vars, self.widgets, self.maps = {}, {}, {}
        for c in range(columns):
            self.grid_columnconfigure(c, weight=1, uniform="col")
        r = c = 0
        for f in fields:
            span = columns if (f.get("type") == "textarea" or f.get("span")) else 1
            if c + span > columns:
                r, c = r + 1, 0
            cell = tk.Frame(self, bg=bg)
            cell.grid(row=r, column=c, columnspan=span, sticky="ew", padx=8, pady=5)
            lab = t(f["label"]) + (" *" if f.get("required") else "")
            tk.Label(cell, text=lab, bg=bg, fg=C["muted"], font=font(10, "bold"), anchor="w").pack(fill="x")
            self._make(cell, f)
            c += span
            if c >= columns:
                r, c = r + 1, 0

    # -- widget factory
    def _make(self, cell, f):
        name, typ = f["name"], f.get("type", "text")
        val = self.initial.get(name, f.get("default"))
        ro = f.get("readonly", False)
        if typ == "choice":
            choices = list(f.get("choices", []))
            if not f.get("required"):
                choices = [(None, "—")] + choices
            labels = [t(l) for _, l in choices]
            self.maps[name] = {lab: choices[i][0] for i, lab in enumerate(labels)}
            var = tk.StringVar()
            cb = ttk.Combobox(cell, textvariable=var, values=labels, state="disabled" if ro else "readonly", font=font(11))
            cb.pack(fill="x", pady=(3, 0))
            cur = next((labels[i] for i, (v, _) in enumerate(choices) if v == val), labels[0] if (labels and not f.get("required")) else "")
            var.set(cur)
            self.vars[name] = var
        elif typ == "textarea":
            box = tk.Frame(cell, bg=C["border"], padx=1, pady=1)
            box.pack(fill="x", pady=(3, 0))
            w = tk.Text(box, height=4, font=font(11), relief="flat", wrap="word", bd=0, padx=6, pady=4)
            w.pack(fill="x")
            if val:
                w.insert("1.0", str(val))
            if ro:
                w.config(state="disabled")
            self.widgets[name] = w
        elif typ == "check":
            var = tk.BooleanVar(value=bool(val if val is not None else True))
            tk.Checkbutton(cell, variable=var, text=t("Yes"), bg=self.bg, font=font(11), anchor="w").pack(fill="x", pady=(3, 0))
            self.vars[name] = var
        else:
            var = tk.StringVar(value=self._to_text(val, typ))
            row = tk.Frame(cell, bg=self.bg)
            row.pack(fill="x", pady=(3, 0))
            e = ttk.Entry(row, textvariable=var, font=font(11), show="•" if typ == "password" else "",
                          state="readonly" if ro else "normal")
            e.pack(side="left", fill="x", expand=True)
            if typ == "file":
                def browse(v=var):
                    p = filedialog.askopenfilename(parent=self)
                    if p:
                        v.set(p)
                FlatButton(row, t("Browse"), browse, "secondary", pady=5).pack(side="left", padx=(6, 0))
            self.vars[name] = var
            if typ in ("date", "time") and not ro:
                tk.Label(cell, text="YYYY-MM-DD" if typ == "date" else "HH:MM", bg=self.bg, fg="#94a3b8", font=font(8), anchor="w").pack(fill="x")

    @staticmethod
    def _to_text(val, typ):
        if val is None:
            return ""
        if typ == "date" and hasattr(val, "isoformat"):
            return val.isoformat()
        if typ == "time" and hasattr(val, "strftime"):
            return val.strftime("%H:%M")
        if typ == "decimal":
            return "{:.2f}".format(Decimal(val))
        return str(val)

    # -- reading values back
    def collect(self):
        """Returns (data, error_message). Error is already translated."""
        data = {}
        for f in self.fields:
            name, typ = f["name"], f.get("type", "text")
            if f.get("readonly"):
                continue
            label = t(f["label"])
            if typ == "choice":
                v = self.maps[name].get(self.vars[name].get())
                if v is None and f.get("required"):
                    return None, "%s: %s" % (label, t("This field is required."))
                data[name] = v
                continue
            if typ == "check":
                data[name] = bool(self.vars[name].get())
                continue
            raw = (self.widgets[name].get("1.0", "end") if typ == "textarea" else self.vars[name].get()).strip()
            if raw == "":
                if f.get("required"):
                    return None, "%s: %s" % (label, t("This field is required."))
                data[name] = None
                continue
            try:
                if typ == "int":
                    data[name] = int(raw)
                elif typ == "decimal":
                    data[name] = Decimal(raw.replace(",", ""))
                    if data[name] < 0 and not f.get("allow_negative"):
                        return None, "%s: %s" % (label, t("Value cannot be negative."))
                elif typ == "date":
                    data[name] = datetime.strptime(raw, "%Y-%m-%d").date()
                elif typ == "time":
                    data[name] = datetime.strptime(raw, "%H:%M").time()
                else:
                    if f.get("maxlen") and len(raw) > f["maxlen"]:
                        return None, "%s: %s" % (label, t("Text is too long."))
                    data[name] = raw
            except (ValueError, InvalidOperation):
                msg = {"int": "Enter a whole number.", "decimal": "Enter a valid amount.",
                       "date": "Enter a valid date (YYYY-MM-DD).", "time": "Enter a valid time (HH:MM)."}[typ]
                return None, "%s: %s" % (label, t(msg))
        return data, None


class FormDialog(tk.Toplevel):
    def __init__(self, parent, title, fields, initial=None, on_save=None, columns=2, save_text="Save", width=720):
        super().__init__(parent)
        from ..errors import friendly
        self._friendly = friendly
        self.on_save = on_save
        self.title(t(title))
        self.configure(bg=C["card"])
        self.transient(parent.winfo_toplevel())
        tk.Label(self, text=t(title), font=font(16, "bold"), bg=C["card"], fg=C["text"], anchor="w").pack(fill="x", padx=24, pady=(20, 6))
        wrap = tk.Frame(self, bg=C["card"])
        wrap.pack(fill="both", expand=True, padx=14)
        self.panel = FormPanel(wrap, fields, initial, columns=columns)
        self.panel.pack(fill="both", expand=True)
        self.err = tk.Label(self, text="", fg=C["danger"], bg=C["card"], font=font(10), anchor="w", wraplength=width - 60, justify="left")
        self.err.pack(fill="x", padx=24, pady=(6, 0))
        bar = tk.Frame(self, bg=C["card"])
        bar.pack(fill="x", padx=24, pady=16)
        FlatButton(bar, t(save_text), self._save, "primary").pack(side="right")
        FlatButton(bar, t("Cancel"), self.destroy, "outline").pack(side="right", padx=8)
        self.update_idletasks()
        h = min(self.winfo_reqheight(), self.winfo_screenheight() - 120)
        x = parent.winfo_toplevel().winfo_rootx() + max(20, (parent.winfo_toplevel().winfo_width() - width) // 2)
        y = parent.winfo_toplevel().winfo_rooty() + 40
        self.geometry("%dx%d+%d+%d" % (width if columns > 1 else min(width, 520), h, x, y))
        self.bind("<Escape>", lambda e: self.destroy())
        self.after(80, self._grab)

    def _grab(self):
        try:
            self.grab_set()
            self.focus_force()
        except tk.TclError:
            pass

    def _save(self):
        data, err = self.panel.collect()
        if err:
            self.err.config(text=err)
            return
        try:
            self.on_save(data)
        except Exception as e:  # shown to the user, dialog stays open
            self.err.config(text=self._friendly(e))
            return
        self.destroy()
