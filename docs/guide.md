# CrossBro Guide

CrossBro is a floating Linux X11 desktop companion for monitoring **Codex Desktop**, **Antigravity Desktop**, and **DSH Web** side by side without modifying any harness configuration.

## Quick start

### Requirements
- Linux X11 desktop (tested on Ubuntu GNOME X11)
- Python 3.10+ with `PyQt5`
- Optional: `wmctrl` (for one-click / Enter window jumping)

### Run locally
```bash
git clone https://github.com/yuanhaorannnnnn/cross-bro.git
cd cross-bro
python3 run.py
```

CLI flags:
- `--pet corgi|owl`: choose initial pet character
- `--demo`: start in demo simulation mode
- `--screenshot <dir>`: render offscreen preview PNGs and exit

### Autostart with `systemd --user`
```bash
./scripts/install-systemd.sh
# Or point explicitly to a Python binary with PyQt5 installed:
./scripts/install-systemd.sh /path/to/python3
```

Manage the service:
```bash
systemctl --user status cross-bro.service
systemctl --user restart cross-bro.service
systemctl --user stop cross-bro.service
./scripts/uninstall-systemd.sh
```

## How it works

### Read-only local probes
CrossBro polls every 2.5s off the UI thread using strictly read-only local reads:

| Harness | Local source | Active / waiting detection |
|---|---|---|
| **Codex Desktop** | `~/.codex/state_5.sqlite` (`?mode=ro`) + rollout JSONL tail (top 15 threads) | Open turn without `task_complete`/`turn_aborted`; approval/input request events |
| **Antigravity Desktop** | `~/.gemini/antigravity/conversation_summaries.db` (`?mode=ro`) + `transcript.jsonl` tail (top 20 top-level chats) | `CASCADE_RUN_STATUS_RUNNING` / `not_fully_idle`; pending `ask_question` / approval |
| **DSH Web** | `~/.dsh/storages/session_projcache/sessions/*.json` + `session_auto_resume.json` (top 20 sessions) | `openTurnStartSeq`, `openStep`, `pendingCalls`; active `userQuestions` / `actionCards` |

### Status aggregation & transition alerts
- Per-harness status rolls up by priority: `waiting` > `working` > `done` (20s post-completion highlight) > `idle` > `offline`.
- When a session transitions `working → idle` or enters `waiting`, CrossBro triggers an animated reaction, speech bubble, and unread badge count.
- Clicking a speech bubble or pressing `Enter` on a harness card jumps straight to that harness window via `wmctrl` (with `http://127.0.0.1:3080/` fallback for DSH Web).

## Pets & keyboard flow

### Global hotkeys (X11 via `libX11`)
- **`Ctrl + Alt + P`**: toggle the 3-harness panel (raises CrossBro and focuses the panel immediately)
- **`Ctrl + Alt + O`**: switch pet in place (`Corgi` ↔ `ISAE-SUPAERO Owl`) without opening the panel

### Panel keyboard navigation
When the panel opens, CrossBro automatically highlights the most urgent harness (`waiting` > `done` > `working` > first):
- **`↑` / `↓`** (or `k` / `j`): move selection across Codex, Antigravity, and DSH
- **`Enter` / `Space`**: jump straight to the selected harness window and close the panel
- **`1` / `2` / `3`**: direct jump to Codex / Antigravity / DSH
- **`Esc`** (or **`Ctrl + Alt + P`**): close the panel

### Mouse controls
- **Left-click pet**: toggle panel
- **Left-drag pet**: reposition anywhere on screen (persisted in `~/.config/cross-bro/config.json`)
- **Left-click speech bubble**: jump straight to the alerting harness
- **Right-click pet / tray icon**: switch pet, show/hide pet, toggle always-on-top, quit

## Boundaries & tests

- Strictly read-only against all three harnesses; never patches binaries or writes into harness state directories.
- Single-instance lock via `$XDG_RUNTIME_DIR/cross-bro-<uid>.lock`.
- Run unit tests:
```bash
python3 -m unittest discover -s tests -v
```
