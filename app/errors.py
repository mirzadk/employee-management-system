import psycopg
from .i18n import t


def friendly(e):
    if isinstance(e, ValueError):
        return t(str(e))
    if isinstance(e, psycopg.errors.UniqueViolation):
        return t("A record with the same unique value (code, name, e-mail or date) already exists.")
    if isinstance(e, psycopg.errors.ForeignKeyViolation):
        return t("This record is linked to other data, so it cannot be removed or changed this way.")
    if isinstance(e, psycopg.errors.CheckViolation):
        return t("One of the values is outside the allowed range.")
    if isinstance(e, psycopg.errors.NotNullViolation):
        return t("A required value is missing.")
    if isinstance(e, psycopg.OperationalError):
        return t("Cannot reach the database. Check that PostgreSQL is running and .env is correct.")
    return str(e)
