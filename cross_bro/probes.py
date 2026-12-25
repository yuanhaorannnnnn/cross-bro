"""Read-only local status probes for Codex Desktop, Antigravity Desktop, and DSH Web."""
from __future__ import annotations

from datetime import datetime
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import time
from typing import Any
from urllib.parse import unquote, urlparse

from .models import HarnessSnapshot, HarnessStatus, SessionInfo


def _process_running(patterns: list[str]) -> bool:
    """Read-only process check via /proc (fast, no subprocess spawn)."""
    proc_root = Path("/proc")
    try:
        for entry in proc_root.iterdir():
            if not entry.name.isdigit():
                continue
            try:
                raw = (entry / "cmdline").read_bytes()
            except OSError:
                continue
            if not raw:
                continue
            cmd = raw.replace(b"\x00", b" ").decode("utf-8", errors="ignore")
            for pat in patterns:
                if pat in cmd:
                    return True
    except OSError:
        pass
    return False


def _clean_title(text: str, fallback: str = "未命名会话", max_len: int = 44) -> str:
    cleaned = " ".join((text or "").strip().split())
    if not cleaned:
        return fallback
    if len(cleaned) > max_len:
        return cleaned[: max_len - 1] + "…"
    return cleaned


def _short_workspace(raw: str) -> str:
    if not raw:
        return ""
    val = raw.strip()
    if val.startswith("file://"):
        val = unquote(urlparse(val).path)
    p = Path(val)
    return p.name or val


def _parse_iso_ts(value: Any) -> float:
    if isinstance(value, (int, float)):
        # Handle milliseconds vs seconds
        return value / 1000.0 if value > 1e12 else float(value)
    if not isinstance(value, str) or not value.strip():
        return 0.0
    txt = value.strip()
    # Trim nanoseconds to microseconds for Python fromisoformat
    if "." in txt:
        head, tail = txt.split(".", 1)
        frac = ""
        tz = ""
        for idx, ch in enumerate(tail):
            if not ch.isdigit():
                frac = tail[:idx]
                tz = tail[idx:]
                break
        else:
            frac = tail
        txt = f"{head}.{frac[:6]}{tz}"
    if txt.endswith("Z"):
        txt = txt[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(txt).timestamp()
    except ValueError:
        return 0.0


def _read_tail_lines(path: Path, max_bytes: int = 32768) -> list[str]:
    try:
        size = path.stat().st_size
        with path.open("rb") as fh:
            if size > max_bytes:
                fh.seek(size - max_bytes)
            chunk = fh.read()
        text = chunk.decode("utf-8", errors="ignore")
        lines = text.splitlines()
        if size > max_bytes and len(lines) > 1:
            lines = lines[1:]
        return lines
    except OSError:
        return []


def _infer_codex_rollout_status(rollout_path: Path, now: float) -> tuple[HarnessStatus, str]:
    if not rollout_path or not rollout_path.exists():
        return HarnessStatus.IDLE, ""
    try:
        mtime = rollout_path.stat().st_mtime
    except OSError:
        return HarnessStatus.IDLE, ""

    # Skip reading old rollouts that haven't moved in over 24 hours
    if (now - mtime) > 86400:
        return HarnessStatus.IDLE, ""

    lines = _read_tail_lines(rollout_path, max_bytes=40000)
    last_significant: str | None = None
    last_detail = ""
    waiting_types = {
        "request_user_input",
        "exec_approval_request",
        "apply_patch_approval_request",
        "approval_request",
        "elicitation_request",
    }
    done_types = {"task_complete", "turn_aborted", "turn_complete"}
    active_event_types = {
        "task_started",
        "agent_reasoning",
        "agent_message",
        "exec_command_begin",
        "mcp_tool_call_begin",
        "web_search_begin",
    }
    active_response_types = {
        "function_call",
        "function_call_output",
        "custom_tool_call",
        "custom_tool_call_output",
        "reasoning",
        "message",
    }

    for ln in reversed(lines):
        if not ln.strip():
            continue
        try:
            obj = json.loads(ln)
        except json.JSONDecodeError:
            continue
        ev_type = obj.get("type")
        payload = obj.get("payload") if isinstance(obj.get("payload"), dict) else {}
        ptype = payload.get("type")

        if ptype in waiting_types or ev_type in waiting_types:
            last_significant = "waiting"
            last_detail = "等待审批或输入"
            break
        if ptype in done_types or ev_type in done_types:
            last_significant = "idle"
            break
        if ev_type == "event_msg" and ptype in active_event_types:
            last_significant = "working"
            if ptype == "exec_command_begin":
                last_detail = "执行命令中"
            elif ptype == "mcp_tool_call_begin":
                last_detail = "调用工具中"
            elif ptype == "agent_reasoning":
                last_detail = "思考中"
            else:
                last_detail = "运行中"
            break
        if ev_type == "response_item" and ptype in active_response_types:
            # Skip pure user-role messages; an open turn has task_started/assistant/tool items
            if ptype == "message" and payload.get("role") == "user":
                continue
            last_significant = "working"
            if ptype in ("function_call", "custom_tool_call"):
                last_detail = "调用工具中"
            elif ptype == "reasoning":
                last_detail = "思考中"
            else:
                last_detail = "运行中"
            break

    if last_significant == "waiting":
        return HarnessStatus.WAITING, last_detail
    if last_significant == "working":
        return HarnessStatus.WORKING, last_detail
    return HarnessStatus.IDLE, ""


def probe_codex(limit: int = 15) -> HarnessSnapshot:
    now = time.time()
    online = _process_running(["/chatgpt/resources/codex", "/chatgpt/ChatGPT", "codex app-server"])
    db_path = Path.home() / ".codex" / "state_5.sqlite"
    sessions: list[SessionInfo] = []
    err = ""

    if db_path.exists():
        con = None
        try:
            con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=0.8)
            rows = con.execute(
                """
                SELECT id, title, name, preview, cwd, updated_at, rollout_path, model
                FROM threads
                WHERE archived = 0
                ORDER BY updated_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            for row in rows:
                tid, title, name, preview, cwd, updated_at, rollout_path, model = row
                display = _clean_title(name or title or preview or "", fallback=f"Thread {str(tid)[:8]}")
                rp = Path(rollout_path) if rollout_path else None
                st = HarnessStatus.IDLE
                detail = model or ""
                if online and rp:
                    inferred, inf_detail = _infer_codex_rollout_status(rp, now)
                    st = inferred
                    if inf_detail:
                        detail = inf_detail
                ts = _parse_iso_ts(updated_at)
                if rp and rp.exists():
                    try:
                        ts = max(ts, rp.stat().st_mtime)
                    except OSError:
                        pass
                sessions.append(
                    SessionInfo(
                        session_id=str(tid),
                        title=display,
                        status=st,
                        workspace=_short_workspace(cwd or ""),
                        updated_at=ts,
                        detail=detail,
                    )
                )
        except Exception as exc:
            err = str(exc)
        finally:
            if con is not None:
                try:
                    con.close()
                except Exception:
                    pass

    waiting_count = sum(1 for s in sessions if s.status == HarnessStatus.WAITING)
    active_count = sum(1 for s in sessions if s.status == HarnessStatus.WORKING)

    if not online:
        overall = HarnessStatus.OFFLINE
    elif waiting_count > 0:
        overall = HarnessStatus.WAITING
    elif active_count > 0:
        overall = HarnessStatus.WORKING
    else:
        overall = HarnessStatus.IDLE

    return HarnessSnapshot(
        key="codex",
        name="Codex Desktop",
        short_label="C",
        accent="#4FD1C5",
        online=online,
        status=overall,
        active_count=active_count,
        waiting_count=waiting_count,
        sessions=sessions,
        source_hint="state_5.sqlite + rollout",
        error=err,
        polled_at=now,
    )


def _check_agy_waiting(conversation_id: str) -> tuple[bool, str]:
    """Inspect latest compact transcript line for pending ask_question / user wait."""
    log_path = (
        Path.home()
        / ".gemini"
        / "antigravity"
        / "brain"
        / conversation_id
        / ".system_generated"
        / "logs"
        / "transcript.jsonl"
    )
    if not log_path.exists():
        return False, ""
    lines = _read_tail_lines(log_path, max_bytes=16384)
    for ln in reversed(lines):
        if not ln.strip():
            continue
        try:
            obj = json.loads(ln)
        except json.JSONDecodeError:
            continue
        status = str(obj.get("status") or "").upper()
        if "WAITING" in status or "APPROVAL" in status:
            return True, "等待确认"
        ev_type = str(obj.get("type") or "")
        if ev_type == "USER_INPUT" or status == "DONE":
            return False, ""
        tool_calls = obj.get("tool_calls")
        if isinstance(tool_calls, list):
            for tc in tool_calls:
                name = str(tc.get("name") or "")
                if name == "ask_question":
                    return True, "等待你回答问题"
        break
    return False, ""


def probe_antigravity(limit: int = 20) -> HarnessSnapshot:
    now = time.time()
    online = _process_running(["override_ide_name antigravity", "/antigravity"])
    db_path = Path.home() / ".gemini" / "antigravity" / "conversation_summaries.db"
    sessions: list[SessionInfo] = []
    err = ""

    if db_path.exists():
        con = None
        try:
            con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=0.8)
            rows = con.execute(
                """
                SELECT conversation_id, title, preview, status, not_fully_idle,
                       last_modified_time, workspace_uris
                FROM conversation_summaries
                WHERE (parent_conversation_id IS NULL OR parent_conversation_id = '')
                  AND (killed IS NULL OR killed = 0)
                ORDER BY last_modified_time DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            for row in rows:
                cid, title, preview, raw_status, not_fully_idle, mtime_str, ws_uris = row
                raw_upper = str(raw_status or "").upper()
                detail = ""
                if not online:
                    st = HarnessStatus.IDLE
                elif "WAITING" in raw_upper or "APPROVAL" in raw_upper:
                    st = HarnessStatus.WAITING
                    detail = "等待审批"
                elif "RUNNING" in raw_upper or bool(not_fully_idle):
                    is_wait, wait_detail = _check_agy_waiting(str(cid))
                    if is_wait:
                        st = HarnessStatus.WAITING
                        detail = wait_detail
                    else:
                        st = HarnessStatus.WORKING
                        detail = "运行中"
                else:
                    st = HarnessStatus.IDLE

                ws_name = ""
                if ws_uris:
                    try:
                        parsed = json.loads(ws_uris) if isinstance(ws_uris, str) and ws_uris.startswith("[") else [ws_uris]
                        if parsed:
                            ws_name = _short_workspace(str(parsed[0]))
                    except Exception:
                        ws_name = _short_workspace(str(ws_uris))

                sessions.append(
                    SessionInfo(
                        session_id=str(cid),
                        title=_clean_title(title or preview or "", fallback=f"Chat {str(cid)[:8]}"),
                        status=st,
                        workspace=ws_name,
                        updated_at=_parse_iso_ts(mtime_str),
                        detail=detail,
                    )
                )
        except Exception as exc:
            err = str(exc)
        finally:
            if con is not None:
                try:
                    con.close()
                except Exception:
                    pass

    waiting_count = sum(1 for s in sessions if s.status == HarnessStatus.WAITING)
    active_count = sum(1 for s in sessions if s.status == HarnessStatus.WORKING)

    if not online:
        overall = HarnessStatus.OFFLINE
    elif waiting_count > 0:
        overall = HarnessStatus.WAITING
    elif active_count > 0:
        overall = HarnessStatus.WORKING
    else:
        overall = HarnessStatus.IDLE

    return HarnessSnapshot(
        key="antigravity",
        name="Antigravity",
        short_label="A",
        accent="#7AA2F7",
        online=online,
        status=overall,
        active_count=active_count,
        waiting_count=waiting_count,
        sessions=sessions,
        source_hint="conversation_summaries.db",
        error=err,
        polled_at=now,
    )


def probe_dsh(limit: int = 20) -> HarnessSnapshot:
    now = time.time()
    online = _process_running(["@deepseek-ai/dsh", ".bin/dsh web", "dsh web"])
    proj_dir = Path.home() / ".dsh" / "storages" / "session_projcache" / "sessions"
    auto_resume_path = Path.home() / ".dsh" / "storages" / "session_auto_resume.json"
    sessions: list[SessionInfo] = []
    err = ""

    running_map: dict[str, dict] = {}
    if auto_resume_path.exists():
        try:
            ar = json.loads(auto_resume_path.read_text(encoding="utf-8"))
            running_map = (ar.get("tables") or {}).get("running") or {}
        except Exception:
            running_map = {}

    if proj_dir.exists():
        try:
            candidates = sorted(
                (p for p in proj_dir.iterdir() if p.suffix == ".json"),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )[:limit]
            for fp in candidates:
                sid = fp.stem
                try:
                    raw = json.loads(fp.read_text(encoding="utf-8"))
                except Exception:
                    continue
                rec = raw.get("record") or {}
                ident = rec.get("identity") or {}
                rows = rec.get("rows") or {}

                title_val = (rows.get("title") or {}).get("val")
                if not title_val:
                    title_val = ((rows.get("titleSnapshot") or {}).get("val") or {}).get("title")
                if not title_val and sid in running_map:
                    title_val = running_map[sid].get("title")

                cwd = (rows.get("workingDirectory") or {}).get("val") or ident.get("cwd") or ""
                tb = (rows.get("turnBoundary") or {}).get("val") or {}
                stats = (rows.get("sessionStats") or {}).get("val") or {}
                uq = ((rows.get("userQuestions") or {}).get("val") or {}).get("questions") or {}
                ac = (rows.get("actionCards") or {}).get("val") or {}
                ar_turn = (rows.get("sessionAutoResumeTurn") or {}).get("val") or {}
                time_ctx = (rows.get("timeContext") or {}).get("val") or {}

                mtime = fp.stat().st_mtime
                last_ts = max(mtime, _parse_iso_ts(time_ctx.get("lastMessageTime")))

                age = max(0.0, now - mtime)
                active_questions = uq.get("active") or []
                pending_cards = ac.get("pendingStatus") or {}
                open_turn = tb.get("openTurnStartSeq") is not None
                open_step = stats.get("openStep") is not None
                pending_calls = bool(stats.get("pendingCalls"))
                not_ended = ar_turn.get("latestTurn") not in (None, "ended", "idle")
                in_auto_resume = sid in running_map
                within_active_window = age < 86400  # match DSH sidebar active sessions up to 24h

                detail = ""
                if not online:
                    st = HarnessStatus.IDLE
                elif (active_questions or pending_cards) and within_active_window:
                    st = HarnessStatus.WAITING
                    detail = "等待提问/卡片确认"
                elif within_active_window and (open_turn or open_step or pending_calls or not_ended or in_auto_resume):
                    st = HarnessStatus.WORKING
                    if pending_calls and not open_step:
                        detail = "等待工具完成"
                    else:
                        detail = "运行中"
                else:
                    st = HarnessStatus.IDLE
                    model_info = ((rows.get("modelSelection") or {}).get("val") or {}).get("lastUsed") or {}
                    detail = model_info.get("model") or ""

                sessions.append(
                    SessionInfo(
                        session_id=sid,
                        title=_clean_title(str(title_val or ""), fallback=f"DSH {sid[:12]}"),
                        status=st,
                        workspace=_short_workspace(str(cwd)),
                        updated_at=last_ts,
                        detail=detail,
                    )
                )
        except Exception as exc:
            err = str(exc)

    waiting_count = sum(1 for s in sessions if s.status == HarnessStatus.WAITING)
    active_count = sum(1 for s in sessions if s.status == HarnessStatus.WORKING)

    if not online:
        overall = HarnessStatus.OFFLINE
    elif waiting_count > 0:
        overall = HarnessStatus.WAITING
    elif active_count > 0:
        overall = HarnessStatus.WORKING
    else:
        overall = HarnessStatus.IDLE

    return HarnessSnapshot(
        key="dsh",
        name="DSH Web",
        short_label="D",
        accent="#F6AD55",
        online=online,
        status=overall,
        active_count=active_count,
        waiting_count=waiting_count,
        sessions=sessions,
        source_hint="session_projcache",
        error=err,
        polled_at=now,
    )


def probe_all() -> list[HarnessSnapshot]:
    return [probe_codex(), probe_antigravity(), probe_dsh()]
