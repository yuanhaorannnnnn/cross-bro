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
_DSH_RE = re.compile(r"^session-(?:codex-(?:review-)?[0-9a-f]{32}|[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})$")


def _desktop_env() -> dict[str, str]:
    env = os.environ.copy()
    rt = env.setdefault("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    env.setdefault("DISPLAY", ":1")
    if not env.get("XAUTHORITY") and os.path.exists(f"{rt}/gdm/Xauthority"):
        env["XAUTHORITY"] = f"{rt}/gdm/Xauthority"
    return env


def _spawn(cmd: list[str], env: dict[str, str]) -> bool:
    try:
        subprocess.Popen(cmd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        return True
    except OSError:
        return False


def _parse_wmctrl_lx(output: str) -> list[tuple[str, str, str]]:
    host_sep = f" {os.uname().nodename} "
    out: list[tuple[str, str, str]] = []
    for raw in output.splitlines():
        parts = raw.strip().split(None, 2)
        if len(parts) < 3:
            continue
        wid, rest = parts[0], parts[2]
        if host_sep in rest:
            cls, title = rest.split(host_sep, 1)
        else:
            sub = rest.split(None, 2)
            cls, title = (sub[0] if sub else ""), (sub[2] if len(sub) >= 3 else "")
        out.append((wid, cls.strip(), title.strip()))
    return out


def _activate_wid(wmctrl: str, wid: str, env: dict[str, str]) -> bool:
    try:
        return subprocess.run([wmctrl, "-i", "-a", wid], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3, check=False).returncode == 0
    except Exception:
        return False


def focus_window_id(win_id: int) -> bool:
    wmctrl = shutil.which("wmctrl")
    return bool(wmctrl and win_id and _activate_wid(wmctrl, hex(win_id), _desktop_env()))


def find_harness_window(harness_key: str, env: Optional[dict[str, str]] = None) -> Optional[str]:
    wmctrl = shutil.which("wmctrl")
    if not wmctrl:
        return None
    try:
        proc = subprocess.run([wmctrl, "-lx"], env=env or _desktop_env(), capture_output=True, text=True, timeout=3, check=False)
        if proc.returncode != 0:
            return None
    except Exception:
        return None

    wins = _parse_wmctrl_lx(proc.stdout)
    matchers = {
        "codex": (lambda c, t: "codex" in c and "chatgpt" in c, lambda c, t: "codex" in c or "chatgpt" in c or t in ("chatgpt", "codex")),
        "antigravity": (lambda c, t: "antigravity" in c, lambda c, t: "antigravity" in t),
        "dsh": (lambda c, t: "deepseek harness" in t or "dsh" in t, lambda c, t: any(k in c for k in ("dsh-desktop", "google-chrome", "chromium", "firefox"))),
    }.get(harness_key, ())
    for pred in matchers:
        for wid, cls, title in wins:
            if pred(cls.lower(), title.lower()):
                return wid
    return None


def _valid_uuid(val: str) -> str | None:
    try:
        return str(UUID(val))
    except (ValueError, TypeError):
        return None


def build_session_url(harness_key: str, session_id: str) -> Optional[str]:
    sid = (session_id or "").strip()
    if harness_key == "codex":
        uid = _valid_uuid(sid)
        return f"codex://threads/{uid}" if uid else None
    if harness_key == "dsh" and _DSH_RE.match(sid):
        return f"{DSH_BASE_URL.rstrip('/')}/?{urlencode({'codexSession': sid})}"
    return None


def _run_cross_at(subdir: str, uid: str, env: dict[str, str]) -> bool:
    jdir = Path.home() / ".local" / "share" / subdir
    if not ((jdir / "jump.py").exists() and Path("/usr/bin/python3").exists()):
        return False
    sub_env = dict(env, PYTHONPATH=str(Path.home() / ".local" / "lib" / "python3.11" / "site-packages"))
    return _spawn(["/usr/bin/python3", "-B", "-c", f"import sys; sys.path.insert(0, {str(jdir)!r}); import jump; jump.navigate({uid!r})"], sub_env)


def focus_harness(harness_key: str, session_id: str = "") -> tuple[bool, str]:
    env = _desktop_env()
    wmctrl = shutil.which("wmctrl")

    if session_id:
        uid = _valid_uuid(session_id)
        if harness_key == "codex" and uid:
            ok = _run_cross_at("codex-mentions", uid, env)
            if not ok:
                url = f"codex://threads/{uid}"
                clean = {k: v for k, v in env.items() if k != "PYTHONPATH"}
                bin_p = Path("/usr/lib/chatgpt/ChatGPT")
                ok = _spawn([str(bin_p), url] if bin_p.exists() else [shutil.which("xdg-open") or "xdg-open", url], clean)
            if ok:
                if wmctrl and (wid := find_harness_window("codex", env)):
                    _activate_wid(wmctrl, wid, env)
                return True, f"已跳转到 Codex 对话 ({uid[:8]})"
        elif harness_key == "antigravity" and uid and _run_cross_at("antigravity-mentions", uid, env):
            return True, f"已跳转到 Antigravity 对话 ({uid[:8]})"

    if wmctrl and (wid := find_harness_window(harness_key, env)):
        if _activate_wid(wmctrl, wid, env):
            return True, f"已切换到 {harness_key} ({wid})"

    if harness_key == "dsh":
        xdg = shutil.which("xdg-open")
        url = build_session_url("dsh", session_id) or DSH_BASE_URL
        if xdg and _spawn([xdg, url], env):
            return True, "已通过浏览器打开 DSH Web"

    return False, f"未找到 {harness_key} 的桌面窗口"
