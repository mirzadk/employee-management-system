"""Backup / restore through PostgreSQL's pg_dump and pg_restore. The password is passed via PGPASSWORD, never on the command line."""
import glob
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from .. import db
from ..config import BACKUP_DIR, db_params
from .common import get_setting

CANDIDATE_DIRS = [
    "/Applications/Postgres.app/Contents/Versions/*/bin", "/Library/PostgreSQL/*/bin",
    "/opt/homebrew/opt/postgresql@*/bin", "/opt/homebrew/bin", "/usr/local/opt/postgresql@*/bin", "/usr/local/bin",
    "C:/Program Files/PostgreSQL/*/bin",
]


def find_bin(name):
    custom = get_setting("pg_bin_path", "")
    if custom:
        for ext in ("", ".exe"):
            p = Path(custom) / (name + ext)
            if p.exists():
                return str(p)
    found = shutil.which(name)
    if found:
        return found
    for pattern in CANDIDATE_DIRS:
        for d in sorted(glob.glob(pattern), reverse=True):
            for ext in ("", ".exe"):
                p = Path(d) / (name + ext)
                if p.exists():
                    return str(p)
    raise RuntimeError("%s was not found. Set 'PostgreSQL bin folder' in System Settings." % name)


def backup_dir():
    d = Path(get_setting("backup_dir", "") or BACKUP_DIR)
    d.mkdir(parents=True, exist_ok=True)
    return d


def _env():
    env = dict(os.environ)
    env["PGPASSWORD"] = db_params()["password"]
    return env


def create_backup():
    p = db_params()
    path = backup_dir() / ("ems_backup_%s.dump" % datetime.now().strftime("%Y%m%d_%H%M%S"))
    cmd = [find_bin("pg_dump"), "-Fc", "-h", p["host"], "-p", str(p["port"]), "-U", p["user"], "-d", p["dbname"], "-f", str(path)]
    r = subprocess.run(cmd, env=_env(), capture_output=True, text=True)
    if r.returncode != 0:
        if path.exists():
            path.unlink()
        raise RuntimeError(r.stderr.strip()[-600:] or "pg_dump failed")
    return path


def restore_backup(path):
    p = db_params()
    db.close()   # release our own connection so objects can be replaced
    cmd = [find_bin("pg_restore"), "--clean", "--if-exists", "--no-owner", "--no-privileges", "-h", p["host"], "-p", str(p["port"]),
           "-U", p["user"], "-d", p["dbname"], str(path)]
    r = subprocess.run(cmd, env=_env(), capture_output=True, text=True)
    db.close()
    if r.returncode != 0 and "error" in r.stderr.lower():
        raise RuntimeError(r.stderr.strip()[-700:])


def list_backups():
    out = []
    for f in sorted(backup_dir().glob("*.dump"), reverse=True):
        st = f.stat()
        out.append({"name": f.name, "path": str(f), "size": "%.1f KB" % (st.st_size / 1024.0), "created": datetime.fromtimestamp(st.st_mtime)})
    return out
