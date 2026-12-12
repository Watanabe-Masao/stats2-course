"""範囲表の写しが指す先の確かめ（build/range_table.py。issue 821・817）。

確かめる対象：範囲表の写しの「概念」「扱う章」が、原本（terms.yaml・index.yaml・章の sections と planned_sections）にあるか。
想定する故障：節を planned_sections から sections へ移すときや、概念・節の id を変えたときに、写しの指す先が切れても気づかない。
見つけ方：作った小さな写しで、指す先がある形（planned_sections の節を含む）と、無い形（節・概念・章）を1つずつ当てる。
既存のテストとの違い：book の検査は章と節の原稿を見る。ここは範囲表の写しから原本への参照を見る。
"""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "build"))
import range_table  # noqa: E402


class TestRangeTable(unittest.TestCase):
    def _run(self, entry: str):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "g.yaml").write_text(entry, encoding="utf-8")
            old = range_table.RANGE
            range_table.RANGE = Path(d)
            try:
                return range_table.errors({"TERM-qual"})
            finally:
                range_table.RANGE = old

    def test_now_clean(self):
        import yaml
        t = yaml.safe_load((ROOT / "content" / "terms.yaml").read_text(encoding="utf-8"))
        ids = {x["id"] for x in (t["terms"] if isinstance(t, dict) else t) if isinstance(x, dict) and "id" in x}
        self.assertEqual(range_table.errors(ids), [])

    def test_planned_section_counts(self):
        self.assertEqual(self._run("- {no: 1, 語: a, 扱う章: CH-01 s-word（予定）}\n- {no: 2, 語: b, 扱う章: CH-01 s-describe}\n"), [])

    def test_missing_section_stops(self):
        e = self._run("- {no: 1, 語: a, 扱う章: CH-01 s-nothing}\n")
        self.assertTrue(any("s-nothing" in x for x in e), e)

    def test_missing_term_and_chapter_stop(self):
        e = self._run("- {no: 1, 語: a, 概念: [TERM-none], 扱う章: CH-99 s-word}\n")
        self.assertTrue(any("TERM-none" in x for x in e) and any("CH-99" in x for x in e), e)


if __name__ == "__main__":
    unittest.main()
