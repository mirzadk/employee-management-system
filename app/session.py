"""Current logged-in user + audit logging."""
from . import db

state = {"user": None}


def user_id():
    u = state["user"]
    return u["id"] if u else None


def username():
    u = state["user"]
    return u["username"] if u else "system"


def audit(action, module, record_id=None, details=None):
    try:
        db.execute(
            "INSERT INTO audit_logs (user_id, username, action, module, record_id, details) "
            "VALUES (%s,%s,%s,%s,%s,%s)",
            (user_id(), username(), action, module, None if record_id is None else str(record_id), details),
        )
    except Exception:
        pass  # auditing must never break the user's action
