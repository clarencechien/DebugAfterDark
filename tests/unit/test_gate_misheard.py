import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools", "first_pass"))
try:
    import pypinyin  # noqa: F401
    import gate
except ImportError as e:
    raise unittest.SkipTest(f"缺 {e.name}")


def run(script, whisper, gemini="—"):
    f = dict(script=script, whisper_heard=whisper, gemini_heard=gemini, by="whisper", context="", episode_time="5:20")
    return gate.misheard([dict(id="s06_x", flagged=[f])])


class Misheard(unittest.TestCase):
    def test_one_side_is_enough(self):  # EP100：只有一套聽成「記憶力」
        self.assertEqual(run("助理", "記憶力")[0][:2], ("WARN", "s06"))

    def test_ignored(self):  # 同音、數字、單字
        for a, h in (("世紀", "事蹟"), ("九十", "就是"), ("它", "他們"), ("助理", "")):
            self.assertEqual(run(a, h), [], (a, h))


if __name__ == "__main__":
    unittest.main()
