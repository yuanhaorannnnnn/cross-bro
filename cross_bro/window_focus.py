"""Focus/raise the corresponding desktop window for Codex, Antigravity, or DSH Web."""
from __future__ import annotations

import os
import shutil
import subprocess
from typing import Optional


def _desktop_env() -> dict[str, str]:
    env = os.environ.copy()
    uid = os.getuid()
    runtime_dir = env.get("XDG_RUNTIME_DIR") or f"/run/user/{uid}"
    env["XDG_RUNTIME_DIR"] = runtime_dir
    if not env.get("DISPLAY"):
        env["DISPLAY"] = ":1"
    if not env.get("XAUTHORITY"):
        gdm_auth = f"{runtime_dir}/gdm/Xauthority"
        if os.path.exists(gdm_auth):
            env["XAUTHORITY"] = gdm_auth
    return env


def _parse_wmctrl_lx(output: str) -> list[tuple[str, str, str]]:
    """Return list of (window_id, wm_class, title) from `wmctrl -lx`."""
    entries: list[tuple[str, str, str]] = []
    for raw in output.splitlines():
        line = raw.strip()
        if not line:
            continue
        # Format: 0x0400008b  0 <wm_class (may contain spaces!)>  <host> <title...>
        # First two whitespace-delimited tokens are wid and desktop id.
        parts = line.split(None, 2)
        if len(parts) < 3:
            continue
        wid = parts[0]
        rest = parts[2]
        # Split host + title using current hostname or double-space delimiter from wmctrl
        host = os.uname().nodename
        marker = f" {host} "
        if marker in rest:
            wm_class, title = rest.split(marker, 1)
        else:
            sub = rest.split(None, 2)
            wm_class = sub[0] if sub else ""
            title = sub[2] if len(sub) >= 3 else ""
        entries.append((wid, wm_class.strip(), title.strip()))
    return entries


def _activate_wid(wmctrl: str, wid: str, env: dict[str, str]) -> bool:
    try:
        proc = subprocess.run(
            [wmctrl, "-i", "-a", wid],
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=3,
            check=False,
        )
        return proc.returncode == 0
    except Exception:
        return False


def find_harness_window(harness_key: str, env: Optional[dict[str, str]] = None) -> Optional[str]:
    wmctrl = shutil.which("wmctrl")
    if not wmctrl:
        return None
    env = _desktop_env() if env is None else env
    try:
        proc = subprocess.run(
            [wmctrl, "-lx"],
            env=env,
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if proc.returncode != 0:
            return None
    except Exception:
        return None

    windows = _parse_wmctrl_lx(proc.stdout)

    if harness_key == "codex":
        # Prefer native Codex Desktop window: wm_class contains "codex" or "chatgpt"
        for wid, cls, title in windows:
            cl = cls.lower()
            if "codex" in cl and "chatgpt" in cl:
                return wid
        for wid, cls, title in windows:
            cl = cls.lower()
            if "codex" in cl or "chatgpt" in cl or title.lower() in ("chatgpt", "codex"):
                return wid

    elif harness_key == "antigravity":
        for wid, cls, _title in windows:
            if "antigravity" in cls.lower():
                return wid
        for wid, _cls, title in windows:
            if "antigravity" in title.lower():
                return wid

    elif harness_key == "dsh":
        # Prefer browser / desktop window explicitly showing DeepSeek Harness
        for wid, _cls, title in windows:
            tl = title.lower()
            if "deepseek harness" in tl or "dsh" in tl:
                return wid
        for wid, cls, _title in windows:
            cl = cls.lower()
            if any(k in cl for k in ("dsh-desktop", "google-chrome", "chromium", "firefox")):
                return wid

    return None


def focus_window_id(win_id: int) -> bool:
    """Explicitly activate an X11 window ID so global hotkey popups receive keyboard focus."""
    wmctrl = shutil.which("wmctrl")
    if not wmctrl or not win_id:
        return False
    return _activate_wid(wmctrl, hex(win_id), _desktop_env())


def focus_harness(harness_key: str) -> tuple[bool, str]:
    """Bring the target harness window to the front. Returns (ok, message)."""
    env = _desktop_env()
    wmctrl = shutil.which("wmctrl")
    if wmctrl:
        wid = find_harness_window(harness_key, env=env)
        if wid and _activate_wid(wmctrl, wid, env):
            return True, f"已切换到 {harness_key} ({wid})"

    if harness_key == "dsh":
        xdg_open = shutil.which("xdg-open")
        if xdg_open:
            try:
                subprocess.Popen(
                    [xdg_open, "http://127.0.0.1:3080/"],
                    env=env,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
                return True, "已通过浏览器打开 DSH Web"
            except OSError:
                pass

    return False, f"未找到 {harness_key} 的桌面窗口"
