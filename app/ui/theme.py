import sys
from tkinter import ttk

C = {
    "bg": "#f4f6fb", "sidebar": "#0f172a", "sidebar_hover": "#1e293b", "sidebar_active": "#4f46e5",
    "card": "#ffffff", "border": "#e5e9f2", "text": "#0f172a", "muted": "#64748b",
    "primary": "#4f46e5", "primary_dark": "#4338ca", "success": "#16a34a", "warning": "#f59e0b",
    "danger": "#dc2626", "info": "#0ea5e9", "violet": "#8b5cf6", "pink": "#ec4899", "teal": "#14b8a6",
}
PALETTE = ["#4f46e5", "#0ea5e9", "#14b8a6", "#f59e0b", "#ec4899", "#8b5cf6", "#16a34a", "#f97316"]

if sys.platform == "darwin":
    FAMILY = "Helvetica Neue"
elif sys.platform.startswith("win"):
    FAMILY = "Segoe UI"
else:
    FAMILY = "DejaVu Sans"


def font(size=11, weight="normal"):
    return (FAMILY, size, weight)


def apply_style(root):
    root.configure(bg=C["bg"])
    s = ttk.Style(root)
    s.theme_use("clam")
    s.configure("Treeview", background="white", fieldbackground="white", foreground=C["text"],
                rowheight=30, borderwidth=0, font=font(11))
    s.configure("Treeview.Heading", background="#eef1f8", foreground=C["muted"], font=font(10, "bold"),
                relief="flat", padding=(8, 8), borderwidth=0)
    s.map("Treeview", background=[("selected", "#e0e7ff")], foreground=[("selected", C["text"])])
    s.map("Treeview.Heading", background=[("active", "#e2e8f0")])
    s.configure("TEntry", padding=6, fieldbackground="white", bordercolor=C["border"],
                lightcolor=C["border"], darkcolor=C["border"])
    s.map("TEntry", bordercolor=[("focus", C["primary"])], lightcolor=[("focus", C["primary"])],
          darkcolor=[("focus", C["primary"])])
    s.configure("TCombobox", fieldbackground="white", background="white", bordercolor=C["border"],
                lightcolor=C["border"], darkcolor=C["border"], arrowsize=14, padding=5, foreground=C["text"])
    s.map("TCombobox", fieldbackground=[("readonly", "white")], selectbackground=[("readonly", "white")],
          selectforeground=[("readonly", C["text"])], bordercolor=[("focus", C["primary"])])
    root.option_add("*TCombobox*Listbox.font", font(11))
    for orient in ("Vertical", "Horizontal"):
        s.configure("%s.TScrollbar" % orient, background="#cbd5e1", troughcolor="#f1f5f9",
                    bordercolor="#f1f5f9", lightcolor="#cbd5e1", darkcolor="#cbd5e1", arrowcolor="#64748b")
    s.configure("TNotebook", background=C["card"], borderwidth=0)
    s.configure("TNotebook.Tab", padding=(16, 8), font=font(10, "bold"), background="#eef1f8", foreground=C["muted"])
    s.map("TNotebook.Tab", background=[("selected", "white")], foreground=[("selected", C["primary"])])
