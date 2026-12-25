"""Daily task completion counter & long-task milestone tracking for CrossBro."""
from __future__ import annotations

from datetime import date
import json
from pathlib import Path
import time
from typing import Optional

STATS_PATH = Path.home() / ".config" / "cross-bro" / "stats.json"
LONG_TASK_THRESHOLD_SECONDS = 300.0  # 5+ minutes = long-running task milestone


class DailyStats:
    """Persists today's completed turns per harness and detects long-task milestones."""

    def __init__(self, path: Path = STATS_PATH) -> None:
        self._path = path
        self._data = self._load()

    def _today_key(self) -> str:
        return date.today().isoformat()

    def _load(self) -> dict:
        if not self._path.exists():
            return {}
        try:
            return json.loads(self._path.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _save(self) -> None:
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._data, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(self._path)
        except OSError:
            pass

    def _today_bucket(self) -> dict:
        key = self._today_key()
        days = self._data.setdefault("days", {})
        # Keep last 14 days only
        if len(days) > 14:
            for old_key in sorted(days.keys())[:-14]:
                days.pop(old_key, None)
        bucket = days.setdefault(key, {"total": 0, "by_harness": {}, "long_tasks": 0, "longest_sec": 0})
        return bucket

    def record_completion(self, harness_key: str, duration_sec: float = 0.0) -> tuple[int, bool]:
        """Record a completed turn. Returns (today_total, is_long_task_milestone)."""
        bucket = self._today_bucket()
        bucket["total"] = int(bucket.get("total", 0)) + 1
        by_h = bucket.setdefault("by_harness", {})
        by_h[harness_key] = int(by_h.get(harness_key, 0)) + 1

        dur = max(0.0, float(duration_sec))
        is_long = dur >= LONG_TASK_THRESHOLD_SECONDS
        if is_long:
            bucket["long_tasks"] = int(bucket.get("long_tasks", 0)) + 1
        if dur > float(bucket.get("longest_sec", 0)):
            bucket["longest_sec"] = int(dur)
        self._save()
        return bucket["total"], is_long

    @property
    def today_total(self) -> int:
        return int(self._today_bucket().get("total", 0))

    @property
    def today_long_tasks(self) -> int:
        return int(self._today_bucket().get("long_tasks", 0))

    def tooltip_summary(self) -> str:
        b = self._today_bucket()
        total = int(b.get("total", 0))
        by_h = b.get("by_harness") or {}
        long_cnt = int(b.get("long_tasks", 0))
        longest = int(b.get("longest_sec", 0))
        parts = [f"今日已完成 {total} 轮"]
        if by_h:
            names = {"codex": "Codex", "antigravity": "Anti", "dsh": "DSH"}
            detail = " · ".join(f"{names.get(k, k)} {v}" for k, v in by_h.items())
            parts.append(detail)
        if long_cnt > 0:
            parts.append(f"长程任务 {long_cnt} 次（最长 {format_duration(longest)}）")
        return "\n".join(parts)


def format_duration(seconds: float) -> str:
    sec = max(0, int(seconds))
    if sec < 60:
        return f"{sec}s"
    mins, rem = divmod(sec, 60)
    if mins < 60:
        return f"{mins}m" if rem < 10 else f"{mins}m{rem}s"
    hrs, mins = divmod(mins, 60)
    return f"{hrs}h{mins}m"
