# CrossBro Guide

CrossBro is a floating Linux X11 desktop companion for monitoring **Codex Desktop**, **Antigravity Desktop**, and **DSH Web** side by side without modifying any harness configuration.

## Quick start

### Requirements
- Linux X11 desktop (tested on Ubuntu GNOME X11)
- Python 3.10+ with `PyQt5`
- Optional: `wmctrl` (for window focusing / session jumping), `paplay` / `pw-play` / `aplay` (for per-pet audio cues)

### Run locally
```bash
git clone https://github.com/yuanhaorannnnnn/cross-bro.git
cd cross-bro
python3 run.py
```

CLI flags:
- `--pet corgi|owl|pikachu`: choose initial pet character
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

### Session-level jump
- **Codex Desktop**: deep-links directly to `codex://threads/<tid>` (or reuses local `cross-at` jump helper when installed) and raises the window.
- **Antigravity Desktop**: reuses local `cross-at` (`antigravity-mentions/jump.py`) when installed for exact `/c/<cid>` switching, with automatic `wmctrl` window-focus fallback.
- **DSH Web**: focuses the existing DeepSeek Harness browser window via `wmctrl` without spawning duplicate tabs; only opens `http://127.0.0.1:3080/?codexSession=<sessionId>` when no browser window is open.

### Daily stats & long-task milestones
- Tracks daily completed turns per harness in `~/.config/cross-bro/stats.json` (shown as a compact `今日 ✓ N` pill in the panel header).
- Tasks running 5+ minutes trigger a gold **long-task milestone** celebration bubble, extra sparkles, and a celebratory pet audio cue.

## Pets, audio & keyboard flow

### 32×32 pixel pets & interactions
- **Corgi (柯基)**, **ISAE-SUPAERO Owl (*La Chouette*)**, and **Blue-Cape Pikachu (蓝披风皮卡丘)** rendered on crisp 32×32 pixel grids (`96×96` on screen) with multi-frame `idle`, `working`, `waiting`, `done`, `pat`, and `sleep` animations.
- Eyes glance smoothly left/right toward your mouse cursor when hovering nearby.
- **Double-click** the pet (or right-click → `摸摸头`) to pat it: floating pixel hearts, happy squint, rotating quips with today's completed count, and a gentle pet chirp/coo.

### Unified per-pet audio cues
CrossBro synthesizes lightweight WAV cues locally (zero external audio dependencies, cached under `~/.cache/cross-bro/sounds/`) so it can serve as your single audio outlet across all three harnesses:
- **Corgi**: warm puppy yip-chirp (`done` double-yip, `waiting` rising yip, `milestone` triple-yip + collar bell, `pat` soft chirp).
- **ISAE-SUPAERO Owl**: mellow woody owl hoot (`done` "hoo — hoooo", `waiting` alert double-hoot, `milestone` hoot + chime, `pat` soft coo).
- **Pikachu**: cheerful electric chirp (`done` "pika-pi!", `waiting` rising double-chirp, `milestone` triad + electric sparkle, `pat` soft squeak).
- Toggle mute or test sound anytime from the right-click or tray menu.

### Global hotkeys (X11 via `libX11`)
- **`Ctrl + Alt + B`**: toggle the 3-harness panel (raises CrossBro, acquires X11 focus, highlights the most urgent session)
- **`Ctrl + Alt + O`**: switch pet in place (`Corgi` → `ISAE-SUPAERO Owl` → `Pikachu`) without opening the panel

### Panel keyboard navigation
- **`↑` / `↓`** (or `k` / `j`): move selection across individual sessions
- **`Enter` / `Space`**: jump straight to the selected session and close the panel
- **`1` / `2` / `3`**: jump straight to the primary session of Codex / Antigravity / DSH
- **`Esc`** (or **`Ctrl + Alt + B`**): close the panel

## Boundaries & tests

- Strictly read-only against all three harnesses; never patches binaries or writes into harness state directories.
- Single-instance lock via `$XDG_RUNTIME_DIR/cross-bro-<uid>.lock`.
- Run unit tests:
```bash
python3 -m unittest discover -s tests -v
```
