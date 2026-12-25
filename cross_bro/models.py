"""Data models and transition tracking for CrossBro."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import time
from typing import Optional


class HarnessStatus(str, Enum):
    OFFLINE, IDLE, WORKING, WAITING, DONE = "offline", "idle", "working", "waiting", "done"


class PetMood(str, Enum):
    OFFLINE, SLEEP, IDLE, WORKING, WAITING, DONE, PAT = "offline", "sleep", "idle", "working", "waiting", "done", "pat"


@dataclass
class SessionInfo:
    session_id: str
    title: str
    status: HarnessStatus
    workspace: str = ""
    updated_at: float = 0.0
    detail: str = ""


@dataclass
class HarnessSnapshot:
    key: str
    name: str
    short_label: str
    accent: str
    online: bool
    status: HarnessStatus
    active_count: int = 0
    waiting_count: int = 0
    sessions: list[SessionInfo] = field(default_factory=list)
    source_hint: str = ""
    error: str = ""
    polled_at: float = field(default_factory=time.time)

    @property
    def primary_session(self) -> Optional[SessionInfo]:
        for t in (HarnessStatus.WAITING, HarnessStatus.WORKING):
            if s := next((x for x in self.sessions if x.status == t), None):
                return s
        return self.sessions[0] if self.sessions else None


@dataclass
class AlertEvent:
    harness_key: str
    harness_name: str
    kind: str
    headline: str
    detail: str
    created_at: float = field(default_factory=time.time)
    sticky: bool = False
    unread: bool = True
    session_id: str = ""
    duration_sec: float = 0.0
    milestone: bool = False


class TransitionTracker:
    """Detects meaningful state transitions and session durations across polls."""

    def __init__(self, done_highlight_seconds: float = 20.0) -> None:
        self._prev: dict[str, HarnessStatus] = {}
        self._prev_s: dict[tuple[str, str], HarnessStatus] = {}
        self._since: dict[tuple[str, str], float] = {}
        self._h_since: dict[str, float] = {}
        self._done_until: dict[str, float] = {}
        self._ttl = done_highlight_seconds
        self._init = False

    def reset(self) -> None:
        for d in (self._prev, self._prev_s, self._since, self._h_since, self._done_until):
            d.clear()
        self._init = False

    def ingest(self, snapshots: list[HarnessSnapshot], now: Optional[float] = None) -> tuple[list[HarnessSnapshot], list[AlertEvent]]:
        now = time.time() if now is None else now
        alerts: list[AlertEvent] = []
        first = not self._init
        self._init = True

        for snap in snapshots:
            prev_all = self._prev.get(snap.key, HarnessStatus.OFFLINE)
            if snap.status == HarnessStatus.WORKING and snap.key not in self._h_since:
                self._h_since[snap.key] = now

            done_s, wait_s = [], []
            for s in snap.sessions:
                pk = (snap.key, s.session_id)
                ps = self._prev_s.get(pk)
                if s.status == HarnessStatus.WORKING and pk not in self._since:
                    self._since[pk] = now
                if not first:
                    if ps == HarnessStatus.WORKING and s.status == HarnessStatus.IDLE:
                        done_s.append((s, max(0.0, now - self._since.pop(pk, now))))
                    elif ps != HarnessStatus.WAITING and s.status == HarnessStatus.WAITING:
                        wait_s.append(s)
                if s.status != HarnessStatus.WORKING:
                    self._since.pop(pk, None)
                self._prev_s[pk] = s.status

            p = snap.primary_session
            if (first and snap.status == HarnessStatus.WAITING) or (not first and (wait_s or (prev_all != HarnessStatus.WAITING and snap.status == HarnessStatus.WAITING))):
                s = wait_s[0] if wait_s else p
                alerts.append(AlertEvent(snap.key, snap.name, "waiting", f"{snap.name} {'等你确认' if first else '需要确认'}", (s.title if s else "") or "请切回去查看", now, sticky=True, session_id=s.session_id if s else ""))
            if not first and (done_s or (prev_all == HarnessStatus.WORKING and snap.status == HarnessStatus.IDLE)):
                s, dur = done_s[0] if done_s else (p, max(0.0, now - self._h_since.pop(snap.key, now)))
                self._done_until[snap.key] = now + self._ttl
                alerts.append(AlertEvent(snap.key, snap.name, "done", f"{snap.name} 完成啦", (s.title if s else "") or "刚刚结束一轮任务", now, session_id=s.session_id if s else "", duration_sec=dur))

            if snap.status != HarnessStatus.WORKING:
                self._h_since.pop(snap.key, None)
            self._prev[snap.key] = snap.status
            if snap.status == HarnessStatus.IDLE and now < self._done_until.get(snap.key, 0.0):
                snap.status = HarnessStatus.DONE
        return snapshots, alerts


def compute_pet_mood(snapshots: list[HarnessSnapshot], idle_seconds: float, patting: bool = False) -> PetMood:
    if patting:
        return PetMood.PAT
    sts = {s.status for s in snapshots}
    for st, md in ((HarnessStatus.WAITING, PetMood.WAITING), (HarnessStatus.DONE, PetMood.DONE), (HarnessStatus.WORKING, PetMood.WORKING)):
        if st in sts:
            return md
    return PetMood.OFFLINE if sts <= {HarnessStatus.OFFLINE} else (PetMood.SLEEP if idle_seconds >= 90.0 else PetMood.IDLE)


def format_relative_time(ts: float, now: Optional[float] = None) -> str:
    if not ts or ts <= 0:
        return "—"
    d = max(0.0, (time.time() if now is None else now) - ts)
    return "刚刚" if d < 45 else (f"{int(d // 60)}m 前" if d < 3600 else (f"{int(d // 3600)}h 前" if d < 86400 else f"{int(d // 86400)}d 前"))
