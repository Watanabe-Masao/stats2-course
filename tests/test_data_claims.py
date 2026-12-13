"""段 3 の試し（Tally 設計レビュー。渡辺さん 2026-12-11）：型 C（このデータでたまたま成り立つ文）を build/data_claims.py が止めるか。

確かめる対象と想定する故障：レビューで見つかった C の型の誤り3件を、直す前の文・条件に戻して入れたときに止まるか
（終わりの条件）。止まらなければ、その型は機械では見つけられない（レビューの観点に残す）。
見つけ方：直す前の文（git の履歴から写した）と、直す前の datasets の条件を errors() に渡す。対照として、今の原本では止まらないこと。
既存のテストとの違い：datasets の assumptions の検査は、書いた条件が崩れたかだけを見る。ここは、条件を書き忘れた文を見る。
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "build"))

import data_claims  # noqa: E402
from datasets import datasets  # noqa: E402

# V-01（9語の公開前の確かめ。#798）：直す前の階級値のつまり（6cc91eb の前の terms.yaml から写した）
V01_GIST = '前月の平均は度数分布表の階級値から、今月の平均は元の値から出して並べると、出し方のずれを増減と取り違える。20日の売上でも、2つの出し方で{{val:(sum((a + 5) * sum(1 for x in sales20 if a <= x < a + 10) for a in range(10, 60, 10)) - sum(sales20)) / len(sales20)}}万円違う。差がそれより小さいときは、増えたか減ったかを言えない。'

# R7-04（第7章 G1。3ead4b4）：直す前の sales20 の条件（最大が 55 以上、とだけ）
R704_OLD = "sum(1 for x in sales20 if 45 <= x < 55) == 0 and max(sales20) >= 55"
R704_NEW = "sum(1 for x in sales20 if 45 <= x < 55) == 0 and sum(1 for x in sales20 if x >= 55) == 1 and max(sales20) == 55"


def _chapter(ch, sec):
    p = ROOT / "content" / "textbook" / ch / f"{sec}.md"
    return (f"{ch} {sec}", "本文", p.read_text(encoding="utf-8"))


class TestDataClaims(unittest.TestCase):
    def test_v01_gist_with_data(self):
        e = data_claims.errors(texts=[("TERM-classmark", "gist", V01_GIST)])
        self.assertTrue(any("つまりにデータの数" in x for x in e), e)

    def test_r7g411_rounded_means(self):
        where, field, text = _chapter("CH-07", "s-freq")
        # 直す前（bf5011f の前）：表から求めた平均と元の平均を小数第1位で出し、「一致しない」と書いていた
        old = text.replace("for a in range(10, 60, 10)) / len(sales20)|.2f}}**（万円）", "for a in range(10, 60, 10)) / len(sales20)|.1f}}**（万円）")
        i = old.index("元の20個の値の平均は")
        j = old.index("。", i)
        old = old[:i] + "元の20個の値の平均は {{val:mean(sales20)|.1f}}万円で、一致しない" + old[j:]
        self.assertNotEqual(old, text)
        e = data_claims.errors(texts=[(where, field, old)])
        self.assertTrue(any("一致しない" in x and "R7-G4-11" in x for x in e), e)

    def test_r704_weak_assumption(self):
        ds = {k: dict(v) for k, v in datasets().items()}
        ds["sales20"]["assumptions"] = [dict(a, expr=R704_OLD) if a["expr"] == R704_NEW else a for a in ds["sales20"]["assumptions"]]
        self.assertNotEqual(ds["sales20"]["assumptions"], datasets()["sales20"]["assumptions"], "直した条件が原本に見つからない")
        # 原本は「55万円」を {{val:max(sales20)}} で出す形に直した（issue 846 の A3。手で書くと build が止める）。ここでは、
        # 手で書いていたころの文に戻して、3つ目の形が弱い条件を見つける力を確かめる
        where, field, text = _chapter("CH-07", "s-bins")
        old = text.replace("{{val:max(sales20)}}万円の1日", "55万円の1日")
        self.assertNotEqual(old, text, "戻す文が原本に見つからない")
        e = data_claims.errors(texts=[(where, field, old)], ds=ds)
        self.assertTrue(any("55万円" in x and "R7-04" in x for x in e), e)

    # 表示の丸めの見張り（4つ目の形。知らせるだけ。issue 819）。確かめる対象：「約・≒」の数が替えたデータでちょうどの値になる所と、
    # 今のデータで丸めの境目ちょうどの所を知らせるか。想定する故障：見張りが何も拾わない／ちょうどでない所まで拾う。
    # 見つけ方：作った小さなデータで、拾うべき形と拾ってはいけない形を1つずつ当てる（原本の文は使わない。原本は直すと変わるため）
    def test_round_notice_exact_under_variant(self):
        ds = {"xs": {"values": [1, 2, 4], "assumptions": []}}
        w = data_claims.notices(texts=[("試し", "本文", "平均は約{{val:mean(xs)|.1f}}点")], ds=ds)
        self.assertTrue(any("ちょうどの値" in x for x in w), w)

    def test_round_notice_tie(self):
        ds = {"xs": {"values": [1, 2], "assumptions": []}}
        w = data_claims.notices(texts=[("試し", "本文", "平均は{{val:mean(xs)|.0f}}点")], ds=ds)
        self.assertTrue(any("境目ちょうど" in x for x in w), w)

    def test_round_notice_quiet(self):
        # 「約」がなく、境目でもない数は拾わない。条件で替えたデータを止めた（ちょうどにならない）ときも拾わない
        ds = {"xs": {"values": [1, 2, 4], "assumptions": [{"expr": "xs == [1, 2, 4]"}]}}
        w = data_claims.notices(texts=[("試し", "本文", "平均は{{val:mean(xs)|.1f}}点、約{{val:mean(xs)|.1f}}点")], ds=ds)
        self.assertEqual(w, [])

    def test_now_clean(self):
        self.assertEqual(data_claims.errors(), [])


if __name__ == "__main__":
    unittest.main()
