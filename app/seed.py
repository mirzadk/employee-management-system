"""Fictional demonstration data: one company, 34 employees and ~3 months of activity.
Everything here is invented. Dates are generated relative to today so the dashboard is always 'live'."""
import random
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from .config import DOCS_DIR
from .security import hash_password
from .services.payroll_calc import compute

DEFAULT_ADMIN = ("admin", "Admin@12345")

DEPARTMENTS = [
    ("ADM", "Administration", "Executive office and general administration"),
    ("HR", "Human Resources (HR)", "Recruitment, people operations and employee relations"),
    ("FIN", "Finance & Accounting", "Accounting, budgeting and payroll control"),
    ("IT", "Information Technology (IT)", "Software development and IT infrastructure"),
    ("SAL", "Sales & Marketing", "Sales, partnerships and marketing campaigns"),
    ("CS", "Customer Support", "Customer service and technical support"),
    ("OPS", "Operations", "Logistics, facilities and daily operations"),
]
# title, level, min, max
POSITIONS = [
    ("Chief Executive Officer (CEO)", 6, 12000, 20000), ("HR Manager", 4, 7000, 10000),
    ("Finance Manager", 4, 7500, 10500), ("IT Manager", 4, 8500, 12000),
    ("Operations Manager", 4, 7500, 10500), ("Sales Manager", 4, 7500, 10500),
    ("Customer Support Manager", 4, 6000, 8500), ("Team Leader", 3, 4500, 8000),
    ("Operations Supervisor", 3, 4500, 6000), ("Software Developer", 2, 3500, 7500),
    ("Accountant", 2, 3500, 5500), ("HR Executive", 2, 3500, 5000),
    ("Sales Executive", 2, 3500, 5500), ("Customer Support Representative", 1, 1500, 3800),
    ("Administrative Assistant", 1, 1500, 3500),
]
# code, first, last, gender, dob, dept, position, manager code, type, join, salary, status
E = [
    ("1001", "Alexander", "Whitmore", "Male", "1974-05-12", "ADM", "Chief Executive Officer (CEO)", None, "Full-time", "2015-03-02", 14500, "Active"),
    ("1002", "Sophia", "Bennett", "Female", "1993-02-21", "ADM", "Administrative Assistant", "1001", "Full-time", "2020-06-15", 3200, "Active"),
    ("1003", "Daniel", "Foster", "Male", "1998-09-30", "ADM", "Administrative Assistant", "1001", "Part-time", "2022-09-01", 1800, "Active"),
    ("1004", "Olivia", "Hartman", "Female", "1981-11-03", "HR", "HR Manager", "1001", "Full-time", "2016-01-11", 8200, "Active"),
    ("1005", "Marcus", "Reed", "Male", "1989-07-19", "HR", "HR Executive", "1004", "Full-time", "2019-04-22", 4100, "Active"),
    ("1006", "Elena", "Vasquez", "Female", "1992-12-08", "HR", "HR Executive", "1004", "Full-time", "2021-08-09", 3900, "Active"),
    ("1007", "Henry", "Caldwell", "Male", "1979-03-27", "FIN", "Finance Manager", "1001", "Full-time", "2016-05-16", 8600, "Active"),
    ("1008", "Grace", "Lindqvist", "Female", "1988-06-14", "FIN", "Accountant", "1007", "Full-time", "2018-02-12", 4700, "Active"),
    ("1009", "Samuel", "Okafor", "Male", "1991-01-25", "FIN", "Accountant", "1007", "Full-time", "2020-10-05", 4300, "Active"),
    ("1010", "Natalie", "Brooks", "Female", "1995-08-16", "FIN", "Accountant", "1007", "Contract", "2024-03-04", 4000, "Active"),
    ("1011", "Rajiv", "Mehta", "Male", "1978-10-09", "IT", "IT Manager", "1001", "Full-time", "2015-09-14", 9800, "Active"),
    ("1012", "Hannah", "Kim", "Female", "1986-04-02", "IT", "Team Leader", "1011", "Full-time", "2017-07-03", 7400, "Active"),
    ("1013", "Lucas", "Meyer", "Male", "1990-02-11", "IT", "Software Developer", "1012", "Full-time", "2019-11-18", 6300, "Active"),
    ("1014", "Amara", "Nwosu", "Female", "1993-05-23", "IT", "Software Developer", "1012", "Full-time", "2020-01-27", 6100, "Active"),
    ("1015", "Ethan", "Clarke", "Male", "1994-09-07", "IT", "Software Developer", "1012", "Full-time", "2021-05-31", 5800, "Active"),
    ("1016", "Zoe", "Patel", "Female", "1997-12-19", "IT", "Software Developer", "1012", "Full-time", "2023-02-13", 5400, "Active"),
    ("1017", "Isaac", "Romero", "Male", "2002-03-15", "IT", "Software Developer", "1012", "Intern", "2026-06-01", 2200, "Active"),
    ("1018", "Victoria", "Shaw", "Female", "1980-01-30", "SAL", "Sales Manager", "1001", "Full-time", "2016-09-05", 8800, "Active"),
    ("1019", "Jordan", "Hayes", "Male", "1987-07-04", "SAL", "Team Leader", "1018", "Full-time", "2018-06-18", 6200, "Active"),
    ("1020", "Mia", "Sullivan", "Female", "1994-10-28", "SAL", "Sales Executive", "1019", "Full-time", "2021-03-08", 4400, "Active"),
    ("1021", "Noah", "Fischer", "Male", "1992-04-17", "SAL", "Sales Executive", "1019", "Full-time", "2022-01-17", 4300, "Active"),
    ("1022", "Chloe", "Dubois", "Female", "1996-11-12", "SAL", "Sales Executive", "1019", "Full-time", "2023-07-10", 4100, "Active"),
    ("1023", "Benjamin", "Ortiz", "Male", "1983-08-21", "CS", "Customer Support Manager", "1001", "Full-time", "2017-02-20", 6900, "Active"),
    ("1024", "Aisha", "Rahman", "Female", "1989-03-09", "CS", "Team Leader", "1023", "Full-time", "2019-08-26", 4900, "Active"),
    ("1025", "Tyler", "Nguyen", "Male", "1995-06-26", "CS", "Customer Support Representative", "1024", "Full-time", "2021-10-04", 3300, "Active"),
    ("1026", "Layla", "Hassan", "Female", "1996-02-14", "CS", "Customer Support Representative", "1024", "Full-time", "2022-04-11", 3200, "Active"),
    ("1027", "Owen", "Gallagher", "Male", "2000-09-05", "CS", "Customer Support Representative", "1024", "Part-time", "2023-09-18", 1700, "Active"),
    ("1028", "Ruby", "Thompson", "Female", "1998-01-22", "CS", "Customer Support Representative", "1024", "Contract", "2025-01-13", 3100, "Active"),
    ("1029", "Gabriel", "Santos", "Male", "1982-12-01", "OPS", "Operations Manager", "1001", "Full-time", "2016-11-07", 8400, "Active"),
    ("1030", "Emily", "Walsh", "Female", "1988-05-18", "OPS", "Operations Supervisor", "1029", "Full-time", "2018-10-15", 5200, "Active"),
    ("1031", "Victor", "Andersson", "Male", "1986-09-13", "OPS", "Operations Supervisor", "1029", "Full-time", "2019-05-13", 5000, "Active"),
    ("1032", "Fatima", "Zahra", "Female", "1995-04-29", "OPS", "Administrative Assistant", "1030", "Full-time", "2022-12-05", 3000, "Active"),
    ("1033", "Liam", "O'Connor", "Male", "1991-10-10", "OPS", "Administrative Assistant", "1030", "Full-time", "2021-07-19", 3100, "On Leave"),
    ("1034", "Carlos", "Mendes", "Male", "1993-07-07", "CS", "Customer Support Representative", "1024", "Full-time", "2020-08-17", 3200, "Resigned"),
]
STREETS = ["Maple Avenue", "Oak Street", "Cedar Lane", "Birch Road", "Willow Court", "Elm Drive", "Pine Street", "Lakeview Blvd"]

LEAVE_TYPES = [("Annual Leave", 20, True), ("Sick Leave", 10, True), ("Casual Leave", 7, True),
               ("Parental Leave", 30, True), ("Unpaid Leave", 0, False)]

HOLIDAYS = [("2026-01-01", "New Year's Day"), ("2026-01-19", "Martin Luther King Jr. Day"),
            ("2026-02-16", "Presidents' Day"), ("2026-05-25", "Memorial Day"), ("2026-06-19", "Juneteenth"),
            ("2026-07-03", "Independence Day (observed)"), ("2026-09-07", "Labor Day"),
            ("2026-10-12", "Columbus Day"), ("2026-11-11", "Veterans Day"), ("2026-11-26", "Thanksgiving Day"),
            ("2026-12-25", "Christmas Day"), ("2027-01-01", "New Year's Day")]

# code, type, start offset (days from today), calendar length, status, reason
LEAVES = [
    ("1005", "Annual Leave", -80, 3, "Approved", "Family vacation"), ("1013", "Sick Leave", -72, 2, "Approved", "Flu"),
    ("1008", "Annual Leave", -65, 5, "Approved", "Trip abroad"), ("1020", "Casual Leave", -58, 1, "Approved", "Personal errand"),
    ("1025", "Sick Leave", -52, 2, "Approved", "Fever"), ("1014", "Annual Leave", -47, 4, "Approved", "Holiday travel"),
    ("1030", "Casual Leave", -40, 1, "Approved", "Moving house"), ("1019", "Annual Leave", -35, 5, "Approved", "Family event"),
    ("1026", "Sick Leave", -30, 3, "Approved", "Medical appointment and recovery"),
    ("1009", "Casual Leave", -26, 1, "Rejected", "Short notice during month-end close"),
    ("1016", "Annual Leave", -22, 3, "Approved", "Vacation"), ("1002", "Sick Leave", -18, 2, "Approved", "Cold"),
    ("1021", "Annual Leave", -15, 2, "Approved", "Wedding"), ("1012", "Casual Leave", -11, 1, "Approved", "Appointment"),
    ("1024", "Annual Leave", -9, 3, "Approved", "Rest"), ("1028", "Sick Leave", -6, 2, "Approved", "Stomach flu"),
    ("1031", "Annual Leave", -3, 4, "Rejected", "Insufficient team coverage"),
    ("1033", "Parental Leave", -10, 21, "Approved", "Newborn care"),
    ("1015", "Annual Leave", 5, 5, "Pending", "Family visit"), ("1022", "Sick Leave", 3, 2, "Pending", "Dental surgery"),
    ("1010", "Casual Leave", 8, 1, "Pending", "Personal matter"), ("1006", "Annual Leave", 14, 7, "Pending", "Year-end holiday"),
    ("1027", "Casual Leave", 4, 1, "Pending", "Errand"),
]

COMPONENTS = [("Housing Allowance", "Allowance", "Percent", 10), ("Transport Allowance", "Allowance", "Fixed", 150),
              ("Meal Allowance", "Allowance", "Fixed", 100), ("Medical Allowance", "Allowance", "Percent", 3),
              ("Income Tax", "Deduction", "Percent", 12), ("Health Insurance", "Deduction", "Fixed", 120),
              ("Retirement Fund (401k)", "Deduction", "Percent", 4)]

STRENGTHS = ["Reliable and consistently meets deadlines", "Strong communicator and team player",
             "Takes initiative and solves problems proactively", "Deep technical knowledge", "Great with customers and stakeholders",
             "Organised, detail oriented and dependable"]
IMPROVE = ["Delegate more and prioritise high-impact tasks", "Improve documentation habits",
           "Develop presentation skills", "Take on a mentoring role", "Reduce context switching on multiple projects"]
COMMENTS = ["Solid quarter with measurable results.", "Exceeded expectations on key objectives.",
            "Good progress; targets for next quarter agreed.", "Valued member of the team."]
DOC_TYPES = [("Employment Contract", "Signed employment contract"), ("Resume", "Curriculum vitae on file"),
             ("ID Verification", "Identity verification record")]


def _d(s):
    return datetime.strptime(s, "%Y-%m-%d").date()


def _is_workday(d, hol):
    return d.weekday() < 5 and d not in hol


def _month_start(d, back=0):
    y, m = d.year, d.month - back
    while m <= 0:
        m += 12
        y -= 1
    return date(y, m, 1)


def _month_end(first):
    nxt = date(first.year + (first.month // 12), first.month % 12 + 1, 1)
    return nxt - timedelta(days=1)


def seed(cur, today=None, write_files=True):
    """Fill an empty schema. `cur` is an open cursor inside a transaction."""
    today = today or date.today()
    rng = random.Random(2026)
    hol = {_d(h[0]) for h in HOLIDAYS}

    # --- company & settings ---------------------------------------------------
    cur.execute(
        "INSERT INTO company (name, legal_name, industry, address, city, country, phone, email, website, tax_id, founded_date, is_demo) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,TRUE)",
        ("Apex Horizon Technologies", "Apex Horizon Technologies Inc. (Fictional Demo Company)",
         "Software & Business Services", "100 Demonstration Way, Suite 400", "Austin, Texas", "United States",
         "+1 (555) 010-0100", "info@apexhorizon.example", "www.apexhorizon.example", "00-0000000", date(2015, 3, 2)))
    settings = [("work_start", "09:00", "Official start of the working day"),
                ("late_after", "09:15", "Check-in after this time is marked Late"),
                ("standard_hours", "8", "Standard working hours per day"),
                ("lunch_break_hours", "1", "Unpaid lunch break deducted from long days"),
                ("default_language", "en", "Default UI language (en / bn)"),
                ("pg_bin_path", "", "Folder containing pg_dump / pg_restore (optional)"),
                ("backup_dir", "", "Backup folder (blank = data/backups)")]
    cur.executemany("INSERT INTO system_settings (key, value, description) VALUES (%s,%s,%s)", settings)

    # --- departments / positions ---------------------------------------------------
    dept_id, pos_id = {}, {}
    for code, name, desc in DEPARTMENTS:
        cur.execute("INSERT INTO departments (code, name, description) VALUES (%s,%s,%s) RETURNING id", (code, name, desc))
        dept_id[code] = cur.fetchone()["id"]
    for title, lvl, mn, mx in POSITIONS:
        cur.execute("INSERT INTO positions (title, level, min_salary, max_salary) VALUES (%s,%s,%s,%s) RETURNING id",
                    (title, lvl, mn, mx))
        pos_id[title] = cur.fetchone()["id"]

    # --- employees --------------------------------------------------------------------
    emp_id, emp = {}, {}
    for i, (code, fn, ln, g, dob, dep, pos, mgr, typ, join, sal, status) in enumerate(E):
        end = today - timedelta(days=45) if status == "Resigned" else None
        email = "%s.%s@apexhorizon.example" % (fn.lower(), ln.lower().replace("'", ""))
        cur.execute(
            "INSERT INTO employees (employee_code, first_name, last_name, gender, date_of_birth, email, phone, address, "
            "department_id, position_id, manager_id, employment_type, status, join_date, end_date, basic_salary, "
            "emergency_contact, is_demo) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,TRUE) RETURNING id",
            ("EMP-" + code, fn, ln, g, _d(dob), email, "+1 (555) 01%02d-%04d" % (i + 10, 1000 + i * 37),
             "%d %s, Austin, TX (fictional)" % (100 + i * 13, STREETS[i % len(STREETS)]),
             dept_id[dep], pos_id[pos], emp_id.get(mgr), typ, status, _d(join), end, Decimal(sal),
             "Emergency Contact %s (fictional) +1 (555) 02%02d-0000" % (ln, i)))
        emp_id[code] = cur.fetchone()["id"]
        emp[code] = {"id": emp_id[code], "dept": dep, "join": _d(join), "end": end, "salary": Decimal(sal),
                     "status": status, "name": "%s %s" % (fn, ln), "mgr": mgr}
    for code, mgr in (("ADM", "1001"), ("HR", "1004"), ("FIN", "1007"), ("IT", "1011"), ("SAL", "1018"), ("CS", "1023"), ("OPS", "1029")):
        cur.execute("UPDATE departments SET manager_id=%s WHERE id=%s", (emp_id[mgr], dept_id[code]))

    # --- admin user ---------------------------------------------------------------------
    cur.execute("INSERT INTO users (username, password_hash, full_name, email, role, language) "
                "VALUES (%s,%s,%s,%s,'Admin','en') RETURNING id",
                (DEFAULT_ADMIN[0], hash_password(DEFAULT_ADMIN[1]), "System Administrator", "admin@apexhorizon.example"))
    admin = cur.fetchone()["id"]

    # --- leave types / holidays / leave requests ------------------------------------------
    lt_id = {}
    for name, days, paid in LEAVE_TYPES:
        cur.execute("INSERT INTO leave_types (name, days_per_year, is_paid) VALUES (%s,%s,%s) RETURNING id", (name, days, paid))
        lt_id[name] = cur.fetchone()["id"]
    cur.executemany("INSERT INTO holidays (holiday_date, name) VALUES (%s,%s)", [(_d(a), b) for a, b in HOLIDAYS])

    leave_days = {}   # employee code -> set of approved leave dates
    for code, ltype, off, length, status, reason in LEAVES:
        start = today + timedelta(days=off)
        while not _is_workday(start, hol):
            start += timedelta(days=1)
        end = start + timedelta(days=length - 1)
        wd, d = [], start
        while d <= end:
            if _is_workday(d, hol):
                wd.append(d)
            d += timedelta(days=1)
        applied = start - timedelta(days=rng.randint(2, 9))
        reviewed = None if status == "Pending" else min(applied + timedelta(days=1), today)
        cur.execute(
            "INSERT INTO leave_requests (employee_id, leave_type_id, start_date, end_date, days, reason, status, applied_on, "
            "reviewed_by, reviewed_on, review_note) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (emp[code]["id"], lt_id[ltype], start, end, Decimal(len(wd)), reason, status, applied,
             None if status == "Pending" else admin, reviewed,
             {"Approved": "Approved", "Rejected": "Not possible at this time"}.get(status)))
        if status == "Approved":
            leave_days.setdefault(code, set()).update(wd)

    # --- attendance (about three months) -----------------------------------------------------
    start_all = today - timedelta(days=92)
    rows = []
    for code, e in emp.items():
        late_p, abs_p = rng.uniform(0.03, 0.16), rng.uniform(0.004, 0.025)
        d = max(e["join"], start_all)
        last = min(today, e["end"] or today)
        while d <= last:
            if _is_workday(d, hol):
                rows.append(_attendance_row(rng, e["id"], code, d, leave_days.get(code, set()), late_p, abs_p, admin))
            d += timedelta(days=1)
    cur.executemany(
        "INSERT INTO attendance (employee_id, att_date, check_in, check_out, working_hours, overtime_hours, status, entry_method, entered_by) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)", rows)

    # --- salary components / payroll --------------------------------------------------------------
    for name, typ, calc, val in COMPONENTS:
        cur.execute("INSERT INTO salary_components (name, component_type, calc_type, value) VALUES (%s,%s,%s,%s)", (name, typ, calc, Decimal(val)))
    comps = [{"component_type": c[1], "calc_type": c[2], "value": Decimal(c[3])} for c in COMPONENTS]
    n_pay_rows = 0
    for back in (3, 2, 1, 0):
        first = _month_start(today, back)
        last = _month_end(first)
        status = "Open" if back == 0 else ("Processed" if back == 1 else "Closed")
        cur.execute("INSERT INTO payroll_periods (period_month, start_date, end_date, status) VALUES (%s,%s,%s,%s) RETURNING id",
                    (first, first, last, status))
        pid = cur.fetchone()["id"]
        if back == 0:
            continue
        eligible = [c for c, e in emp.items() if e["join"] <= last and (e["end"] is None or e["end"] >= first)]
        for idx, code in enumerate(eligible):
            e = emp[code]
            bonus = Decimal("0")
            if e["dept"] == "SAL":
                bonus = (e["salary"] * Decimal("0.05")).quantize(Decimal("0.01"))
            elif rng.random() < 0.10:
                bonus = Decimal("200.00")
            r = compute(e["salary"], comps, bonus)
            pending = back == 1 and idx >= len(eligible) - 5
            cur.execute(
                "INSERT INTO payroll (period_id, employee_id, basic_salary, allowances, bonus, deductions, net_salary, payment_status, paid_on) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
                (pid, e["id"], r["basic"], r["allowances"], r["bonus"], r["deductions"], r["net"],
                 "Pending" if pending else "Paid", None if pending else date(first.year, first.month, 28)))
            payid = cur.fetchone()["id"]
            n_pay_rows += 1
            if not pending:
                cur.execute(
                    "INSERT INTO salary_payments (payroll_id, amount, payment_date, method, reference, paid_by) VALUES (%s,%s,%s,%s,%s,%s)",
                    (payid, r["net"], date(first.year, first.month, 28), "Bank Transfer",
                     "TXN-%s%02d-%s" % (first.year, first.month, code), admin))

    # --- performance reviews ------------------------------------------------------------------------
    q = (today.month - 1) // 3 + 1
    qs = [(q - 1, today.year), (q - 2, today.year)]
    perf = []
    for qq, yy in qs:
        if qq <= 0:
            qq += 4
            yy -= 1
        qend = date(yy, qq * 3, 1)
        qend = _month_end(qend)
        rdate = qend + timedelta(days=10)
        if rdate > today:
            continue
        for code, e in emp.items():
            if e["status"] == "Resigned" or e["join"] > qend - timedelta(days=30):
                continue
            if (qq, yy) == qs[1] and rng.random() < 0.55:
                continue
            reviewer = e["mgr"] or "1001"
            rating = rng.choice([3.0, 3.5, 3.5, 4.0, 4.0, 4.0, 4.5, 4.5, 5.0, 2.5])
            perf.append((e["id"], "Q%d %d" % (qq, yy), rdate - timedelta(days=rng.randint(0, 5)), emp_id[reviewer],
                         Decimal(str(rating)), rng.choice(STRENGTHS), rng.choice(IMPROVE), rng.choice(COMMENTS), "Completed"))
    cur.executemany("INSERT INTO performance (employee_id, review_period, review_date, reviewer_id, rating, strengths, improvements, comments, status) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)", perf)

    # --- documents (small placeholder files so 'Open' works) ------------------------------------------------
    docs = []
    for code, e in emp.items():
        folder = DOCS_DIR / ("EMP-" + code)
        for dtype, note in DOC_TYPES[: 2 if int(code) % 3 else 3]:
            fname = "%s_EMP-%s.txt" % (dtype.replace(" ", "_"), code)
            if write_files:
                folder.mkdir(parents=True, exist_ok=True)
                (folder / fname).write_text(
                    "DEMONSTRATION DOCUMENT (fictional)\n%s\nEmployee: %s (EMP-%s)\nThis file is sample data created by the demo seeder.\n"
                    % (dtype, e["name"], code), encoding="utf-8")
            docs.append((e["id"], dtype, "%s - %s" % (dtype, e["name"]), fname, "EMP-%s/%s" % (code, fname), note, admin,
                         datetime.combine(e["join"], time(10, 0)) if e["join"] > today - timedelta(days=400) else datetime.combine(today - timedelta(days=rng.randint(20, 85)), time(11, 0))))
    cur.executemany("INSERT INTO documents (employee_id, doc_type, title, file_name, file_path, notes, uploaded_by, uploaded_at) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s)", docs)

    # --- audit trail ----------------------------------------------------------------------------------------
    logs = []
    for off in range(92, -1, -1):
        d = today - timedelta(days=off)
        if _is_workday(d, hol) and rng.random() < 0.55:
            logs.append((admin, "admin", "LOGIN", "Authentication", None, "Administrator signed in",
                         datetime.combine(d, time(rng.randint(8, 10), rng.randint(0, 59)))))
    for code, ltype, off, length, status, reason in LEAVES:
        if status in ("Approved", "Rejected"):
            d = min(today + timedelta(days=off) - timedelta(days=1), today)
            logs.append((admin, "admin", status.upper()[:7] if status == "Approved" else "REJECT", "Leave Management", None,
                         "%s leave for EMP-%s: %s" % (ltype, code, status), datetime.combine(d, time(11, rng.randint(0, 59)))))
    for back in (3, 2, 1):
        first = _month_start(today, back)
        logs.append((admin, "admin", "PAYROLL", "Payroll Management", None, "Payroll generated for %s" % first.strftime("%B %Y"),
                     datetime.combine(_month_end(first) - timedelta(days=4), time(15, 20))))
        if back > 1:
            logs.append((admin, "admin", "PAYMENT", "Payroll Management", None, "All salaries paid for %s" % first.strftime("%B %Y"),
                         datetime.combine(date(first.year, first.month, 28), time(16, 5))))
    logs.append((admin, "admin", "BACKUP", "Backup & Restore", None, "Database backup created", datetime.combine(today - timedelta(days=7), time(18, 0))))
    logs.append((admin, "admin", "CREATE", "Employee Management", "EMP-1017", "Employee EMP-1017 created", datetime.combine(_d("2026-06-01"), time(9, 40))))
    logs.sort(key=lambda r: r[6])
    cur.executemany("INSERT INTO audit_logs (user_id, username, action, module, record_id, details, created_at) VALUES (%s,%s,%s,%s,%s,%s,%s)", logs)
    return {"employees": len(E), "attendance": len(rows), "payroll": n_pay_rows, "leaves": len(LEAVES)}


def _attendance_row(rng, emp_pk, code, d, leave_set, late_p, abs_p, admin):
    if d in leave_set:
        return (emp_pk, d, None, None, 0, 0, "Leave", "Manual", admin)
    r = rng.random()
    if r < abs_p:
        return (emp_pk, d, None, None, 0, 0, "Absent", "Manual", admin)
    method, by = ("Automatic", None) if rng.random() < 0.78 else ("Manual", admin)
    if r < abs_p + 0.03:   # half day
        cin = time(9, rng.randint(0, 10)); cout = time(13, rng.randint(0, 30))
        hrs = _hours(cin, cout, lunch=0)
        return (emp_pk, d, cin, cout, hrs, 0, "Half Day", method, by)
    if r < abs_p + 0.03 + late_p:
        cin = time(9, rng.randint(20, 59)); cout = time(rng.choice([17, 17, 18]), rng.randint(30, 59))
        status = "Late"
    else:
        cin = time(rng.choice([8, 8, 9]), rng.randint(45, 59) if True else 0)
        if cin.hour == 9:
            cin = time(9, rng.randint(0, 10))
        cout = time(17, rng.randint(0, 59)) if rng.random() < 0.8 else time(18, rng.randint(0, 40))
        status = "Present"
    hrs = _hours(cin, cout)
    return (emp_pk, d, cin, cout, hrs, max(Decimal("0.00"), hrs - Decimal("8")), status, method, by)


def _hours(cin, cout, lunch=1):
    mins = (cout.hour * 60 + cout.minute) - (cin.hour * 60 + cin.minute)
    return max(Decimal("0.00"), (Decimal(mins) / Decimal(60) - Decimal(lunch)).quantize(Decimal("0.01")))
