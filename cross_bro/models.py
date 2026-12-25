"""Data models and transition tracking for CrossBro."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import time
from typing import Optional


class HarnessStatus(str, Enum):
    OFFLINE = "offline"
    IDLE = "idle"
    WORKING = "working"
    WAITING = "waiting"
    DONE = "done"


class PetMood(str, Enum):
    OFFLINE = "offline"
    SLEEP = "sleep"
    IDLE = "idle"
    WORKING = "working"
    WAITING = "waiting"
    DONE = "done"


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
    key: str  # "codex" | "antigravity" | "dsh"
    name: str
    short_label: str  # "C" | "A" | "D"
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
        for s in self.sessions:
            if s.status == HarnessStatus.WAITING:
                return s
        for s in self.sessions:
            if s.status == HarnessStatus.WORKING:
                return s
        return self.sessions[0] if self.sessions else None


@dataclass
class AlertEvent:
    harness_key: str
    harness_name: str
    kind: str  # "done" | "waiting" | "info"
    headline: str
    detail: str
    created_at: float = field(default_factory=time.time)
    sticky: bool = False
    unread: bool = True


class TransitionTracker:
    """Detects meaningful state transitions across polls to emit pet alerts."""

    def __init__(self, done_highlight_seconds: float = 20.0) -> None:
        self._prev_status: dict[str, HarnessStatus] = {}
        self._prev_session_status: dict[tuple[str, str], HarnessStatus] = {}
        self._done_until: dict[str, float] = {}
        self._done_highlight_seconds = done_highlight_seconds
        self._initialized = False

    def reset(self) -> None:
        self._prev_status.clear()
        self._prev_session_status.clear()
        self._done_until.clear()
        self._initialized = False

    def ingest(self, snapshots: list[HarnessSnapshot], now: Optional[float] = None) -> tuple[list[HarnessSnapshot], list[AlertEvent]]:
        now = time.time() if now is None else now
        alerts: list[AlertEvent] = []

        if not self._initialized:
            for snap in snapshots:
                self._prev_status[snap.key] = snap.status
                for sess in snap.sessions:
                    self._prev_session_status[(snap.key, sess.session_id)] = sess.status
                if snap.status == HarnessStatus.WAITING:
                    primary = snap.primary_session
                    alerts.append(
                        AlertEvent(
                            harness_key=snap.key,
                            harness_name=snap.name,
                            kind="waiting",
                            headline=f"{snap.name} 等你确认",
                            detail=(primary.title if primary else "有会话等待输入"),
                            created_at=now,
                            sticky=True,
                        )
                    )
            self._initialized = True
            return snapshots, alerts

        for snap in snapshots:
            prev_overall = self._prev_status.get(snap.key, HarnessStatus.OFFLINE)

            # Check per-session transitions first for crisp titles
            finished_sessions: list[SessionInfo] = []
            new_waiting_sessions: list[SessionInfo] = []
            for sess in snap.sessions:
                pkey = (snap.key, sess.session_id)
                prev_s = self._prev_session_status.get(pkey)
                if prev_s == HarnessStatus.WORKING and sess.status == HarnessStatus.IDLE:
                    finished_sessions.append(sess)
                elif prev_s != HarnessStatus.WAITING and sess.status == HarnessStatus.WAITING:
                    new_waiting_sessions.append(sess)
                self._prev_session_status[pkey] = sess.status

            if new_waiting_sessions:
                s = new_waiting_sessions[0]
                alerts.append(
                    AlertEvent(
                        harness_key=snap.key,
                        harness_name=snap.name,
                        kind="waiting",
                        headline=f"{snap.name} 需要确认",
                        detail=s.title or "请切回去查看",
                        created_at=now,
                        sticky=True,
                    )
                )
            elif prev_overall != HarnessStatus.WAITING and snap.status == HarnessStatus.WAITING:
                primary = snap.primary_session
                alerts.append(
                    AlertEvent(
                        harness_key=snap.key,
                        harness_name=snap.name,
                        kind="waiting",
                        headline=f"{snap.name} 需要确认",
                        detail=(primary.title if primary else "请切回去查看"),
                        created_at=now,
                        sticky=True,
                    )
                )

            if finished_sessions:
                s = finished_sessions[0]
                self._done_until[snap.key] = now + self._done_highlight_seconds
                alerts.append(
                    AlertEvent(
                        harness_key=snap.key,
                        harness_name=snap.name,
                        kind="done",
                        headline=f"{snap.name} 完成啦",
                        detail=s.title or "刚刚结束一轮任务",
                        created_at=now,
                        sticky=False,
                    )
                )
            elif prev_overall == HarnessStatus.WORKING and snap.status == HarnessStatus.IDLE:
                primary = snap.primary_session
                self._done_until[snap.key] = now + self._done_highlight_seconds
                alerts.append(
                    AlertEvent(
                        harness_key=snap.key,
                        harness_name=snap.name,
                        kind="done",
                        headline=f"{snap.name} 完成啦",
                        detail=(primary.title if primary else "刚刚结束一轮任务"),
                        created_at=now,
                        sticky=False,
                    )
                )

            self._prev_status[snap.key] = snap.status

            # Surface recent completion highlight while still idle
            if snap.status == HarnessStatus.IDLE and now < self._done_until.get(snap.key, 0.0):
                snap.status = HarnessStatus.DONE

        return snapshots, alerts


def compute_pet_mood(snapshots: list[HarnessSnapshot], idle_seconds: float) -> PetMood:
    statuses = [s.status for s in snapshots]
    if HarnessStatus.WAITING in statuses:
        return PetMood.WAITING
    if HarnessStatus.DONE in statuses:
        return PetMood.DONE
    if HarnessStatus.WORKING in statuses:
        return PetMood.WORKING
    if all(st == HarnessStatus.OFFLINE for st in statuses):
        return PetMood.OFFLINE
    if idle_seconds >= 90.0:
        return PetMood.SLEEP
    return PetMood.IDLE


def format_relative_time(ts: float, now: Optional[float] = None) -> str:
    if not ts or ts <= 0:
        return "—"
    now = time.time() if now is None else now
    diff = max(0.0, now - ts)
    if diff < 45:
        return "刚刚"
    if diff < 3600:
        return f"{int(diff // 60)}m 前"
    if diff < 86400:
        return f"{int(diff // 3600)}h 前"
    return f"{int(diff // 86400)}d 前"
