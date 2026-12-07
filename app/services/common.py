"""Shared helpers: settings, lookups, work-day maths."""
from datetime import date, datetime, timedelta, time
from decimal import Decimal
from .. import db, session


# ---- settings ---------------------------------------------------------------
def get_setting(key, default=None):
    v = db.scalar("SELECT value FROM system_settings WHERE key=%s", (key,))
    return default if v in (None, "") else v


def set_setting(key, value, description=None):
    db.execute(
        "INSERT INTO system_settings (key, value, description) VALUES (%s,%s,%s) "
        "ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value, updated_at=NOW()",
        (key, value, description),
    )


# ---- lookups (value, label) --------------------------------------------------
def employee_choices(active_only=True, exclude_id=None):
    w = db.Where()
    if active_only:
        w.add("status IN ('Active','On Leave')")
    if exclude_id:
        w.add("id <> %s", exclude_id)
    rows = db.query("SELECT id, employee_code, first_name, last_name FROM employees %s ORDER BY employee_code" % w.sql(), w.params)
    return [(r["id"], "%s — %s %s" % (r["employee_code"], r["first_name"], r["last_name"])) for r in rows]


def department_choices():
    return [(r["id"], r["name"]) for r in db.query("SELECT id, name FROM departments WHERE is_active ORDER BY name")]


def position_choices():
    return [(r["id"], r["title"]) for r in db.query("SELECT id, title FROM positions WHERE is_active ORDER BY level DESC, title")]


def leave_type_choices():
    return [(r["id"], r["name"]) for r in db.query("SELECT id, name FROM leave_types ORDER BY id")]


def next_employee_code():
    row = db.scalar("SELECT MAX(CAST(SUBSTRING(employee_code FROM 5) AS INTEGER)) FROM employees WHERE employee_code ~ '^EMP-[0-9]+$'")
    return "EMP-%d" % ((row or 1000) + 1)


# ---- work-day maths ----------------------------------------------------------
def holiday_set(start, end):
    rows = db.query("SELECT holiday_date FROM holidays WHERE holiday_date BETWEEN %s AND %s", (start, end))
    return {r["holiday_date"] for r in rows}


def work_days(start, end):
    """List of working days (Mon-Fri, excluding holidays) between two dates inclusive."""
    hol = holiday_set(start, end)
    out, d = [], start
    while d <= end:
        if d.weekday() < 5 and d not in hol:
            out.append(d)
        d += timedelta(days=1)
    return out


def compute_hours(check_in, check_out):
    """Return (working_hours, overtime_hours) as Decimals from two time objects."""
    if not check_in or not check_out:
        return Decimal("0.00"), Decimal("0.00")
    delta = datetime.combine(date.today(), check_out) - datetime.combine(date.today(), check_in)
    hours = delta.total_seconds() / 3600.0
    lunch = float(get_setting("lunch_break_hours", "1"))
    if hours > 5:
        hours -= lunch
    hours = max(hours, 0.0)
    std = float(get_setting("standard_hours", "8"))
    ot = max(hours - std, 0.0)
    return Decimal(str(round(hours, 2))), Decimal(str(round(ot, 2)))


def parse_hhmm(s, default):
    try:
        h, m = str(s).split(":")[:2]
        return time(int(h), int(m))
    except Exception:
        return default
