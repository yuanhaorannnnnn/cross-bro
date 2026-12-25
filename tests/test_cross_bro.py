"""Unit tests for CrossBro state transitions, sprite integrity, and window parser."""
from __future__ import annotations

import os
import unittest

from cross_bro.models import (
    HarnessSnapshot,
    HarnessStatus,
    PetMood,
    SessionInfo,
    TransitionTracker,
    compute_pet_mood,
)
from cross_bro.sprites import PETS
from cross_bro.window_focus import _parse_wmctrl_lx


class TestCrossBro(unittest.TestCase):
    def test_transition_tracker_emits_done_and_waiting(self) -> None:
        tr = TransitionTracker(done_highlight_seconds=20.0)
        t0 = 1000.0
        s1 = [
            HarnessSnapshot(
                "codex", "Codex Desktop", "C", "#4FD1C5", True, HarnessStatus.WORKING, 1, 0,
                [SessionInfo("t1", "Build feature", HarnessStatus.WORKING, "repo", t0)],
            )
        ]
        _, alerts1 = tr.ingest(s1, now=t0)
        self.assertEqual(alerts1, [])

        s2 = [
            HarnessSnapshot(
                "codex", "Codex Desktop", "C", "#4FD1C5", True, HarnessStatus.IDLE, 0, 0,
                [SessionInfo("t1", "Build feature", HarnessStatus.IDLE, "repo", t0 + 3)],
            )
        ]
        out2, alerts2 = tr.ingest(s2, now=t0 + 3)
        self.assertEqual(len(alerts2), 1)
        self.assertEqual(alerts2[0].kind, "done")
        self.assertEqual(out2[0].status, HarnessStatus.DONE)

        s3 = [
            HarnessSnapshot(
                "codex", "Codex Desktop", "C", "#4FD1C5", True, HarnessStatus.WAITING, 0, 1,
                [SessionInfo("t1", "Build feature", HarnessStatus.WAITING, "repo", t0 + 6)],
            )
        ]
        _, alerts3 = tr.ingest(s3, now=t0 + 6)
        self.assertEqual(len(alerts3), 1)
        self.assertEqual(alerts3[0].kind, "waiting")
        self.assertTrue(alerts3[0].sticky)

    def test_pet_mood_priority(self) -> None:
        base = lambda key, st: HarnessSnapshot(key, key, key[0].upper(), "#fff", st != HarnessStatus.OFFLINE, st)
        self.assertEqual(compute_pet_mood([base("c", HarnessStatus.WORKING), base("d", HarnessStatus.WAITING)], 0), PetMood.WAITING)
        self.assertEqual(compute_pet_mood([base("c", HarnessStatus.DONE), base("a", HarnessStatus.WORKING)], 0), PetMood.DONE)
        self.assertEqual(compute_pet_mood([base("c", HarnessStatus.IDLE), base("a", HarnessStatus.WORKING)], 0), PetMood.WORKING)
        self.assertEqual(compute_pet_mood([base("c", HarnessStatus.IDLE)], 120), PetMood.SLEEP)
        self.assertEqual(compute_pet_mood([base("c", HarnessStatus.OFFLINE)], 0), PetMood.OFFLINE)

    def test_sprites_have_valid_palette_keys(self) -> None:
        for pet_key, spec in PETS.items():
            for mood, frames in spec.frames.items():
                self.assertTrue(frames, f"{pet_key}.{mood} has no frames")
                for grid in frames:
                    self.assertEqual(len(grid), 18, f"{pet_key}.{mood} row count != 18")
                    for row in grid:
                        for ch in row:
                            if ch not in (".", " "):
                                self.assertIn(ch, spec.palette, f"missing palette key {ch!r} in {pet_key}.{mood}")

    def test_parse_wmctrl_handles_spaces_in_wm_class(self) -> None:
        host = os.uname().nodename
        sample = (
            f"0x0400008b  0 chatgpt (/home/user/.config/Codex).Chatgpt  {host} ChatGPT\n"
            f"0x03000004  0 antigravity.antigravity  {host} My Project\n"
            f"0x05600004  0 google-chrome.Google-chrome  {host} Session — DeepSeek Harness - Google Chrome\n"
        )
        parsed = _parse_wmctrl_lx(sample)
        self.assertEqual(len(parsed), 3)
        self.assertEqual(parsed[0][0], "0x0400008b")
        self.assertIn("Codex", parsed[0][1])
        self.assertEqual(parsed[0][2], "ChatGPT")
        self.assertEqual(parsed[2][2], "Session — DeepSeek Harness - Google Chrome")

    def test_drawer_keyboard_selection_and_priority(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PyQt5.QtWidgets import QApplication
        from cross_bro.ui import StatusDrawer

        _app = QApplication.instance() or QApplication(["cross-bro-test"])
        drawer = StatusDrawer(initial_pet="corgi")
        drawer.update_snapshots([
            HarnessSnapshot("codex", "Codex Desktop", "C", "#4FD1C5", True, HarnessStatus.IDLE),
            HarnessSnapshot("antigravity", "Antigravity", "A", "#7AA2F7", True, HarnessStatus.WORKING, 1, 0),
            HarnessSnapshot("dsh", "DSH Web", "D", "#F6AD55", True, HarnessStatus.WAITING, 0, 1),
        ])
        drawer.select_default_harness()
        # Waiting (dsh) should be selected by default
        self.assertEqual(drawer.selected_harness_key, "dsh")
        drawer.move_selection(1)
        self.assertEqual(drawer.selected_harness_key, "codex")
        drawer.move_selection(-1)
        self.assertEqual(drawer.selected_harness_key, "dsh")
        drawer.close()


if __name__ == "__main__":
    unittest.main()
