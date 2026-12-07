-- Employee Management System - PostgreSQL 15 schema
-- All monetary values use NUMERIC. Single company (enforced by unique index).

CREATE TABLE company (
    id            SERIAL PRIMARY KEY,
    name          VARCHAR(150) NOT NULL,
    legal_name    VARCHAR(200),
    industry      VARCHAR(100),
    address       VARCHAR(255),
    city          VARCHAR(100),
    country       VARCHAR(100),
    phone         VARCHAR(40),
    email         VARCHAR(150),
    website       VARCHAR(150),
    tax_id        VARCHAR(50),
    founded_date  DATE,
    currency      CHAR(3) NOT NULL DEFAULT 'USD' CHECK (currency = 'USD'),
    is_demo       BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at    TIMESTAMP NOT NULL DEFAULT NOW()
);
CREATE UNIQUE INDEX uq_company_single ON company ((TRUE));

CREATE TABLE departments (
    id           SERIAL PRIMARY KEY,
    code         VARCHAR(10)  NOT NULL UNIQUE,
    name         VARCHAR(100) NOT NULL UNIQUE,
    description  VARCHAR(255),
    manager_id   INTEGER,
    is_active    BOOLEAN NOT NULL DEFAULT TRUE,
    created_at   TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE positions (
    id           SERIAL PRIMARY KEY,
    title        VARCHAR(100) NOT NULL UNIQUE,
    level        SMALLINT NOT NULL DEFAULT 1 CHECK (level BETWEEN 1 AND 6),
    min_salary   NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (min_salary >= 0),
    max_salary   NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (max_salary >= 0),
    description  VARCHAR(255),
    is_active    BOOLEAN NOT NULL DEFAULT TRUE,
    CHECK (max_salary >= min_salary)
);

CREATE TABLE employees (
    id                 SERIAL PRIMARY KEY,
    employee_code      VARCHAR(20)  NOT NULL UNIQUE,
    first_name         VARCHAR(60)  NOT NULL,
    last_name          VARCHAR(60)  NOT NULL,
    gender             VARCHAR(10)  CHECK (gender IN ('Male','Female','Other')),
    date_of_birth      DATE,
    email              VARCHAR(150) UNIQUE,
    phone              VARCHAR(40),
    address            VARCHAR(255),
    department_id      INTEGER NOT NULL REFERENCES departments(id),
    position_id        INTEGER NOT NULL REFERENCES positions(id),
    manager_id         INTEGER REFERENCES employees(id),
    employment_type    VARCHAR(20) NOT NULL DEFAULT 'Full-time'
                       CHECK (employment_type IN ('Full-time','Part-time','Contract','Intern')),
    status             VARCHAR(20) NOT NULL DEFAULT 'Active'
                       CHECK (status IN ('Active','On Leave','Resigned','Terminated')),
    join_date          DATE NOT NULL,
    end_date           DATE,
    basic_salary       NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (basic_salary >= 0),
    emergency_contact  VARCHAR(150),
    is_demo            BOOLEAN NOT NULL DEFAULT FALSE,
    created_at         TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at         TIMESTAMP NOT NULL DEFAULT NOW(),
    CHECK (end_date IS NULL OR end_date >= join_date),
    CHECK (manager_id IS NULL OR manager_id <> id)
);
CREATE INDEX idx_employees_department ON employees(department_id);
CREATE INDEX idx_employees_manager    ON employees(manager_id);
CREATE INDEX idx_employees_status     ON employees(status);

ALTER TABLE departments
    ADD CONSTRAINT fk_departments_manager FOREIGN KEY (manager_id) REFERENCES employees(id);

-- Admin login now, role column keeps the design open for HR Manager /
-- Department Manager / Employee logins in a future release.
CREATE TABLE users (
    id               SERIAL PRIMARY KEY,
    username         VARCHAR(50) NOT NULL UNIQUE,
    password_hash    TEXT NOT NULL,
    full_name        VARCHAR(120) NOT NULL,
    email            VARCHAR(150),
    role             VARCHAR(30) NOT NULL DEFAULT 'Admin'
                     CHECK (role IN ('Admin','HR Manager','Department Manager','Employee')),
    employee_id      INTEGER REFERENCES employees(id) ON DELETE SET NULL,
    language         CHAR(2) NOT NULL DEFAULT 'en' CHECK (language IN ('en','bn')),
    is_active        BOOLEAN NOT NULL DEFAULT TRUE,
    failed_attempts  INTEGER NOT NULL DEFAULT 0,
    locked_until     TIMESTAMP,
    last_login       TIMESTAMP,
    created_at       TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE audit_logs (
    id         BIGSERIAL PRIMARY KEY,
    user_id    INTEGER REFERENCES users(id) ON DELETE SET NULL,
    username   VARCHAR(50),
    action     VARCHAR(50) NOT NULL,
    module     VARCHAR(60),
    record_id  VARCHAR(40),
    details    TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_audit_created ON audit_logs(created_at DESC);
CREATE INDEX idx_audit_module  ON audit_logs(module);

CREATE TABLE attendance (
    id             SERIAL PRIMARY KEY,
    employee_id    INTEGER NOT NULL REFERENCES employees(id),
    att_date       DATE NOT NULL,
    check_in       TIME,
    check_out      TIME,
    working_hours  NUMERIC(5,2) NOT NULL DEFAULT 0 CHECK (working_hours >= 0),
    overtime_hours NUMERIC(5,2) NOT NULL DEFAULT 0 CHECK (overtime_hours >= 0),
    status         VARCHAR(15) NOT NULL
                   CHECK (status IN ('Present','Absent','Late','Half Day','Leave')),
    entry_method   VARCHAR(10) NOT NULL DEFAULT 'Manual'
                   CHECK (entry_method IN ('Manual','Automatic')),
    entered_by     INTEGER REFERENCES users(id) ON DELETE SET NULL,
    notes          VARCHAR(255),
    created_at     TIMESTAMP NOT NULL DEFAULT NOW(),
    UNIQUE (employee_id, att_date),
    CHECK (check_in IS NULL OR check_out IS NULL OR check_out >= check_in)
);
CREATE INDEX idx_attendance_date ON attendance(att_date);

CREATE TABLE leave_types (
    id            SERIAL PRIMARY KEY,
    name          VARCHAR(60) NOT NULL UNIQUE,
    days_per_year NUMERIC(5,1) NOT NULL DEFAULT 0 CHECK (days_per_year >= 0),
    is_paid       BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE leave_requests (
    id            SERIAL PRIMARY KEY,
    employee_id   INTEGER NOT NULL REFERENCES employees(id),
    leave_type_id INTEGER NOT NULL REFERENCES leave_types(id),
    start_date    DATE NOT NULL,
    end_date      DATE NOT NULL,
    days          NUMERIC(5,1) NOT NULL CHECK (days > 0),
    reason        VARCHAR(255),
    status        VARCHAR(15) NOT NULL DEFAULT 'Pending'
                  CHECK (status IN ('Pending','Approved','Rejected','Cancelled')),
    applied_on    DATE NOT NULL DEFAULT CURRENT_DATE,
    reviewed_by   INTEGER REFERENCES users(id) ON DELETE SET NULL,
    reviewed_on   DATE,
    review_note   VARCHAR(255),
    CHECK (end_date >= start_date)
);
CREATE INDEX idx_leave_status   ON leave_requests(status);
CREATE INDEX idx_leave_employee ON leave_requests(employee_id);

CREATE TABLE payroll_periods (
    id           SERIAL PRIMARY KEY,
    period_month DATE NOT NULL UNIQUE CHECK (EXTRACT(DAY FROM period_month) = 1),
    start_date   DATE NOT NULL,
    end_date     DATE NOT NULL,
    status       VARCHAR(15) NOT NULL DEFAULT 'Open'
                 CHECK (status IN ('Open','Processed','Closed')),
    CHECK (end_date >= start_date)
);

CREATE TABLE salary_components (
    id             SERIAL PRIMARY KEY,
    name           VARCHAR(80) NOT NULL UNIQUE,
    component_type VARCHAR(15) NOT NULL CHECK (component_type IN ('Allowance','Deduction','Bonus')),
    calc_type      VARCHAR(10) NOT NULL CHECK (calc_type IN ('Fixed','Percent')),
    value          NUMERIC(10,2) NOT NULL CHECK (value >= 0),
    is_active      BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE payroll (
    id             SERIAL PRIMARY KEY,
    period_id      INTEGER NOT NULL REFERENCES payroll_periods(id),
    employee_id    INTEGER NOT NULL REFERENCES employees(id),
    basic_salary   NUMERIC(12,2) NOT NULL CHECK (basic_salary >= 0),
    allowances     NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (allowances >= 0),
    bonus          NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (bonus >= 0),
    deductions     NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (deductions >= 0),
    net_salary     NUMERIC(12,2) NOT NULL CHECK (net_salary >= 0),
    payment_status VARCHAR(15) NOT NULL DEFAULT 'Pending'
                   CHECK (payment_status IN ('Pending','Paid','On Hold')),
    paid_on        DATE,
    generated_at   TIMESTAMP NOT NULL DEFAULT NOW(),
    UNIQUE (period_id, employee_id),
    CHECK (net_salary = basic_salary + allowances + bonus - deductions)
);
CREATE INDEX idx_payroll_employee ON payroll(employee_id);

CREATE TABLE salary_payments (
    id           SERIAL PRIMARY KEY,
    payroll_id   INTEGER NOT NULL REFERENCES payroll(id),
    amount       NUMERIC(12,2) NOT NULL CHECK (amount > 0),
    payment_date DATE NOT NULL,
    method       VARCHAR(20) NOT NULL DEFAULT 'Bank Transfer'
                 CHECK (method IN ('Bank Transfer','Cash','Cheque')),
    reference    VARCHAR(60),
    paid_by      INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at   TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE performance (
    id            SERIAL PRIMARY KEY,
    employee_id   INTEGER NOT NULL REFERENCES employees(id),
    review_period VARCHAR(30) NOT NULL,
    review_date   DATE NOT NULL,
    reviewer_id   INTEGER REFERENCES employees(id),
    rating        NUMERIC(2,1) NOT NULL CHECK (rating BETWEEN 1 AND 5),
    strengths     VARCHAR(500),
    improvements  VARCHAR(500),
    comments      VARCHAR(500),
    status        VARCHAR(15) NOT NULL DEFAULT 'Completed'
                  CHECK (status IN ('Draft','Completed')),
    UNIQUE (employee_id, review_period)
);

CREATE TABLE documents (
    id           SERIAL PRIMARY KEY,
    employee_id  INTEGER NOT NULL REFERENCES employees(id),
    doc_type     VARCHAR(50) NOT NULL,
    title        VARCHAR(150) NOT NULL,
    file_name    VARCHAR(255),
    file_path    VARCHAR(500),
    notes        VARCHAR(255),
    uploaded_by  INTEGER REFERENCES users(id) ON DELETE SET NULL,
    uploaded_at  TIMESTAMP NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_documents_employee ON documents(employee_id);

CREATE TABLE system_settings (
    key         VARCHAR(60) PRIMARY KEY,
    value       TEXT,
    description VARCHAR(255),
    updated_at  TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE holidays (
    id           SERIAL PRIMARY KEY,
    holiday_date DATE NOT NULL UNIQUE,
    name         VARCHAR(100) NOT NULL
);
