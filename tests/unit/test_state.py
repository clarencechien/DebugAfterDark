"""python3 -m unittest discover -s tests/unit"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import state as S  # noqa: E402


class StateTest(unittest.TestCase):
    def setUp(self):
        self.st = {"schema": 1, "items": {}}

    def test_new_item_needs_stage_and_why(self):
        with self.assertRaises(S.StateError):
            S.apply(self.st, "ep72-video", why="x")
        with self.assertRaises(S.StateError):
            S.apply(self.st, "ep72-video", stage="排隊", why="")

    def test_required_fields(self):
        with self.assertRaises(S.StateError):
            S.apply(self.st, "ep72-video", stage="已上傳", why="up")
        self.assertEqual(self.st["items"], {})   # 驗不過不留半套
        S.apply(self.st, "ep72-video", stage="已上傳", sets=[("youtube.id", "aaa")], why="up")
        self.assertEqual(self.st["items"]["ep72-video"]["youtube"]["id"], "aaa")

    def test_replaced_is_recorded(self):
        S.apply(self.st, "ep72-video", stage="已上傳", sets=[("youtube.id", "aaa")], why="up")
        S.apply(self.st, "ep72-video", sets=[("youtube.id", "bbb")], why="節奏 B 重傳", today="2026-12-07")
        it = self.st["items"]["ep72-video"]
        self.assertEqual(it["youtube"]["id"], "bbb")
        self.assertEqual(it["replaced"], [{"field": "youtube.id", "old": "aaa", "at": "2026-12-07", "why": "節奏 B 重傳"}])

    def test_unknown_stage(self):
        with self.assertRaises(S.StateError):
            S.apply(self.st, "Q83", stage="已上傳", why="x")

    def test_wait_for_clarence_needs_where_and_say(self):
        S.apply(self.st, "ep73", stage="等試聽", why="x")
        with self.assertRaises(S.StateError):
            S.apply(self.st, "ep73", wait={"who": "clarence", "what": "試聽"}, why="x")
        S.apply(self.st, "ep73", wait={"who": "clarence", "what": "試聽", "where": "EP73 thread", "say": "EP73 可以"}, why="x")
        S.apply(self.st, "ep73", stage="等合併", clear_wait=True, why="Clarence 說可以")
        self.assertNotIn("waitingOn", self.st["items"]["ep73"])

    def test_null_deletes_and_kinds(self):
        S.apply(self.st, "ep45-short", stage="製作中", sets=[("note", "x")], why="x")
        S.apply(self.st, "ep45-short", sets=[("note", None)], why="x")
        self.assertNotIn("note", self.st["items"]["ep45-short"])
        self.assertEqual(S.kind_of("Q100"), "report")
        self.assertEqual(S.kind_of("ep07"), "episode")


if __name__ == "__main__":
    unittest.main()
