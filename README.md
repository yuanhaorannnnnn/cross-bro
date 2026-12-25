# CrossBro

A lightweight, read-only Linux (X11) floating desktop companion that watches **Codex Desktop**, **Antigravity Desktop**, and **DSH Web** side by side — with crisp pixel pets, ambient status indicators, transition alerts, global hotkeys, and one-click window switching.

Part of the `cross-*` multi-harness toolkit alongside [`cross-to`](https://github.com/yuanhaorannnnnn/cross-to) and [`cross-at`](https://github.com/yuanhaorannnnnn/cross-at).

## Features

- **Read-only live monitoring** (zero intrusion, no harness config edits):
  - **Codex Desktop** — reads `~/.codex/state_5.sqlite` (`mode=ro`) + active rollout JSONL tail.
  - **Antigravity Desktop** — reads `~/.gemini/antigravity/conversation_summaries.db` (`mode=ro`) + compact transcript tail.
  - **DSH Web** — reads `~/.dsh/storages/session_projcache/sessions/*.json` + running process state.
- **Two built-in pixel pets** (switchable anytime):
  - **Corgi (柯基)** — ginger loaf, upright ears, red collar with gold bell.
  - **ISAE-SUPAERO Owl (SUPAERO 猫头鹰 / *La Chouette*)** — aerospace cobalt plumage, brass aviator goggles, golden eyes.
- **Ambient awareness & gentle reminders**:
  - Compact `C | A | D` LED status pill under the pet's paws.
  - Animated reactions (`idle`, `sleep`, `working`, `done`, `waiting`), speech bubbles, and unread count badge when a turn finishes (`working → idle`) or needs confirmation (`waiting`).
- **One-click window jump**:
  - Click any harness card in the expanded panel — or click an active speech bubble — to focus that harness window via `wmctrl`.
- **System-wide X11 hotkeys** (via `libX11`, zero extra dependencies):
  - `Ctrl + Alt + P` — summon/raise CrossBro and toggle the 3-harness panel
  - `Ctrl + Alt + H` — hide / restore the floating pet
  - `Ctrl + Alt + O` — switch pet (`Corgi` ↔ `ISAE-SUPAERO Owl`)

## Requirements

- Linux X11 desktop (tested on Ubuntu GNOME X11)
- Python 3.10+ with `PyQt5`
- Optional: `wmctrl` (for click-to-jump window focusing)

## Quick Start

```bash
git clone https://github.com/yuanhaorannnnnn/cross-bro.git
cd cross-bro
python3 run.py
```

CLI options:
```bash
python3 run.py --pet owl   # start with ISAE-SUPAERO Owl
python3 run.py --demo      # start in demo simulation mode
```

## Autostart as a `systemd --user` Service

Install and start CrossBro so it launches automatically with your graphical login session and restarts on crash:

```bash
./scripts/install-systemd.sh
# Or specify a Python binary that has PyQt5 installed:
./scripts/install-systemd.sh /path/to/python3
```

Manage the service:
```bash
systemctl --user status cross-bro.service
systemctl --user restart cross-bro.service
systemctl --user stop cross-bro.service
./scripts/uninstall-systemd.sh
```

## Configuration

Saved automatically to `~/.config/cross-bro/config.json` (last screen coordinates and selected pet).

## License

MIT — see [LICENSE](LICENSE).
