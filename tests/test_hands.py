"""体験ノート（content/hands.yaml）の止め。issue 1085。
確かめる対象：予想の置き方。想定する故障：正解が選び肢にない問い（2026-12-30 の下書きで1つ見つかった）・予想の項目の書き落としが、公開まで残る。
見つけ方：正しい1つを写して1か所だけ壊し、その文で止まるかを見る。既存との違い：画面の試験は、場面の数と手順だけを見て、予想の正解を知らない。
"""
import copy
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "build"))
import hands  # noqa: E402

BASE = {"aha": "a", "title": "t", "form": "予想して確かめる", "scene": "line", "set": {"m": 1}, "task": "t",
        "ask": "q", "options": ["上がる", "下がる"], "correct": "上がる", "answer": "a",
        "steps": [{"do": "d", "when": [["m", "=", 1]], "rec": "r"}], "read": "r", "gist": "g", "check": {"ask": "q", "answer": "a"}}


class Hands(unittest.TestCase):
    BODY = "{{hands:HANDS-x}}\n\n::: gist 題 {TERM-x HANDS-x}\n文。\n:::"

    def errs(self, body=BODY, **change):
        h = copy.deepcopy(BASE)
        for k, v in change.items():
            if v is None:
                h.pop(k)
            else:
                h[k] = v
        with mock.patch.object(hands, "hands", lambda: {"HANDS-x": h}):
            return "\n".join(hands.errors({"TERM-x": {}}, [("CH-01#s-a", body)]))

    def test_guess(self):
        self.assertEqual(self.errs(), "")
        self.assertIn("options にない", self.errs(correct="同じ"))
        self.assertIn("4つを一緒に", self.errs(answer=None))
        none = dict(ask=None, options=None, correct=None, answer=None)
        self.assertIn("4つを一緒に", self.errs(**none))
        self.assertEqual(self.errs(form="動かして気づく", **none), "")

    def test_parent(self):
        """体験ノートは、同じ節の「つまり」の枠1つから指され、親の概念はその枠が持つ。
        想定する故障：「つまり」の枠を消した・ほかの節へ移した・親の概念を書き違えたとき、体験から戻る先と概念のページの一覧が、黙って消える"""
        self.assertIn("ちょうど1つ要る", self.errs("{{hands:HANDS-x}}"))
        self.assertIn("ちょうど1つ要る", self.errs(self.BODY + "\n\n::: gist 別 {TERM-x HANDS-x}\n文。\n:::"))
        self.assertIn("用語にない", self.errs(self.BODY.replace("TERM-x", "TERM-y")))
        self.assertIn("の枠に書く", self.errs(self.BODY + "\n\nつまり、文。"))
        self.assertEqual(self.errs(self.BODY + "\n\n::: gist 体験のないつまり {TERM-x}\n文。\n:::"), "")


if __name__ == "__main__":
    unittest.main()
