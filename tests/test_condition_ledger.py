"""条件の行の棚卸しの台帳（#978。build/condition_ledger.py）が、古い振り分け・条件の落ちを見つけるか。

確かめる対象と想定する故障：原本・基準の定義・引き継ぎ先が変わっても古い役目が残る／同じカードで問いが入れ替わる／移した条件の行き先がない。
見つけ方：数枚のカードだけの台帳を、今の原本で指紋を取り直してから1か所だけ壊し、その理由の文で落ちることを見る（対照：壊さなければ0件）。
既存のテストとの違い：build は条件の行の形（区分・外れたとき）だけを見る。台帳そのものが今の原本と合うかは、CI では見ない（手で condition_ledger.py を走らせる）。
"""
import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "build"))

import condition_ledger as cl  # noqa: E402

CARDS = {"TERM-hist", "TERM-scatter", "TERM-confound", "TERM-boxplot", "TERM-bar", "TERM-normal", "REL-xbar-popmean"}


class TestConditionLedger(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = cl.load_source()
        led = cl._load(cl.DIR / "ledger.yaml")
        led["units"] = [u for u in led["units"] if u["card"] in CARDS]
        led["missing"] = [m for m in led["missing"] if m["card"] in CARDS]
        led["scope"] = {k: v for k, v in led["scope"].items() if k in CARDS}
        led["cases"] = [c for c in led["cases"] if c["fails"] and c["fails"][0].replace("+", "#").split("#")[0] in CARDS]
        led["books"] = cl.books(cls.src)
        for u in led["units"]:
            u["prints"] = cl.prints(u, cls.src)
        for m in led["missing"]:
            m["card_print"] = cl._h(cl.card_part(cls.src[m["card"]]))
        cls.led = led

    def broken(self, change):
        led, src = copy.deepcopy(self.led), copy.deepcopy(self.src)
        change({u["id"]: u for u in led["units"]}, src, led)
        return "\n".join(cl.errors(led, src))

    def test_untouched(self):
        self.assertEqual(self.broken(lambda u, s, l: None), "")

    def test_source_changes(self):
        def swap(u, s, l):
            m = s["TERM-confound"]["conditions"]["math"]
            m[0], m[1] = m[1], m[0]
        F = "カードの定義・基準の定義"
        for name, want, change in [
            ("定義1文", "TERM-scatter#1：" + F, lambda u, s, l: s["TERM-scatter"].update(short="x")),
            ("基準の定義の文だけ", "TERM-scatter#1：" + F, lambda u, s, l: s["TERM-scatter"]["basis"].update(text="x")),
            ("基準の定義の式だけ", "TERM-normal#1：" + F, lambda u, s, l: next(f for f in s["TERM-normal"]["formulas"] if f.get("id") == "F-normal-pdf").update(tree={})),
            ("外れの文", "TERM-scatter#1：条件の文・外れの文", lambda u, s, l: s["TERM-scatter"]["conditions"]["math"][0].update(outside="x")),
            ("行の入れ替え", "TERM-confound#2：位置が変わった", swap),
            ("引き継ぎ先（四分位数）の要件だけ", "TERM-boxplot#1.ii：引き継ぎ先 TERM-quartile", lambda u, s, l: s["TERM-quartile"]["conditions"]["math"][0].update(text="値が量的で、n≧4")),
            ("行にない条件を拾った元の、基準の定義", "TERM-bar+1：カードの基準の定義が変わった", lambda u, s, l: s["TERM-bar"]["basis"].update(text="x")),
            ("行にない条件の移し先", "行にない条件 TERM-bar+1：移し先がない", lambda u, s, l: next(m for m in l["missing"] if m["id"] == "TERM-bar+1").update(role="移す:手続きの設定")),
            ("製本", "製本が変わった", lambda u, s, l: s["_books"].update(conditions="x")),
        ]:
            with self.subTest(name):
                self.assertIn(want, self.broken(change))

    def test_ledger_mistakes(self):
        def drop(u, s, l):
            l["units"] = [x for x in l["units"] if x["id"] != "TERM-confound#3"]
        case = lambda l, i: next(c for c in l["cases"] if c["fails"] == [i] and not c.get("second"))
        for name, want, change in [
            ("役目の語", "役目の語", lambda u, s, l: u["TERM-normal#1"].update(role="範囲")),
            ("引き継ぐ先の id", "引き継ぐ先 TERM-quartil がない", lambda u, s, l: u["TERM-boxplot#1.i"].update(inherits=["TERM-quartil"])),
            ("行の抜け", "TERM-confound#3：台帳に単位がない", drop),
            ("移す役目に別の処置", "移す役目と処置が合わない", lambda u, s, l: u["TERM-bar#1.ii"].update(action="分ける")),
            ("移し先がない", "移し先がない", lambda u, s, l: u["TERM-bar#1.ii"].pop("dest")),
            ("図表の中で問いを入れ替える", "主の問いの型", lambda u, s, l: u["TERM-scatter#2"].update(qtype="当たるか", about="対象を分ける", role=cl.DEFN)),
            ("材料の条件を定義の要件にする", "主語 材料 なら 範囲の要件", lambda u, s, l: u["TERM-scatter#2"].update(role=cl.DEFN)),
            ("見立てだけで決まる行", "見立て c だけ", lambda u, s, l: u["TERM-confound#2"].update(materials=["c"])),
            ("基準の定義が指す概念の要件を落とす", "TERM-hist：基準の定義が指す TERM-relfreq", lambda u, s, l: u["TERM-hist#1"].update(inherits=["TERM-freqdens", "TERM-freqtable"])),
            ("主の問いを書いていないカード", "主の問いが決まっていない", lambda u, s, l: l["questions"].pop("TERM-confound")),
            ("行にない条件の役目", "TERM-bar+1：主語 作り方 なら 定義の要件", lambda u, s, l: next(m for m in l["missing"] if m["id"] == "TERM-bar+1").update(role=cl.SCOPE)),
            ("教材の範囲なのに「求められない」と答える", "と合わない", lambda u, s, l: case(l, "TERM-bar#1.i").update(answer="求められない")),
            ("否定の答えに主語がない", "と合わない", lambda u, s, l: case(l, "TERM-bar+1").update(answer="棒グラフではない")),
            ("外れると意味を持たない条件を、仮定にする", "仮定の必要性は十分条件", lambda u, s, l: u["TERM-bar#1.ii"].update(role="移す:主張の仮定")),
            ("2つ目の問いを書いていない", "2つ目の問い", lambda u, s, l: l["questions"].update({"TERM-scatter": ["作れるか"]})),
            ("外れる単位のない例", "外れる単位がないのに", lambda u, s, l: case(l, "TERM-bar#1.i").update(fails=[])),
        ]:
            with self.subTest(name):
                self.assertIn(want, self.broken(change))


if __name__ == "__main__":
    unittest.main()
