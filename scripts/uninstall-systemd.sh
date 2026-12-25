#!/usr/bin/env bash
set -euo pipefail

UNIT_PATH="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/cross-bro.service"

systemctl --user disable --now cross-bro.service 2>/dev/null || true
rm -f "$UNIT_PATH"
systemctl --user daemon-reload
echo "Uninstalled cross-bro.service"
