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

    def test_article(self):
        self.assertEqual(S.kind_of("nl01"), "article")
        with self.assertRaises(S.StateError):
            S.apply(self.st, "nl01", stage="草稿已上傳", why="up")   # 沒有 url
        S.apply(self.st, "nl01", stage="草稿已上傳", sets=[("url", "https://vocus.cc/new-editor/x")], why="up")
        with self.assertRaises(S.StateError):
            S.apply(self.st, "nl01", stage="已排程", why="排")        # 沒有 publishAt
        S.apply(self.st, "nl01", stage="已排程", sets=[("publishAt", "2026-12-23T20:00:00+08:00")], why="排")
        self.assertEqual(self.st["items"]["nl01"]["stage"], "已排程")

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


class SyncTest(unittest.TestCase):
    def test_plan(self):
        import state_sync as SY
        st = {"items": {}}
        S.apply(st, "ep45-video", stage="已排程", sets=[("youtube.id", "V"), ("publishAt", "2026-12-07T12:00+08:00")], why="x")
        S.apply(st, "ep45-short", stage="已排程", parent="ep45", sets=[("youtube.id", "SH")], why="x")
        S.apply(st, "ep27-short", stage="已上線", parent="ep27", sets=[("youtube.id", "S27")], why="x")
        # 影片和 Short 都公開了、相關影片還沒設 → 推到已上線 + 掛等 Clarence
        ch = dict(SY.plan(st, {"V": "public", "SH": "public"}, lambda s: set()))
        self.assertEqual(ch["ep45-video"]["stage"], "已上線")
        self.assertEqual(ch["ep45-short"]["stage"], "已上線")
        self.assertNotIn("ep27-short", ch)   # 它的影片版還沒上線
        self.assertIn("wait", ch["ep45-short"])
        # 相關影片設好了 → 已設相關影片、清 waitingOn
        for i, kw in SY.plan(st, {"V": "public", "SH": "public"}, lambda s: set()):
            S.apply(st, i, **kw)
        self.assertIn("waitingOn", st["items"]["ep45-short"])
        ch3 = dict(SY.plan(st, {"V": "public", "SH": "public"}, lambda s: {"V"}))
        self.assertEqual(ch3["ep45-short"]["stage"], "已設相關影片")
        S.apply(st, "ep45-short", **ch3["ep45-short"])
        self.assertNotIn("waitingOn", st["items"]["ep45-short"])


class EpisodeSyncTest(unittest.TestCase):
    def test_merge_then_live(self):
        import datetime as dt
        import state_sync as SY
        st = {"items": {}}
        S.apply(st, "ep73", stage="等試聽", wait={"who": "clarence", "what": "試聽", "where": "EP73 thread", "say": "EP73 可以"}, why="x")
        eps = {"ep73": {"title": "T", "publishAt": "2026-12-12T20:00+08:00", "guid": "g73", "final": True, "dir": "episodes/ep73-x"}}
        before = dt.datetime(2026, 12, 12, 10, tzinfo=S.TPE)
        for i, kw in SY.merge(SY.plan_episodes(st, eps, set(), before)):
            S.apply(st, i, **kw)
        it = st["items"]["ep73"]
        self.assertEqual((it["stage"], it["publishAt"]), ("已排程", "2026-12-12T20:00+08:00"))
        self.assertNotIn("waitingOn", it)
        after = dt.datetime(2026, 12, 12, 20, 10, tzinfo=S.TPE)
        self.assertEqual(SY.plan_episodes(st, eps, set(), after), [])          # feed 還沒有：不推
        ch = dict(SY.merge(SY.plan_episodes(st, eps, {"g73"}, after)))
        self.assertEqual(ch["ep73"]["stage"], "已上線")
