"""教科書の第12〜14章（2つの量の関係・時系列）の、本文の中心の数を、データを替えて別の計算で照らす（issue 946〜948）。

確かめる対象：共分散・相関係数・群の分け方・偏相関係数など、本文に {{val}} で出る中心の統計量。
想定する故障：{{val}} の式の書き間違い（n と n−1 の取り違え、x と y の片方を別のデータで求める、群の片方だけを合わせる、偏相関の分母の抜け）。
  データの成立条件も build も、式が動けば通る。
見つけ方：条件を満たす別のデータに替えた写しで本文を展開し、文の中の数を読み取って、ここで分数から書いた計算と、数学の性質
  （|r|≦1、群の中＋群の間＝合わせた積の和、残りどうしの相関＝式の値）に照らす。build の {{val}} の式と statistics は使わない。
既存との違い：tests/test_answers.py は問いの答え。ここは節の本文の例。
"""
from __future__ import annotations

import json
import math
import re
import sys
import tempfile
import unittest
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "build"))

import datasets  # noqa: E402
import section_refs  # noqa: E402
from model import load_yaml  # noqa: E402

BOOK = ROOT / "content" / "textbook"
NUM = r"(−?[\d.]+)"


def expand(sec: str, **data) -> str:
    """データを替えた写しで節を展開する。替えたデータが成立条件を満たすことも見る"""
    src = load_yaml(datasets.PATH)
    for k, v in data.items():
        src[k]["values" if "values" in src[k] else "value"] = v
    tmp = Path(tempfile.mkdtemp()) / "datasets.yaml"
    tmp.write_text(json.dumps(src, ensure_ascii=False), encoding="utf-8")
    old = datasets.PATH
    datasets.PATH = tmp
    datasets.datasets.cache_clear()
    try:
        ch, name = sec.split("/")              # この節の文が頼る条件だけ（同じデータを使う、ほかの章の条件は見ない）
        bad = [e for e in datasets.assumption_errors() if ch in e.rsplit("頼る文：", 1)[-1] and name in e.rsplit("頼る文：", 1)[-1]]
        assert not bad, bad
        return datasets.expand_text(section_refs.read_text(BOOK / f"{sec}.md"), "test")
    finally:
        datasets.PATH = old
        datasets.datasets.cache_clear()


def sums(x, y):
    """（x の平均, y の平均, 偏差の積の和, x の2乗の和, y の2乗の和）"""
    x, y = [F(str(v)) for v in x], [F(str(v)) for v in y]
    mx, my = sum(x) / len(x), sum(y) / len(y)
    return mx, my, sum((a - mx) * (b - my) for a, b in zip(x, y)), sum((a - mx) ** 2 for a in x), sum((b - my) ** 2 for b in y)


def corr(x, y) -> float:
    _, _, sxy, sxx, syy = sums(x, y)
    return float(sxy) / math.sqrt(sxx * syy)


def got(pat: str, t: str) -> list[float]:
    m = re.search(pat, t)
    assert m, f"本文に形がない：{pat}"
    return [float(v.replace("−", "-")) for v in m.groups()]


class TestCorrelationText(unittest.TestCase):
    """第12章。データは、元の値と、条件を満たす別の値の2通り"""

    def test_cov_and_r(self):
        for x, y in (([20, 22, 24, 26, 28], [30, 34, 35, 40, 41]), ([18, 21, 24, 27, 30], [28, 29, 31, 35, 37])):
            with self.subTest(x=x):
                mx, my, sxy, sxx, syy = sums(x, y)
                t = expand("CH-12/s-cov", tmp5=x, ice5=y)
                self.assertEqual(got(rf"気温の平均は{NUM}℃、アイスの平均は{NUM}個", t), [mx, my])
                self.assertEqual(got(rf"積の和は{NUM}で、日数の{NUM}で割って平均すると、{NUM}÷{NUM}＝{NUM}", t),
                                 [sxy, len(x), sxy, len(x), float(sxy / len(x))])
                self.assertEqual(got(rf"（この5日では、{NUM}÷{NUM}＝{NUM}）", t), [sxy, len(x) - 1, float(sxy / (len(x) - 1))])
                t = expand("CH-12/s-corr", tmp5=x, ice5=y)
                r = corr(x, y)
                self.assertLess(abs(got(rf"≒\*\*{NUM}\*\*", t)[0] - r), 0.00501)
                self.assertEqual(got(rf"{NUM}÷√\({NUM}×{NUM}\)≒", t), [sxy, sxx, syy])
                self.assertEqual(got(rf"偏差の2乗の和は、気温が{NUM}、アイスが{NUM}で、{NUM}で割ると{NUM}と{NUM}になる", t),
                                 [sxx, syy, len(x), float(sxx / len(x)), float(syy / len(x))])
                for unit, k in (("℃と個", 1), ("℃と円（1個150円）", 150), ("℉と個", F(9, 5))):
                    c, rr = got(rf"\| {re.escape(unit)} \| {NUM} \| {NUM} \|", t)
                    self.assertAlmostEqual(c, float(sxy / len(x) * k), places=6)
                    self.assertLess(abs(rr - r), 0.00501)

    def test_layers(self):
        A, a, B, b = [10, 12, 12, 14], [2, 1, 3, 2], [20, 22, 22, 24], [5, 4, 6, 5]
        for h in (b, [v + 2 for v in b]):
            with self.subTest(hot_acc=h):
                t = expand("CH-12/s-layer", hot_acc=h)
                self.assertLess(abs(got(rf"右上がりに見え、相関係数は{NUM}になる", t)[0] - corr(A + B, a + h)), 0.00501)
                mx, my, sxy, _, _ = sums(A + B, a + h)
                between = 0
                for lab, X, Y in (("涼しい日が", A, a), ("暑い日が", B, h)):
                    gx, gy, inner, _, _ = sums(X, Y)
                    self.assertEqual(inner, 0)
                    v = got(rf"{lab}\(?{NUM}\)?×\(?{NUM}\)?×{NUM}＝{NUM}", t)
                    self.assertEqual(v, [float(gx - mx), float(gy - my), len(X), float((gx - mx) * (gy - my) * len(X))])
                    between += (gx - mx) * (gy - my) * len(X)
                self.assertEqual(between, sxy)            # 群の中（0）＋群の間＝合わせた積の和
                self.assertEqual(got(rf"合わせて{NUM}。合わせた積の和も{NUM}である", t), [float(sxy)] * 2)

    def test_reverse(self):
        """群の中＋群の平均のずれ＝合わせた積の和（逆転する例。BLK-B-12-10・32）。ずれの側は群の平均から別に求める"""
        ds = load_yaml(datasets.PATH)
        A, a, B, b = (ds[k]["values"] for k in ("hr_a", "sc_a", "hr_b", "sc_b"))
        t = expand("CH-12/s-layer")
        mx, my, whole, _, _ = sums(A + B, a + b)
        parts = [sums(X, Y) for X, Y in ((A, a), (B, b))]
        between = sum((g[0] - mx) * (g[1] - my) * len(X) for g, X in zip(parts, (A, B)))
        v = got(rf"群の中の積の和は{NUM}と{NUM}で合計{NUM}、群の平均のずれから来る分は{NUM}で、合わせると{NUM}になる", t)
        self.assertEqual(v, [parts[0][2], parts[1][2], parts[0][2] + parts[1][2], between, whole])

    def test_partial(self):
        z = [1, 2, 3, 4, 5]
        for x, y in (([5, 5, 7, 11, 12], [35, 30, 55, 60, 70]), ([6, 6, 8, 12, 13], [40, 35, 60, 65, 75])):
            with self.subTest(x=x):
                t = expand("CH-12/s-partial", ad5=x, sale5=y)
                rest = []
                for v in (x, y):                          # z の直線で見込める分を引いた残りを、ここで作る
                    mz, mv, szv, szz, _ = sums(z, v)
                    rest.append([F(q) - mv - szv / szz * (c - mz) for c, q in zip(z, v)])
                p = corr(*rest)
                self.assertLess(abs(got(rf"残りどうしの相関係数は、[^≒]*≒{NUM}である", t)[0] - p), 0.00501)
                self.assertLess(abs(got(rf"残りどうしの相関係数と同じ{NUM}になる", t)[0] - p), 0.00501)
                self.assertEqual(got(rf"掛けて足すと{NUM}、残りの2乗の和は広告費が{NUM}、売上が{NUM}になる", t),
                                 [float(sum(u * w for u, w in zip(*rest))), float(sum(u * u for u in rest[0])), float(sum(w * w for w in rest[1]))])
                rows = re.findall(rf"^\| {NUM} \| [^|]*＝{NUM} \| [^|]*＝{NUM} \|$", t, re.M)
                self.assertEqual([[float(c.replace("−", "-")) for c in r] for r in rows], [[c, float(u), float(w)] for c, u, w in zip(z, *rest)])


class TestDotsFigure(unittest.TestCase):
    """確かめる対象：点を打つ図（figures.dots）の点の位置と、組にできないときの止め。
    想定する故障：x と y の個数が違うのに、短い方に合わせて黙って打つ／重なった点が1つに見える／目盛りの外に点が出る。
    既存との違い：validate_figures は図の数が本文にあるかを見る。位置と個数は見ない"""

    def _svg(self, x, y):
        import figures
        return figures.dots({"type": "dots", "panels": [{"x": "x", "y": "y", "groups": [{"x": x, "y": y}]}]})

    def test_points(self):
        s = self._svg([1, 2, 3, 3], [10, 30, 20, 20])
        pts = [(float(a), float(b)) for a, b in re.findall(r'<circle cx="([\d.]+)" cy="([\d.]+)"', s)]
        self.assertEqual(len(pts), 3)
        self.assertIn("2個", s)
        (x1, y1), (x2, y2), (x3, y3) = sorted(pts)
        self.assertAlmostEqual(x2 - x1, x3 - x2, delta=0.2)
        self.assertAlmostEqual(y1 - y3, y3 - y2, delta=0.2)   # 上ほど y が小さい（10・20・30 が等間隔）
        self.assertGreater(y1, y2)
        with self.assertRaises(ValueError):
            self._svg([1, 2, 3], [1, 2])


def line(x, y):
    """（切片, 傾き, 残差の2乗の和）。傾きは点の組すべての (xⱼ−xᵢ)(yⱼ−yᵢ) の和を (xⱼ−xᵢ)² の和で割る（平均も偏差も使わない同じ値の出し方）"""
    x, y = [F(str(v)) for v in x], [F(str(v)) for v in y]
    prs = [(i, j) for i in range(len(x)) for j in range(i)]
    b = sum((x[j] - x[i]) * (y[j] - y[i]) for i, j in prs) / sum((x[j] - x[i]) ** 2 for i, j in prs)
    a = (sum(y) - b * sum(x)) / len(x)
    return a, b, sum((v - a - b * u) ** 2 for u, v in zip(x, y))


class TestRegressionText(unittest.TestCase):
    """第13章。気温とアイスを、条件を満たす別の値にも替える。最小であることは、係数を少し動かすと2乗の和が増えることで見る"""

    def test_line_and_r2(self):
        x = [20, 22, 24, 26, 28]
        for y, hot, mid in (([30, 34, 35, 40, 41], 30, 51), ([31, 34, 33, 40, 42], 30, 45), ([29, 34, 35, 40, 42], None, None)):   # 猛暑日・真ん中の日も、条件に合う値にずらす
            with self.subTest(y=y):
                a, b, sse = line(x, y)
                for da, db in ((F(1, 10), 0), (-F(1, 10), 0), (0, F(1, 100)), (0, -F(1, 100)), (F(-24, 100), F(1, 100))):
                    self.assertGreater(sum((v - a - da - (b + db) * u) ** 2 for u, v in zip(map(F, x), y)), sse)
                _, _, _, _, syy = sums(x, y)
                self.r2(x, y, syy, sse)
                if hot is None:                       # 傾きも変わる値。13.2 の猛暑日の条件には合わないので、13.4 だけで見る
                    continue
                t = expand("CH-13/s-ols", tmp5=x, ice5=y, hot_i=hot, far_mid=mid)
                self.assertEqual(got(rf"回帰直線は \*\*ŷ＝{NUM}＋{NUM}x\*\*", t), [float(a), float(b)])
                self.assertEqual(got(rf"\| 2乗の和 \| {NUM} \| {NUM} \|", t), [sum((v - 12 - u) ** 2 for u, v in zip(x, y)), float(sse)])

    def r2(self, x, y, syy, sse):
        t = expand("CH-13/s-r2", tmp5=x, ice5=y)
        self.assertEqual(got(rf"偏差の2乗の和は{NUM}で、ちょうど{NUM}＋{NUM}になる", t), [float(syy), float(syy - sse), float(sse)])
        self.assertLess(abs(got(rf"≒\*\*{NUM}\*\*", t)[0] - float(1 - sse / syy)), 0.00501)

    def test_outlier_and_swap(self):
        """外れた1日を加えた直線（13.2）と、x と y を入れ替えた直線（13.3）"""
        d = {k: v["values"] for k, v in load_yaml(datasets.PATH).items() if "values" in v}
        t = expand("CH-13/s-ols")
        v = got(rf"（{NUM}℃）で{NUM}個だった日を加える\*\*：傾きは{NUM}から{NUM}になる", t)
        self.assertEqual(v[2:], [float(line(d["tmp5"], d["ice5"])[1]), float(line(d["tmp5"] + [v[0]], d["ice5"] + [v[1]])[1])])
        t = expand("CH-13/s-coef")
        a, b, _ = line(d["sal4"], d["vis4"])
        self.assertEqual(got(rf"切片は{NUM}で、{NUM}＋{NUM}×{NUM}＝{NUM}（十人）", t), [float(a), float(a), float(b), max(d["sal4"]), float(a + b * max(d["sal4"]))])



def moving(x, m):
    c = [F(0)]
    for v in x:
        c.append(c[-1] + F(str(v)))
    return [(c[i + m] - c[i]) / m for i in range(len(x) - m + 1)]


def acf(x, k):
    """自己相関（偏差を作らず、積の和 Σxₜxₜ₊ₖ から出す）"""
    x = [F(str(v)) for v in x]; n = len(x); m = sum(x) / n
    return float((sum(a * b for a, b in zip(x, x[k:])) - m * (sum(x[:n - k]) + sum(x[k:])) + (n - k) * m * m) / (sum(v * v for v in x) - n * m * m))


class TestTimeSeries(unittest.TestCase):
    """第14章（時系列）の本文の数と、描くときに計算する図の点（移動平均・自己相関）。
    想定する故障：窓が1つずれる・中央と後方を取り違える・自己相関を、ずらした2列の相関係数や組の数で割った平均にする。
    図の点は {{val}} でないので、build の「図の数は本文にある」にも成立条件にもかからない"""
    # 4週とも平均は同じだけ増え、曜日の形は少しずつ違う（成立条件を満たす別の記録）
    ALT = [20, 17, 20, 21, 25, 35, 30, 21, 18, 19, 23, 26, 37, 31, 20, 22, 20, 22, 27, 38, 33, 23, 20, 22, 24, 27, 39, 34]

    def test_text(self):
        x = self.ALT
        t = expand("CH-14/s-ma", day28=x)
        self.assertIn(f"({x[0]}＋{x[1]}＋{x[2]})÷3＝{moving(x, 3)[0]}", t)
        self.assertIn(f"÷3＝約{float(moving(x, 3)[2]):.1f}", t)
        self.assertIn("4日目から25日目までの22日分", t)
        t = expand("CH-14/s-acf", day28=x, acf6=[3, 9, 6, 3, 9, 6])
        r7, r14 = re.search(rf"ラグ7が約{NUM}で.*ラグ14も約{NUM}の山", t).groups()
        self.assertEqual((r7, r14), (f"{acf(x, 7):.2f}", f"{acf(x, 14):.2f}"))
        self.assertIn("3, 9, 6, 3, 9, 6の、ラグ1〜3", t)
        for k, v in zip((1, 2, 3), re.findall(rf"\| [123] \| \d組で{NUM} \| {NUM} \|", t)):
            self.assertAlmostEqual(float(v[1].replace("−", "-")), acf([3, 9, 6, 3, 9, 6], k), 9)
        # 候補の例：短い候補（5か月）は、2倍のラグも山なのに、折れ線を3月から進むと外れる。毎年くり返す12か月だけが当たる
        base, *high = map(int, re.search(r"ふだんの月が(\d+)、1月が(\d+)、3月が(\d+)、8月が(\d+)の売上が4年続くと、5か月も候補", t).groups())
        year = [base] * 12; year[0], year[2], year[7] = high
        m = year * 4; r = [1] + [acf(m, k) for k in range(1, 34)]
        peak = lambda k: r[k] > 0 and r[k] > max(r[k - 1], r[k + 1]) + 1e-9
        cand = [k for k in range(2, 17) if peak(k) and peak(2 * k)]
        self.assertIn(5, cand); self.assertGreater(m[2 + 5], base); self.assertGreater(m[2 + 10], base); self.assertEqual(m[2 + 15], base)
        self.assertEqual([k for k in cand if all(m[i] > base for s in (0, 2, 7) for i in range(s, 48, k))], [12])
        t = expand("CH-14/s-growth", day28=x)
        w = [sum(x[7 * k:7 * k + 7]) for k in range(4)]
        self.assertIn(f"約{(w[1] / w[0] - 1) * 100:.1f}%増", t)
        self.assertIn(f"3週目からなら約{(w[3] / w[2] - 1) * 100:.1f}%増", t)

    def test_figure_points(self):
        import figures
        x = self.ALT
        got = [pts for _, pts in figures._dots_groups({"groups": [{"y": x, "ma": 7}, {"y": x, "ma": 7, "place": "back"}, {"y": x, "acf": 16}]})]
        mid, back, r = got
        want = [float(v) for v in moving(x, 7)]
        for pts, first in ((mid, 4), (back, 7)):
            self.assertEqual([p[0] for p in pts], [first + i for i in range(22)])
            for (_, a), b in zip(pts, want):
                self.assertAlmostEqual(a, b, 9)
        for (k, a), j in zip(r, range(1, 17)):
            self.assertEqual(k, j); self.assertAlmostEqual(a, acf(x, j), 9)
        with self.assertRaises(ValueError):
            figures._dots_groups({"groups": [{"y": x, "ma": 6}]})       # 幅が偶数なら、中央には置けない


if __name__ == "__main__":
    unittest.main()
