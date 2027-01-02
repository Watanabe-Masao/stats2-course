"""教科書の問いの答えを、書き出した問いの数から独立に計算し直して照らす（issue 855。試験の照らし表の順3）。

確かめる対象：章の問い（::: check）と答え（::: toggle）のうち、答えに計算した数（{{val:}}）か手で書いた数がある全部。答えの途中式・値・結論が、
  問いの数（問いに無ければ、問いが指すデータの値）から、この試験の中で別に計算した数と同じ形で出ること。
想定する故障：答えの数は {{val}} でデータとつながっているが、式が別のデータ・別の量を指す（第9章 R9B-02：問7 の商品B の変動係数を
  商品A のデータで求めた。第8章で「中央値は」の式を max にしても build が通った。照らし表の M03）。結論の向きを逆に書く（M15）。
見つけ方：問いごとに小さな計算（ORACLES）を1つ持つ。build の {{val}} の式は使わない（独立性）。statistics も使わず、分数で計算する。
  答えに {{val}} か、問いにない手で書いた数（build/book.py の answer_new_numbers）がある問いが ORACLES にも EXEMPT にもなければ落ちる
  （足し忘れを止める。仕組みから試験を導く「足すとき」の5。手で書いた数は issue 846 の B1 で足した）。答えの中で置いた仮の数（例の値）は
  入力とし、そこから出す数を計算する
既存との違い：build/stat_words.py は「中央値は{{val}}」の形の所だけを、語ごとに見る。ここは問いごとに、答えの全部の数と結論を見る。
  第9章の問7・問9 は、前の tests/test_review_variants.py の test_ch09_answers_recomputed をここへ移した（同じ故障を2か所で見ない）。
確かめられないこと：答えの文の言い切り・理由の正しさ（数でない所）、問いが求めた項目が全部あるか（照らし表の E2）。
"""
from __future__ import annotations

import itertools
import math
import re
import sys
import unittest
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "build"))

import datasets  # noqa: E402
import section_refs  # noqa: E402
from model import parse_blocks, walk  # noqa: E402

BOOK = ROOT / "content" / "textbook"


def pairs():
    """(問いの印, 問いの書き出し, 答えの書き出し, 答えの原本, 題つきの問いの原本)。印は「CH-08/s-review#問2（計算）」"""
    out = []
    for f in sorted(BOOK.glob("CH-*/*.md")):
        raw = section_refs.read_text(f)   # {{sec:…}} を番号に開いて読む
        blocks, _ = parse_blocks(raw, str(f))
        top = [b for b in blocks if not (b.kind == "line" and not b.text.strip())]
        for j, b in enumerate(top):
            if b.kind != "container" or b.name != "check" or j + 1 >= len(top) or top[j + 1].name != "toggle":
                continue
            q = "\n".join(x.text for x in walk(b.inner))
            a = "\n".join(x.text for x in walk(top[j + 1].inner))
            key = f"{f.parent.name}/{f.stem}#{b.title}"
            out.append((key, datasets.expand_text(q, key), datasets.expand_text(a, key), a, b.title + "\n" + q))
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
    return [f"約{float(mean(v)):.1f}人", f"{num(min(v))}人から{num(max(v))}人", f"先月の{len(v)}日"]


def o_ch02_parameter(q, a):
    # 母数（全部の値の平均）と、選んだ2店の平均（第2章 2.2）。値は問いの文から読む
    x = listed(q, r"廃棄数は([\d, ]+)個")
    out = [f"({'＋'.join(num(v) for v in x)})÷{len(x)}＝{num(sum(x))}÷{len(x)}＝**{num(mean(x))}個**"]
    for i, j in ((0, 1), (2, 3)):
        out.append(f"({num(x[i])}＋{num(x[j])})÷2＝**{num((x[i] + x[j]) / 2)}個**")
    return out


def o_ch02_r2(q, a):
    # 3店の母数と、2店の選び方の全部（第2章 2.5 問2）。母数と同じになる組を数える
    x = listed(q, r"（百人）は([\d, ]+)で")
    m = mean(x)
    pairs_ = [(0, 1), (0, 2), (1, 2)]
    out = [f"({'＋'.join(num(v) for v in x)})÷{len(x)}＝**{num(m)}**（百人）"]
    out += [f"{num(x[i])}と{num(x[j])}なら**{num((x[i] + x[j]) / 2)}**" for i, j in pairs_]
    same = [(i, j) for i, j in pairs_ if (x[i] + x[j]) / 2 == m]
    assert len(same) == 1
    out.append(f"{num(x[same[0][0]])}と{num(x[same[0][1]])}を選んだときだけ同じになる")
    return out


def o_ch03_r2(q, a):
    # 比べた差と、同じ大きさどうしの差（第3章 3.4 問2）。データは問いの前の表（tag_*）
    bo, bf, so, sf = D("tag_big_on"), D("tag_big_off"), D("tag_small_on"), D("tag_small_off")
    on, off = (sum(bo) + sum(so)) / (len(bo) + len(so)), (sum(bf) + sum(sf)) / (len(bf) + len(sf))
    return [f"({num(sum(bo))}＋{num(sum(so))})÷{len(bo) + len(so)}＝{num(on)}", f"({num(sum(bf))}＋{num(sum(sf))})÷{len(bf) + len(sf)}＝{num(off)}",
            f"比べた差は**{num(on - off)}**万円", f"{num(mean(bo))}−{num(mean(bf))}＝**{num(mean(bo) - mean(bf))}**",
            f"{num(mean(so))}−{num(mean(sf))}＝**{num(mean(so) - mean(sf))}**", f"{len(bo) + len(so)}店のうち{len(bo)}店"]


def o_ch03_r3(q, a):
    # 交絡かどうか（第3章 3.4 問3）。表のデータ（tag_*）から、入れた店の数と大きい店の数、全部の店の数
    bo, bf, so, sf = D("tag_big_on"), D("tag_big_off"), D("tag_small_on"), D("tag_small_off")
    return [f"{len(bo) + len(so)}店のうち{len(bo)}店", f"{len(bo) + len(bf) + len(so) + len(sf)}店の表だけでは"]


def o_ch04_q1(q, a):
    # Σ を書き下す（第4章 4.2）。値は問いの文から読み、datasets を使わない。Σ(xᵢ＋2) は 2 も n回足す
    m = re.search(r"販売数が(.+?)個だった", q)
    x = [fr(v) for v in re.findall(r"\d+", m.group(1))]
    s, s2, n = sum(x), sum(v * v for v in x), len(x)
    return [f"＝**{num(s)}**。", "＋".join(num(v * v) for v in x) + f"＝**{num(s2)}**（2乗してから足す）", f"{num(s)}²＝**{num(s * s)}**（足してから2乗する）",
            f"{num(s)}＋2×{n}＝**{num(s + 2 * n)}**", f"{num(s)}＋2＝{num(s + 2)}ではない"]


def _plus(xs) -> str:
    return "＋".join(num(v) for v in xs)


def o_ch04_subscript(q, a):
    # 添字を読む（第4章 4.1）。値は問いの文から読む。x₂＋x₄ を 6x と取り違えない
    x = listed(q, r"値は([\d, ]+)個")
    n = len(x)
    return [f"n＝**{n}**", f"2日目の値で**{num(x[1])}**", f"4日目の値で**{num(x[3])}**", f"x₂＋x₄＝{num(x[1])}＋{num(x[3])}＝**{num(x[1] + x[3])}**",
            "6xではない", f"n＝{n}番目の値で", f"＝**{num(x[-1])}**"]


def o_ch04_range(q, a):
    # 表の行ごとの和（第4章 4.3）。重み fⱼ を掛けてから足す。Σxⱼ は合計ではない
    # 添字は字の x_j（画面が下付きにする）。ⱼ は iPhone の字体になく離れて見え（#901）、式の $x_j$ は書体が混ざった（#938。2026-12-17）
    x = listed(q, r"値段x_jが([\d, ]+)円")
    f = listed(q, r"f_j＝([\d, ]+)個")
    tot = sum(fi * xi for fi, xi in zip(f, x))
    return [f"Σf_j＝{_plus(f)}＝**{num(sum(f))}個**", "＋".join(f"{num(fi)}×{num(xi)}" for fi, xi in zip(f, x)) + f"＝**{num(tot)}円**",
            f"Σx_j＝{_plus(x)}＝**{num(sum(x))}円**"]


def o_ch04_function(q, a):
    # 関数に入れる・絶対値の和（第4章 4.4）。f(x)＝3x−2 と販売数は問いの文から読む
    m = re.search(r"f\(x\)＝(\d+)x−(\d+)", q)
    c, d = int(m.group(1)), int(m.group(2))
    x = listed(q, r"販売数([\d, ]+)個")
    aa = [fr(v) for v in re.findall(r"a＝(\d+)", q)]
    out = [f"f(4)＝{c}×4−{d}＝**{num(c * 4 - d)}**", f"f(0)＝{c}×0−{d}＝**{num(-d)}**"]
    for k, av in enumerate(aa):
        ds = [abs(v - av) for v in x]
        out.append(("＋".join(f"|{num(v)}−{num(av)}|" for v in x) + "＝" if k == 0 else "") + f"{_plus(ds)}＝**{num(sum(ds))}**")
    return out


def o_ch04_transform(q, a):
    # 合計＝個数×平均と、Σ(xᵢ−x̄)²＝Σxᵢ²−n x̄²（第4章 4.5）
    m = re.search(r"(\d+)日間の1日あたりの販売数（合計を日数で割った数）が(\d+)個", q)
    n1, m1 = int(m.group(1)), int(m.group(2))
    x = listed(q, r"販売数が([\d, ]+)個のとき")
    xb, n = mean(x), len(x)
    sq = [(v - xb) ** 2 for v in x]
    s2 = sum(v * v for v in x)
    return [f"Σxᵢ＝n x̄＝{n1}×{m1}＝**{num(n1 * m1)}個**", f"x̄＝{num(xb)}なので", "＋".join(f"({num(v)}−{num(xb)})²" for v in x) + f"＝{_plus(sq)}＝**{num(sum(sq))}**",
            f"Σxᵢ²＝{num(s2)}なので", f"{num(s2)}−{n}×{num(xb)}²＝{num(s2)}−{num(n * xb * xb)}＝**{num(s2 - n * xb * xb)}**"]


def o_ch04_r1(q, a):
    # 書き下して計算する（第4章 4.7 問1）。Σ(2xᵢ＋1)＝2Σxᵢ＋n
    x = listed(q, r"販売数が([\d, ]+)個")
    n, s1 = len(x), sum(x)
    return [f"Σxᵢ＝{_plus(x)}＝**{num(s1)}**", f"Σxᵢ²＝{_plus(v * v for v in x)}＝**{num(sum(v * v for v in x))}**", f"(Σxᵢ)²＝{num(s1)}²＝**{num(s1 * s1)}**",
            f"2Σxᵢ＋{n}＝2×{num(s1)}＋{n}＝**{num(2 * s1 + n)}**", f"1は{n}回足される", f"x̄＝Σxᵢ÷n＝{num(s1)}÷{n}＝**{num(mean(x))}個**"]


def o_ch04_r2(q, a):
    # 取り違えを見つける（第4章 4.7 問2）。データは問1（cnt5）。誤った Σxᵢ²−x̄² と正しい Σxᵢ²−n x̄²
    x = D("cnt5")
    n, xb, s2 = len(x), mean(x), sum(v * v for v in x)
    d = [v - xb for v in x]
    return [f"{num(s2)}−{num(xb)}²＝{num(s2 - xb * xb)}と計算した", f"引くのはn＝{n}回分の", f"Σxᵢ²−n x̄²＝{num(s2)}−{n}×{num(xb)}²＝**{num(s2 - n * xb * xb)}**",
            f"x̄＝{num(xb)}からの差は" + ", ".join(num(v) for v in d), f"{_plus(v * v for v in d)}＝**{num(sum(v * v for v in d))}**"]


def o_ch04_r3(q, a):
    # L(a)・M(a) に入れる（第4章 4.7 問3）。データは問1（cnt5）
    x = D("cnt5")
    xb = mean(x)
    l2 = [(v - xb + 1) ** 2 for v in x]
    ab = [abs(v - xb) for v in x]
    return [f"L({num(xb)})＝**{num(ss(x))}**", f"L({num(xb - 1)})＝{_plus(l2)}＝**{num(sum(l2))}**", f"M({num(xb)})＝{_plus(ab)}＝**{num(sum(ab))}**"]


def o_ch04_r6(q, a):
    # (Σx)² が Σx² より小さくなる反例（第4章 4.7 問6）。値は問いの文から読む（負の数を含む）
    m = re.search(r"増減が([−\d, ]+)個", q)
    x = [fr(v.replace("−", "-")) for v in re.findall(r"−?\d+", m.group(1))]
    out = [f"(Σxᵢ)²＝({'＋'.join(num(v) for v in x)})²＝**{num(sum(x) ** 2)}**", f"Σxᵢ²＝{_plus(v * v for v in x)}＝**{num(sum(v * v for v in x))}**",
           f"違う日どうしの積（{num(x[0])}×{num(x[1])}）が{'負' if x[0] * x[1] < 0 else '負でない'}"]
    assert len(x) == 2 and sum(x) ** 2 < sum(v * v for v in x)   # 答えの「値が2つで」
    out.append("足してから2乗した方が小さい")
    return out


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


def o_ch11_share(q, a):
    # 11.2 の問い：パンの人数が最も多い年代（列の合計で割る）と、パンの割合が最も高い年代（行の合計で割る）を、データから別に求める
    rows = {"20代": D("buy_20"), "40代": D("buy_40"), "60代": D("buy_60")}
    col = sum(r[2] for r in rows.values())
    most = max(rows, key=lambda k: rows[k][2])
    rate = {k: r[2] / sum(r) * 100 for k, r in rows.items()}
    top = max(rate, key=rate.get)
    return [f"{most}が{num(rows[most][2])}人で最も多い", f"約{round(float(rows[most][2] / col * 100))}%",
            "・".join(f"{k}{num(v)}%" for k, v in rate.items()) + f" で、{top}が最も高い", f"パンを買った{num(col)}人",
            "、".join(f"{k}は{num(sum(rows[k]))}人×{num(rate[k])}%＝{num(sum(rows[k]) * rate[k] / 100)}人" for k in (most, top))]   # (3) 人数＝客の数×割合


def o_ch11_tally(q, a):
    # 11.1 の問い：8人の記録に「60代・パン」の1人を足した表の、行の合計・列の合計・総数を、記録から別に数える
    age, item = list(D("rec8_age")) + [60], list(D("rec8_item")) + [3]
    rows = [age.count(k) for k in (20, 40, 60)]
    cols = [item.count(k) for k in (1, 2, 3)]
    assert sum(rows) == sum(cols) == len(age)
    return [f"60代は{rows[2]}人", f"パンは{cols[2]}人", f"総数は{len(age)}人",
            f"行の合計は{'＋'.join(map(str, rows))}", f"列の合計は{'＋'.join(map(str, cols))}で、どちらも{len(age)}になる", f"記録の人数（{len(D('rec8_age'))}人に1人を足した{len(age)}人）とも等しい"]


def o_ch11_assoc(q, a):
    # 11.3 の問い：カードのあり・なしごとの、レジ袋を買った割合（行の合計で割る）。割合が違えば「関連が見られる」
    y, n = D("bag_yes"), D("bag_no")
    py, pn = F(y[0], sum(y)) * 100, F(n[0], sum(n)) * 100
    out = [f"カードあり{y[0]}÷{sum(y)}＝{num(py)}%", f"カードなし{n[0]}÷{sum(n)}＝{num(pn)}%"]
    out.append("関連が見られる" if py != pn else "関連は見られない")
    # 差は、どちらが高いか（言葉）と人数も一緒に照らす
    out.append(f"カードを{'持たない' if pn > py else '持つ'}人の方が、レジ袋を買った割合が{num(abs(pn - py))}ポイント高い（{sum(n)}人中と{sum(y)}人中）")
    return out


def o_ch11_layer(q, a):
    # 11.4 の問い：店ごとの割合はそのまま、あり・なしの人数を入れ替えて2店を合わせる（人数×割合の和÷人数の和）
    ca, cb = D("camp_a"), D("camp_b")          # [ありで買った, ありの人数, なしで買った, なしの人数]
    ra, na = F(ca[0], ca[1]), F(ca[2], ca[3])  # A店の割合
    rb, nb = F(cb[0], cb[1]), F(cb[2], cb[3])
    ya, yb, xa, xb = ca[3], cb[3], ca[1], cb[1]  # 入れ替えた人数：あり A=元のなし、なし A=元のあり
    yes, no = ya * ra + yb * rb, xa * na + xb * nb
    pyes, pno = yes / (ya + yb) * 100, no / (xa + xb) * 100
    was_yes, was_no = F(ca[0] + cb[0], ca[1] + cb[1]), F(ca[2] + cb[2], ca[3] + cb[3])   # もとの表の、合わせた割合
    same = (pyes > pno) == (ra > na) == (rb > nb)
    return [f"A店{ya}人×{num(ra * 100)}%＝{num(ya * ra)}人", f"B店{yb}人×{num(rb * 100)}%＝{num(yb * rb)}人",
            f"{num(yes)}÷{ya + yb}≒{round(float(pyes))}%", f"A店{xa}人×{num(na * 100)}%＝{num(xa * na)}人",
            f"B店{xb}人×{num(nb * 100)}%＝{num(xb * nb)}人", f"{num(no)}÷{xa + xb}≒{round(float(pno))}%",
            ("もとの表とは逆に" if (pyes > pno) != (was_yes > was_no) else "もとの表と同じく") + f"、合わせても{'あり' if pyes > pno else 'なし'}の方が高く",
            "店ごとの向きと同じ" if same else "店ごとの向きと逆",
            f"合わせた差は約{round(float(pyes - pno))}ポイントで、店ごとの差（どちらも{num((ra - na) * 100)}ポイント）よりずっと大きい" if ra - na == rb - nb and pyes - pno > 3 * (ra - na) * 100 else "店ごとの差の言い方が合わない"]


def o_ch11_rv1(q, a):
    # 11.5 の問1：2つの並びを組ごとに数え、行の合計・列の合計・総数を別に数える
    g, c = D("rv_grade"), D("rv_club")
    cell = {(i, j): sum(1 for x, y in zip(g, c) if (x, y) == (i, j)) for i in (1, 2) for j in (1, 2)}
    rows, cols = [cell[1, 1] + cell[1, 2], cell[2, 1] + cell[2, 2]], [cell[1, 1] + cell[2, 1], cell[1, 2] + cell[2, 2]]
    return [f"1年は運動部{cell[1, 1]}人・文化部{cell[1, 2]}人", f"2年は運動部{cell[2, 1]}人・文化部{cell[2, 2]}人",
            f"1年{rows[0]}人・2年{rows[1]}人", f"運動部{cols[0]}人・文化部{cols[1]}人",
            f"{rows[0]}＋{rows[1]}も{cols[0]}＋{cols[1]}も{len(g)}で、生徒の人数（{len(g)}人）とも等しい"]


def o_ch11_rv2(q, a):
    # 11.5 の問2：40代の弁当を、行・列・総数で割る
    t = [D("buy_20"), D("buy_40"), D("buy_60")]
    x = t[1][0]
    dens = [sum(t[1]), sum(r[0] for r in t), sum(map(sum, t))]
    out = [f"{x}÷{d}＝{num(F(x, d) * 100)}%" for d in dens]
    # 章のはじめの問いへの答え（EXT-07）：弁当を選んだ割合（行）が最も高い年代と、弁当を買った人の内訳（列）で最も多い年代。取り違えると落ちる
    ages = ("20代", "40代", "60代")
    row = [F(r[0], sum(r)) * 100 for r in t]
    col = [F(r[0], dens[1]) * 100 for r in t]
    top, most = row.index(max(row)), col.index(max(col))
    out += ["・".join(f"{k}{num(v)}%" for k, v in zip(ages, row)) + f" で、{ages[top]}が最も高い",
            f"{ages[most]}が{num(col[most])}% で最も多く、{ages[top]}は約{round(float(col[top]))}%"]
    return out


def o_ch11_rv3(q, a):
    # 11.5 の問3：日ごとの合計で割った L の割合。同じなら「関連は見られない」
    w, h = D("rv_wk"), D("rv_hd")
    pw, ph = F(w[1], sum(w)) * 100, F(h[1], sum(h)) * 100
    return [f"平日は{w[1]}÷{sum(w)}＝{num(pw)}%", f"休日は{h[1]}÷{sum(h)}＝{num(ph)}%",
            "関連は見られない" if pw == ph else "関連が見られる"]


def o_ch11_rv4(q, a):
    # 11.5 の問4：組ごとの割合、合わせた割合（合格の和÷人数の和）、どちらの組に多いか
    ca, cb = D("rv_ca"), D("rv_cb")   # [あり合格, あり人数, なし合格, なし人数]
    pct = lambda x, y: num(F(x, y) * 100)  # noqa: E731
    yes, no = F(ca[0] + cb[0], ca[1] + cb[1]), F(ca[2] + cb[2], ca[3] + cb[3])
    out = [f"A組はあり{pct(ca[0], ca[1])}%・なし{pct(ca[2], ca[3])}%", f"B組はあり{pct(cb[0], cb[1])}%・なし{pct(cb[2], cb[3])}%",
           f"ありは{ca[0] + cb[0]}÷{ca[1] + cb[1]}＝{num(yes * 100)}%", f"なしは{ca[2] + cb[2]}÷{ca[3] + cb[3]}＝{num(no * 100)}%",
           f"補習を受けた{ca[1] + cb[1]}人のうち{max(ca[1], cb[1])}人が{'B' if cb[1] > ca[1] else 'A'}組",
           f"受けなかった{ca[3] + cb[3]}人のうち{max(ca[3], cb[3])}人が{'A' if ca[3] > cb[3] else 'B'}組"]
    if F(ca[0], ca[1]) > F(ca[2], ca[3]) and F(cb[0], cb[1]) > F(cb[2], cb[3]):
        out.append("どちらの組もありが高い")
    out.append("なしが高くなる" if no > yes else "ありが高くなる")
    return out



def o_ch11_rv5(q, a):
    # 11.5 の問5：報告の%（整数に四捨五入）と合う元の人数を全部並べ、4つの文がどの場合も成り立つかを見る。答えの例の「言える」「言えない」と比べる
    pct, ans, came = ([int(v) for v in D(k)] for k in ("lib_pct", "lib_ans", "lib_came"))
    fits = [[F(100 * x, n) for x in range(n + 1) if math.floor(F(100 * x, n) + F(1, 2)) == p] for p, n in zip(pct, ans)]
    h, u, w = fits
    gaps = [z - x for x in h for z in w]
    whole = [F(ans[2] * z / 100 + k, came[2]) * 100 for z in w for k in range(came[2] - ans[2] + 1)]   # 答えなかった人のうち k 人が借りた
    sure = [all(len({x, y, z}) > 1 for x in h for y in u for z in w), all(x == y for x in h for y in u),
            all(g == pct[2] - pct[0] for g in gaps), all(math.floor(v + F(1, 2)) == pct[2] for v in whole)]
    assert any(x == y for x in h for y in u), "高校生と大学生は、違うと決まる（「決められない」にならない）"
    out = [f"({i + 1}) {'言える' if ok else '言えない'}。" for i, ok in enumerate(sure)]
    out.append("言えるのは" + "".join(f"({i + 1})" for i, ok in enumerate(sure) if ok) + "だけ")
    # (3) の理由：答えた人数が書いてあるので、差は合う人数の組の分だけの候補に絞れる。範囲で「までしか分からない」と言うと誤り（EXT-1005-01）
    assert min(gaps) > 0 and "までしか" not in a
    m = re.search(r"高校生(\d+)人（[^）]*）・社会人(\d+)人（[^）]*）ならちょうど(\d+)ポイントだが、高校生(\d+)人（[^）]*）・社会人(\d+)人", a)
    x1, z1, _, x2, z2 = map(int, m.groups())
    hi, wo = (lambda x: F(100 * x, ans[0])), (lambda z: F(100 * z, ans[2]))
    assert {hi(x1), hi(x2)} <= set(h) and {wo(z1), wo(z2)} <= set(w), "報告の%と合わない人数を例にしている"
    assert wo(z1) - hi(x1) == pct[2] - pct[0] != wo(z2) - hi(x2)
    out += [f"高校生{x1}人（{num(hi(x1))}%）・社会人{z1}人（{num(wo(z1))}%）ならちょうど{num(wo(z1) - hi(x1))}ポイント",
            f"高校生{x2}人（約{float(hi(x2)):.1f}%）・社会人{z2}人（{num(wo(z2))}%）なら約{float(wo(z2) - hi(x2)):.1f}ポイント"]
    # (4) の決め手：答えなかった人のうち借りた人数だけが分かっても、来た人全体の%（整数）が決まらない場合がある（EXT-1005-02）
    settled = all(len({math.floor(F(100 * (z * ans[2] / 100 + k), came[2]) + F(1, 2)) for z in w}) == 1 for k in range(came[2] - ans[2] + 1))
    out += [f"答えた{ans[2]}人の中の割合", f"答えなかった{came[2] - ans[2]}人",
            "答えなかった人が借りたかどうかが分かれば決まる" if settled else "答えなかった人も含めて、借りた人の数が分かれば決まる"]
    # (2) の例：同じになる組と、違う組
    x, y, x3, y2 = map(int, re.search(r"(\d+)人と(\d+)人なら、どちらも約[\d.]+% で同じだが、(\d+)人と(\d+)人なら、", a).groups())
    un = lambda v: F(100 * v, ans[1])  # noqa: E731
    assert x == x3 and hi(x) in h and {un(y), un(y2)} <= set(u) and hi(x) == un(y) != un(y2)
    # 候補は、報告の%と合う人数の全部を挙げる（S11b-01：手順を教えるので、抜けや余分を止める）
    k = lambda v, n: "・".join(str(int(p * n / 100)) for p in v) + "人"  # noqa: E731
    return out + [f"どちらも約{float(hi(x)):.1f}%", f"大学生が約{float(un(y2)):.1f}%", f"高校生{ans[0]}人なら{k(h, ans[0])}、大学生{ans[1]}人なら{k(u, ans[1])}",
                  f"社会人{ans[2]}人で{pct[2]}% になるのは{k(w, ans[2])}"]


def o_ch07_q2(q, a):
    x = listed(q, r"30人の得点([\d, ]+)を")
    n = len(x)
    cnt = [sum(1 for v in x if lo <= v < lo + 10) for lo in range(30, 100, 10)]
    c89, below80 = cnt[5], sum(1 for v in x if v < 80)
    s1 = sum(c * (lo + 5) for c, lo in zip(cnt, range(30, 100, 10)))
    return [f"30〜40から順に{', '.join(map(str, cnt))}", f"80〜90は{c89}人、相対度数は{c89}÷{n}≒**{c89 / n:.2f}**",
            f"80点未満は{below80}人で、{below80}÷{n}≒**{below80 / n:.2f}**", f"合計は{s1}、元の値の合計は{num(sum(x))}",
            f"約{s1 / n:.2f}点と約{float(sum(x)) / n:.2f}点", f"階級値（{30 + 5}・{40 + 5}・…・{90 + 5}）"]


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
            f"{num(mode(x))}が{sum(1 for v in x if v == mode(x))}回出るので最頻値は**{num(mode(x))}**"]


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
            f"＝{num(ss(y))}、データの分散は{num(ss(y))}÷{len(y)}＝{num(ss(y) / len(y))}、データの標準偏差は{num(sy)}と同じ",
            "偏差平方和は" + "＋".join(f"{num(abs(v - mean(y)))}²" for v in y if v != mean(y)) + f"＝{num(ss(y))}"]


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


def o_ch10_q1(q, a):
    # z得点は n で割るデータの標準偏差で割る（第10章 10.1）。標準偏差は分数の ss から math.sqrt で（build の statistics.pstdev を使わない）
    m = re.search(r"店Aが(\d+)個、店Bが(\d+)個", q)
    out, zs = [], {}
    for name, x in (("A", fr(m.group(1))), ("B", fr(m.group(2)))):
        d = D("shop" + name)
        mu, sd = mean(d), math.sqrt(ss(d) / len(d))
        zs[name] = float(x - mu) / sd
        f2 = lambda v: f"{v:.2f}".replace("-", "−")  # noqa: E731
        out.append(f"店{name}はz＝({num(x)}−{num(mu)})÷{f2(sd)}≒**{f2(zs[name])}**")
    low = min(zs, key=zs.get)
    ga, gb = mean(D("shopA")) - fr(m.group(1)), mean(D("shopB")) - fr(m.group(2))
    out.append(f"平均との差は店{'B' if gb > ga else 'A'}の方が大きい（{num(max(ga, gb))}個と{num(min(ga, gb))}個）")
    out.append(f"zは**店{low}の方が小さく**")
    return out


def _zf(d, x, ddof=0):
    """z得点（分数の ss から math.sqrt。ddof＝1 は不偏分散の平方根で割る）"""
    return float(fr(x) - mean(d)) / math.sqrt(ss(d) / (len(d) - ddof))


def _gk(d, k):
    """この本の歪度（k＝3）・尖度（k＝4）。z を分数のまま扱うため、(偏差^k の和÷n)÷(ss÷n)^(k/2)"""
    n = len(d)
    mk = sum((fr(v) - mean(d)) ** k for v in d) / n
    return float(mk) / (float(ss(d) / n) ** (k / 2))


def _chi(d):
    e = sum(d) / len(d)
    return sum((fr(v) - e) ** 2 for v in d) / e


def f2(v, k=2) -> str:
    return f"{v:.{k}f}".replace("-", "−")


def o_ch10_r2(q, a):
    x = listed(q, r"5つの値([\d, ]+)で")
    z = _zf(x, max(x))
    return [f"平均は{num(mean(x))}", f"偏差平方和は{num(ss(x))}", f"≒{f2(math.sqrt(ss(x) / len(x)))}",
            f"≒**{f2(z, 1)}**", f"偏差値は50＋10z≒**{f2(50 + 10 * z, 1)}**"]


def o_ch10_r3(q, a):
    x = listed(q, r"在院日数（日）は([\d, ]+)だった")
    z0, z1 = _zf(x, max(x)), _zf(x, max(x), 1)
    lo, hi = sorted(x)[: len(x) // 2], sorted(x)[len(x) // 2:]
    q1, q3 = median(lo), median(hi)
    fence = q3 + F(3, 2) * (q3 - q1)
    n = len(x)
    assert max(z0, z1) < 3 and max(x) > fence, "問3 の結論（z では外れ値にならず、柵では外れ値）が崩れる"
    return [f"平均は{num(mean(x))}日", f"約{f2(math.sqrt(ss(x) / n), 4)}日", f"約{f2(math.sqrt(ss(x) / (n - 1)), 4)}日", f"z≒**{f2(z0)}**", f"z≒**{f2(z1)}**", "**外れ値にならない**", f"√{n - 1}＝{num(F(math.isqrt(n - 1)))}" if math.isqrt(n - 1) ** 2 == n - 1 else "√",
            f"約{f2((n - 1) / math.sqrt(n))}", f"Q₃＝{num(q3)}", f"四分位範囲{num(q3 - q1)}", f"上の柵は{num(fence)}", "**外れ値になる**"]


def o_ch10_r4(q, a):
    x = D("ret6")
    m = mean(x)
    assert sum((v - m) ** 3 for v in x) == 0 and sorted(x) != sorted(2 * m - v for v in x)
    return [f"{len(x)}つの値{', '.join(map(num, x))}", f"平均{num(m)}", f"偏差{', '.join(num(v - m) for v in x)}", f"3乗の和が{num(sum((v - m) ** 3 for v in x))}",
            f"左には{num(m - min(x))}離れた値が2つ", f"右には{num(max(x) - m)}離れた値が1つ"]


def o_ch10_r5(q, a):
    # 平均・データの分散・歪度・尖度が同じ2つ（R10A-05）。歪度は偏差の3乗の和、尖度は (4乗の平均)÷(2乗の平均)² を分数で
    p, qq = D("pair6a"), D("pair6b")
    n = len(p)
    m = mean(p)
    v = ss(p) / n
    m4 = sum((x - m) ** 4 for x in p) / n
    assert mean(qq) == m and ss(qq) / n == v and sum((x - m) ** 3 for x in p) == 0 == sum((x - m) ** 3 for x in qq)
    assert sum((x - m) ** 4 for x in qq) / n == m4 and sorted(qq) == sorted(2 * m - x for x in p) and sorted(p) != sorted(qq)
    return [f"どちらも平均{num(m)}", f"偏差はPが{', '.join(num(x - m) for x in p)}", f"Qが{', '.join(num(x - m) for x in qq)}",
            f"データの分散はどちらも{num(v)}", f"偏差の3乗の和はどちらも{num(sum((x - m) ** 3 for x in p))}",
            f"偏差の4乗の平均はどちらも{num(m4)}", f"尖度は{num(m4)}÷{num(v)}²＝**{num(m4 / v ** 2)}**",
            f"平均{num(m)}のまわりで左右に折り返した", f"左に{num(m - min(p))}離れた値が1つ", f"右に{num(max(p) - m)}離れた値が2つ"]

def o_ch10_r6(q, a):
    g, e = D("cat4g"), D("cat4a")
    assert all(x == 2 * y for x, y in zip(g, e))
    e0 = sum(g) / len(g)
    return [f"E＝{num(sum(g))}÷{len(g)}＝{num(e0)}", f"差は{', '.join(num(x - e0) for x in g)}", f"2乗して足すと{num(sum((x - e0) ** 2 for x in g))}", f"**{num(_chi(g))}**", f"店Kの{num(_chi(e))}の2倍",
            "**かたよっているとは言えない**"]


def pct(x) -> str:
    return num(fr(x) * 100)


def r1(x) -> str:
    return f"{float(x):.1f}"


# ---- 答えに手で書いた数のある問い（issue 846 の B1）。答えの中で置いた仮の数（例の値）は入力とし、そこから出す数を計算する ----
def o_ch01_q3(q, a):
    n, k = map(int, re.search(r"客(\d+)人に聞いたら、(\d+)人", q).groups())
    return [f"聞いた{n}人のうち{k}人", f"およそ{round(k / n * 10)}割"]


def o_ch01_q4(q, a):
    w, n = map(int, re.search(r"仮に(\d+)割と置いて、(\d+)人", q).groups())
    return [f"{num(F(w * n, 10))}人くらいと見込める"]


def o_ch05_q1(q, a):
    hot, cold = map(int, re.search(r"(\d+)℃ は(\d+)℃ の2倍", q).groups())
    k = (hot + 273.15) / (cold + 273.15)
    f = fr(hot * 9) / 5 + 32
    g = fr(cold * 9) / 5 + 32
    return [f"約{k:.3f}倍", f"℉ では{num(f / g)}倍"]


def o_ch05_q2(q, a):
    h1, h2, ratio, diff = map(int, re.search(r"(\d+)時は(\d+)時の(\d+)倍とは言えないが、(\d+)時間遅い", a).groups())
    assert (ratio, diff) == (h1 // h2 if h1 % h2 == 0 else None, h1 - h2), "置いた時刻から出す比と差が違う"
    return []


def o_ch05_q3(q, a):
    y1, y2 = map(int, re.search(r"西暦(\d+)年は(\d+)年の2倍", q).groups())
    return [f"「{y1}年は{y2}年の{y1 - y2}年後」"]


def o_ch05_q5(q, a):
    n = int(re.search(r"(\d+)人の会員", q).group(1))
    p = fr(re.search(r"平均が([\d.]+)だった", q).group(1))
    return [f"割合{pct(p)}% を表す", f"{n}×{num(p)}＝**{num(n * p)}人**"]


def o_ch05_q6(q, a):
    c1 = [int(x) for x in re.search(r"部門コード([\d・]+)の", a).group(1).split("・")]
    c2 = [int(x) for x in re.search(r"コードを([\d・]+)に付け直す", a).group(1).split("・")]
    return [f"平均すると{num(mean(c1))}になる", f"「{num(mean(c1))}は真ん中の部門」", f"平均は{num(mean(c2))}になり"]


def o_ch06_base(q, a):
    p = fr(re.search(r"同じ「(\d+)%」", q).group(1)) / 100
    m, v = (int(x.replace(",", "")) for x in re.search(r"会員が([\d,]+)人、先月の来店客（人数で数える）が([\d,]+)人", a).groups())
    v2 = int(re.search(r"来店客が([\d,]+)人なら", a).group(1).replace(",", ""))
    hit = m * p
    assert hit == v * p, "会員と来店客の数が同じでなく、同じ人数を指さない"
    return [f"の{num(hit)}人を指す", f"{num(hit)}÷{v2:,}＝{pct(hit / v2)}%"]


def o_ch06_change(q, a):
    x0, x1 = map(int, re.search(r"(\d+)万円から(\d+)万円", q).groups())
    y = fr(re.search(r"前年比(\d+)%", q).group(1)) / 100
    r = F(x1 - x0, x0)
    return [f"差は{num(x1 - x0)}万円", f"増減率は{num(x1 - x0)}÷{x0}＝{num(r)}で{pct(-r)}%減", f"倍率は{x1}÷{x0}＝{num(F(x1, x0))}倍",
            f"倍率{num(y)}のことで、{num(y)}−1＝{num(y - 1)}なので、{pct(1 - y)}%減った"]


def o_ch06_point(q, a):
    p0, p1 = map(int, re.search(r"(\d+)%から(\d+)%に", q).groups())
    return [f"{p1 - p0}ポイント上がった（{p0}%→{p1}%）", f"前の{p0}%に対して{pct(F(p1 - p0, p0))}%上がった（{num(F(p1, p0))}倍になった）"]


def o_ch06_chain(q, a):
    g = fr(re.search(r"ある月に(\d+)%増え", q).group(1)) / 100
    m = (1 + g) ** 2
    return [f"倍率は{num(1 + g)}×{num(1 + g)}＝{num(m)}なので、{pct(m - 1)}%増", f"足した{pct(2 * g)}%より、{num(g)}×{num(g)}＝{num(g * g)}",
            "倍率0.5を1に戻すので、倍率は1÷0.5＝2、つまり100%上げる", "元の値の0.5×1.5＝0.75倍"]


def o_ch06_growth(q, a):
    x0, x1 = (int(v.replace(",", "")) for v in re.search(r"3年前が([\d,]+)人、今年が([\d,]+)人", q).groups())
    m = F(x1, x0)
    g = round(float(m) ** (1 / 3), 10)
    return [f"{x1:,}÷{x0:,}＝{num(m)}", f"{num(fr(g))}×{num(fr(g))}×{num(fr(g))}＝{num(m)}より{num(fr(g))}", f"平均成長率は{pct(fr(g) - 1)}%"]


def o_ch06_index(q, a):
    p20, p23, p25 = map(int, re.search(r"2020年に(\d+)円、2023年に(\d+)円、2025年に(\d+)円", q).groups())
    i1, i2 = F(p25, p20) * 100, F(p25, p23) * 100
    return [f"{p25}÷{p20}×100＝{num(i1)}", f"{p25}÷{p23}×100＝{num(i2)}", f"「2020年の{num(i1 / 100)}倍」", f"「2023年の{num(i2 / 100)}倍」"]


def o_ch06_r2(q, a):
    now, last = map(int, re.search(r"売上全体の(\d+)%だった。昨年は(\d+)%", q).groups())
    big, small = (int(v.replace(",", "")) for v in re.search(r"売上全体が([\d,]+)万円から([\d,]+)万円に", a).groups())
    return [f"{last}%から{now}%は「{now - last}ポイント上昇」", f"{now - last}÷{last}＝{pct(F(now - last, last))}%上昇",
            f"新商品は{num(big * F(last, 100))}万円から{num(small * F(now, 100))}万円に減っている"]


def o_ch06_r3(q, a):
    up, down = (fr(v) / 100 for v in re.search(r"先週(\d+)%値上げし、今週(\d+)%値下げ", q).groups())
    m = (1 + up) * (1 - down)
    back = 1 / (1 + up)
    return [f"倍率は{num(1 + up)}×{num(1 - down)}＝{num(m)}なので、もとの値段より{pct(1 - m)}%安い", f"1÷{num(1 + up)}≒{float(back):.3f}",
            f"約{float((1 - back) * 100):.1f}%の値下げ"]


def o_ch06_r4(q, a):
    n, x0, x1 = map(int, re.search(r"(\d+)年前の(\d+)万人から、今年(\d+)万人", q).groups())
    m = F(x1, x0)
    root = float(m) ** (1 / n)
    say = F(1) - m
    each = say / n
    return [f"{x1}÷{x0}＝{num(m)}", f"約{root:.3f}で、平均成長率は約−{(1 - root) * 100:.1f}%", f"−{pct(say)}%を期間の数で割った",
            f"{num(1 - each)}を{n}回掛けて約{float(1 - each) ** n:.3f}倍"]


def o_ch06_r5(q, a):
    xs = [int(v) for v in re.search(r"商品X：([\d→]+)", q).group(1).split("→")]
    ys = [int(v) for v in re.search(r"商品Y：([\d→]+)", q).group(1).split("→")]
    ix = [num(F(v, xs[0]) * 100) for v in xs]
    iy = [num(F(v, ys[0]) * 100) for v in ys]
    return [f"商品Xの指数は{'・'.join(ix)}、商品Yは{'・'.join(iy)}", f"{num(F(xs[-1], xs[0]))}倍になった商品X",
            f"Xが{xs[-1] - xs[0]}万円、Yが{ys[-1] - ys[0]}万円"] + (["で同じ"] if xs[-1] - xs[0] == ys[-1] - ys[0] else [])


def o_ch06_r6(q, a):
    a0, a1, b0, b1 = map(int, re.search(r"(\d+)から(\d+)に上がった店と、(\d+)から(\d+)に上がった", q).groups())
    assert a1 - a0 == b1 - b0
    d = a1 - a0
    s1, s2 = (int(v) for v in re.findall(r"(\d+)万円の店", a))
    return [f"{d}ポイントの上昇", f"{d}÷{a0}＝{pct(F(d, a0))}%と{d}÷{b0}≒{float(F(d, b0)) * 100:.1f}%", f"{s1}万円の店なら{d}ポイントは{num(F(s1 * d, 100))}万円",
            f"{s2}万円の店なら{num(F(s2 * d, 100))}万円"]


def o_ch06_r7(q, a):
    r0, r1, s0, s1 = (int(v.replace(",", "")) for v in re.search(r"前年の(\d+)%から今年の(\d+)%に上がった。売上は前年([\d,]+)万円、今年([\d,]+)万円", q).groups())
    p0, p1 = s0 * F(r0, 100), s1 * F(r1, 100)
    return [f"前年{s0:,}×{num(F(r0, 100))}＝{num(p0)}万円、今年{s1}×{num(F(r1, 100))}＝{num(p1)}万円で、{num(p0 - p1)}万円（{pct((p0 - p1) / p0)}%）減っている",
            f"利益率は{r1 - r0}ポイント（{pct(F(r1 - r0, r0))}%）上がった", f"売上が{pct(F(s0 - s1, s0))}%減った"]


def o_ch06_r9(q, a):
    rates = [fr(v.replace("＋", "").replace("−", "-")) / 100 for v in re.search(r"4週続けて([＋−\d%・]+)だった", q).group(1).replace("%", "").split("・")]
    avg = sum(rates) / len(rates)
    cum, path = F(1), []
    for r in rates:
        cum *= 1 + r
        path.append(cum)
    line = [(1 + avg) ** k for k in range(1, 5)]
    over = float(line[3] / path[3])
    g = float(path[3]) ** 0.25 - 1
    sh = lambda k: float((path[k] - line[k]) / path[k]) * 100  # noqa: E731
    tot = float((sum(path) - sum(line)) / sum(path)) * 100
    return [f"平均して毎週＋{pct(avg)}%", f"{'×'.join(num(1 + r) for r in rates)}＝{num(path[3])}倍", f"見込みは1.05⁴≒{float(line[3]):.4f}倍",
            f"約{(over - 1) * 100:.1f}%（1.05⁴÷{num(path[3])}≒{over:.3f}）", f"約{g * 100:.2f}%", f"1週後は{num(path[0])}倍・2週後は{num(path[1])}倍・3週後は{num(path[2])}倍",
            f"（{num(line[0])}倍・{num(line[1])}倍・約{float(line[2]):.4f}倍）", f"1週後で{sh(0):.1f}%、3週後で約{sh(2):.1f}%足りず", f"約{tot:.1f}%少ない"]


def o_ch07_r4(q, a):
    n = int(re.search(r"同じ(\d+)日", q).group(1))
    return [f"（{n // 2}番目と{n // 2 + 1}番目の値）"]


def o_ch07_r6(q, a):
    x = D("buy40")
    cnt = [sum(1 for v in x if k <= v < k + 1) for k in range(0, 8)]
    peaks = [k for k in range(8) if cnt[k] > (cnt[k - 1] if k else -1) and cnt[k] >= (cnt[k + 1] if k < 7 else -1)]
    assert len(peaks) == 2, f"山が2つでない：{cnt}"
    p, r = peaks
    return [f"購入額は{p}〜{p + 1}千円と{r}〜{r + 1}千円の2か所に多く", f"元の2つの山（{p}〜{p + 1}千円と{r}〜{r + 1}千円）"]


def o_ch08_q5(q, a):
    m = fr(re.search(r"平均が同じ(\d+)で", q).group(1))
    n = int(re.search(r"それぞれ(\d+)個", q).group(1))
    g1, g2 = re.search(r"A: ?([\d, ]+)と([\d, ]+)。", "A: " + a).groups()
    l1, l2 = ([fr(v) for v in g.split(", ")] for g in (g1, g2))
    assert len(l1) == len(l2) == n and mean(l1) == mean(l2) == m, "置いた2組が問いの条件（個数・平均）に合わない"
    assert max(l1) - min(l1) < max(l2) - min(l2)
    return [f"どちらも平均{num(m)}"]


def o_ch08_q7(q, a):
    m = fr(re.search(r"2年で([\d.]+)倍", q).group(1))
    w = int(re.search(r"配達の(\d+)割", q).group(1))
    g = fr(round(math.sqrt(m), 10))
    return [f"{num(F(w, 10))}分位点", f"g＝√{num(m)}＝{num(g)}倍（1年あたり{pct(g - 1)}% 増）", f"積が{num(m)}"]


def o_ch09_q5(q, a):
    sd = int(re.search(r"標準偏差が(\d+)円", q).group(1))
    unit = 1000
    return [f"**{num(F(sd, unit))}千円**", f"1/{unit * unit}倍で、{sd}²＝{sd * sd}（円²）から**{num(F(sd * sd, unit * unit))}（千円²）**"]


def o_ch09_q8(q, a):
    tm, ts = map(int, re.search(r"平均(\d+)℃、不偏分散の平方根s＝(\d+)℃", q).groups())
    cm, cs = map(int, re.search(r"平均(\d+)人、s＝(\d+)人", q).groups())
    return [f"平均{tm}℃は", f"（{ts}÷{tm}＝{num(F(ts, tm))}）", f"{cs}÷{cm}＝{num(F(cs, cm))}"]


def _xy(x, y):
    """偏差の積の並びと、2乗の和（第12・13章）"""
    x, y = [fr(v) for v in x], [fr(v) for v in y]
    mx, my = mean(x), mean(y)
    return mx, my, [(a - mx) * (b - my) for a, b in zip(x, y)], ss(x), ss(y)


def _pts(q, pat=r"((?:\(−?[\d.]+, −?[\d.]+\))+)"):
    """問いの文の (1, 2)(3, 4)… を読む。並びごとに [(x, y), …]"""
    return [[(fr(a.replace("−", "-")), fr(b.replace("−", "-"))) for a, b in re.findall(r"\((−?[\d.]+), (−?[\d.]+)\)", g)] for g in re.findall(pat, q)]


def _r(p, sx, sy):
    return float(sum(p)) / math.sqrt(sx * sy)


def o_ch12_cov(q, a):
    # 12.2：問いの組から、平均・偏差の積・共分散。千円にすると10倍
    pts, = _pts(q)
    mx, my, p, _, _ = _xy(*zip(*pts))
    c = sum(p) / len(p)
    return [f"来店数が{num(mx)}十人、売上が{num(my)}万円", f"順に{', '.join(num(v) for v in p)}で、和は{num(sum(p))}", f"{num(sum(p))}÷{len(p)}＝{num(c)}",
            f"{num(c)}×10＝{num(c * 10)}"]


def o_ch12_corr(q, a):
    # 12.3：問いにある共分散と分散から。もとの4組（12.2 の問い）からも別に求めて一致を見る
    c, vx, vy = (fr(v) for v in re.search(r"共分散が([\d.]+)、データの標準偏差は来店数が√([\d.]+)、売上が√([\d.]+)だった", q).groups())
    _, _, p, sx, sy = _xy(D("vis4"), D("sal4"))
    r = float(c) / math.sqrt(vx * vy)
    assert abs(r - _r(p, sx, sy)) < 1e-12
    t = num(fr(round(r, 10)))
    return [f"{num(c)}÷(√{num(vx)}×√{num(vy)})＝{t}", f"(2) {t}のまま", f"売上の偏差も標準偏差も{10000 // 1000}倍", "(3) 求められない"]


def o_ch12_layer(q, a):
    # 12.5：4店を合わせた平均・積の和の符号と、2店ずつの相関係数
    g1, g2 = _pts(q)
    mx, my, p, _, _ = _xy(*zip(*(g1 + g2)))
    one = []
    for g in (g1, g2):
        _, _, pp, sx, sy = _xy(*zip(*g))
        one.append(num(fr(round(_r(pp, sx, sy), 10))))
    return [f"値引き率{num(mx)}%、売れた数{num(my)}個", f"順に{', '.join(num(v) for v in p)}で、和は{num(sum(p))}",
            "相関係数は負" if sum(p) < 0 else "相関係数は正", f"2組なので{one[0]}。郊外も{one[1]}"]


def o_ch12_partial(q, a):
    # 12.7：3つの相関係数から。分子と分母を分数で
    xy, z = (fr(v) for v in re.search(r"相関係数は([\d.]+)、気温zとの相関係数は、アイスも飲み物も([\d.]+)だった", q.replace(" ", "")).groups())
    top, bot = xy - z * z, 1 - z * z   # 2つの z との相関が同じなので、√ の中は (1−z²)²
    return [f"({num(xy)}−{num(z)}×{num(z)})", f"＝{num(top)}÷{num(bot)}≒{num(fr(round(float(top / bot), 2)))}"]


def o_ch12_rv1(q, a):
    pts, = _pts(q)
    mx, my, p, sx, sy = _xy(*zip(*pts))
    return [f"平均の点({num(mx)}, {num(my)})", f"順に{', '.join(num(v) for v in p)}で、和は{num(sum(p))}", f"{num(sum(p))}÷{len(p)}＝{num(sum(p) / len(p))}",
            f"広告費が{num(sx)}、売上が{num(sy)}", f"{num(sum(p))}÷√({num(sx)}×{num(sy)})≒{_r(p, sx, sy):.2f}"]


def o_ch12_rv2(q, a):
    # 問1のデータを、実際に替えて計算し直す（広告費を10倍・売上に5を足す・60から引く）
    x, y = D("rv_ad"), D("rv_sa")
    out = []
    for X, Y in (([v * 10 for v in x], y), (x, [v + 5 for v in y]), (x, [60 - v for v in y])):
        _, _, p, sx, sy = _xy(X, Y)
        out.append((sum(p) / len(p), f"{_r(p, sx, sy):.2f}".replace("-", "−")))
    base = _xy(x, y)
    assert out[1][0] == sum(base[2]) / len(x) and out[1][1] == out[0][1] == f"{_r(*base[2:]):.2f}"
    return [f"共分散は10倍の{num(out[0][0])}。相関係数は{out[0][1]}のまま", "共分散も相関係数も変わらない", f"共分散は{num(out[2][0])}、相関係数は{out[2][1]}"]


def o_ch12_rv3(q, a):
    x = [fr(v) for v in (-2, -1, 0, 1, 2)]
    y = [v * v for v in x]
    _, _, p, _, _ = _xy(x, y)
    assert sum(p) == 0
    r = [_r(*_xy(D(f"hr_{k}"), D(f"sc_{k}"))[2:]) for k in "ab"]
    al = _r(*_xy(D("hr_a") + D("hr_b"), D("sc_a") + D("sc_b"))[2:])
    assert f"{r[0]:.2f}" == f"{r[1]:.2f}"
    return [f"2乗の{', '.join(num(v) for v in y)}", f"偏差の積の和が{num(sum(p))}になり", f"どちらのクラスも{r[0]:.2f}", f"合わせると{al:.2f}".replace("-", "−")]


def _line(x, y):
    """（切片, 傾き, 残差）。正規方程式 na＋bΣx＝Σy・aΣx＋bΣx²＝Σxy を解く（本文の偏差の式・statistics は使わない）"""
    x, y = [fr(v) for v in x], [fr(v) for v in y]
    n, sx, sy, sxx, sxy = len(x), sum(x), sum(y), sum(v * v for v in x), sum(a * b for a, b in zip(x, y))
    det = n * sxx - sx * sx
    a, b = (sy * sxx - sx * sxy) / det, (n * sxy - sx * sy) / det
    return a, b, [v - a - b * u for u, v in zip(x, y)]


def _eq(a, b):
    return f"ŷ＝{num(a)}{'＋' if b > 0 else '−'}{num(abs(b))}x"


def _lst(v):
    return ", ".join(num(x) for x in v)


def _sq(e):
    return sum(v * v for v in e)


def o_ch13_coef(q, a):
    b = fr(re.search(r"ŷ＝80＋(\d+)x", q)[1])
    assert "100枚多い日" in q and f"{num(b)}人多い" in q and f"傾きは{num(b / 100)}になる" in q     # (1)・(4) は言える文
    return [f"{num(b)}÷100＝{num(b / 100)}人", "(1) 言える", "(4) 言える"]


def o_ch13_extrap(q, a):
    x, y = D("cut_x"), D("cut_y")
    c, b, e = _line(x, y)
    up = fr(re.search(r"(\d+)円の値下げ", q)[1]) / 10
    assert up > max(x) and [v > 0 for v in e] == [False, True, True, True, False]   # 範囲の外・山の形
    return [_eq(c, b), f"{num(c)}＋{num(b)}×{num(up)}＝{num(c + b * up)}個", f"{num(min(x) * 10)}〜{num(max(x) * 10)}円の外", f"残差が{num(e[-1])}"]


def o_ch13_log(q, a):
    v = [int(x) for x in re.search(r"順に([\d, ]+)個", q)[1].split(",")]
    k = []
    for x in v:                                                  # log を使わず、1になるまで2で割った回数で数える
        n = 0
        while x > 1:
            assert x % 2 == 0
            x //= 2; n += 1
        k.append(n)
    step, = {b - c for c, b in zip(k, k[1:])}                    # 点が1本の直線に乗る（減り方がどの週も同じ）
    assert step == -1 and all(c == 2 * b for c, b in zip(v, v[1:]))
    return [f"順に{_lst(k)}", "傾きは−1", f"対数は{k[-1]}からさらに1減って{k[-1] - 1}", f"2を{k[-1] - 1}回掛けて{v[-1] // 2}個", "外挿"]


def o_ch13_line(q, a):
    pts, = _pts(q)
    e = [y - 1 - x for x, y in pts]
    big = [i + 1 for i, v in enumerate(e) if v == max(e)]
    return [f"1＋5＝{num(1 + 5)}（万円）", f"予測値は{_lst([1 + x for x, _ in pts])}なので、残差は{_lst(e)}（万円）",
            f"{'と'.join(f'{i}日目' for i in big)}で、どちらも見込みより{num(max(e))}万円多く"]


def o_ch13_ols(q, a):
    x, y = D("vis4"), D("sal4")
    c, b, e = _line(x, y)
    mx, my, p, sx, _ = _xy(x, y)
    return [f"偏差の積の和は{num(sum(p))}、来店数の偏差の2乗の和は{num(sx)}", f"来店数が{num(mx)}、売上が{num(my)}", f"b＝{num(sum(p))}÷{num(sx)}＝{num(b)}",
            f"a＝{num(my)}−{num(b)}×{num(mx)}＝{num(c)}", _eq(c, b), f"予測値は{_lst([c + b * v for v in x])}、残差は{_lst(e)}で、和は{num(sum(e))}",
            f"回帰直線は{num(_sq(e))}、ŷ＝1＋xは{num(_sq([v - 1 - u for u, v in zip(x, y)]))}"]


def o_ch13_r2(q, a):
    x, y = D("vis4"), D("sal4")
    e = _line(x, y)[2]
    r2 = 1 - _sq(e) / ss(y)
    r = _r(*_xy(x, y)[2:])
    assert abs(r * r - r2) < 1e-12
    return [f"残差の2乗の和が{num(_sq(e))}、売上の偏差の2乗の和が{num(ss(y))}", f"1−{num(_sq(e))}÷{num(ss(y))}＝{num(r2)}", f"売上の変動の{num(r2 * 100)}%",
            f"{num(fr(round(r, 10)))}² ＝{num(r2)}", "(3) 求められない"]


def o_ch13_rv1(q, a):
    pts, = _pts(q)
    x, y = zip(*pts)
    c, b, e = _line(x, y)
    mx, my, p, sx, sy = _xy(x, y)
    return [f"平均は{num(mx)}分と{num(my)}万円", f"偏差の積の和は{num(sum(p))}、xの偏差の2乗の和は{num(sx)}", f"b＝{num(sum(p))}÷{num(sx)}＝{num(b)}",
            f"a＝{num(my)}＋{num(-b)}×{num(mx)}＝{num(c)}", _eq(c, b), f"残差は{_lst(e)}（万円）", f"残差の2乗の和は{num(_sq(e))}、yの偏差の2乗の和は{num(sy)}",
            f"1−{num(_sq(e))}÷{num(sy)}＝{num(1 - _sq(e) / sy)}", f"{num(c)}−{num(-b)}×7＝{num(c + b * 7)}万円"]


def o_ch13_rv2(q, a):
    x, y = D("wk5"), D("rent5")
    c, b, e = _line(x, y)
    r2 = 1 - _sq(e) / ss(y)
    assert c + b * 20 < 0 and max(x) < 20
    return [f"平均して{num(-b * 10000)}円安い", f"{num(c)}−{num(-b)}×20＝{num(c + b * 20)}", f"{num(min(x))}〜{num(max(x))}分なので外挿", f"決定係数が{num(r2)}なので、{num(r2 * 100)}%",
            f"家賃の変動の{num(r2 * 100)}%を、この{len(x)}つの部屋"]


def o_ch13_rv3(q, a):
    one, two = _pts(a)
    out = []
    for g in (one, two):
        x, y = zip(*g)
        _, b, e = _line(x, y)
        assert sum(e) == 0
        out.append((b, 1 - _sq(e) / ss(y)))
    assert out[1][1] == 1
    return [f"傾きは{num(out[0][0])}、決定係数は{num(out[0][1])}", f"傾きは{num(out[1][0])}で、全部の点が直線に乗る"]


def _moving(x, m):
    """幅 m の移動平均（累積和の差で出す。窓ごとに足し直さない）"""
    c = [F(0)]
    for v in x:
        c.append(c[-1] + fr(v))
    return [(c[i + m] - c[i]) / m for i in range(len(x) - m + 1)]


def _acf(x, k):
    """自己相関（偏差を作らず、もとの値の積の和から出す）"""
    x = [fr(v) for v in x]; n = len(x); m = sum(x) / n
    top = sum(x[t] * x[t + k] for t in range(n - k)) - m * (sum(x[:n - k]) + sum(x[k:])) + (n - k) * m * m
    return top / (sum(v * v for v in x) - n * m * m)


def o_ch14_trend(q, a):
    av, sat = (tuple(int(v) for v in re.findall(r"(\d+)個", s)) for s in re.search(r"週ごとに(.+?)で、土曜は(.+?)だった", q).groups())
    dif, mul = [s - m for m, s in zip(av, sat)], {F(s, m) for m, s in zip(av, sat)}
    assert len(av) == len(sat) == 3 and dif == sorted(set(dif)) and len(mul) == 1                # 差は広がり、倍はそろう
    return ["(5) 割合。", f"差は{'、'.join(f'{d}個' for d in dif)}と広がる", f"どの週も{num(mul.pop())}倍"]


def o_ch14_ma(q, a):
    x = listed(q, r"順に([\d, ]+)だった"); v = _moving(x, 3)
    ok = [t for t in range(2, len(x)) if 4 not in (t - 1, t, t + 1)]      # 4日目が欠けたとき、窓に入らない日
    assert ok == [2]
    return [f"2日目から{len(x) - 1}日目まで、順に{_lst(v)}", f"({'＋'.join(num(t) for t in x[-3:])})÷3＝{num(v[-1])}", f"4〜{len(x)}日目の平均",
            f"中央では{len(x) - 1}日目の値", f"{len(x)}日目は次の日がない", f"(3) {ok[0]}日目だけ", "3日目・4日目・5日目の窓"]


def o_ch14_maread(q, a):
    was, now = (int(v) for v in re.search(r"昨日のちょうど(\d+)人から今日はちょうど(\d+)人", q).groups())
    d = (now - was) * 7                                                   # 合計の差＝今日−7日前
    return [f"平均が{now - was}人上がった", f"{now - was}×7＝{d}人増えた", f"7日前より{d}人多い", "12か月。", "14.3"]


def o_ch14_acf(q, a):
    n, k = (int(v) for v in re.search(r"(\d+)日の記録で、ラグ(\d+)が0\.05", q).groups())
    per3 = [1, 0, 0] * 10                                                 # 3日ごとの波は、ラグ3でも6でも山になり、ラグ6の方が低い
    r = [None] + [_acf(per3, j) for j in range(1, 8)]
    assert r[3] > r[6] > max(r[5], r[7]) and r[3] > max(r[2], r[4])
    up = [t + (6 if t % 7 in (5, 6) else 0) for t in range(60)]           # 強いトレンド＋週の波：ラグ1〜14 が全部正で、もとの記録では高さが下がっていく
    assert all(_acf(up, j) > 0 for j in range(1, 15)) and _acf(up, 14) < _acf(up, 1)
    return [f"足すのは{len(range(n - k))}組しかなく", f"{n}日は{k}日の3回分に足りない", "3日の間隔なら、6日ずらしても重なる"]


def _candidates(x):
    """間隔の候補：自分と2倍のラグがどちらも山で、3回分以上"""
    r = [1] + [_acf(x, k) for k in range(1, len(x) - 1)]
    peak = lambda k: r[k] > 0 and r[k] > max(r[k - 1], r[k + 1])
    return [k for k in range(2, len(x) // 3 + 1) if peak(k) and peak(2 * k)]


def o_ch14_step(q, a):
    x = list(D("day28")); rain, low = (int(v) for v in re.search(r"(\d+)日目（3週目の土曜）だけが、大雨で(\d+)個", q).groups())
    x[rain - 1] = low
    sat = x[5::7]; mean = F(sum(x), len(x))
    assert _candidates(x) == [7] and rain == 20 and [i for i, v in enumerate(sat) if v < mean] == [2]      # 候補は7日だけのまま、外れるのは20日目だけ
    y = ([14, 10, 20, 10, 10, 10, 10, 16] + [10] * 4) * 4                 # 14.5 本文の店（本文の数との照らしは test_two_vars）
    run = y[0::7]
    assert 7 in _candidates(y) and run[3:] == [10] * 4 and all(set(y[s + 7 * k] for k in range(2, 6)) == {10} for s in (2, 7))
    mon = [(7 * k) % 12 + 1 for k in range(7)]
    return [f"{'・'.join(str(d) for d in range(6, 29, 7))}日目は、{'・'.join(num(v) for v in sat)}個で、{rain}日目だけが外れる",
            f"{mon[0]}月、{mon[1]}月、次の年の{mon[2]}月は{'・'.join(num(v) for v in run[:3])}と高いが、その次の{mon[3]}月は{run[3]}で、そのあとの{'・'.join(f'{m}月' for m in mon[4:])}も{run[4]}である"]


def o_ch14_growth(q, a):
    now, was = (int(v) for v in re.search(r"売上は(\d+)万円で、昨日の(\d+)万円", q).groups())
    r = F(now, was) - 1
    assert f"{num(r * 100)}%増えた" in q
    return [f"({now}−{was})÷{was}＝{num(r)}で、{num(r * 100)}%増", "第3章3.1・3.2"]


def o_ch14_rv1(q, a):
    x = D("cof14"); v = _moving(x, 7)
    assert v[-1] - v[0] == 1
    return ["(1) 7日。", f"14−6＝{len(v)}日分（4日目から{3 + len(v)}日目まで）", f"{num(sum(x[:7]))}÷7＝{num(v[0])}杯", f"{num(sum(x[7:]))}÷7＝{num(v[-1])}杯", "1日あたり1杯多く", "この記録からは確かめられない"]


def o_ch14_rv2(q, a):
    x = D("cof14"); w = [x[:7], x[7:]]
    assert len(x) == 14 and all(max(range(7), key=lambda i: s[i]) == 5 and sorted(s)[-1] > sorted(s)[-2] for s in w)
    return [f"前の日より{num(x[6] - x[7])}杯少ない", f"1週目の月曜と比べると{num(x[7] - x[0])}杯多い", f"約{float((sum(w[1]) / sum(w[0]) - 1) * 100):.1f}%多い",
            f"({num(sum(w[1]))}−{num(sum(w[0]))})÷{num(sum(w[0]))}", "ラグ14の自己相関は求められない（14.5）", "7日のちょうど2回分"]


def o_ch14_rv3(q, a):
    x = listed(a, r"作れる。([\d, ]+)なら")
    flat = set(_moving(x, 2))
    assert len(x) == 6 and len(set(x)) == 2 and len(flat) == 1
    y = [3, 1, 4, 1, 5, 9, 2, 3]                                          # 7日目と8日目の平均が同じ ⇔ 1日目と8日目が同じ
    assert _moving(y, 7)[0] == _moving(y, 7)[1] and _moving(y[:7] + [8], 7)[0] != _moving(y[:7] + [8], 7)[1]
    top = _acf([1, 5, 2, 1, 5, 2], 3)
    return [f"({num(x[0])}＋{num(x[1])})÷2＝{num(flat.pop())}", f"2回くり返したときの{num(top)}になる", "上の3組を全部足しても、下の6日分の和の半分まで", "7日目の窓は1〜7日目、8日目の窓は2〜8日目"]


def o_ch14_rv4(q, a):
    n6, n5, y6 = (int(v.replace(",", "")) for v in re.search(r"6月の利用者は([\d,]+)人で、5月の([\d,]+)人.*前年の6月は([\d,]+)人", q).groups())
    up, dn = F(n6, n5) - 1, F(n6, y6) - 1
    return [f"({n6}−{n5})÷{n5}＝{num(up)}", f"({n6}−{y6})÷{y6}＝{num(dn)}", f"{num(-dn * 100)}%少ない", f"5月より{num(up * 100)}%多い"]


# ---- 第15章（場合の数。issue 1034）：式（順列・組合せの公式）を使わず、書き出して数える ----
def _ways(xs, r, order=True, reuse=False, ok=lambda p: True, key=None):
    """xs から r 個を1つずつ順に選んだ列を全部書き出し、同じとみなすもの（key）をまとめた数。order＝False なら順番を区別しない"""
    out = [[]]
    for _ in range(r):
        out = [p + [i] for p in out for i in range(len(xs)) if reuse or i not in p]
    key = key or (lambda p: tuple(p) if order else tuple(sorted(p)))
    return len({key([xs[i] for i in p]) for p in out if ok([xs[i] for i in p])})


def _ints(q, pat):
    return [int(v) for v in re.search(pat, q, re.S).groups()]


def o_ch15_oneway(q, a):
    assert "違う2枚のポスター" in q and "同じポスター2枚" in q and "4人から、研修に行く2人" in q
    pair = _ways("ABCD", 2, order=False)
    return [f"(1) {_ways('PQ', 2)}通り", f"(2) {_ways('PP', 2)}通り", f"(3) {pair}通り", f"同じなら{pair}通り", f"区別して{_ways('ABCD', 2)}通り", "AB・AC・AD・BC・BD・CD"]


def o_ch15_product(q, a):
    b, d = _ints(q, r"弁当が(\d+)種類、飲み物が(\d+)種類")
    both = [(i, j) for i in range(b) for j in range(d)]
    tea = [(i, j) for i, j in both if i > 0 or j == 0]                       # 弁当0は飲み物0（お茶）だけ
    top, k1, n1, k2, n2, wrong = _ints(q, r"1〜(\d+)の番号札で、(\d+)の倍数は(\d+)枚、(\d+)の倍数は(\d+)枚ある。.*?札は(\d+)枚ある")
    A, B = {k for k in range(1, top + 1) if k % k1 == 0}, {k for k in range(1, top + 1) if k % k2 == 0}
    assert (len(A), len(B), len(A) + len(B)) == (n1, n2, wrong)
    return [f"{b}×{d}＝{len(both)}通り", f"{b - 1}×{d}＋1×1＝{len(tea)}通り", f"{b}＋{d}＝{b + d}通り", "と".join(map(str, sorted(A & B))) + "は両方の倍数",
            f"{n1}＋{n2}−{len(A & B)}＝{len(A | B)}枚"]


def o_ch15_perm(q, a):
    n, r = _ints(q, r"違う(\d+)つの商品から(\d+)つ"); m, = _ints(q, r"(\d+)人から、月曜と火曜"); k, = _ints(q, r"(\d+)人全員")
    assert "₇P₂を「7!÷2!」" in q
    assert _ways(range(5), 5) == 120 and math.prod(range(1, 8)) // 2 == math.prod(range(3, 8))   # 7!÷2! は7つから5つ（7×6×5×4×3）
    return [f"₆P₃＝{n}×{n - 1}×{n - 2}＝{_ways(range(n), r)}通り", f"{m}×{m}＝{_ways(range(m), 2, reuse=True)}通り", f"{k}!＝{_ways(range(k), k)}通り",
            f"残す{7 - 2}つの並べ方{7 - 2}!", f"7!÷{7 - 2}!＝7×6＝{_ways(range(7), 2)}になる", "7つから5つを並べる数"]


def o_ch15_comb(q, a):
    n, r = _ints(q, r"\(1\) (\d+)人から、同じ係をする(\d+)人"); r2, = _ints(q, r"\(2\) 8人から、同じ係をする(\d+)人"); x, y = _ints(q, r"赤い札(\d+)枚と白い札(\d+)枚")
    row = _ways("R" * x + "W" * y, x + y)
    one = {_ways(range(n), 1), _ways(range(n), 1, order=False)}
    assert len(one) == 1 and r2 == n - r
    return [f"₈C₂＝8×7÷2＝{_ways(range(n), r, order=False)}通り", f"(2) {_ways(range(n), r2, order=False)}通り。選ばない{n - r2}人", f"{x + y}つの場所から赤の場所を{x}つ",
            f"₆C₂＝6×5÷2＝{row}通り", f"どちらも{one.pop()}通り"]


def _halves(people, size):
    """2組に分ける分け方：(1組目, 2組目) の列と、組を見分けないときの集合"""
    named = {(g, tuple(p for p in people if p not in g)) for g in itertools.combinations(people, size)}
    return len(named), len({frozenset(v) for v in named})


def o_ch15_choose(q, a):
    assert "3桁の番号" in q and "0から始まってもよい" in q and "2種類の飲み物から3本" in q
    nums = [f"{k:03d}" for k in range(1000)]
    return [f"10³＝{len(nums)}通り", f"10×9×8＝{sum(1 for v in nums if len(set(v)) == 3)}通り", f"0・1・2・3本の{_ways('XY', 3, order=False, reuse=True)}通り"]


def o_ch15_cond(q, a):
    assert "6人を3人ずつの2組" in q and "新商品3つと定番3つから2つ" in q
    named, plain = _halves("ABCDEF", 3)
    items = ["新1", "新2", "新3", "定1", "定2", "定3"]
    al, no = _ways(items, 2, order=False), _ways(items, 2, order=False, ok=lambda p: all(v[0] == "定" for v in p))
    new = _ways(items, 2, order=False, ok=lambda p: any(v[0] == "新" for v in p))
    assert al - no == new
    n, win, r, k = _ints(q, r"(\d+)本のくじのうち、(\d+)本が当たりである。9本から(\d+)本を選ぶとき、当たりがちょうど(\d+)本")
    hit = _ways(range(n), r, order=False, ok=lambda p: sum(v < win for v in p) == k)
    return [f"₆C₃＝{named}通り", f"{named}÷2＝{plain}通り", f"はずれの{n - win}本から{r - k}本", f"₃C₁×₆C₃＝{win}×{hit // win}＝{hit}通り", f"₆C₂＝{al}通り", f"₃C₂＝{no}通りを引いて、{new}通り"]


def o_ch15_rv1(q, a):
    n, = _ints(q, r"(\d+)人のサークル")
    a3, c3 = _ways(range(n), 3), _ways(range(n), 3, order=False)
    lead = _ways(range(n), 3, key=lambda p: (p[0], tuple(sorted(p[1:]))))
    pair = _ways(range(n - 1), 2, order=False)
    return [f"₉P₃＝9×8×7＝{a3}通り", f"₉C₃＝{a3}÷{a3 // c3}＝{c3}通り", f"{n}×{n}＝{_ways(range(n), 2, reuse=True)}通り", f"会長は{n}通り", f"残りの{n - 1}人から2人",
            f"9×₈C₂＝9×{pair}＝{lead}通り"]


def o_ch15_rv2(q, a):
    assert "赤い札2枚と白い札1枚" in q
    row = _ways("RRW", 3)
    return [f"6÷2＝{row}通り", "0!は1である", "選ぶ数が0か1のときは同じ数"]


def o_ch15_rv3(q, a):
    p5 = "ABCDE"
    od, sm, re2 = _ways(p5, 2), _ways(p5, 2, order=False), _ways(p5, 2, reuse=True)
    assert [f"({k}) {v}通りになる場面" in q for k, v in ((1, od), (2, sm), (3, re2))] == [True] * 3
    return [f"5×4＝{od}通り", f"{od}÷2＝{sm}通り", f"5×5＝{re2}通り", f"{od}を2で割った{sm}"]


def o_ch15_rv4(q, a):
    x, y, r, wrong = _ints(q, r"新商品(\d+)つと定番(\d+)つの7つから、チラシに載せる(\d+)つ.*?＝(\d+)通りある")
    items = [f"新{i}" for i in range(x)] + [f"定{i}" for i in range(y)]
    cnt = lambda f: _ways(items, r, order=False, ok=lambda p: f(sum(v[0] == "新" for v in p)))  # noqa: E731
    al, none, one, two = cnt(lambda k: True), cnt(lambda k: k == 0), cnt(lambda k: k == 1), cnt(lambda k: k == 2)
    assert one + 2 * two == wrong and al - none == one + two == wrong - two
    return [f"そのような選び方は{two}通り", f"₇C₃−₅C₃＝{al}−{none}＝{al - none}通り", f"2×₅C₂＋1×₅C₁＝{one}＋{two}＝{one + two}通り", f"{wrong}から、2回目に数えた{two}通りを引いても"]


# ---- 第16章（確率）：人・玉・目の1つずつを書き出し、当てはまる物を数えて割る（公式は使わない） ----
def _crowd(n, x, y, both):
    """n 人の記録（x の人・y の人・両方の人数）から、1人ずつの (x か, y か) の列を作る"""
    v = [(1, 1)] * both + [(1, 0)] * (x - both) + [(0, 1)] * (y - both)
    assert both <= min(x, y) and len(v) <= n
    return v + [(0, 0)] * (n - len(v))


def _pr(omega, ev, given=lambda w: True):
    """どの結果も同じ確率のとき：given の中で ev に当てはまる割合"""
    in_ = [w for w in omega if given(w)]
    return F(sum(1 for w in in_ if ev(w)), len(in_))


def _rep(p, n, ev):
    """当たる確率 p を n 回、互いに独立にくり返したとき、当たりの列が ev に合う確率（当たり・外れの列を全部書き出して足す）"""
    tot = F(0)
    for v in itertools.product((1, 0), repeat=n):
        if ev(v):
            w = F(1)
            for x in v:
                w *= p if x else 1 - p
            tot += w
    return tot


def _f(v):
    return f"{v.numerator}/{v.denominator}"


def o_ch16_space(q, a):
    assert "硬貨を2枚" in q and "区別し" in q
    om = list(itertools.product("表裏", repeat=2))
    return ["、".join(f"（{x}, {y}）" for x, y in om) + f"の{len(om)}つ", f"（裏, 裏）以外の{sum('表' in w for w in om)}つ", f"「少なくとも1枚は裏」。{sum(w != ('表', '表') for w in om)}つある"]


def o_ch16_prob(q, a):
    x, y = map(fr, re.search(r"1等([\d.]+)、2等([\d.]+)と決める", q).groups())
    rest = 1 - x - y
    assert fr("0.7") + fr("0.6") == fr("1.3") > 1   # 排反なら、合わせた確率が1を超えてしまう
    return [f"1−0.05−0.15＝{num(rest)}とする", f"0.05＋0.15＝{num(x + y)}", f"1−{num(rest)}としても同じ", "足した数は1を超えてよい", "2つは排反ではない"]


def o_ch16_count(q, a):
    om = list(itertools.product(range(1, 7), repeat=2))
    k = {s: sum(sum(w) == s for w in om) for s in (10, 11, 12)}
    red, blue = _ints(q, r"赤い玉(\d+)個と青い玉(\d+)個")
    g = list(itertools.combinations([1] * red + [0] * blue, 2))
    c = {r: sum(sum(w) == r for w in g) for r in (2, 1, 0)}
    n, b = _ints(q, r"先月の客(\d+)人のうち、弁当を買った人は(\d+)人")
    assert F(b, n) == fr("0.3")
    return [f"和が10は{k[10]}通り、11は{k[11]}通り、12は{k[12]}通りで、合わせて{sum(k.values())}通り", f"{sum(k.values())}/{len(om)}＝{_f(_pr(om, lambda w: sum(w) >= 10))}",
            f"₅C₂＝{len(g)}通り、2個とも赤は{c[2]}通りなので、{c[2]}/{len(g)}", f"{len(g)}通りのうち、順に{c[2]}・{c[1]}・{c[0]}通り", f"{b}/{n}＝{num(F(b, n))}"]


def o_ch16_or(q, a):
    n, x, y, z = _ints(q, r"答えた(\d+)人のうち、動画を見た人は(\d+)人、チラシを見た人は(\d+)人、両方を見た人は(\d+)人")
    om = _crowd(n, x, y, z)
    un = sum(max(w) for w in om)
    span = [sum(max(w) for w in _crowd(n, x, y, k)) for k in range(0, min(x, y) + 1) if x + y - k <= n]
    return [f"45＋35−20＝{un}人なので、{num(_pr(om, max))}", f"100−{un}＝{n - un}人なので、{num(_pr(om, lambda w: not max(w)))}", f"{un}−20＝{sum(w[0] != w[1] for w in om)}人なので、{num(_pr(om, lambda w: w[0] != w[1]))}",
            f"{num(F(min(span), n))}以上{num(F(max(span), n))}以下である"]


def o_ch16_cond(q, a):
    n, x, y, z = _ints(q, r"客(\d+)人のうち、傘を持っていた人は(\d+)人、弁当を買った人は(\d+)人、傘を持っていて弁当も買った人は(\d+)人")
    om = _crowd(n, x, y, z)
    p1, p3 = _pr(om, lambda w: w[1], lambda w: w[0]), _pr(om, lambda w: w[1], lambda w: not w[0])
    no, nob = sum(not w[0] for w in om), sum(w == (0, 1) for w in om)
    assert p1 + p3 != 1
    return [f"18/40＝{num(p1)}", f"18/30＝{num(_pr(om, lambda w: w[0], lambda w: w[1]))}", f"120−40＝{no}人", f"30−18＝{nob}人なので、{nob}/{no}＝{num(p3)}", "(4) 正しくない"]


def o_ch16_mult(q, a):
    n, w = _ints(q, r"(\d+)本のくじに、当たりが(\d+)本")
    om = list(itertools.permutations([1] * w + [0] * (n - w), 2))
    both, late, second = _pr(om, lambda v: v == (1, 1)), _pr(om, lambda v: v == (0, 1)), _pr(om, lambda v: v[1])
    assert second == _pr(om, lambda v: v[0]) == both + late
    return [f"3/10×2/9＝{int(both * 90)}/90＝{_f(both)}", f"7/10×3/9＝{int(late * 90)}/90＝{_f(late)}", f"{int(second * 90)}/90＝{_f(second)}。Aが当たる確率と同じ", f"当たりが{w - 1}本なので、{_f(_pr(om, lambda v: v[1], lambda v: v[0]))}"]


def o_ch16_indep(q, a):
    n, x, y, z = _ints(q, r"来店客(\d+)人のうち、男性は(\d+)人、弁当を買った人は(\d+)人、男性で弁当を買った人は(\d+)人")
    om = _crowd(n, x, y, z)
    pz, px, py = _pr(om, min), _pr(om, lambda w: w[0]), _pr(om, lambda w: w[1])
    lo, hi, d = (lambda v: v <= 3), (lambda v: v >= 5), range(1, 7)
    assert pz == px * py and not any(lo(v) and hi(v) for v in d) and _pr(d, lo) * _pr(d, hi) > 0
    ten = [(i < 5, j < 4) for i in range(10) for j in range(10)]   # 0.5 と 0.4 の独立な組：10×10 のマス
    return [f"12/100＝{num(pz)}", f"0.4×0.3＝{num(px * py)}で等しいので、独立である", f"12/40＝{num(_pr(om, lambda w: w[1], lambda w: w[0]))}で、全体の{num(py)}と同じ", "排反である。どちらの確率も0でないので、独立ではない",
            f"0.5×0.4＝{num(_pr(ten, all))}", f"0.5＋0.4−{num(_pr(ten, all))}＝{num(_pr(ten, any))}", "(4) 言えない"]


def o_ch16_trials(q, a):
    p, n = re.search(r"故障する確率が([\d.]+)の機械がある。各日の故障が互いに独立なら、(\d+)日", q).groups()
    none = _rep(fr(p), int(n), lambda v: not any(v))
    p4, n4 = re.search(r"当たる確率が([\d.]+)のくじを、互いに独立に(\d)回", q).groups()
    miss = _rep(fr(p4), int(n4), lambda v: not any(v))
    assert int(n) * fr(p) == fr("0.35") and 1 - none < int(n) * fr(p)
    return [f"0.95⁷＝約{float(none):.3f}", f"1−0.95⁷＝約{float(1 - none):.2f}", "0.05×7＝0.35", f"0.8³＝{num(miss)}", f"1−{num(miss)}＝{num(_rep(fr(p4), int(n4), any))}"]


def o_ch16_rv1(q, a):
    n, x, y, z = _ints(q, r"客(\d+)人のうち、常連は(\d+)人、コーヒーを買った人は(\d+)人、常連でコーヒーを買った人は(\d+)人")
    om = _crowd(n, x, y, z)
    c = _pr(om, lambda w: w[1], lambda w: w[0])
    k, w = _ints(q, r"くじは(\d+)本あり、当たりは(\d+)本")
    draw = [(i < w, j < w) for i, j in itertools.permutations(range(k), 2)]   # 戻さずに2本を順に引く列を全部書き出す
    two, some, none = _pr(draw, all), _pr(draw, any), _pr(draw, lambda v: not any(v))
    assert some != 1 - F(k - w, k) ** 2
    return [f"32＋40−24＝{sum(max(w) for w in om)}人", f"/80＝{num(_pr(om, max))}", f"24/32＝{num(c)}", f"24/40＝{num(_pr(om, lambda w: w[0], lambda w: w[1]))}", f"3/8×2/7＝{int(two * 56)}/56＝{_f(two)}",
            f"5/8×4/7＝{int(none * 56)}/56", f"1−{int(none * 56)}/56＝{int(some * 56)}/56＝{_f(some)}", "1−(5/8)²とはできない"]


def o_ch16_rv2(q, a):
    s = fr("0.6") + fr("0.7")
    assert "P(A)＝0.6、P(B)＝0.7" in q and s > 1
    return [f"0.6＋0.7＝{num(s)}", "次も1/6である"]


def o_ch16_rv3(q, a):
    n, x, y = _ints(q, r"来店客(\d+)人のうち、会員が(\d+)人、買った客が(\d+)人")
    can = [z for z in range(0, min(x, y) + 1) if x + y - z <= n]
    ind = [z for z in can if _pr(_crowd(n, x, y, z), min) == F(x, n) * F(y, n)]
    z, = _ints(a, r"たとえば(\d+)人にする")
    om = _crowd(n, x, y, z)
    p, r = _pr(om, lambda w: w[1], lambda w: w[0]), _pr(om, lambda w: w[1], lambda w: not w[0])
    assert len(ind) == 1 and p > r
    return [f"0.4×0.5＝{num(F(x, n) * F(y, n))}なので、{ind[0]}人", f"{ind[0]}/40＝{num(F(ind[0], x))}で、全体の割合と同じ", f"{z}/40＝{num(p)}", f"{z}/50＝{num(_pr(om, lambda w: w[0], lambda w: w[1]))}",
            f"{y - z}/{n - x}＝約{float(r):.2f}で、会員の方が高い", f"{min(can)}人以上{max(can)}人以下"]


def o_ch16_rv4(q, a):
    assert "商品の1割に傷" in q and "5個入りの袋" in q
    none = _rep(F(1, 10), 5, lambda v: not any(v))
    hit = 1 - none
    return [f"0.9⁵＝約{float(none):.3f}", f"1−0.9⁵＝約{float(hit):.2f}", f"10袋のうち{round(10 * hit)}袋くらい", f"ちょうど{round(10 * hit)}袋とは限らない"]


def _sort(p, se, fp, n=100000):
    """第17章：n 個を（原因か, 結果が出たか）の組で全部並べる。割合を個数に直してから数える（本文の式と別の道）"""
    h = p * n
    hit, bad = h * se, (n - h) * fp
    assert all(v.denominator == 1 for v in (h, hit, bad))
    h, hit, bad = int(h), int(hit), int(bad)
    return [(1, 1)] * hit + [(1, 0)] * (h - hit) + [(0, 1)] * bad + [(0, 0)] * (n - h - bad)


def _seen(om, flag=1):
    """結果が flag だった物のうち、原因に当たる割合"""
    return _pr(om, lambda w: w[0], lambda w: w[1] == flag)


def _pct(q, pat):
    return [F(v) / 100 for v in re.search(pat, q).groups()]


def o_ch17_cases(q, a):
    p, r, x, y = _pct(q, r"弁当は、(\d+)%を工場Pから、(\d+)%を工場Qから仕入れている。ふたのゆるい弁当は、Pの(\d+)%、Qの(\d+)%")
    assert p + r == 1
    om, half = _sort(p, x, y), _sort(F(1, 2), x, y)
    assert _pr(half, lambda w: w[1]) == (x + y) / 2 != _pr(om, lambda w: w[1])
    return [f"{num(p)}×{num(x)}＋{num(r)}×{num(y)}＝{num(_pr(om, all))}＋{num(_pr(om, lambda w: w == (0, 1)))}＝{num(_pr(om, lambda w: w[1]))}", "同じ数だけ仕入れているとみなしている", f"0.5×0.02＋0.5×0.05＝{num(_pr(half, lambda w: w[1]))}"]


def o_ch17_reverse(q, a):
    p, x, y = _pct(q, r"メールの(\d+)%は、迷惑メールである。自動の振り分けは、迷惑メールの(\d+)%と、ふつうのメールの(\d+)%")
    om = _sort(p, x, y, 1000)
    k = {w: om.count(w) for w in set(om)}
    box = k[1, 1] + k[0, 1]
    return [f"迷惑メール{k[1, 1] + k[1, 0]}通のうち{k[1, 1]}通、ふつうのメール{k[0, 1] + k[0, 0]}通のうち{k[0, 1]}通で、合わせて{box}通", f"{k[1, 1]}/{box}＝約{float(_seen(om)):.2f}",
            f"箱に入らない迷惑メールは{k[1, 0]}通、箱に入らないメールは{1000 - box}通なので、{k[1, 0]}/{1000 - box}＝約{float(_seen(om, 0)):.3f}", "95%は、迷惑メールを分母にした割合"]


def o_ch17_names(q, a):
    p, r, x, y = _pct(q, r"製品の(\d+)%を機械Xが、(\d+)%を機械Yが作る。傷があるのは、Xの製品の(\d+)%、Yの製品の(\d+)%")
    om = _sort(p, x, y, 1000)
    i, j = om.count((1, 1)), om.count((0, 1))
    assert p + r == 1 and x < y and _seen(om) > F(1, 2)
    return ["1000個あたりの見込み", f"事前確率は{num(p)}、尤度は{num(x)}", f"Xの傷は{i}個、Yの傷は{j}個なので、{i}/{i + j}＝約{float(_seen(om)):.2f}", f"{j}/{i + j}＝約{float(1 - _seen(om)):.2f}で、Xより低い", "(4) 正しくない"]


def o_ch17_base(q, a):
    x, y = _pct(q, r"利用の(\d+)%と、本人の利用の(\d+)%に、警告")
    lo, hi, half = (_sort(F(k, 100), x, y) for k in (1, 30, 50))
    assert "利用の1%が" in q and "30%が本人でない" in q and f"約{float(_seen(half)) * 100:.0f}%は本人でない" in q and 1 - _seen(lo) > F(9, 10)
    bay = lambda k: f"{num(k)}×{num(x)}÷({num(k)}×{num(x)}＋{num(1 - k)}×{num(y)})＝"
    return [f"{bay(F(1, 100))}{num(_pr(lo, all))}÷{num(_pr(lo, lambda w: w[1]))}＝約{float(_seen(lo)):.3f}", f"{bay(F(3, 10))}{num(_pr(hi, all))}÷{num(_pr(hi, lambda w: w[1]))}＝約{float(_seen(hi)):.2f}", "「もとの割合を50%と置けば」", "9割以上は本人のもの"]


def o_ch17_again(q, a):
    p, x, y = _pct(q, r"品の(\d+)%が不良で、不良品の(\d+)%と、良品の(\d+)%が引っかかる")
    om = _sort(p, x, y, 1000)
    i, j = om.count((1, 1)), om.count((0, 1))
    # 2回目：1回目に引っかかった物だけを残し、その中で割合どおりに引っかけて数える
    i2, j2 = i * x, j * y
    # 照らし：2回の結果の組を先に全部並べて、2回とも引っかかった物から数える
    both = {h: (p if h else 1 - p) * (x if h else y) ** 2 for h in (1, 0)}
    assert F(i2, i2 + j2) == both[1] / sum(both.values())
    return ["1000個あたり", f"不良品{om.count((1, 1)) + om.count((1, 0))}個のうち{i}個、良品900個のうち{j}個が引っかかる。{i}/{i + j}＝約{float(_seen(om)):.2f}", f"80×0.8＝{num(i2)}個、良品は90×0.1＝{num(j2)}個", f"{num(i2)}/{num(i2 + j2)}＝約{float(i2 / (i2 + j2)):.2f}", f"不良品80−64＝{num(i - i2)}個、良品90−9＝{num(j - j2)}個なので、{num(i - i2)}/{num(i + j - i2 - j2)}＝約{float((i - i2) / (i + j - i2 - j2)):.2f}", "(4) 使ってよいとは言えない", "使ってよいとは言えない"]


def o_ch17_rv1(q, a):
    p, x, y = _pct(q, r"箱の(\d+)%は、中身が足りない。重さを量る機械は、中身の足りない箱の(\d+)%と、足りている箱の(\d+)%")
    om = _sort(p, x, y)
    t = _pr(om, lambda w: w[1])
    return [f"{num(p)}×{num(x)}＋{num(1 - p)}×{num(y)}＝{num(_pr(om, all))}＋{num(_pr(om, lambda w: w == (0, 1)))}＝{num(t)}で、{num(t * 100)}%", f"0.04÷0.135＝約{float(_seen(om)):.2f}", f"0.05×0.2＝{num(_pr(om, lambda w: w == (1, 0)))}", f"1−0.135＝{num(1 - t)}なので、0.01÷0.865＝約{float(_seen(om, 0)):.3f}"]


def o_ch17_rv3(q, a):
    x, y = _pct(q, r"不良品の(\d+)%と、良品の(\d+)%が引っかかる")
    k, = _ints(a, r"\(1\) たとえば(\d+)%")
    m, = _ints(a, r"\(2\) たとえば(\d+)%")
    one, two = _sort(F(k, 100), x, y), _sort(F(2, 100), x, F(m, 100))
    assert _seen(one) > F(1, 2) and _seen(two) > F(1, 2) and _seen(_sort(F(2, 100), x, y)) < F(1, 2)
    return [f"たとえば{k}%。{num(F(k, 100))}×{num(x)}＝", f"{num(1 - F(k, 100))}×{num(y)}＝{num(_pr(one, lambda w: w == (0, 1)))}", f"たとえば{m}%。0.02×{num(x)}＝", f"0.98×{num(F(m, 100))}＝{num(_pr(two, lambda w: w == (0, 1)))}"] + [
        f"{num(_pr(o, all))}÷{num(_pr(o, lambda w: w[1]))}＝約{float(_seen(o)):.2f}" for o in (one, two)]


def o_ch17_rv4(q, a):
    p, x, y = _pct(q, r"商品の(\d+)%には、異物が入っている。検査は、異物の入った商品の(\d+)%と、入っていない商品の(\d+)%")
    om = _sort(p, x, y)
    assert round(1 / _seen(om)) == 5
    return [f"{num(p)}×{num(x)}÷({num(p)}×{num(x)}＋{num(1 - p)}×{num(y)})＝{num(_pr(om, all))}÷{num(_pr(om, lambda w: w[1]))}＝約{float(_seen(om)):.2f}", "数えてよいとは言えない", f"異物入りは{round(1 / _seen(om))}個に1個くらい"]


def _tickets(pr: dict, n=1000) -> list:
    """第18章：確率の表を、確率どおりの枚数の札（値を1つ書く）に直す。期待値・分散は、札を全部並べた平均・偏差の2乗の平均で数える（本文の「2乗の期待値−期待値の2乗」と別の道）"""
    out = []
    for v, p in pr.items():
        k = fr(p) * n
        assert k.denominator == 1
        out += [v] * int(k)
    assert len(out) == n
    return out


def _mv(om, f=lambda w: w) -> tuple:
    v = [F(f(w)) for w in om]
    m = sum(v) / len(v)
    return m, sum((x - m) ** 2 for x in v) / len(v)


def _covn(om) -> F:
    """札の組 (x, y) の、偏差の積の平均"""
    mx, my = _mv(om, lambda w: w[0])[0], _mv(om, lambda w: w[1])[0]
    return sum((x - mx) * (y - my) for x, y in om) / len(om)


def _table(q, pat) -> list:
    return [F(v) for v in re.search(pat, q).groups()]


def o_ch18_rv(q, a):
    p0, p1 = _table(q, r"0件が([\d.]+)、1件が([\d.]+)で、残りは2件")
    k = sum(1 for x in range(1, 7) for y in range(1, 7) if x + y == 4)
    assert "確率が0.5・0.6・−0.1の表" in q and F("0.5") + F("0.6") - F("0.1") == 1
    return [f"P(X＝2)＝1−0.6−0.3＝{num(1 - p0 - p1)}", f"P(X≧1)＝0.3＋0.1＝{num(1 - p0)}", f"の{k}組なので、{k}/36＝1/{F(k, 36).denominator}", "いえない"]


def o_ch18_expect(q, a):
    x, p, y, r, s = _table(q, r"(\d+)円が([\d.]+)、(\d+)円が([\d.]+)、0円が([\d.]+)")
    m, _ = _mv(_tickets({x: p, y: r, 0: s}))
    n, k, c = _ints(q, r"来店客(\d+)人のうち(\d+)人が買い、買った4人の購入額の平均は(\d+)円")
    crowd, _ = _mv([c] * k + [0] * (n - k))
    return [f"500×0.02＋50×0.1＝{num(x * p)}＋{num(y * r)}＝{num(m)}円", f"平均して{num(20 - m)}円の損", f"500×4＝{c * k}円なので、2000÷10＝{num(crowd)}円"]


def o_ch18_var(q, a):
    pr = dict(zip((0, 1, 2), _table(q, r"0本が([\d.]+)、1本が([\d.]+)、2本が([\d.]+)")))
    m, v = _mv(_tickets(pr))
    e2, _ = _mv(_tickets(pr), lambda w: w * w)
    one = _mv([1] * 10)
    assert F("1.5") - F("1.3") ** 2 == F("-0.19")
    return [f"0.2＋0.8＝{num(m)}本", f"0.2＋4×0.4＝{num(e2)}なので、分散は1.8−1＝{num(v)}、標準偏差は約{float(v) ** 0.5:.2f}本", f"期待値は{num(one[0])}本、分散は{num(one[1])}", "分散は負にならない"]


def o_ch18_linear(q, a):
    m, s = _ints(q, r"期待値が(\d+)時間、標準偏差が(\d+)時間")
    om = [m - s, m + s]   # 期待値・標準偏差がこの値になる勤務時間の例（どの例でも、aX＋b の値は同じ）
    y, v = _mv(om, lambda h: 1000 * h + 500)
    assert _mv(om) == (m, s * s) and v == _mv(om, lambda h: 1000 * h + 800)[1]
    return [f"1000×5＋500＝{num(y)}円、標準偏差は1000×1＝{num(F(float(v) ** 0.5))}円、分散は1000²×1＝{int(v)}（円の2乗）", "(2) 変わらない", "求めてよいとは言えない"]


def o_ch18_sum(q, a):
    x, y = _table(q, r"弁当の個数の期待値は([\d.]+)個、お茶の本数の期待値は([\d.]+)本")
    b, c = _ints(q, r"雑誌を買った客は1人あたり(\d+)冊、本を買った客は1人あたり(\d+)冊")
    p, r = _ints(q, r"来店客の(\d+)%が雑誌を、(\d+)%が本を買う")
    # 100人を並べ、重なり方を変えても合計の平均が同じことを見る
    ms = {_mv([b * (i < p) + c * (s <= i < s + r) for i in range(100)])[0] for s in (0, 20, 60)}
    assert len(ms) == 1
    return [f"0.6＋0.5＝{num(x + y)}", "変わらない", f"0.3×2＝{num(F(p, 100) * b)}冊、本は0.2×1＝{num(F(r, 100) * c)}冊なので、合わせて{num(ms.pop())}冊", f"2＋1＝{b + c}冊ではない", "(3) よい"]


def o_ch18_cov(q, a):
    w, x, y, z = _table(q, r"両方買う確率は([\d.]+)、弁当だけは([\d.]+)、お茶だけは([\d.]+)、どちらも買わないのは([\d.]+)")
    om = _tickets({(1, 1): w, (1, 0): x, (0, 1): y, (0, 0): z}, 10)
    (mx, vx), (my, vy), (mxy, _) = _mv(om, lambda t: t[0]), _mv(om, lambda t: t[1]), _mv(om, lambda t: t[0] * t[1])
    c = _covn(om)
    assert c != 0
    return [f"E(X)＝0.3＋0.2＝{num(mx)}、E(Y)＝0.3＋0.1＝{num(my)}", f"E(XY)＝{num(mxy)}", f"0.3−0.5×0.4＝{num(c)}", f"0.5−0.5²＝{num(vx)}、Yが0.4−0.4²＝{num(vy)}", f"0.1÷(√0.25×√0.24)＝約{float(c) / float(vx * vy) ** 0.5:.2f}", "独立ではない", "言ってよいとは言えない"]


def _pair(sx, sy, c=0):
    """標準偏差 sx・sy、共分散 c の量の組の例（期待値0。2つの±1の札の組を、偏りを付けて並べる）"""
    r = F(c, sx * sy)
    n = 4 * r.denominator
    k = (1 + r) * r.denominator
    om = [(1, 1), (-1, -1)] * int(k) + [(1, -1), (-1, 1)] * int(2 * r.denominator - k)
    assert len(om) == n
    om = [(sx * i, sy * j) for i, j in om]
    assert _covn(om) == c
    return om


def o_ch18_sumvar(q, a):
    s, t = _ints(q, r"午前の来店客数の標準偏差は(\d+)人、午後は(\d+)人")
    c, = _ints(q, r"共分散が(\d+)なら")
    n, = _ints(q, r"、(\d+)人の買い方は互いに独立")
    m, v = _table(q, r"期待値は([\d.]+)個、分散は([\d.]+)で")
    add, sub, cc = _mv(_pair(s, t), sum)[1], _mv(_pair(s, t), lambda w: w[0] - w[1])[1], _mv(_pair(s, t, c), sum)[1]
    r = lambda z: num(F(round(float(z) ** 0.5, 9)))
    return [f"3²＋4²＝{num(add)}なので、合計の標準偏差は{r(add)}人。差の分散も{num(sub)}で、標準偏差は{r(sub)}人", f"25＋2×6＝{num(cc)}", f"1.1×400＝{num(m * n)}個", f"0.49×400＝{num(v * n)}なので、標準偏差は{r(v * n)}個", "110個と言える"]


def o_ch18_pop(q, a):
    x = _ints(q, r"先月の参加回数は(\d+)、(\d+)、(\d+)、(\d+)回")
    m, v = _mv(x)
    sq = "＋".join(num((F(i) - m) ** 2) for i in x)
    return [f"(2＋4＋4＋10)÷4＝{num(m)}回", f"({sq})÷4＝{num(v)}、標準偏差は{num(F(float(v) ** 0.5))}回", "この4人が知りたい全体なので、4で割る"]


def o_ch18_rv1(q, a):
    pr = dict(zip((1, 2, 3), _table(q, r"1人が([\d.]+)、2人が([\d.]+)、3人が([\d.]+)")))
    om = _tickets(pr)
    (m, v), (e2, _), (y, w) = _mv(om), _mv(om, lambda k: k * k), _mv(om, lambda k: 300 + 100 * k)
    return [f"0.5＋0.6＋0.6＝{num(m)}人", f"0.5＋4×0.3＋9×0.2＝{num(e2)}なので、分散は3.5−1.7²＝{num(v)}、標準偏差は約{float(v) ** 0.5:.2f}人", f"期待値は{num(y)}円、標準偏差は100×√0.61＝約{float(w) ** 0.5:.0f}円",
            f"期待値は{num(m * 100)}人", f"0.61×100＝{num(v * 100)}なので、標準偏差は約{float(v * 100) ** 0.5:.1f}人"]


def o_ch18_rv2(q, a):
    s, t = _ints(q, r"標準偏差は(\d+)個と(\d+)個で、無相関")
    v = _mv(_pair(s, t), sum)[1]
    return [f"{s * s}＋{t * t}＝{num(v)}なので、標準偏差は{num(F(round(float(v) ** 0.5, 9)))}個", "100回の合計の期待値が1300円"]


def o_ch18_rv3(q, a):
    one, two = (_mv(_tickets(dict(zip((0, 1, 2), p)))) for p in (("0.1", "0.8", "0.1"), ("0.4", "0.2", "0.4")))
    assert one[0] == two[0] == 1 and one[1] != two[1]
    ind, same, opp = (_mv(o, sum) for o in ([(i, j) for i in (0, 1) for j in (0, 1)], [(i, i) for i in (0, 1)], [(i, 1 - i) for i in (0, 1)]))
    assert ind[0] == same[0] == opp[0]
    return [f"0.1＋0.1＝{num(one[1])}", f"0.4＋0.4＝{num(two[1])}", f"どちらも期待値は{num(one[0])}", f"0.5＋0.5＝{num(ind[0])}", f"0.25＋0.25＝{num(ind[1])}", f"合計が0か2なので{num(same[1])}", f"合計がいつも1なので{num(opp[1])}"]


def o_ch18_rv4(q, a):
    m, s = _ints(q, r"期待値が(\d+)個、標準偏差が(\d+)個")
    n, = _ints(q, r"明日は(\d+)人が来る")
    v = n * _mv([m - s, m + s])[1]
    sd = num(F(float(v) ** 0.5))
    return [f"期待値は2×100＝{m * n}個", f"1×100＝{num(v)}なので、標準偏差は{sd}個", f"独立とみなした標準偏差{sd}個より"]


# ---- 第19章（離散型の確率分布）：組合せの式を使わず、1回ずつ足していく表・組の書き出し・級数で計算する（本文の {{val}} の式と別の道） ----
def _steps(ps) -> list:
    """1回ずつ（起きれば +1）足していった、起きた回数の確率の表"""
    d = [F(1)]
    for p in ps:
        d = [(d[k] if k < len(d) else 0) * (1 - p) + (d[k - 1] * p if k else 0) for k in range(len(d) + 1)]
    return d


def _mvd(d, f=lambda k: k) -> tuple:
    """確率の表（0,1,2,… の確率）の期待値と分散（偏差の2乗から）"""
    assert sum(d) == 1
    m = sum(f(k) * q for k, q in enumerate(d))
    return m, sum((f(k) - m) ** 2 * q for k, q in enumerate(d))


def _draw(total: int, hit: int, n: int) -> list:
    """total 個のうち hit 個が当たり。戻さずに1個ずつ取り、残りの数で確率を進めた、当たりの個数の表"""
    d = {(0): F(1)}
    for i in range(n):
        nx: dict = {}
        for k, q in d.items():
            p = F(hit - k, total - i)
            nx[k + 1], nx[k] = nx.get(k + 1, 0) + q * p, nx.get(k, 0) + q * (1 - p)
        d = nx
    return [d.get(k, F(0)) for k in range(n + 1)]


def _exp_neg(x) -> float:
    """e^(−x)。級数で足す（math.exp を使わない）"""
    t = s = 1.0
    for i in range(1, 60):
        t *= x / i
        s += t
    return 1 / s


def _dec(v, d=3) -> str:
    return f"{float(v):.{d}f}"


def o_ch19_bern(q, a):
    p, = _table(q, r"不良品になる確率は、([\d.]+)である")
    (m, v), (m2, v2), (_, h) = _mvd([1 - p, p]), _mvd([p, 1 - p]), _mvd([F(1, 2)] * 2)
    assert v == v2 and h > v
    return [f"期待値は{num(m)}、分散は0.1×0.9＝{num(v)}、標準偏差は√0.09＝{num(F(round(float(v) ** 0.5, 9)))}", f"期待値は{num(m2)}に変わる", f"0.9×0.1＝{num(v2)}で、変わらない", f"0.9なら{num(v2)}、0.5なら{num(h)}"]


def o_ch19_binom(q, a):
    d = _steps([F(1, 6)] * 4)
    ways = sum(1 for w in itertools.product((0, 1), repeat=4) if sum(w) == 2)
    c = _steps([F(1, 2)] * 3)
    three = sum(1 for w in itertools.product((0, 1), repeat=10) if sum(w) == 3)
    return [f"並びは₄C₂＝{ways}通り", f"{ways}×(1/6)²×(5/6)²＝約{_dec(d[2])}", f"1−(5/6)⁴＝約{_dec(1 - d[0])}", "順に、" + "・".join(num(x) for x in c), f"₁₀C₃＝{three}通り", f"{three}×0.2³×0.8⁷＝約{_dec(_steps([F(1, 5)] * 10)[3])}"]


def o_ch19_mv(q, a):
    m, v = _mvd(_steps([F("0.1")] * 50))
    m9, v9 = _mvd(_steps([F("0.1")] * 450))
    six, seven = _table(q, r"ちょうど6人の確率は([\d.]+)、7人以上の確率は([\d.]+)")
    d = _steps([F(1, 5)] * 20)
    assert (_dec(d[6]), _dec(sum(d[7:]))) == (str(float(six)), str(float(seven)))
    return [f"0.1×50＝{num(m)}個、分散は0.09×50＝{num(v)}、標準偏差は√4.5＝約{_dec(float(v) ** 0.5, 2)}個", f"期待値は{num(m9 / m)}倍、標準偏差は√9＝{num(F(round(float(v9 / v) ** 0.5, 9)))}倍", f"0.109＋0.087＝{num(six + seven)}", f"7人以上なので、{num(seven)}", f"1−0.8⁵＝約{_dec(1 - _steps([F(1, 5)] * 5)[0], 2)}"]


def o_ch19_check(q, a):
    g = _steps([F("0.1")] * 6)
    m = _mvd(g, lambda k: 5 * k)[0]
    one = _steps([F("0.1")] * 30)
    assert _mvd(one)[0] == m
    ten = _steps([F("0.1")] * 10)[0]
    assert _dec(ten, 2) == "0.35"
    return [f"0.1×30＝{num(m)}人", f"0.9⁶＝約{_dec(g[0], 2)}", f"1人ずつ決める場合の約{_dec(one[0], 2)}", "互いに独立とみなせば、0.35である"]


def o_ch19_hyper(q, a):
    d = _draw(30, 3, 5)
    m, v = _mvd(d)
    good, al = (sum(1 for _ in itertools.combinations(range(n), 5)) for n in (27, 30))
    mb, vb = _mvd(_steps([F("0.1")] * 5))
    assert m == mb and F(good, al) == d[0] and v / vb == F(25, 29)
    return [f"1個も入らない確率は{good}÷{al}＝約{_dec(d[0])}、期待値は5×3/30＝{num(m)}個", f"0.9⁵＝約{_dec(_steps([F('0.1')] * 5)[0])}", f"25/29＝約{_dec(v / vb, 2)}倍"]


def o_ch19_pois(q, a):
    l, = _ints(q, r"1時間に平均(\d+)件、3つの条件")
    k, = _ints(q, r"件数がPo\((\d+)\)")
    n, = _ints(q, r"(\d+)個の中に不良品")
    terms = [_exp_neg(k)]
    for i in range(1, 80):
        terms.append(terms[-1] * k / i)
    m = sum(i * t for i, t in enumerate(terms))
    v = sum((i - m) ** 2 * t for i, t in enumerate(terms))
    lam = F("0.001") * n
    assert abs(float(F(999, 1000) ** n) - _exp_neg(float(lam))) < 0.0005   # 代えてよい（二項分布の値と小数第3位まで同じ）
    return [f"e⁻²＝約{_dec(_exp_neg(l))}", f"1−{_dec(_exp_neg(l))}＝約{_dec(1 - _exp_neg(l))}", f"30分なら平均1件なのでe⁻¹＝約{_dec(_exp_neg(l / 2))}", f"期待値は{m:.0f}件、分散は{v:.0f}、標準偏差は{v ** 0.5:.0f}件", f"0.001×3000＝{num(lam)}個なので、e⁻³＝約{_dec(_exp_neg(float(lam)))}"]


def o_ch19_geom(q, a):
    p = F("0.1")
    left, pr = F(1), [F(0)]
    for _ in range(600):   # まだ当たっていない確率を1回ずつ減らしながら、ちょうどその回に当たる確率を並べる
        pr.append(left * p)
        left *= 1 - p
    m = float(sum(k * float(x) for k, x in enumerate(pr)))
    v = sum((k - m) ** 2 * float(x) for k, x in enumerate(pr))
    two = [sum(pr[i] * pr[k - i] for i in range(1, k)) for k in range(2, 4)]
    return [f"0.9²×0.1＝{num(pr[3])}。期待値は1÷0.1＝{m:.0f}回目、標準偏差は√0.9÷0.1＝約{v ** 0.5:.2f}回", f"互いに独立なので、{num(p)}のまま。平均して、そこから{m:.0f}回目", f"2÷0.1＝{2 * m:.0f}回目", f"2×0.1²×0.9＝{num(two[1])}", f"1−{_dec(1 - sum(pr[:11]))}＝約{_dec(sum(pr[:11]), 2)}"]


def o_ch19_rv1(q, a):
    d = _steps([F("0.3")] * 6)
    m, v = _mvd(d)
    h = _draw(12, 3, 4)
    good, al = (sum(1 for _ in itertools.combinations(range(n), 4)) for n in (9, 12))
    assert h[0] == F(good, al)
    f, pr = F(1), []
    for _ in range(3):
        pr.append(f * F(1, 4))
        f *= F(3, 4)
    return [f"15×0.09×0.2401＝約{_dec(d[2])}", f"0.3×6＝{num(m)}人、分散は1.8×0.7＝{num(v)}", f"良品{12 - 3}個から4個を選ぶ₉C₄＝{good}通りを、₁₂C₄＝{al}通りで割り、約{_dec(h[0])}", f"期待値は{30 // 10}件、標準偏差は√3＝約{3 ** 0.5:.2f}件", f"e⁻³＝約{_dec(_exp_neg(3))}", f"1÷0.25＝{num(1 / F('0.25'))}回、3回目までは1−0.75³＝約{_dec(sum(pr))}"]


def o_ch19_rv2(q, a):
    m = _mvd(_steps([F("0.3")] * 30))[0]
    same = _mv([(x, x, 1 - x) for x in (0, 1)], sum)[1]
    ind = _mv(list(itertools.product((0, 1), repeat=3)), sum)[1]
    assert same < ind
    return [f"0.3×30＝{num(m)}日", f"分散は{num(same)}になる", f"互いに独立なら{num(ind)}なので、小さく"]


def o_ch19_rv3(q, a):
    one, pair = _steps([F("0.2")] * 10), _steps([F("0.2")] * 5)
    assert _mvd(one)[0] == _mvd(pair, lambda k: 2 * k)[0] == 2
    row = [1, 0, 0, 1, 0, 0]
    got = [row[i] + row[i + 3] for i in range(3)]
    m, v = _mv(got)
    back = _mvd(_steps([F(1, 3)] * 2))[1]
    assert v > back and m == F(2, 3) and sum(F(x * x, 3) for x in got) == F(4, 3) and f"約{_dec(back)}" in q
    return [f"0.8¹⁰＝約{_dec(one[0])}", f"0.8⁵＝約{_dec(pair[0])}", "期待値は2/3個", f"2乗の期待値4/3から4/9を引いて、約{_dec(v)}"]


def o_ch19_rv4(q, a):
    d = _steps([F("0.1")] * 50)
    assert _dec(sum(d[10:]), 2) == "0.02"
    return [f"0.1×50＝{num(_mvd(d)[0])}人", "10人以上が買う確率は約0.02"]


ORACLES = {
    "CH-01/s-review#問1（どの問いに答えている数か）": o_ch01_q1,
    "CH-02/s-parameter#問（母数と統計量）": o_ch02_parameter,
    "CH-02/s-review#問2（母数と統計量を計算する）": o_ch02_r2,
    "CH-03/s-review#問2（比べた差を分ける）": o_ch03_r2,
    "CH-03/s-review#問3（交絡かどうか）": o_ch03_r3,
    "CH-04/s-sigma#問（計算・取り違え）": o_ch04_q1,
    "CH-04/s-subscript#問（添字を読む）": o_ch04_subscript,
    "CH-04/s-range#問（何について足すか）": o_ch04_range,
    "CH-04/s-function#問（関数と絶対値）": o_ch04_function,
    "CH-04/s-transform#問（式を変形する・展開する）": o_ch04_transform,
    "CH-04/s-review#問1（書き下して計算する）": o_ch04_r1,
    "CH-04/s-review#問2（取り違えを見つける）": o_ch04_r2,
    "CH-04/s-review#問3（関数として読む）": o_ch04_r3,
    "CH-04/s-review#問6（反例）": o_ch04_r6,
    "CH-06/s-review#問1（入口の問い）": o_ch06_q1,
    "CH-07/s-qual#問（人数で比べるか、割合で比べるか）": o_ch07_qual,
    "CH-11/s-share#問（何を全体にするか）": o_ch11_share,
    "CH-11/s-crosstab#問（組ごとに数える）": o_ch11_tally,
    "CH-11/s-assoc#問（関連を読む）": o_ch11_assoc,
    "CH-11/s-layer#問（合わせた割合の向き）": o_ch11_layer,
    "CH-11/s-review#問1（表を作る）": o_ch11_rv1,
    "CH-11/s-review#問2（何を全体にするか）": o_ch11_rv2,
    "CH-11/s-review#問3（関連を読む）": o_ch11_rv3,
    "CH-11/s-review#問4（層で向きが変わる）": o_ch11_rv4,
    "CH-11/s-review#問5（報告を読む）": o_ch11_rv5,
    "CH-12/s-cov#問（共分散を求める）": o_ch12_cov,
    "CH-12/s-corr#問（相関係数を求める）": o_ch12_corr,
    "CH-12/s-layer#問（分けると、どう変わるか）": o_ch12_layer,
    "CH-12/s-partial#問（偏相関係数を求めて読む）": o_ch12_partial,
    "CH-12/s-review#問1（図と数）": o_ch12_rv1,
    "CH-12/s-review#問2（替えても変わらないもの）": o_ch12_rv2,
    "CH-12/s-review#問3（反例を作る）": o_ch12_rv3,
    "CH-13/s-line#問（予測値と残差）": o_ch13_line,
    "CH-13/s-ols#問（回帰直線を求める）": o_ch13_ols,
    "CH-13/s-coef#問（係数を読む）": o_ch13_coef,
    "CH-13/s-r2#問（決定係数を求める）": o_ch13_r2,
    "CH-13/s-extrap#問（どこまで使えるか）": o_ch13_extrap,
    "CH-13/s-transform#問（対数に直して読む）": o_ch13_log,
    "CH-13/s-review#問1（直線を引く）": o_ch13_rv1,
    "CH-13/s-review#問2（言えること・言えないこと）": o_ch13_rv2,
    "CH-13/s-review#問3（データを作る）": o_ch13_rv3,
    "CH-14/s-trend#問（どの動きか）": o_ch14_trend,
    "CH-14/s-ma#問（移動平均を求める）": o_ch14_ma,
    "CH-14/s-ma-read#問（ならして読む）": o_ch14_maread,
    "CH-14/s-acf#問（コレログラムを読む）": o_ch14_acf,
    "CH-14/s-acf#問（折れ線で候補を確かめる）": o_ch14_step,
    "CH-14/s-growth#問（報告を直す）": o_ch14_growth,
    "CH-14/s-review#問1（ならす）": o_ch14_rv1,
    "CH-14/s-review#問2（言えること・言えないこと）": o_ch14_rv2,
    "CH-14/s-review#問3（データを作る）": o_ch14_rv3,
    "CH-14/s-review#問4（報告を直す）": o_ch14_rv4,
    "CH-15/s-oneway#問（書き出して数える）": o_ch15_oneway,
    "CH-15/s-product#問（掛けるか、足すか）": o_ch15_product,
    "CH-15/s-perm#問（順列で数える）": o_ch15_perm,
    "CH-15/s-comb#問（組合せで数える）": o_ch15_comb,
    "CH-15/s-choose#問（数え方を選ぶ）": o_ch15_choose,
    "CH-15/s-cond#問（条件がつくとき）": o_ch15_cond,
    "CH-15/s-review#問1（数え方を選ぶ）": o_ch15_rv1,
    "CH-15/s-review#問2（条件を確かめる）": o_ch15_rv2,
    "CH-15/s-review#問3（場面を作る）": o_ch15_rv3,
    "CH-15/s-review#問4（説明を直す）": o_ch15_rv4,
    "CH-16/s-space#問（結果を書き出す）": o_ch16_space,
    "CH-16/s-prob#問（決まりを確かめる）": o_ch16_prob,
    "CH-16/s-count#問（数えて割る）": o_ch16_count,
    "CH-16/s-or#問（重なりを引く）": o_ch16_or,
    "CH-16/s-cond#問（分かったうえでの確率）": o_ch16_cond,
    "CH-16/s-mult#問（続けて起こる）": o_ch16_mult,
    "CH-16/s-indep#問（独立を確かめる）": o_ch16_indep,
    "CH-16/s-trials#問（くり返す）": o_ch16_trials,
    "CH-16/s-review#問1（求める）": o_ch16_rv1,
    "CH-16/s-review#問2（条件を確かめる）": o_ch16_rv2,
    "CH-16/s-review#問3（場面を作る）": o_ch16_rv3,
    "CH-16/s-review#問4（説明を直す）": o_ch16_rv4,
    "CH-17/s-cases#問（場合に分けて足す）": o_ch17_cases,
    "CH-17/s-reverse#問（逆向きにたどる）": o_ch17_reverse,
    "CH-17/s-names#問（3つの確率を見分ける）": o_ch17_names,
    "CH-17/s-base#問（もとの割合を変える）": o_ch17_base,
    "CH-17/s-again#問（もう1度調べる）": o_ch17_again,
    "CH-17/s-review#問1（求める）": o_ch17_rv1,
    "CH-17/s-review#問3（場面を作る）": o_ch17_rv3,
    "CH-17/s-review#問4（説明を直す）": o_ch17_rv4,
    "CH-18/s-rv#問（値と確率を並べる）": o_ch18_rv,
    "CH-18/s-expect#問（期待値を求める）": o_ch18_expect,
    "CH-18/s-var#問（分散を求める）": o_ch18_var,
    "CH-18/s-linear#問（足す・掛ける）": o_ch18_linear,
    "CH-18/s-sum#問（合計の期待値）": o_ch18_sum,
    "CH-18/s-cov#問（一緒に動く分）": o_ch18_cov,
    "CH-18/s-sumvar#問（合計の散らばり）": o_ch18_sumvar,
    "CH-18/s-pop#問（母平均と母分散）": o_ch18_pop,
    "CH-18/s-review#問1（求める）": o_ch18_rv1,
    "CH-18/s-review#問2（条件を確かめる）": o_ch18_rv2,
    "CH-18/s-review#問3（場面を作る）": o_ch18_rv3,
    "CH-18/s-review#問4（説明を直す）": o_ch18_rv4,
    "CH-19/s-bern#問（1と0で表す）": o_ch19_bern,
    "CH-19/s-binom#問（回数の確率）": o_ch19_binom,
    "CH-19/s-binom-mv#問（平均と散らばり）": o_ch19_mv,
    "CH-19/s-binom-check#問（条件を確かめる）": o_ch19_check,
    "CH-19/s-hyper#問（戻さずに取り出す）": o_ch19_hyper,
    "CH-19/s-poisson#問（件数の確率）": o_ch19_pois,
    "CH-19/s-geom#問（起きるまでの回数）": o_ch19_geom,
    "CH-19/s-review#問1（求める）": o_ch19_rv1,
    "CH-19/s-review#問2（条件を確かめる）": o_ch19_rv2,
    "CH-19/s-review#問3（場面を作る）": o_ch19_rv3,
    "CH-19/s-review#問4（説明を直す）": o_ch19_rv4,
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
    "CH-01/s-review#問3（4つに分ける）": o_ch01_q3,
    "CH-01/s-review#問4（統計という言葉と向き）": o_ch01_q4,
    "CH-05/s-review#問1（入口の問い）": o_ch05_q1,
    "CH-05/s-review#問2（判定）": o_ch05_q2,
    "CH-05/s-review#問3（説明）": o_ch05_q3,
    "CH-05/s-review#問5（記録の仕方）": o_ch05_q5,
    "CH-05/s-review#問6（反例）": o_ch05_q6,
    "CH-06/s-base#問（何に対しての割合か）": o_ch06_base,
    "CH-06/s-change#問（増減率と倍率）": o_ch06_change,
    "CH-06/s-point#問（ポイントと%）": o_ch06_point,
    "CH-06/s-chain#問（増減を重ねる）": o_ch06_chain,
    "CH-06/s-growth#問（平均成長率）": o_ch06_growth,
    "CH-06/s-index#問（指数）": o_ch06_index,
    "CH-06/s-review#問2（何に対しての割合か）": o_ch06_r2,
    "CH-06/s-review#問3（重ねる・戻す）": o_ch06_r3,
    "CH-06/s-review#問4（平均成長率）": o_ch06_r4,
    "CH-06/s-review#問5（指数）": o_ch06_r5,
    "CH-06/s-review#問6（説明）": o_ch06_r6,
    "CH-06/s-review#問7（割合と量）": o_ch06_r7,
    "CH-06/s-review#問9（週の伸び率で見込む）": o_ch06_r9,
    "CH-07/s-review#問4（説明：何が残り、何が消えるか）": o_ch07_r4,
    "CH-07/s-review#問6（事実と解釈を分ける）": o_ch07_r6,
    "CH-08/s-review#問5（比較）": o_ch08_q5,
    "CH-08/s-review#問7（応用）": o_ch08_q7,
    "CH-09/s-review#問5（比較）": o_ch09_q5,
    "CH-09/s-review#問8（判断）": o_ch09_q8,
    "CH-10/s-z#問（計算・比較）": o_ch10_q1,
    "CH-10/s-review#問2（計算）": o_ch10_r2,
    "CH-10/s-review#問3（計算・判断）": o_ch10_r3,
    "CH-10/s-review#問4（反例）": o_ch10_r4,
    "CH-10/s-review#問5（比較：2つの図を並べる）": o_ch10_r5,
    "CH-10/s-review#問6（応用）": o_ch10_r6,
}
EXEMPT: dict[str, str] = {   # 答えに数があるが計算し直さない問い：理由（数が計算の答えでない）
    "CH-19/s-which#問（分布を選ぶ）": "トランプのハートの枚数（13枚）・電話に出る人の数（1人）・章の番号で、計算した数ではない",
    "CH-12/s-read#問（数だけの報告を読む）": "散布図の形の例の店の数（9店と1店・2つの群）と節の番号（12.5）で、計算した数ではない",
    "CH-07/s-shape#問（形を言葉にする）": "「山が2つ」の数え方で、計算した数ではない",
    "CH-03/s-confound#問（場面を分ける）": "「第34章」の章の番号（場面を分ける説明の問いで、計算はない）",
    "CH-02/s-census#問（全数か標本か）": "節の番号（2.4・第3章3.3）を指すだけで、計算はない",
    "CH-02/s-review#問3（反例）": "2.4 の仮の数（協力店の数・全100店）を指すだけで、計算した数ではない",
    "CH-02/s-review#問4（報告を書き直す）": "2.1 の数（10店・平均・全100店）を書き直すだけで、計算はない",
    "CH-03/s-review#問4（組み方を変える）": "「第34章」の章の番号（組み方を説明する問いで、計算はない）",
    "CH-08/s-review#問4（説明）": "「2乗の和」の言葉の中の数で、計算した数ではない",
    "CH-08/s-review#問8（つながり）": "「第9章」の章の番号",
    "CH-09/s-review#問1（知識）": "「2つの値」の数え方で、計算した数ではない",
    "CH-09/s-review#問4（説明）": "「2乗する」の言葉の中の数で、計算した数ではない",
    "CH-10/s-review#問1（知識）": "「3乗」の言葉の中の数で、計算した数ではない（R10A-04 の直し）",
    "CH-17/s-review#問2（条件を確かめる）": "この章の検品の設定（90%と5%）を指すだけで、計算はない",
}


# 答えに置いた入力の数（例の値・反例の値・換算の倍率・数え方の言葉）。計算し直しの数（ORACLES の文の数）と問いの数のほかに、答えに出てよい数は
# ここに書いた数だけ（独立審査 2026-12-14 の S1-05。前は「計算した文字列が答えにあるか」だけを見たので、足した誤った数が通った）
INPUTS: dict[str, tuple[set[str], str]] = {
    "CH-19/s-bern#問（1と0で表す）": ({"6"}, "さいころの目の数と、選んだ目（計算した数ではない）"),
    "CH-19/s-review#問2（条件を確かめる）": ({"5000"}, "1万個の半分という、取り出す個数の例"),
    "CH-19/s-review#問3（場面を作る）": ({"10", "0.2", "5"}, "答えの例に置いた場面（10人・確率0.2・2人ずつの5組）"),
    "CH-12/s-review#問3（反例を作る）": ({"12.4", "12.5"}, "節の番号"),
    "CH-14/s-growth#問（報告を直す）": ({"7"}, "比べ方の期間（7日の合計どうし）"),
    "CH-13/s-review#問3（データを作る）": ({"400", "600", "0.02", "0.03"}, "問いが作らせた点（答えの例）"),
    "CH-05/s-review#問2（判定）": ({"3", "6", "9"}, "時刻の例（9時・3時・6時間遅い）"),
    "CH-05/s-review#問3（説明）": ({"2000"}, "0の置き方を替える例（2000年を0にする）"),
    "CH-05/s-review#問6（反例）": ({"3", "10", "30"}, "反例に置いた部門コード（10・20・30）と部門の数"),
    "CH-06/s-base#問（何に対しての割合か）": ({"1000"}, "例として置いた会員と来店客の人数"),
    "CH-06/s-chain#問（増減を重ねる）": ({"50"}, "比べに置いた上げ率（50%上げると）"),
    "CH-06/s-review#問2（何に対しての割合か）": ({"1000", "500"}, "例として置いた売上全体"),
    "CH-08/s-review#問5（比較）": ({"10", "30", "48", "49", "51", "52", "70", "90"}, "問いが作らせた2組の値（答えの例）"),
    "CH-08/s-review#問6（反例）": ({"2", "10", "90"}, "反例に置いた値と、山の数"),
    "CH-08/s-review#問10（転移：記述と見込みを分ける）": ({"2"}, "前提の数（2つの前提）"),
    "CH-09/s-review#問5（比較）": ({"1000"}, "単位の換算（1/1000倍）"),
    "CH-09/s-review#問6（反例）": ({"2", "10", "30", "90", "130"}, "反例に置いた値と、山の数"),
}
# 計算し直さない問いの答えに出てよい数（EXEMPT の問いの数の集まりを固定する。S1-05）
EXEMPT_NUMBERS: dict[str, set[str]] = {
    "CH-19/s-which#問（分布を選ぶ）": {"13", "20"},
    "CH-12/s-read#問（数だけの報告を読む）": {"9"},
    "CH-03/s-confound#問（場面を分ける）": {"34"},
    "CH-02/s-census#問（全数か標本か）": {"2.4"},   # 節の番号
    "CH-02/s-review#問3（反例）": {"2.4", "10", "30", "100", "40"},   # 2.4 は節の番号（「2.4の場面」）。40 は 2.4 の熱心な店の数（eager_n。仮定の上で協力店が超えない数。BLK-A9-02）
    "CH-02/s-review#問4（報告を書き直す）": {"100"},
    "CH-03/s-review#問4（組み方を変える）": {"34"},
    "CH-07/s-shape#問（形を言葉にする）": {"2"},
    "CH-08/s-review#問4（説明）": {"2"},
    "CH-08/s-review#問8（つながり）": {"9"},
    "CH-09/s-review#問1（知識）": {"2"},
    "CH-09/s-review#問4（説明）": {"2"},
    "CH-10/s-review#問1（知識）": {"3"},
    "CH-17/s-review#問2（条件を確かめる）": {"90"},   # 5 は問いの番号「(5)」にもあるので、答えだけの数にならない
}


class TestAnswers(unittest.TestCase):
    def test_every_answer_with_numbers_is_registered(self):
        """答えに {{val}} か、問いにない手で書いた数がある問いは、ORACLES か EXEMPT にある（足し忘れを止める）。消えた問いの行も残さない"""
        import book
        keys = {k for k, _, _, raw, rq in pairs() if "{{val:" in raw or book.answer_new_numbers(rq, raw)}
        self.assertEqual(sorted(keys - ORACLES.keys() - EXEMPT.keys()), [], "計算し直す問いに足していない（ORACLES か EXEMPT に理由つきで）")
        self.assertEqual(sorted((ORACLES.keys() | EXEMPT.keys()) - keys), [], "もうない問いの行が残っている")

    def test_answer_numbers_are_accounted_for(self):
        """答えの数は、計算し直した文の数・問いの数・答えに置いた入力（INPUTS）・計算し直さない問いの決めた数（EXEMPT_NUMBERS）だけ
        （独立審査 2026-12-14 の S1-05 の D4・D5：登録した答えに「不偏分散は99」、EXEMPT の答えに誤った数を足しても通った）。
        想定する故障：答えに誤った数を書き足す。見つけ方：答えの数の集まりから、上の4つを引いて空になる。
        確かめられないこと：入力の数そのものの正しさ（例の値）、結論・理由の言葉（数でない）。
        検出の確かめ（2026-12-14）：第9章の問2の答えに「不偏分散は99」を足すと落ちることを見た"""
        import book
        from model import numbers
        for key, q, a, raw, rq in pairs():
            if key not in ORACLES and key not in EXEMPT:
                continue
            with self.subTest(key):
                got = numbers(book.strip_refs(a)) - numbers(book.strip_refs(q)) - {"0", "1"}
                if key in EXEMPT:
                    allowed = EXEMPT_NUMBERS.get(key, set())
                else:
                    wants = ORACLES[key](q, a)
                    allowed = set().union(*(numbers(w) for w in wants)) | INPUTS.get(key, (set(), ""))[0]
                self.assertEqual(sorted(got - allowed), [], f"{key}：答えの数が、計算し直した数・問いの数・置いた入力のどれでもない")
                self.assertEqual(sorted((INPUTS.get(key, (set(), ""))[0] | (EXEMPT_NUMBERS.get(key, set()) if key in EXEMPT else set())) - got), [],
                                 f"{key}：INPUTS・EXEMPT_NUMBERS の数がもう答えにない（行を直す）")

    def test_answers_recomputed(self):
        for key, q, a, *_ in pairs():
            if key not in ORACLES:
                continue
            with self.subTest(key):
                for want in ORACLES[key](q, a):
                    self.assertIn(want, q + "\n" + a, f"{key}：別に計算した「{want}」が問い・答えにない")


if __name__ == "__main__":
    unittest.main()
