"""Unit tests for CrossBro v0.2 (transitions, 32x32 sprites, sounds, stats, session jump, keyboard nav)."""
from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest

from cross_bro.models import (
    HarnessSnapshot,
    HarnessStatus,
    PetMood,
    SessionInfo,
    TransitionTracker,
    compute_pet_mood,
)
from cross_bro import probes
from cross_bro.sounds import SoundPlayer
from cross_bro.sprites import PETS, get_frame_pixmap
from cross_bro.stats import DailyStats
from cross_bro.window_focus import _parse_wmctrl_lx, build_session_url


class TestCrossBroV2(unittest.TestCase):
    def test_transition_tracker_tracks_duration_and_session_id(self) -> None:
        tr = TransitionTracker(done_highlight_seconds=20.0)
        t0 = 1000.0
        s1 = [
            HarnessSnapshot(
                "codex", "Codex Desktop", "C", "#4FD1C5", True, HarnessStatus.WORKING, 1, 0,
                [SessionInfo("01a28376-6845-7410-b46b-2c0c5a5c47ec", "Long build", HarnessStatus.WORKING, "repo", t0)],
            )
        ]
        _, alerts1 = tr.ingest(s1, now=t0)
        self.assertEqual(alerts1, [])

        s2 = [
            HarnessSnapshot(
                "codex", "Codex Desktop", "C", "#4FD1C5", True, HarnessStatus.IDLE, 0, 0,
                [SessionInfo("01a28376-6845-7410-b46b-2c0c5a5c47ec", "Long build", HarnessStatus.IDLE, "repo", t0 + 420)],
            )
        ]
        out2, alerts2 = tr.ingest(s2, now=t0 + 420)
        self.assertEqual(len(alerts2), 1)
        self.assertEqual(alerts2[0].kind, "done")
        self.assertEqual(alerts2[0].session_id, "01a28376-6845-7410-b46b-2c0c5a5c47ec")
        self.assertGreaterEqual(alerts2[0].duration_sec, 419.0)
        self.assertEqual(out2[0].status, HarnessStatus.DONE)

    def test_pet_mood_priority_and_pat(self) -> None:
        base = lambda key, st: HarnessSnapshot(key, key, key[0].upper(), "#fff", st != HarnessStatus.OFFLINE, st)
        self.assertEqual(compute_pet_mood([base("c", HarnessStatus.IDLE)], 0, patting=True), PetMood.PAT)
        self.assertEqual(compute_pet_mood([base("c", HarnessStatus.WORKING), base("d", HarnessStatus.WAITING)], 0), PetMood.WAITING)
        self.assertEqual(compute_pet_mood([base("c", HarnessStatus.DONE), base("a", HarnessStatus.WORKING)], 0), PetMood.DONE)
        self.assertEqual(compute_pet_mood([base("c", HarnessStatus.IDLE)], 120), PetMood.SLEEP)

    def test_sprites_32x32_render_all_moods(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PyQt5.QtWidgets import QApplication

        _app = QApplication.instance() or QApplication(["cross-bro-test"])
        for pet_key in PETS:
            for mood in PetMood:
                for look in (-1, 0, 1):
                    px = get_frame_pixmap(pet_key, mood, tick=2, scale=3, look_offset=look)
                    self.assertEqual(px.width(), 96)
                    self.assertEqual(px.height(), 96)

    def test_sound_synthesis_creates_valid_wavs(self) -> None:
        player = SoundPlayer(enabled=False)
        for pet in ("corgi", "owl", "pikachu"):
            for kind in ("done", "waiting", "milestone", "pat"):
                wav = player.ensure_wav(pet, kind)
                self.assertTrue(wav.exists())
                self.assertGreater(wav.stat().st_size, 1000)

    def test_daily_stats_and_long_task_milestone(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            stats = DailyStats(path=Path(td) / "stats.json")
            total1, long1 = stats.record_completion("codex", 45.0)
            self.assertEqual(total1, 1)
            self.assertFalse(long1)
            total2, long2 = stats.record_completion("dsh", 620.0)
            self.assertEqual(total2, 2)
            self.assertTrue(long2)
            self.assertEqual(stats.today_long_tasks, 1)

    def test_session_url_builders_and_wmctrl_parser(self) -> None:
        self.assertEqual(
            build_session_url("codex", "01a28376-6845-7410-b46b-2c0c5a5c47ec"),
            "codex://threads/01a28376-6845-7410-b46b-2c0c5a5c47ec",
        )
        dsh_url = build_session_url("dsh", "session-1245df85-da11-4021-ba35-914a7db3e007")
        self.assertIsNotNone(dsh_url)
        self.assertIn("codexSession=session-1245df85-da11-4021-ba35-914a7db3e007", dsh_url or "")

        host = os.uname().nodename
        sample = f"0x0400008b  0 chatgpt (/home/user/.config/Codex).Chatgpt  {host} ChatGPT\n"
        parsed = _parse_wmctrl_lx(sample)
        self.assertEqual(parsed[0][0], "0x0400008b")

    def test_drawer_multi_session_keyboard_navigation(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PyQt5.QtWidgets import QApplication
        from cross_bro.ui import StatusDrawer

        _app = QApplication.instance() or QApplication(["cross-bro-test"])
        drawer = StatusDrawer(initial_pet="corgi")
        drawer.update_snapshots([
            HarnessSnapshot(
                "codex", "Codex Desktop", "C", "#4FD1C5", True, HarnessStatus.IDLE, 0, 0,
                [SessionInfo("c1", "Idle chat", HarnessStatus.IDLE, "repo", 100)],
            ),
            HarnessSnapshot(
                "antigravity", "Antigravity", "A", "#7AA2F7", True, HarnessStatus.WORKING, 1, 0,
                [SessionInfo("a1", "Active chat", HarnessStatus.WORKING, "repo", 200)],
            ),
            HarnessSnapshot(
                "dsh", "DSH Web", "D", "#F6AD55", True, HarnessStatus.WAITING, 1, 1,
                [
                    SessionInfo("d1", "Waiting chat", HarnessStatus.WAITING, "repo", 300),
                    SessionInfo("d2", "Second active chat", HarnessStatus.WORKING, "repo", 250),
                ],
            ),
        ])
        drawer.select_default_session()
        self.assertEqual(drawer.selected_target, ("dsh", "d1"))
        drawer.move_selection(1)
        self.assertEqual(drawer.selected_target, ("dsh", "d2"))
        drawer.move_selection(1)
        self.assertEqual(drawer.selected_target, ("codex", "c1"))
        drawer.close()

    def test_dsh_probe_cache_invalidates_on_file_update(self) -> None:
        import json
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            sf = d / "session-1245df85-da11-4021-ba35-914a7db3e007.json"
            sf.write_text(json.dumps({"record": {"rows": {"title": {"val": "First"}, "turnBoundary": {"val": {"openTurnStartSeq": 1}}}}}), encoding="utf-8")
            old_dir, old_ar = probes.DSH_DIR, probes.DSH_AR
            try:
                probes.DSH_DIR, probes.DSH_AR = d, d / "missing.json"
                probes.reset_probe_cache()
                s1 = probes.probe_dsh(_online=True)
                self.assertEqual((s1.status, s1.sessions[0].title), (HarnessStatus.WORKING, "First"))
                s1_hit = probes.probe_dsh(_online=True)
                self.assertEqual(s1_hit.sessions, s1.sessions)
                sf.write_text(json.dumps({"record": {"rows": {"title": {"val": "Done task"}, "turnBoundary": {"val": {}}}}}), encoding="utf-8")
                os.utime(sf, (sf.stat().st_atime + 2, sf.stat().st_mtime + 2))
                s2 = probes.probe_dsh(_online=True)
                self.assertEqual((s2.status, s2.sessions[0].title), (HarnessStatus.IDLE, "Done task"))
            finally:
                probes.DSH_DIR, probes.DSH_AR = old_dir, old_ar
                probes.reset_probe_cache()

    def test_ctrl_alt_b_toggles_panel_and_hides_pet(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from types import SimpleNamespace
        from PyQt5.QtWidgets import QApplication
        from cross_bro.app import CrossBroController
        from cross_bro.ui import PetWidget, StatusDrawer

        _app = QApplication.instance() or QApplication(["cross-bro-test"])
        drawer = StatusDrawer(initial_pet="corgi")
        pet = PetWidget("corgi", drawer)
        pet._anim_timer.stop()
        ctrl = SimpleNamespace(_drawer=drawer, _pet=pet)
        toggle = lambda: CrossBroController.summon_or_toggle_panel(ctrl)
        try:
            pet.show()
            self.assertTrue(pet.isVisible())
            self.assertFalse(drawer.isVisible())
            # 1) Pet visible, panel closed -> open panel
            toggle()
            self.assertTrue(pet.isVisible() and drawer.isVisible())
            # 2) Panel open -> hide both panel and pet
            toggle()
            self.assertFalse(pet.isVisible() or drawer.isVisible())
            # 3) Both hidden -> summon both pet and panel
            toggle()
            self.assertTrue(pet.isVisible() and drawer.isVisible())
            # 4) Esc closes only panel, keeping pet visible
            drawer.hide()
            self.assertTrue(pet.isVisible())
            self.assertFalse(drawer.isVisible())
        finally:
            drawer.close()
            pet.close()


if __name__ == "__main__":
    unittest.main()
