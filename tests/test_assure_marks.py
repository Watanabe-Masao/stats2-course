"""本文の数の印（build/assure_marks.py。#799）の確かめ。

確かめる対象と想定する故障：
1. {{def}} が束の show の文字と、画面・照合が読む印になる（印の形を変え忘れる・書式を落とす・読み替えを落とす）
2. 照合に渡す本文で、印が span になり、食い違った数を照合が止める（印を span にし忘れて照合が何も見ない・
   止めない結び方をする）。見つけ方：本文の数を1つ書き換えて走らせ、終了コード 1 と食い違いの報告を見る
既存のテストとの違い：Assure 側の試験は照合そのものを確かめる。ここは教材の build と照合の結び目だけを見る。
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "build"))

import assure_marks  # noqa: E402
from datasets import datasets  # noqa: E402


class TestAssureMarks(unittest.TestCase):
    def test_def_and_data_marks(self):
        s = assure_marks.expand("{{data:straw3@0}}→{{def:stats2:ch06:week2-change|pct:0}}%（{{def:stats2:ch06:week2-change|num:2}}）", "test")
        v = datasets()["straw3"]["values"]
        pct = round((v[1] - v[0]) * 100 / v[0])
        self.assertEqual(s, f"[[data:straw3@0|{v[0]}]]→[[def:stats2:ch06:week2-change@pct:0|{pct}]]%（"
                            f"[[def:stats2:ch06:week2-change@num:2|{(v[1] - v[0]) / v[0]:.2f}]]）")
        with self.assertRaises(ValueError):
            assure_marks.expand("{{data:straw3@99}}", "test")
        with self.assertRaises(ValueError):
            assure_marks.expand("{{def:stats2:no-such|pct:0}}", "test")

    def test_check_catches_changed_number(self):
        book = {"chapters": [{"id": "CH-T", "sections": [{"id": "s", "blocks": [
            {"t": "md", "md": assure_marks.expand("増減率は{{def:stats2:ch06:week2-change|pct:0}}%。", "test")}]}]}]}
        old, lim = assure_marks.OUT, assure_marks.LIMITS
        with tempfile.TemporaryDirectory() as d:
            try:
                assure_marks.OUT = Path(d)
                texts = assure_marks.write_check_inputs(book)
                self.assertIn('<span data-def="stats2:ch06:week2-change" data-fmt="pct:0">', texts[0]["text"])
                rep = Path(d) / "r.json"
                assure_marks.LIMITS = Path(d) / "none.json"
                code, r = assure_marks.run_check(rep)
                self.assertEqual(code, 0, r)
                good = texts[0]["text"]
                v = datasets()["straw3"]["values"]
                pct = round((v[1] - v[0]) * 100 / v[0])
                (Path(d) / "texts.json").write_text(json.dumps([{"page": "CH-T/s", "text": good.replace(f">{pct}<", f">{pct + 1}<")}],
                                                               ensure_ascii=False), encoding="utf-8")
                bad = json.loads((Path(d) / "texts.json").read_text(encoding="utf-8"))[0]["text"]
                self.assertNotEqual(bad, good, "書き換える数が本文にない（データが変わったらテストの数を直す）")
                code, r = assure_marks.run_check(rep)
                self.assertEqual(code, 1)
                self.assertTrue(r.get("mismatches"))
            finally:
                assure_marks.OUT = old
                assure_marks.LIMITS = lim


if __name__ == "__main__":
    unittest.main()
