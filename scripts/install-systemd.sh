#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BIN="${1:-$(command -v python3)}"
UNIT_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
UNIT_PATH="$UNIT_DIR/cross-bro.service"

if ! "$PYTHON_BIN" -c "import PyQt5" >/dev/null 2>&1; then
  echo "Error: $PYTHON_BIN cannot import PyQt5." >&2
  echo "Pass a Python binary with PyQt5 installed: $0 /path/to/python3" >&2
  exit 1
fi

mkdir -p "$UNIT_DIR"

cat >"$UNIT_PATH" <<EOF
[Unit]
Description=CrossBro — multi-harness floating desktop companion (X11)
PartOf=graphical-session.target
After=graphical-session.target

[Service]
Type=simple
WorkingDirectory=$REPO_DIR
ExecStart=$PYTHON_BIN -B $REPO_DIR/run.py
Restart=on-failure
RestartSec=3
NoNewPrivileges=yes

[Install]
WantedBy=graphical-session.target
EOF

systemctl --user daemon-reload
systemctl --user enable --now cross-bro.service
echo "Installed and started: $UNIT_PATH"
systemctl --user --no-pager status cross-bro.service || true
