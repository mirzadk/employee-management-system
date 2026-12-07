"""Report queries. Each returns (title, headers, rows) where rows are lists."""
from .. import db


def _w(df, dt, col):
    w = db.Where()
    if df:
        w.add("%s >= %%s" % col, df)
    if dt:
        w.add("%s <= %%s" % col, dt)
    return w


def employee_directory(p):
    w = db.Where()
    if p.get("dept"):
        w.add("e.department_id=%s", p["dept"])
    rows = db.query(
        "SELECT e.employee_code, e.first_name || ' ' || e.last_name AS name, d.name AS dept, pos.title, COALESCE(m.first_name || ' ' || m.last_name,'-') AS mgr, "
        "e.employment_type, e.status, e.join_date, e.email, e.phone FROM employees e JOIN departments d ON d.id=e.department_id "
        "JOIN positions pos ON pos.id=e.position_id LEFT JOIN employees m ON m.id=e.manager_id %s ORDER BY e.employee_code" % w.sql(), w.params)
    return ("Employee Directory", ["ID", "Name", "Department", "Position", "Reports To", "Type", "Status", "Joined", "E-mail", "Phone"],
            [list(r.values()) for r in rows])


def department_report(p):
    rows = db.query(
        "SELECT d.name, COALESCE(m.first_name || ' ' || m.last_name,'-') AS mgr, COUNT(e.id) FILTER (WHERE e.status IN ('Active','On Leave')) AS active, "
        "COUNT(e.id) AS total, COALESCE(AVG(e.basic_salary) FILTER (WHERE e.status IN ('Active','On Leave')),0) AS avg_sal, "
        "COALESCE(SUM(e.basic_salary) FILTER (WHERE e.status IN ('Active','On Leave')),0) AS sum_sal FROM departments d "
        "LEFT JOIN employees m ON m.id=d.manager_id LEFT JOIN employees e ON e.department_id=d.id GROUP BY d.id, m.first_name, m.last_name ORDER BY d.name")
    return ("Department Report", ["Department", "Manager", "Active Staff", "Total Records", "Average Basic Salary", "Total Monthly Basic"], [list(r.values()) for r in rows])


def attendance_report(p):
    w = _w(p.get("from"), p.get("to"), "a.att_date")
    if p.get("dept"):
        w.add("e.department_id=%s", p["dept"])
    rows = db.query(
        "SELECT e.employee_code, e.first_name || ' ' || e.last_name AS name, d.name AS dept, COUNT(*) FILTER (WHERE a.status='Present') AS present, "
        "COUNT(*) FILTER (WHERE a.status='Late') AS late, COUNT(*) FILTER (WHERE a.status='Half Day') AS half, COUNT(*) FILTER (WHERE a.status='Absent') AS absent, "
        "COUNT(*) FILTER (WHERE a.status='Leave') AS leave_days, COALESCE(SUM(a.working_hours),0) AS hours, COALESCE(SUM(a.overtime_hours),0) AS ot "
        "FROM attendance a JOIN employees e ON e.id=a.employee_id JOIN departments d ON d.id=e.department_id %s "
        "GROUP BY e.id, d.name ORDER BY e.employee_code" % w.sql(), w.params)
    return ("Attendance Report", ["ID", "Employee", "Department", "Present", "Late", "Half Day", "Absent", "Leave", "Total Hours", "Overtime"], [list(r.values()) for r in rows])


def leave_report(p):
    w = _w(p.get("from"), p.get("to"), "lr.start_date")
    if p.get("dept"):
        w.add("e.department_id=%s", p["dept"])
    rows = db.query(
        "SELECT e.employee_code, e.first_name || ' ' || e.last_name AS name, lt.name, lr.start_date, lr.end_date, lr.days, lr.status, lr.reason "
        "FROM leave_requests lr JOIN employees e ON e.id=lr.employee_id JOIN leave_types lt ON lt.id=lr.leave_type_id %s ORDER BY lr.start_date DESC" % w.sql(), w.params)
    return ("Leave Report", ["ID", "Employee", "Leave Type", "From", "To", "Days", "Status", "Reason"], [list(r.values()) for r in rows])


def payroll_report(p):
    w = _w(p.get("from"), p.get("to"), "pp.period_month")
    if p.get("dept"):
        w.add("e.department_id=%s", p["dept"])
    rows = db.query(
        "SELECT to_char(pp.period_month,'YYYY-MM') AS period, e.employee_code, e.first_name || ' ' || e.last_name AS name, d.name AS dept, "
        "py.basic_salary, py.allowances, py.bonus, py.deductions, py.net_salary, py.payment_status FROM payroll py JOIN payroll_periods pp ON pp.id=py.period_id "
        "JOIN employees e ON e.id=py.employee_id JOIN departments d ON d.id=e.department_id %s ORDER BY pp.period_month DESC, e.employee_code" % w.sql(), w.params)
    return ("Payroll Report", ["Period", "ID", "Employee", "Department", "Basic", "Allowances", "Bonus", "Deductions", "Net Salary", "Status"], [list(r.values()) for r in rows])


def salary_statement(p):
    if not p.get("employee"):
        raise ValueError("Select an employee for the salary statement.")
    w = _w(p.get("from"), p.get("to"), "pp.period_month")
    w.add("py.employee_id=%s", p["employee"])
    rows = db.query(
        "SELECT to_char(pp.period_month,'YYYY-MM') AS period, py.basic_salary, py.allowances, py.bonus, py.deductions, py.net_salary, py.payment_status, py.paid_on "
        "FROM payroll py JOIN payroll_periods pp ON pp.id=py.period_id %s ORDER BY pp.period_month" % w.sql(), w.params)
    name = db.scalar("SELECT employee_code || ' ' || first_name || ' ' || last_name FROM employees WHERE id=%s", (p["employee"],))
    return ("Salary Statement - %s" % name, ["Period", "Basic", "Allowances", "Bonus", "Deductions", "Net Salary", "Status", "Paid On"], [list(r.values()) for r in rows])


def performance_report(p):
    w = _w(p.get("from"), p.get("to"), "pf.review_date")
    if p.get("dept"):
        w.add("e.department_id=%s", p["dept"])
    rows = db.query(
        "SELECT e.employee_code, e.first_name || ' ' || e.last_name AS name, d.name AS dept, pf.review_period, pf.review_date, pf.rating, "
        "COALESCE(r.first_name || ' ' || r.last_name,'-') AS reviewer, pf.status, pf.comments FROM performance pf JOIN employees e ON e.id=pf.employee_id "
        "JOIN departments d ON d.id=e.department_id LEFT JOIN employees r ON r.id=pf.reviewer_id %s ORDER BY pf.review_date DESC, e.employee_code" % w.sql(), w.params)
    return ("Performance Report", ["ID", "Employee", "Department", "Period", "Date", "Rating", "Reviewer", "Status", "Comments"], [list(r.values()) for r in rows])


REPORTS = [("Employee Directory", employee_directory), ("Department Report", department_report), ("Attendance Report", attendance_report),
           ("Leave Report", leave_report), ("Payroll Report", payroll_report), ("Salary Statement", salary_statement),
           ("Performance Report", performance_report)]
