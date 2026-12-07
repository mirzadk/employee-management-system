"""Application configuration. Database credentials come from the .env file only."""
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

APP_NAME = "Employee Management System"
APP_VERSION = "1.0.0"

DATA_DIR = BASE_DIR / "data"
DOCS_DIR = DATA_DIR / "documents"
BACKUP_DIR = DATA_DIR / "backups"
EXPORT_DIR = DATA_DIR / "exports"
SCHEMA_FILE = BASE_DIR / "sql" / "schema.sql"
for _d in (DATA_DIR, DOCS_DIR, BACKUP_DIR, EXPORT_DIR):
    _d.mkdir(parents=True, exist_ok=True)


def db_params():
    return {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", "5432")),
        "dbname": os.getenv("DB_NAME", "employee_management_db"),
        "user": os.getenv("DB_USER", "postgres"),
        "password": os.getenv("DB_PASSWORD", ""),
    }
