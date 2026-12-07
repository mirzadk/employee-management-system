import shutil
from datetime import date
from decimal import Decimal
from pathlib import Path

from .. import db, session
from ..config import DOCS_DIR
from ..i18n import t
from ..services.common import employee_choices
from ..services.system import open_path
from ..ui.crud import CrudPage
from ..ui.widgets import show_info, show_error

RATINGS = [(Decimal(str(x / 2.0)), "%.1f" % (x / 2.0)) for x in range(2, 11)]


class PerformancePage(CrudPage):
    title = "Performance"
    module = "Performance Management"
    table = "performance"
    add_label = "New Review"
    columns = [("employee_code", "ID", 75), ("name", "Employee", 150), ("department", "Department", 160), ("review_period", "Period", 80),
               ("review_date", "Date", 90), ("rating", "Rating", 60, "center"), ("stars", "Score", 90), ("reviewer", "Reviewer", 140), ("status", "Status", 85),
               ("comments", "Comments", 260)]

    def filters(self):
        periods = [(r["review_period"], r["review_period"]) for r in db.query("SELECT DISTINCT review_period FROM performance ORDER BY 1 DESC")]
        return [{"name": "period", "label": "Period", "choices": periods},
                {"name": "status", "label": "Status", "choices": [("Draft", "Draft"), ("Completed", "Completed")]}]

    def fetch(self, search, f):
        w = db.Where()
        if search:
            p = db.like(search)
            w.add("(e.employee_code ILIKE %s OR e.first_name ILIKE %s OR e.last_name ILIKE %s)", p, p, p)
        if f.get("period"):
            w.add("pf.review_period = %s", f["period"])
        if f.get("status"):
            w.add("pf.status = %s", f["status"])
        rows = db.query(
            "SELECT pf.id, e.employee_code, e.first_name || ' ' || e.last_name AS name, d.name AS department, pf.review_period, pf.review_date, pf.rating, "
            "COALESCE(r.first_name || ' ' || r.last_name, '—') AS reviewer, pf.status, pf.comments FROM performance pf JOIN employees e ON e.id=pf.employee_id "
            "JOIN departments d ON d.id=e.department_id LEFT JOIN employees r ON r.id=pf.reviewer_id %s ORDER BY pf.review_date DESC, e.employee_code" % w.sql(), w.params)
        for r in rows:
            n = int(round(float(r["rating"])))
            r["stars"] = "★" * n + "☆" * (5 - n)
        return rows

    def fields(self, row=None):
        emps = employee_choices(False)
        return [{"name": "employee_id", "label": "Employee", "type": "choice", "choices": emps, "required": True},
                {"name": "reviewer_id", "label": "Reviewer", "type": "choice", "choices": emps},
                {"name": "review_period", "label": "Review Period (e.g. Q3 2026)", "required": True, "maxlen": 30},
                {"name": "review_date", "label": "Review Date", "type": "date", "required": True},
                {"name": "rating", "label": "Rating (1-5)", "type": "choice", "choices": RATINGS, "required": True},
                {"name": "status", "label": "Status", "type": "choice", "choices": [("Draft", "Draft"), ("Completed", "Completed")], "required": True},
                {"name": "strengths", "label": "Strengths", "type": "textarea", "maxlen": 500},
                {"name": "improvements", "label": "Areas for Improvement", "type": "textarea", "maxlen": 500},
                {"name": "comments", "label": "Comments", "type": "textarea", "maxlen": 500}]

    def defaults(self):
        return {"review_date": date.today(), "status": "Completed", "rating": Decimal("4.0")}


class DocumentsPage(CrudPage):
    title = "Employee Documents"
    module = "Employee Documents"
    table = "documents"
    add_label = "Upload Document"
    columns = [("employee_code", "ID", 75), ("name", "Employee", 150), ("doc_type", "Type", 140), ("title", "Title", 260),
               ("file_name", "File", 230), ("uploaded_at", "Uploaded", 130)]
    TYPES = ["Employment Contract", "Resume", "ID Verification", "Offer Letter", "Certificate", "Performance Letter", "Other"]

    def filters(self):
        return [{"name": "type", "label": "Type", "choices": [(x, x) for x in self.TYPES]}]

    def fetch(self, search, f):
        w = db.Where()
        if search:
            p = db.like(search)
            w.add("(e.employee_code ILIKE %s OR e.first_name ILIKE %s OR e.last_name ILIKE %s OR doc.title ILIKE %s)", p, p, p, p)
        if f.get("type"):
            w.add("doc.doc_type = %s", f["type"])
        return db.query("SELECT doc.id, e.employee_code, e.first_name || ' ' || e.last_name AS name, doc.doc_type, doc.title, doc.file_name, doc.file_path, doc.uploaded_at "
                        "FROM documents doc JOIN employees e ON e.id=doc.employee_id %s ORDER BY doc.uploaded_at DESC" % w.sql(), w.params)

    def fields(self, row=None):
        f = [{"name": "employee_id", "label": "Employee", "type": "choice", "choices": employee_choices(False), "required": True},
             {"name": "doc_type", "label": "Document Type", "type": "choice", "choices": [(x, x) for x in self.TYPES], "required": True},
             {"name": "title", "label": "Title", "required": True, "maxlen": 150, "span": True}]
        if row is None:
            f.append({"name": "source_file", "label": "File", "type": "file", "span": True})
        f.append({"name": "notes", "label": "Notes", "span": True, "maxlen": 255})
        return f

    def create(self, data):
        src = data.pop("source_file", None)
        fname = path = None
        if src:
            code = db.scalar("SELECT employee_code FROM employees WHERE id=%s", (data["employee_id"],))
            folder = DOCS_DIR / code
            folder.mkdir(parents=True, exist_ok=True)
            name = Path(src).name
            dest = folder / name
            i = 1
            while dest.exists():
                dest = folder / ("%s_%d%s" % (Path(name).stem, i, Path(name).suffix))
                i += 1
            shutil.copy2(src, dest)
            fname, path = dest.name, "%s/%s" % (code, dest.name)
        data.update({"file_name": fname, "file_path": path, "uploaded_by": session.user_id()})
        return super().create(data)

    def extra_actions(self):
        return [("Open File", "outline", self.open_file, True)]

    def open_file(self, row):
        if not row.get("file_path"):
            return show_info(t("No file is attached to this record."), self)
        p = DOCS_DIR / row["file_path"]
        if not p.exists():
            return show_error(t("File not found on disk."), self)
        open_path(p)

    def remove(self, row_id):
        row = self.load(row_id)
        super().remove(row_id)
        if row and row.get("file_path"):
            try:
                (DOCS_DIR / row["file_path"]).unlink()
            except OSError:
                pass
