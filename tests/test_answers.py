"""教科書の問いの答えを、書き出した問いの数から独立に計算し直して照らす（issue 855。試験の照らし表の順3）。

確かめる対象：章の問い（::: check）と答え（::: toggle）のうち、答えに計算した数（{{val:}}）がある全部。答えの途中式・値・結論が、
  問いの数（問いに無ければ、問いが指すデータの値）から、この試験の中で別に計算した数と同じ形で出ること。
想定する故障：答えの数は {{val}} でデータとつながっているが、式が別のデータ・別の量を指す（第9章 R9B-02：問7 の商品B の変動係数を
  商品A のデータで求めた。第8章で「中央値は」の式を max にしても build が通った。照らし表の M03）。結論の向きを逆に書く（M15）。
見つけ方：問いごとに小さな計算（ORACLES）を1つ持つ。build の {{val}} の式は使わない（独立性）。statistics も使わず、分数で計算する。
  答えに {{val}} がある問いが ORACLES にも EXEMPT にもなければ落ちる（足し忘れを止める。仕組みから試験を導く「足すとき」の5）。
既存との違い：build/stat_words.py は「中央値は{{val}}」の形の所だけを、語ごとに見る。ここは問いごとに、答えの全部の数と結論を見る。
  第9章の問7・問9 は、前の tests/test_review_variants.py の test_ch09_answers_recomputed をここへ移した（同じ故障を2か所で見ない）。
確かめられないこと：答えの文の言い切り・理由の正しさ（数でない所）、問いが求めた項目が全部あるか（照らし表の E2）。
"""
from __future__ import annotations

import math
import re
import sys
import unittest
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "build"))

import datasets  # noqa: E402
from model import parse_blocks, walk  # noqa: E402

BOOK = ROOT / "content" / "textbook"


def pairs():
    """(問いの印, 問いの書き出し, 答えの書き出し, 答えの原本)。印は「CH-08/s-review#問2（計算）」"""
    out = []
    for f in sorted(BOOK.glob("CH-*/*.md")):
        raw = f.read_text(encoding="utf-8")
        blocks, _ = parse_blocks(raw, str(f))
        top = [b for b in blocks if not (b.kind == "line" and not b.text.strip())]
        for j, b in enumerate(top):
            if b.kind != "container" or b.name != "check" or j + 1 >= len(top) or top[j + 1].name != "toggle":
                continue
            q = "\n".join(x.text for x in walk(b.inner))
            a = "\n".join(x.text for x in walk(top[j + 1].inner))
            key = f"{f.parent.name}/{f.stem}#{b.title}"
            out.append((key, datasets.expand_text(q, key), datasets.expand_text(a, key), a))
    return out


# ---- 独立の計算（分数） ----
def fr(x) -> F:
    return F(str(x))


def num(v) -> str:
    """書き出しの数の書き方（整数は整数、ほかは小数のまま。負は −）"""
    v = fr(v) if not isinstance(v, F) else v
    s = str(v.numerator // v.denominator) if v.denominator == 1 else f"{float(v):g}"
    return s.replace("-", "−")


def mean(x):
    return sum(map(fr, x)) / len(x)


def median(x):
    s = sorted(map(fr, x))
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def mode(x):
    c: dict = {}
    for v in x:
        c[v] = c.get(v, 0) + 1
    top = max(c.values())
    ks = [k for k, v in c.items() if v == top]
    assert len(ks) == 1, "最頻値が1つに決まらない"
    return fr(ks[0])


def ss(x):
    m = mean(x)
    return sum((fr(v) - m) ** 2 for v in x)


def listed(q: str, pat: str) -> list[F]:
    """問いの文から、pat の (…) に入る「a, b, c」の並びを読む"""
    m = re.search(pat, q)
    assert m, f"問いに並びがない：{pat}"
    return [fr(x) for x in re.findall(r"\d+(?:\.\d+)?", m.group(1))]


def D(name):
    return [fr(v) for v in datasets.datasets()[name]["values"]]


# ---- 問いごとの計算：(問いの書き出し, 答えの書き出し) → 答えに出るべき文の並び ----
def o_ch01_q1(q, a):
    v = D("visits30")
    return [f"約{float(mean(v)):.1f}人", f"{num(min(v))}人から{num(max(v))}人"]


def o_ch06_q1(q, a):
    w = [fr(x) for x in re.findall(r"(\d+)パック", q)[:3]]
    r1, r2 = w[1] / w[0], w[2] / w[1]
    g = math.sqrt(r1 * r2) - 1
    return [f"{num((r1 - 1) * 100)}%増えて", f"{num((1 - r2) * 100)}%減った", f"倍率{num(r1)}×{num(r2)}＝{num(r1 * r2)}",
            f"{num((r1 * r2 - 1) * 100)}%増えた", f"√{num(r1 * r2)}−1≒{g * 100:.2f}%"]


def o_ch07_qual(q, a):
    wa, ca, ba = D("mode_a")
    wb, cb, bb = D("mode_b")
    pa, pb = ba / (wa + ca + ba) * 100, bb / (wb + cb + bb) * 100
    more = "B店" if bb > ba else "A店"
    out = [f"(1) {more}（{num(max(ba, bb))}人。{'A' if more == 'B店' else 'B'}店は{num(min(ba, bb))}人）", f"A店は{num(pa)}%、B店は{num(pb)}%"]
    if pa == pb:
        out.append("割合は同じ")
    return out


def o_ch07_q2(q, a):
    x = listed(q, r"30人の得点([\d, ]+)を")
    n = len(x)
    cnt = [sum(1 for v in x if lo <= v < lo + 10) for lo in range(30, 100, 10)]
    c89, below80 = cnt[5], sum(1 for v in x if v < 80)
    s1 = sum(c * (lo + 5) for c, lo in zip(cnt, range(30, 100, 10)))
    return [f"30〜40から順に{', '.join(map(str, cnt))}", f"80〜90は{c89}人、相対度数は{c89}÷{n}≒**{c89 / n:.2f}**",
            f"80点未満は{below80}人で、{below80}÷{n}≒**{below80 / n:.2f}**", f"合計は{s1}、元の値の合計は{num(sum(x))}",
            f"約{s1 / n:.2f}点と約{float(sum(x)) / n:.2f}点"]


def o_ch07_q3(q, a):
    x = D("quiz30")
    c = lambda lo, hi: sum(1 for v in x if lo <= v < hi)  # noqa: E731
    low, c78, c89, c90 = c(30, 70), c(70, 80), c(80, 90), c(90, 100)
    out = [f"30〜70の度数は{low}人", f"{low}×4＝{low * 4}", f"80〜90の柱（面積{c89}）", f"{low}÷40＝**{num(F(low, 40))}**",
           f"70〜80は{c78 / 10:.1f}", f"80〜90は{c89 / 10:.1f}", f"90〜100は{c90 / 10:.1f}"]
    if low < c89:
        out.append(f"30〜70の方が少ない（{low}人と{c89}人）")
    return out


def o_ch07_q5(q, a):
    x = D("buy40")
    cnt = {k: sum(1 for v in x if k <= v < k + 1) for k in range(0, 8)}
    top = max(cnt, key=cnt.get)
    m = median(x)
    out = [f"いちばん高い柱は{top}〜{top + 1}千円（{cnt[top]}人）", f"中央値は{num(m)}千円で、{math.floor(m)}〜{math.floor(m) + 1}千円の階級"]
    if math.floor(m) != top:
        out.append("正しくない")
    return out


def o_ch07_q7(q, a):
    wa, ca, ba = D("mode_a")
    wb, cb, bb = D("mode_b")
    na, nb = wa + ca + ba, wb + cb + bb
    pa, pb = ca / na * 100, cb / nb * 100
    r = (ca + cb) / (na + nb)
    out = [f"{num(nb)}×{num(wb / nb)}＝**{num(wb)}人**", f"車は{num(ca)}＋{num(cb)}＝{num(ca + cb)}人で、{num(ca + cb)}÷{num(na + nb)}≒**{float(r):.2f}**（約{round(float(r) * 100)}%）",
           f"（{num(pa)}＋{num(pb)}）÷2＝{num((pa + pb) / 2)}%"]
    if (pa + pb) / 2 != r * 100:
        out.append("同じではない")
    return out


def o_ch07_stem(q, a):
    x = listed(q, r"30人の得点（7.5）は([\d, ]+)だった")
    s = sorted(x)
    n = len(s)
    stems = {}
    for v in s:
        stems.setdefault(int(v) // 10, []).append(int(v) % 10)
    big = max(stems, key=lambda k: len(stems[k]))
    out = [f"| {k} | {' '.join(map(str, ls))} |" for k, ls in stems.items()]
    out += [f"幹{big}（{len(stems[big])}個）", f"{n // 2}番目と{n // 2 + 1}番目（{num(s[n // 2 - 1])}と{num(s[n // 2])}）の平均で**{num(median(s))}点**"]
    return out


def o_ch08_q2(q, a):
    x = listed(q, r"5つの値([\d, ]+)の")
    return [f"平均は{num(sum(x))}÷{len(x)}＝**{num(mean(x))}**", f"中央値は{len(x) // 2 + 1}番目の**{num(median(x))}**",
            f"最頻値は**{num(mode(x))}**"]


def o_ch08_q3(q, a):
    m = re.search(r"Aクラス(\d+)人の平均点は(\d+)点、Bクラス(\d+)人の平均点は(\d+)点", q)
    na, xa, nb, xb = map(int, m.groups())
    tot = na * xa + nb * xb
    return [f"({na}×{xa}＋{nb}×{xb})÷({na}＋{nb})＝{tot}÷{na + nb}＝**{num(F(tot, na + nb))}点**", f"真ん中{num(F(xa + xb, 2))}点ではない"]


def o_ch08_q6(q, a):
    x = D("twin")
    assert mean(x) == median(x)
    return [f"平均も中央値も{num(median(x))}"]


def o_ch08_q9(q, a):
    x = listed(q, r"待ち時間（分）は([\d, ]+)だった")
    m = mean(x)
    return [f"中央値{num(median(x))}分（最頻値{num(mode(x))}分", f"平均{num(m)}分より短い人が{len(x)}人中{sum(1 for v in x if v < m)}人",
            f"{num(max(x))}分の1人", f"平均×人数＝{num(m)}×{len(x)}＝{num(sum(x))}分"]


def o_ch08_q10(q, a):
    x = D("wait10")
    return [f"今日の合計{num(sum(x))}分", f"今日の{num(max(x))}分のような"]


def o_ch09_q2(q, a):
    x = listed(q, r"5つの値([\d, ]+)の")
    m, s = mean(x), ss(x)
    return [f"範囲は{num(max(x))}−{num(min(x))}＝**{num(max(x) - min(x))}**", f"平均は{num(m)}で、偏差は{', '.join(num(v - m) for v in x)}",
            f"偏差平方和は{num(s)}", f"{num(s)}÷{len(x)}＝**{num(s / len(x))}**", f"√{num(s / len(x))}≒**{math.sqrt(s / len(x)):.2f}**"]


def o_ch09_q3(q, a):
    x = D("q5")
    n, s = len(x), ss(x)
    return [f"偏差平方和{num(s)}をn−1＝{n - 1}で割って、不偏分散は**{num(s / (n - 1))}**", f"n/(n−1)＝{n}/{n - 1}＝**{num(F(n, n - 1))}倍**",
            f"**n**で割って{num(s / n)}", f"**n−1**で割って{num(s / (n - 1))}"]


def o_ch09_q6(q, a):
    x = D("twin")
    y = [fr(v.replace("−", "-")) for v in re.search(r"8つの数 ([−\d, ]+)（", a).group(1).split(", ")]
    sx, sy = math.sqrt(ss(x) / len(x)), math.sqrt(ss(y) / len(y))
    assert sx == sy, "2つのデータの標準偏差が同じでない（反例が崩れる）"
    return [f"平均{num(mean(x))}、データの標準偏差{num(sx)}", f"も平均{num(mean(y))}で、偏差平方和は",
            f"＝{num(ss(y))}、データの分散は{num(ss(y))}÷{len(y)}＝{num(ss(y) / len(y))}、データの標準偏差は{num(sy)}と同じ"]


def o_ch09_q7(q, a):
    m = re.search(r"商品Aの3日の販売数は([\d, ]+)、商品Bは([\d, ]+)（個）", q)
    out, cvs, sds = [], {}, {}
    for name, g in (("A", m.group(1)), ("B", m.group(2))):
        x = [fr(v) for v in g.split(", ")]
        mu, s2 = mean(x), ss(x)
        sd = F(math.isqrt(int(s2 / (len(x) - 1)))) if (s2 / (len(x) - 1)).denominator == 1 and math.isqrt(int(s2 / (len(x) - 1))) ** 2 == s2 / (len(x) - 1) else None
        assert sd is not None, "s が整数でない（答えを「＝」で書けない）"
        cvs[name], sds[name] = sd / mu, sd
        out.append(f"商品{name}は平均{num(mu)}、偏差は{', '.join(num(v - mu) for v in x)}で偏差平方和は{num(s2)}、"
                   f"s＝√({num(s2)}÷{len(x) - 1})＝**{num(sd)}**、変動係数は{num(sd)}÷{num(mu)}＝**{num(sd / mu)}**")
    big_sd, big_cv = max(sds, key=sds.get), max(cvs, key=cvs.get)
    out.append(f"標準偏差は商品{big_sd}の方が大きいが、平均に対する散らばりは**商品{big_cv}の方が大きい**")
    return out


def o_ch09_q9(q, a):
    x = sorted(listed(q, r"在院日数（日）は([\d, ]+)だった"))
    lo, hi = x[: len(x) // 2], x[len(x) // 2:]
    q1, q3 = median(lo), median(hi)
    iqr = q3 - q1
    fence = q3 + F(3, 2) * iqr
    return [f"下半分{', '.join(map(num, lo))}、上半分{', '.join(map(num, hi))}",
            f"中央値は ({num(x[len(x) // 2 - 1])}＋{num(x[len(x) // 2])})÷2＝**{num(median(x))}日**",
            f"Q₁＝{num(q1)}、Q₃＝{num(q3)}なので四分位範囲は**{num(iqr)}日**", f"Q₃＋1.5×{num(iqr)}＝{num(fence)}を超える",
            f"「1人は{num(max(x))}日」"] + ([] if max(x) > fence else ["（外れ値の条件が崩れる）"])


ORACLES = {
    "CH-01/s-review#問1（どの問いに答えている数か）": o_ch01_q1,
    "CH-06/s-review#問1（入口の問い）": o_ch06_q1,
    "CH-07/s-qual#問（人数で比べるか、割合で比べるか）": o_ch07_qual,
    "CH-07/s-review#問2（度数分布表を作る）": o_ch07_q2,
    "CH-07/s-review#問3（面積で表す）": o_ch07_q3,
    "CH-07/s-review#問5（反例）": o_ch07_q5,
    "CH-07/s-review#問7（割合から人数へ・合わせた割合）": o_ch07_q7,
    "CH-07/s-stem#問（幹葉図を作って読む）": o_ch07_stem,
    "CH-08/s-review#問2（計算）": o_ch08_q2,
    "CH-08/s-review#問3（計算）": o_ch08_q3,
    "CH-08/s-review#問6（反例）": o_ch08_q6,
    "CH-08/s-review#問9（転移：別の場面で選ぶ）": o_ch08_q9,
    "CH-08/s-review#問10（転移：記述と見込みを分ける）": o_ch08_q10,
    "CH-09/s-review#問2（計算）": o_ch09_q2,
    "CH-09/s-review#問3（計算・判断）": o_ch09_q3,
    "CH-09/s-review#問6（反例）": o_ch09_q6,
    "CH-09/s-review#問7（計算・比較）": o_ch09_q7,
    "CH-09/s-review#問9（応用）": o_ch09_q9,
}
EXEMPT: dict[str, str] = {}   # 答えに {{val}} があるが計算し直さない問い：理由


class TestAnswers(unittest.TestCase):
    def test_every_answer_with_numbers_is_registered(self):
        """答えに {{val}} がある問いは、ORACLES か EXEMPT にある（足し忘れを止める）。消えた問いの行も残さない"""
        keys = {k for k, _, _, raw in pairs() if "{{val:" in raw}
        self.assertEqual(sorted(keys - ORACLES.keys() - EXEMPT.keys()), [], "計算し直す問いに足していない（ORACLES か EXEMPT に理由つきで）")
        self.assertEqual(sorted((ORACLES.keys() | EXEMPT.keys()) - keys), [], "もうない問いの行が残っている")

    def test_answers_recomputed(self):
        for key, q, a, _ in pairs():
            if key not in ORACLES:
                continue
            with self.subTest(key):
                for want in ORACLES[key](q, a):
                    self.assertIn(want, q + "\n" + a, f"{key}：別に計算した「{want}」が問い・答えにない")


if __name__ == "__main__":
    unittest.main()
