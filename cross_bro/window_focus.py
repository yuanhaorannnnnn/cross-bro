"""Window-level & session-level jump navigation for Codex, Antigravity, and DSH Web."""
from __future__ import annotations

import os
from pathlib import Path
import re
import shutil
import subprocess
from typing import Optional
from urllib.parse import urlencode
from uuid import UUID

DSH_BASE_URL = os.environ.get("CROSS_BRO_DSH_URL") or "http://127.0.0.1:3080/"
_DSH_SESSION_RE = re.compile(
    r"^session-(?:codex-(?:review-)?[0-9a-f]{32}|[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})$"
)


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
        parts = line.split(None, 2)
        if len(parts) < 3:
            continue
        wid = parts[0]
        rest = parts[2]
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


def focus_window_id(win_id: int) -> bool:
    """Explicitly activate an X11 window ID so global hotkey popups receive keyboard focus."""
    wmctrl = shutil.which("wmctrl")
    if not wmctrl or not win_id:
        return False
    return _activate_wid(wmctrl, hex(win_id), _desktop_env())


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
        for wid, _cls, title in windows:
            tl = title.lower()
            if "deepseek harness" in tl or "dsh" in tl:
                return wid
        for wid, cls, _title in windows:
            cl = cls.lower()
            if any(k in cl for k in ("dsh-desktop", "google-chrome", "chromium", "firefox")):
                return wid

    return None


def _is_uuid(value: str) -> bool:
    try:
        UUID(value)
        return True
    except (ValueError, TypeError):
        return False


def build_session_url(harness_key: str, session_id: str) -> Optional[str]:
    """Build a native deep-link URL for supported harnesses."""
    sid = (session_id or "").strip()
    if not sid:
        return None
    if harness_key == "codex" and _is_uuid(sid):
        return f"codex://threads/{UUID(sid)}"
    if harness_key == "dsh" and _DSH_SESSION_RE.match(sid):
        base = DSH_BASE_URL.rstrip("/") + "/"
        return f"{base}?{urlencode({'codexSession': sid})}"
    return None


def _jump_codex_session(session_id: str, env: dict[str, str]) -> bool:
    url = build_session_url("codex", session_id)
    if not url:
        return False
    # Prefer cross-at jump helper if present (fast sidebar click + route verify), else direct URI
    codex_jump_dir = Path.home() / ".local" / "share" / "codex-mentions"
    if (codex_jump_dir / "jump.py").exists() and Path("/usr/bin/python3").exists():
        try:
            sub_env = dict(env)
            sub_env["PYTHONPATH"] = str(Path.home() / ".local" / "lib" / "python3.11" / "site-packages")
            code = (
                f"import sys; sys.path.insert(0, {str(codex_jump_dir)!r}); "
                f"import jump; jump.navigate({str(UUID(session_id))!r})"
            )
            subprocess.Popen(
                ["/usr/bin/python3", "-B", "-c", code],
                env=sub_env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            return True
        except OSError:
            pass

    # Standard Codex Desktop URI handler
    chatgpt_bin = Path("/usr/lib/chatgpt/ChatGPT")
    cmd = [str(chatgpt_bin), url] if chatgpt_bin.exists() else [shutil.which("xdg-open") or "xdg-open", url]
    try:
        clean_env = dict(env)
        clean_env.pop("PYTHONPATH", None)
        subprocess.Popen(
            cmd,
            env=clean_env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return True
    except OSError:
        return False


def _jump_antigravity_session(session_id: str, env: dict[str, str]) -> bool:
    if not _is_uuid(session_id):
        return False
    anti_jump_dir = Path.home() / ".local" / "share" / "antigravity-mentions"
    if (anti_jump_dir / "jump.py").exists() and Path("/usr/bin/python3").exists():
        try:
            sub_env = dict(env)
            sub_env["PYTHONPATH"] = str(Path.home() / ".local" / "lib" / "python3.11" / "site-packages")
            code = (
                f"import sys; sys.path.insert(0, {str(anti_jump_dir)!r}); "
                f"import jump; jump.navigate({str(UUID(session_id))!r})"
            )
            subprocess.Popen(
                ["/usr/bin/python3", "-B", "-c", code],
                env=sub_env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            return True
        except OSError:
            pass
    return False


def _jump_dsh_session(session_id: str, env: dict[str, str]) -> bool:
    url = build_session_url("dsh", session_id)
    if not url:
        return False
    xdg_open = shutil.which("xdg-open")
    if not xdg_open:
        return False
    try:
        subprocess.Popen(
            [xdg_open, url],
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return True
    except OSError:
        return False


def focus_harness(harness_key: str, session_id: str = "") -> tuple[bool, str]:
    """Jump to an exact session when native without spawning duplicate tabs, else focus window."""
    env = _desktop_env()
    wmctrl = shutil.which("wmctrl")

    # 1) Native session-level navigation for desktop apps (no duplicate browser tabs)
    if session_id:
        if harness_key == "codex" and _jump_codex_session(session_id, env):
            if wmctrl:
                wid = find_harness_window("codex", env=env)
                if wid:
                    _activate_wid(wmctrl, wid, env)
            return True, f"已跳转到 Codex 对话 ({session_id[:8]})"

        if harness_key == "antigravity" and _jump_antigravity_session(session_id, env):
            return True, f"已跳转到 Antigravity 对话 ({session_id[:8]})"

    # 2) Prefer focusing the existing harness / DSH browser window (avoids spawning extra tabs)
    if wmctrl:
        wid = find_harness_window(harness_key, env=env)
        if wid and _activate_wid(wmctrl, wid, env):
            return True, f"已切换到 {harness_key} ({wid})"

    # 3) Only open a new DSH browser tab if no existing DSH / browser window was found
    if harness_key == "dsh":
        if session_id and _jump_dsh_session(session_id, env):
            return True, f"已打开 DSH 对话 ({session_id[:16]})"
        xdg_open = shutil.which("xdg-open")
        if xdg_open:
            try:
                subprocess.Popen(
                    [xdg_open, DSH_BASE_URL],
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
