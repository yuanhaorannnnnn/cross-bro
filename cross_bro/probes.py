"""High-speed read-only local probes for Codex Desktop, Antigravity Desktop, and DSH Web."""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime
import json
import os
from pathlib import Path
import sqlite3
import time
from typing import Any, Callable
from urllib.parse import unquote, urlparse

from .models import HarnessSnapshot, HarnessStatus, SessionInfo

HOME = Path.home()
CODEX_DB = HOME / ".codex" / "state_5.sqlite"
AGY_DB = HOME / ".gemini" / "antigravity" / "conversation_summaries.db"
AGY_BRAIN = HOME / ".gemini" / "antigravity" / "brain"
DSH_DIR = HOME / ".dsh" / "storages" / "session_projcache" / "sessions"
DSH_AR = HOME / ".dsh" / "storages" / "session_auto_resume.json"

PROCS = {"codex": (b"/chatgpt/resources/codex", b"/chatgpt/ChatGPT", b"codex app-server"), "antigravity": (b"override_ide_name antigravity", b"/antigravity"), "dsh": (b"@deepseek-ai/dsh", b".bin/dsh web", b"dsh web")}
_WAIT_EV = {"request_user_input", "exec_approval_request", "apply_patch_approval_request", "approval_request", "elicitation_request"}
_DONE_EV = {"task_complete", "turn_aborted", "turn_complete"}
_ACT_EV = {"task_started": "运行中", "agent_reasoning": "思考中", "agent_message": "运行中", "exec_command_begin": "执行命令中", "mcp_tool_call_begin": "调用工具中", "web_search_begin": "运行中"}
_ACT_RESP = {"function_call": "调用工具中", "custom_tool_call": "调用工具中", "function_call_output": "运行中", "custom_tool_call_output": "运行中", "reasoning": "思考中", "message": "运行中"}


def _fp(p: str | Path) -> tuple[int, int, int] | None:
    try:
        st = os.stat(p)
        return (st.st_mtime_ns, st.st_size, st.st_ino)
    except OSError:
        return None


def _cmdline(pid: int) -> bytes:
    try:
        fd = os.open(f"/proc/{pid}/cmdline", os.O_RDONLY)
        try:
            return os.read(fd, 512).replace(b"\x00", b" ")
        finally:
            os.close(fd)
    except OSError:
        return b""


class _Cache:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        for _, con in getattr(self, "conns", {}).values():
            try:
                con.close()
            except Exception:
                pass
        self.pids, self.scan_at, self.conns, self.tail = {}, 0.0, {}, {}
        self.dsh_dir_mt, self.dsh_paths, self.dsh_sess, self.dsh_ar_fp, self.dsh_ar, self.snaps = -1, [], {}, None, {}, {}

    def online(self, keys: tuple[str, ...] = ("codex", "antigravity", "dsh")) -> dict[str, bool]:
        out, miss = {}, []
        for k in keys:
            pid = self.pids.get(k)
            if pid and (cmd := _cmdline(pid)) and any(p in cmd for p in PROCS[k]):
                out[k] = True
            else:
                self.pids.pop(k, None)
                miss.append(k)
        if miss:
            now_m = time.monotonic()
            if self.scan_at == 0.0 or now_m - self.scan_at >= 2.0:
                self.scan_at, rem = now_m, set(miss)
                try:
                    with os.scandir("/proc") as it:
                        for e in it:
                            if not e.name.isdigit() or not (cmd := _cmdline(int(e.name))):
                                continue
                            for k in list(rem):
                                if any(p in cmd for p in PROCS[k]):
                                    self.pids[k], out[k] = int(e.name), True
                                    rem.discard(k)
                            if not rem:
                                break
                except OSError:
                    pass
            for k in miss:
                out.setdefault(k, False)
        return out

    def db(self, key: str, path: Path, ino: int) -> sqlite3.Connection:
        if (c := self.conns.get(key)) and c[0] == ino:
            return c[1]
        if c:
            try:
                c[1].close()
            except Exception:
                pass
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=0.8, check_same_thread=False)
        self.conns[key] = (ino, con)
        return con


_C = _Cache()
reset_probe_cache = _C.reset


def _title(s: str, fb: str, n: int = 44) -> str:
    t = " ".join((s or "").split())
    return fb if not t else (t[: n - 1] + "…" if len(t) > n else t)


def _ws(raw: str) -> str:
    v = (raw or "").strip()
    if v.startswith("file://"):
        v = unquote(urlparse(v).path)
    return os.path.basename(v.rstrip("/")) or v if v else ""


def _ts(val: Any) -> float:
    if isinstance(val, (int, float)):
        return val / 1000.0 if val > 1e12 else float(val)
    if not isinstance(val, str) or not (t := val.strip()):
        return 0.0
    if "." in t:
        h, tail = t.split(".", 1)
        i = next((idx for idx, ch in enumerate(tail) if not ch.isdigit()), len(tail))
        t = f"{h}.{tail[:min(i, 6)]}{tail[i:]}"
    try:
        return datetime.fromisoformat(t[:-1] + "+00:00" if t.endswith("Z") else t).timestamp()
    except ValueError:
        return 0.0


def _rev_jsonl(p: str, n: int):
    try:
        with open(p, "rb") as fh:
            fh.seek(0, os.SEEK_END)
            sz = fh.tell()
            if sz > n:
                fh.seek(sz - n)
            ls = fh.read().decode("utf-8", errors="ignore").splitlines()
    except OSError:
        return
    for ln in reversed(ls[1:] if sz > n and len(ls) > 1 else ls):
        if ln.strip():
            try:
                yield json.loads(ln)
            except json.JSONDecodeError:
                pass


def _mk(key: str, name: str, short: str, acc: str, online: bool, sess: list[SessionInfo], hint: str, err: str, now: float) -> HarnessSnapshot:
    w, a = sum(s.status == HarnessStatus.WAITING for s in sess), sum(s.status == HarnessStatus.WORKING for s in sess)
    st = HarnessStatus.OFFLINE if not online else (HarnessStatus.WAITING if w else (HarnessStatus.WORKING if a else HarnessStatus.IDLE))
    return HarnessSnapshot(key, name, short, acc, online, st, a, w, sess, hint, err, now)


def _sqlite_probe(key: str, name: str, short: str, acc: str, hint: str, db_path: Path, sql: str, limit: int, row_fn: Callable, _online: bool | None) -> HarnessSnapshot:
    now = time.time()
    online = _C.online((key,))[key] if _online is None else _online
    db_fp, wal_fp = _fp(db_path), _fp(f"{db_path}-wal")
    if (c := _C.snaps.get(key)) and c[0][:3] == (online, db_fp, wal_fp) and all(_fp(p) == fp for p, fp in zip(c[0][3], c[0][4])):
        return replace(c[1], polled_at=now)
    sess, tp, tf, err = [], [], [], ""
    if db_fp:
        try:
            for row in _C.db(key, db_path, db_fp[2]).execute(sql, (limit,)):
                sess.append(row_fn(row, online, now, tp, tf))
        except Exception as exc:
            err = str(exc)
            _C.conns.pop(key, None)
    snap = _mk(key, name, short, acc, online, sess, hint, err, now)
    _C.snaps[key] = ((online, db_fp, wal_fp, tuple(tp), tuple(tf)), snap)
    return replace(snap, polled_at=now)


def _codex_tail(rp: str, now: float) -> tuple[HarnessStatus, str, float]:
    if not (fp := _fp(rp)):
        return HarnessStatus.IDLE, "", 0.0
    mt = fp[0] / 1e9
    if now - mt > 86400:
        return HarnessStatus.IDLE, "", mt
    if (c := _C.tail.get(rp)) and c[0] == fp:
        return c[1][0], c[1][1], mt
    st, d = HarnessStatus.IDLE, ""
    for o in _rev_jsonl(rp, 40000):
        ev, pl = o.get("type"), o.get("payload") if isinstance(o.get("payload"), dict) else {}
        pt = pl.get("type")
        if pt in _WAIT_EV or ev in _WAIT_EV:
            st, d = HarnessStatus.WAITING, "等待审批或输入"
            break
        if pt in _DONE_EV or ev in _DONE_EV:
            break
        if ev == "event_msg" and pt in _ACT_EV:
            st, d = HarnessStatus.WORKING, _ACT_EV[pt]
            break
        if ev == "response_item" and pt in _ACT_RESP and not (pt == "message" and pl.get("role") == "user"):
            st, d = HarnessStatus.WORKING, _ACT_RESP[pt]
            break
    _C.tail[rp] = (fp, (st, d))
    return st, d, mt


def _codex_row(row, online: bool, now: float, tp: list, tf: list) -> SessionInfo:
    tid, title, name, prev, cwd, upd, rp, model = row
    st, det, ts = HarnessStatus.IDLE, model or "", _ts(upd)
    if rp:
        if (rfp := _fp(rp)) and now - rfp[0] / 1e9 <= 86400:
            tp.append(rp)
            tf.append(rfp)
        if online:
            st, inf, rmt = _codex_tail(rp, now)
            det, ts = inf or det, max(ts, rmt)
        elif rfp:
            ts = max(ts, rfp[0] / 1e9)
    return SessionInfo(str(tid), _title(name or title or prev or "", f"Thread {str(tid)[:8]}"), st, _ws(cwd or ""), ts, det)


def probe_codex(limit: int = 15, _online: bool | None = None) -> HarnessSnapshot:
    return _sqlite_probe("codex", "Codex Desktop", "C", "#4FD1C5", "state_5.sqlite + rollout", CODEX_DB, "SELECT id,title,name,preview,cwd,updated_at,rollout_path,model FROM threads WHERE archived=0 ORDER BY updated_at DESC LIMIT ?", limit, _codex_row, _online)


def _agy_wait(lp: str) -> tuple[bool, str, tuple[int, int, int] | None]:
    if not (fp := _fp(lp)):
        return False, "", None
    if (c := _C.tail.get(lp)) and c[0] == fp:
        return c[1][0], c[1][1], fp
    res = (False, "")
    for o in _rev_jsonl(lp, 16384):
        st = str(o.get("status") or "").upper()
        if "WAITING" in st or "APPROVAL" in st:
            res = (True, "等待确认")
        elif str(o.get("type") or "") != "USER_INPUT" and st != "DONE" and any(isinstance(tc, dict) and tc.get("name") == "ask_question" for tc in (o.get("tool_calls") or [])):
            res = (True, "等待你回答问题")
        break
    _C.tail[lp] = (fp, res)
    return res[0], res[1], fp


def _agy_row(row, online: bool, _now: float, tp: list, tf: list) -> SessionInfo:
    cid, title, prev, raw_st, nfi, mt_s, wsu = row
    ru, st, det, ws = str(raw_st or "").upper(), HarnessStatus.IDLE, "", ""
    if online and ("WAITING" in ru or "APPROVAL" in ru):
        st, det = HarnessStatus.WAITING, "等待审批"
    elif online and ("RUNNING" in ru or bool(nfi)):
        lp = str(AGY_BRAIN / str(cid) / ".system_generated" / "logs" / "transcript.jsonl")
        iw, wd, tfp = _agy_wait(lp)
        tp.append(lp)
        tf.append(tfp)
        st, det = (HarnessStatus.WAITING, wd) if iw else (HarnessStatus.WORKING, "运行中")
    if wsu:
        try:
            p = json.loads(wsu) if isinstance(wsu, str) and wsu.startswith("[") else [wsu]
            ws = _ws(str(p[0])) if p else ""
        except Exception:
            ws = _ws(str(wsu))
    return SessionInfo(str(cid), _title(title or prev or "", f"Chat {str(cid)[:8]}"), st, ws, _ts(mt_s), det)


def probe_antigravity(limit: int = 20, _online: bool | None = None) -> HarnessSnapshot:
    return _sqlite_probe("antigravity", "Antigravity", "A", "#7AA2F7", "conversation_summaries.db", AGY_DB, "SELECT conversation_id,title,preview,status,not_fully_idle,last_modified_time,workspace_uris FROM conversation_summaries WHERE (parent_conversation_id IS NULL OR parent_conversation_id='') AND (killed IS NULL OR killed=0) ORDER BY last_modified_time DESC LIMIT ?", limit, _agy_row, _online)


def probe_dsh(limit: int = 20, _online: bool | None = None) -> HarnessSnapshot:
    now = time.time()
    online = _C.online(("dsh",))["dsh"] if _online is None else _online
    dir_fp, ar_fp = _fp(DSH_DIR), _fp(DSH_AR)
    if ar_fp != _C.dsh_ar_fp:
        _C.dsh_ar_fp = ar_fp
        _C.dsh_sess.clear()
        try:
            _C.dsh_ar = (json.loads(DSH_AR.read_text(encoding="utf-8")).get("tables") or {}).get("running") or {} if ar_fp else {}
        except Exception:
            _C.dsh_ar = {}
    if dir_fp and dir_fp[0] != _C.dsh_dir_mt:
        _C.dsh_dir_mt = dir_fp[0]
        try:
            with os.scandir(DSH_DIR) as it:
                _C.dsh_paths = [p for _, p in sorted(((e.stat().st_mtime_ns, e.path) for e in it if e.name.endswith(".json")), reverse=True)[:limit]]
        except OSError:
            _C.dsh_paths = []
    elif not dir_fp:
        _C.dsh_paths = []

    fps = tuple(_fp(p) for p in _C.dsh_paths)
    key = (online, ar_fp, tuple(_C.dsh_paths), fps)
    if (c := _C.snaps.get("dsh")) and c[0] == key:
        return replace(c[1], polled_at=now)

    sess: list[SessionInfo] = []
    for p, fp in zip(_C.dsh_paths, fps):
        if not fp:
            continue
        if online and (sc := _C.dsh_sess.get(p)) and sc[0] == fp:
            sess.append(sc[1])
            continue
        sid = os.path.basename(p)[:-5]
        try:
            rec = json.loads(Path(p).read_text(encoding="utf-8")).get("record") or {}
        except Exception:
            continue
        rows = rec.get("rows") or {}
        g = lambda k: (rows.get(k) or {}).get("val")
        title = g("title") or (g("titleSnapshot") or {}).get("title") or (_C.dsh_ar.get(sid) or {}).get("title") or ""
        cwd = g("workingDirectory") or (rec.get("identity") or {}).get("cwd") or ""
        tb, stats, ac, art, tctx = g("turnBoundary") or {}, g("sessionStats") or {}, g("actionCards") or {}, g("sessionAutoResumeTurn") or {}, g("timeContext") or {}
        mt, fresh, st, det = fp[0] / 1e9, (now - fp[0] / 1e9) < 86400, HarnessStatus.IDLE, ""
        if online and fresh and (((g("userQuestions") or {}).get("questions") or {}).get("active") or ac.get("pendingStatus")):
            st, det = HarnessStatus.WAITING, "等待提问/卡片确认"
        elif online and fresh and (tb.get("openTurnStartSeq") is not None or stats.get("openStep") is not None or stats.get("pendingCalls") or art.get("latestTurn") not in (None, "ended", "idle") or sid in _C.dsh_ar):
            st, det = HarnessStatus.WORKING, "等待工具完成" if (stats.get("pendingCalls") and stats.get("openStep") is None) else "运行中"
        elif online:
            det = ((g("modelSelection") or {}).get("lastUsed") or {}).get("model") or ""
        info = SessionInfo(sid, _title(str(title), f"DSH {sid[:12]}"), st, _ws(str(cwd)), max(mt, _ts(tctx.get("lastMessageTime"))), det)
        if online:
            _C.dsh_sess[p] = (fp, info)
        sess.append(info)

    sess.sort(key=lambda s: s.updated_at, reverse=True)
    snap = _mk("dsh", "DSH Web", "D", "#F6AD55", online, sess, "session_projcache", "", now)
    _C.snaps["dsh"] = (key, snap)
    return replace(snap, polled_at=now)


def probe_all() -> list[HarnessSnapshot]:
    on = _C.online()
    return [probe_codex(_online=on["codex"]), probe_antigravity(_online=on["antigravity"]), probe_dsh(_online=on["dsh"])]
