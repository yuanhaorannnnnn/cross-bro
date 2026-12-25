"""Daily task completion counter & long-task milestone tracking for CrossBro."""
from __future__ import annotations

from datetime import date
import json
from pathlib import Path

STATS_PATH = Path.home() / ".config" / "cross-bro" / "stats.json"
LONG_TASK_THRESHOLD_SECONDS = 300.0


def load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except Exception:
        return {}


def save_json(path: Path, data: dict) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(path)
    except OSError:
        pass


class DailyStats:
    """Persists today's completed turns per harness and detects long-task milestones."""

    def __init__(self, path: Path = STATS_PATH) -> None:
        self._path, self._data = path, load_json(path)

    def _bucket(self) -> dict:
        days = self._data.setdefault("days", {})
        for k in sorted(days)[:-14]:
            days.pop(k, None)
        return days.setdefault(date.today().isoformat(), {"total": 0, "by_harness": {}, "long_tasks": 0, "longest_sec": 0})

    def record_completion(self, harness_key: str, duration_sec: float = 0.0) -> tuple[int, bool]:
        b = self._bucket()
        b["total"] = int(b.get("total", 0)) + 1
        by_h = b.setdefault("by_harness", {})
        by_h[harness_key] = int(by_h.get(harness_key, 0)) + 1
        dur = max(0.0, float(duration_sec))
        is_long = dur >= LONG_TASK_THRESHOLD_SECONDS
        if is_long:
            b["long_tasks"] = int(b.get("long_tasks", 0)) + 1
        b["longest_sec"] = max(int(b.get("longest_sec", 0)), int(dur))
        save_json(self._path, self._data)
        return b["total"], is_long

    today_total = property(lambda self: int(self._bucket().get("total", 0)))
    today_long_tasks = property(lambda self: int(self._bucket().get("long_tasks", 0)))

    def tooltip_summary(self) -> str:
        b = self._bucket()
        names = {"codex": "Codex", "antigravity": "Anti", "dsh": "DSH"}
        lines = [f"今日已完成 {int(b.get('total', 0))} 轮"]
        if b.get("by_harness"):
            lines.append(" · ".join(f"{names.get(k, k)} {v}" for k, v in b["by_harness"].items()))
        if int(b.get("long_tasks", 0)) > 0:
            lines.append(f"长程任务 {b['long_tasks']} 次（最长 {format_duration(b.get('longest_sec', 0))}）")
        return "\n".join(lines)


def format_duration(seconds: float) -> str:
    sec = max(0, int(seconds))
    if sec < 60:
        return f"{sec}s"
    m, r = divmod(sec, 60)
    if m < 60:
        return f"{m}m" if r < 10 else f"{m}m{r}s"
    h, m = divmod(m, 60)
    return f"{h}h{m}m"
