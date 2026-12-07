#!/bin/bash
# Installs the Employee Management System as a folder on your Desktop, creates a virtual
# environment, sets up the PostgreSQL database with demo data and creates a clickable launcher.
#   Usage (Terminal):  bash install_to_desktop.sh
set -e
SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/Desktop/EmployeeManagementSystem"
echo "==> Installing to: $DEST"

# 1) find a Python that has a working Tk 8.6+ (python.org Python 3.10-3.13 recommended)
PY=""
for c in python3.13 python3.12 python3.11 python3.10 python3.9 python3 \
         /Library/Frameworks/Python.framework/Versions/3.13/bin/python3 \
         /Library/Frameworks/Python.framework/Versions/3.12/bin/python3 \
         /Library/Frameworks/Python.framework/Versions/3.11/bin/python3 \
         /Library/Frameworks/Python.framework/Versions/3.10/bin/python3 \
         /usr/local/bin/python3 /opt/homebrew/bin/python3; do
  if command -v "$c" >/dev/null 2>&1; then
    if "$c" -c "import tkinter,sys; assert tkinter.TkVersion>=8.6 and sys.version_info>=(3,8)" >/dev/null 2>&1; then PY="$(command -v "$c")"; break; fi
  fi
done
if [ -z "$PY" ]; then
  echo "ERROR: no suitable Python with Tk 8.6 found."
  echo "Install Python 3.11 or 3.12 from https://www.python.org/downloads/macos/ and run this script again."
  exit 1
fi
echo "==> Using Python: $PY"

# 2) copy the project
mkdir -p "$DEST"
rsync -a --exclude '.venv' --exclude '__pycache__' --exclude '.idea' --exclude 'data/backups' --exclude 'data/documents' "$SRC/" "$DEST/"
cd "$DEST"
[ -f .env ] || cp .env.example .env

# 3) database password (stored only in the local .env file)
if ! grep -Eq '^DB_PASSWORD=.+' .env; then
  read -r -s -p "PostgreSQL password for user 'postgres' (press Enter if none): " PGPW; echo
  EMS_PW="$PGPW" "$PY" - <<'PYEOF'
import os, re
pw = os.environ.get("EMS_PW", "").replace("\\", "\\\\").replace('"', '\\"')
txt = open(".env").read()
txt = re.sub(r"(?m)^DB_PASSWORD=.*$", lambda m: 'DB_PASSWORD="%s"' % pw, txt)
open(".env", "w").write(txt)
PYEOF
fi

# 4) virtual environment + packages
"$PY" -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip >/dev/null
python -m pip install -r requirements.txt

# 5) database + demo data
python setup_db.py

# 6) launchers
cat > "Start EMS.command" <<'LAUNCH'
#!/bin/bash
cd "$(dirname "$0")"
. .venv/bin/activate
python main.py
LAUNCH
chmod +x "Start EMS.command"

APP="$HOME/Desktop/Employee Management System.app"
rm -rf "$APP"; mkdir -p "$APP/Contents/MacOS"
cat > "$APP/Contents/MacOS/EMS" <<LAUNCH
#!/bin/bash
cd "$DEST"
exec "$DEST/.venv/bin/python" main.py >> "$DEST/data/app.log" 2>&1
LAUNCH
chmod +x "$APP/Contents/MacOS/EMS"
cat > "$APP/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>Employee Management System</string>
<key>CFBundleExecutable</key><string>EMS</string>
<key>CFBundleIdentifier</key><string>local.ems.demo</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleVersion</key><string>1.0</string>
<key>LSMinimumSystemVersion</key><string>10.15</string>
</dict></plist>
PLIST
xattr -cr "$APP" "$DEST" 2>/dev/null || true

echo
echo "=========================================================="
echo " Done!"
echo " App folder : $DEST"
echo " Launcher   : Desktop > 'Employee Management System.app'"
echo "              (first time: right-click > Open > Open)"
echo " Login      : admin / Admin@12345"
echo "=========================================================="
