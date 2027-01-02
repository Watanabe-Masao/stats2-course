"""問題・例題ごとの図解を、原本に書いた設定（figure:）から SVG で作る。

問題（problems/*.yaml）:   figure: {type: ladder, caption: …, …}   → 図ID FIG-<問題ID>（答えの中に「図で確かめる」）
単元（units/*/unit.yaml）: figures: [{id: FIG-U03-exA, caption: …, spec: {type: …}}] → 本文で {{fig:FIG-U03-exA}}

図の中の数は、問題文・答え（単元の図は本文）にある数だけを使う（validate_figures が調べる）。
計算で出す数（合計・比・係数）は、図を作るときにこの中で計算する。
幅360の図にする（iPhone の Notion で、文字が12px前後に見える）。
"""
from __future__ import annotations

import math
import sys
from fractions import Fraction
from pathlib import Path

from model import ROOT, Course, numbers
from rounding import exact

sys.path.insert(0, str(ROOT / "tools" / "figure-src"))
from svgkit import BG, BLUE, GRID, INK, INK2, INK3, LIGHT, ORANGE, RED, SOFT, SURFACE, VIOLET, WARM_BG, Svg, esc  # noqa: E402

OUT = ROOT / "out" / "fig"
W = 360
SCALES = ["名義", "順序", "間隔", "比例"]
OPS = ["＝ ≠", "＜ ＞", "＋ −", "× ÷"]
WARM = ORANGE
NO_HEAD = "、。，．）」』】〕・ー々…）)"
NO_TAIL = "（「『【〔("


# ---- 文字の折り返し（全角1字＝1em、半角＝0.55em で幅を見積もる） ----
def _w(ch: str) -> float:
    return 0.55 if ord(ch) < 0x2000 else 1.0


def wrap(text: str, width_px: float, size: float) -> list[str]:
    import re as _re
    lines, cur, cw = [], "", 0.0
    # 半角の英数字の並び（47.75、Q₁ など）は途中で折らない
    for tok in _re.findall(r"[0-9A-Za-z.,%₀-₉]+|\n|.", str(text)):
        if tok == "\n":
            lines.append(cur); cur, cw = "", 0.0; continue
        tw = sum(_w(ch) for ch in tok) * size
        if cw + tw > width_px and cur:
            lines.append(cur); cur, cw = "", 0.0
        cur += tok; cw += tw
    if cur:
        lines.append(cur)
    # 行頭に来てはいけない字（句読点・閉じ括弧）は前の行へ、行末の開き括弧は次の行へ
    for i in range(1, len(lines)):
        while lines[i] and lines[i][0] in NO_HEAD and lines[i - 1]:
            lines[i - 1] += lines[i][0]; lines[i] = lines[i][1:]
        while lines[i - 1] and lines[i - 1][-1] in NO_TAIL:
            lines[i] = lines[i - 1][-1] + lines[i]; lines[i - 1] = lines[i - 1][:-1]
    return [ln for ln in lines if ln] or [""]


# ---- 図の中の字が、図の外へはみ出さないか・同じ行で重ならないか（全部の図に共通の確かめ。幅は wrap と同じ見積もり） ----
_TEXT = None


def text_problems(svg: str) -> list[tuple]:
    """はみ出し・重なりの一覧。同じ字を同じ所に重ねたもの（縁取りの二重描き）は除く。幅は見積もりなので、1px の遊びを置く"""
    import html as _html
    import re as _re
    global _TEXT
    _TEXT = _TEXT or _re.compile(r'<text x="([-\d.]+)" y="([-\d.]+)" font-size="([\d.]+)"[^>]*?text-anchor="(\w+)"[^>]*>(.*?)</text>')
    width = float(_re.search(r'width="([\d.]+)"', svg).group(1))
    bs = []
    for x, y, sz, a, t in _TEXT.findall(svg):
        t = _html.unescape(_re.sub(r"<[^>]+>", "", t)); x, y, sz = float(x), float(y), float(sz)
        w = sum(_w(ch) for ch in t) * sz
        x0 = x if a == "start" else x - w / 2 if a == "middle" else x - w
        bs.append((x0, x0 + w, y, sz, t))
    out = [("はみ出し", b[4]) for b in bs if b[0] < -1 or b[1] > width + 1]
    for i, a in enumerate(bs):
        for b in bs[i + 1:]:
            if (a[4], round(a[0]), round(a[2])) == (b[4], round(b[0]), round(b[2])):
                continue
            if abs(a[2] - b[2]) < min(a[3], b[3]) * 0.7 and a[0] < b[1] - 1 and b[0] < a[1] - 1:
                out.append(("重なり", a[4], b[4]))
    return out


class Canvas(Svg):
    """高さを後で決める Svg。"""

    def __init__(self):
        super().__init__(W, 10)
        self.parts = []

    def para(self, x, y, text, width, size=13, color=INK, weight=None, anchor="start", lh=1.45):
        for i, line in enumerate(wrap(text, width, size)):
            self.text(x, y + i * size * lh, line, size, color, anchor, weight)
        return y + len(wrap(text, width, size)) * size * lh

    def done(self, h):
        self.h = int(h)
        self.parts.insert(0, f'<rect width="{W}" height="{self.h}" rx="10" fill="{BG}"/>')
        return self.svg()


# ---- 母集団と標本（どの数がどちらの側か） ----
def popsample(sp: dict) -> str:
    c = Canvas()
    pop, smp = sp["pop"], sp.get("sample") or {}
    # 母集団の枠（標本はその中の一部）
    y = 30
    head = [f"母集団：{pop['label']}"] + ([pop["size"]] if pop.get("size") else [])
    top = 8
    c_parts_before = len(c.parts)
    y = c.para(22, y, head[0], 316, 14, BLUE, "bold")
    if len(head) > 1:
        y = c.para(22, y, head[1], 316, 13, INK2)
    sy0 = y + 4
    sy = sy0 + 22
    if sp.get("whole"):
        sy = c.para(38, sy, "全数調査：知りたい全体を全部調べた", 284, 13, BLUE, "bold")
        dash = True
    else:
        sy = c.para(38, sy, f"標本：{smp['label']}", 284, 14, WARM, "bold")
        if smp.get("size"):
            sy = c.para(38, sy, smp["size"], 284, 13, INK2)
        if smp.get("bias"):
            sy = c.para(38, sy + 2, "⚠ " + smp["bias"], 284, 12.5, RED)
        dash = False
    sbox = (26, sy0, 308, sy - sy0 + 6)
    pbox = (8, top, 344, sbox[1] + sbox[3] + 12 - top)
    box = [f'<rect x="{pbox[0]}" y="{pbox[1]}" width="{pbox[2]}" height="{pbox[3]:.0f}" rx="12" fill="{LIGHT}" stroke="{BLUE}" stroke-width="1.5"/>']
    if dash:
        box.append(f'<rect x="{sbox[0]}" y="{sbox[1]}" width="{sbox[2]}" height="{sbox[3]:.0f}" rx="10" fill="{SURFACE}" stroke="{BLUE}" stroke-width="1.5" stroke-dasharray="5 4"/>')
    else:
        box.append(f'<rect x="{sbox[0]}" y="{sbox[1]}" width="{sbox[2]}" height="{sbox[3]:.0f}" rx="10" fill="{WARM_BG}" stroke="{WARM}" stroke-width="1.5"/>')
    c.parts[c_parts_before:c_parts_before] = box
    y = pbox[1] + pbox[3] + 24
    # どちらの側の数か
    groups = [("param", "母数（母集団の値）", BLUE, sp.get("param_note") or "決まっているが、ふつうは分からない"),
              ("stat", "統計量（標本から計算した値）", WARM, "標本を取り直すと変わる")]
    for key, title, color, sub in groups:
        vals = sp.get(key) or []
        if not vals:
            continue
        c.rect(8, y - 15, 5, 18, color, rx=2)
        y = c.para(20, y, title, 330, 13.5, color, "bold")
        y = c.para(20, y, sub, 330, 12, INK2)
        for v in vals:
            y = c.para(28, y + 2, "・" + v, 322, 13, INK)
        y += 14
    if sp.get("note"):
        y = c.para(8, y, sp["note"], 344, 12.5, INK2)
    return c.done(y + 4)


# ---- 尺度の階段にデータを置く（段ごとに1行。スマホで読める幅にする） ----
STEP_OPS = ["＝ ≠ だけ", "＜ ＞ まで", "＋ − まで", "× ÷ まで"]


def ladder(sp: dict) -> str:
    c = Canvas()
    rows = [[] for _ in SCALES]
    for it in sp["items"]:
        rows[it["scale"]].append(it)
    y = 8
    lx, lw, cx0, cx1 = 8, 70, 84, 352
    for i, name in enumerate(SCALES):
        color = WARM if i < 2 else BLUE
        bg = WARM_BG if i < 2 else LIGHT
        # 中のカードを並べる（左から詰めて、はみ出したら次の行）
        cards, x, yy, rowh = [], cx0 + 6, y + 6, 0
        for it in rows[i]:
            name_l = wrap(it["name"], cx1 - cx0 - 24, 13)
            note_l = wrap(it.get("note", ""), cx1 - cx0 - 24, 12) if it.get("note") else []
            wpx = max([sum(_w(ch) * 13 for ch in ln) for ln in name_l] + [sum(_w(ch) * 12 for ch in ln) for ln in note_l]) + 16
            hpx = 10 + len(name_l) * 17 + len(note_l) * 16 + 2
            if x + wpx > cx1 - 4 and x > cx0 + 6:
                x, yy = cx0 + 6, yy + rowh + 6
                rowh = 0
            cards.append((x, yy, wpx, hpx, name_l, note_l, it.get("ng")))
            x += wpx + 6
            rowh = max(rowh, hpx)
        band = (yy + rowh + 6 - y) if cards else 36
        band = max(band, 44)
        c.rect(lx, y, cx1 - lx, band, bg, rx=8, stroke=color)
        c.text(lx + 8, y + 20, name, 14, color, weight="bold")
        c.text(lx + 8, y + 37, STEP_OPS[i], 11, INK2)
        for (x, yy, wpx, hpx, name_l, note_l, ng) in cards:
            c.rect(x, yy, wpx, hpx, SURFACE, rx=6, stroke=color)
            ty = yy + 18
            for ln in name_l:
                c.text(x + 8, ty, ln, 13, INK, weight="bold"); ty += 17
            for ln in note_l:
                c.text(x + 8, ty - 1, ln, 12, RED if ng else INK2); ty += 16
        if not cards:
            c.text(cx0 + 10, y + 27, "（この段のデータはない）", 11.5, INK3)
        y += band + 6
    c.rect(lx, y + 4, 10, 10, WARM, rx=2); c.text(lx + 16, y + 13, "質的変数（名義・順序）", 12, INK2)
    c.rect(lx + 176, y + 4, 10, 10, BLUE, rx=2); c.text(lx + 192, y + 13, "量的変数（間隔・比例）", 12, INK2)
    y += 34
    if sp.get("note"):
        y = c.para(8, y, sp["note"], 344, 12.5, INK2)
    return c.done(y + 4)


# ---- 棒グラフ（値・平均の線） ----
def bars(sp: dict) -> str:
    if (drawn := _drawn(sp, "bars")):   # 画面と同じ math-lab の関数で描く（#696）
        return drawn
    c = Canvas()
    data = sp["bars"]
    unit = sp.get("unit", "")
    vmax = max(v for _, v in data)
    top, base, left, right = 46, 196, 16, 344
    y = 20
    dec = sp.get("decimals")
    fmt = (lambda v: f"{v:.{dec}f}") if dec is not None else _num
    if sp.get("title"):
        c.para(8, y, sp["title"], 230 if "mean" in sp else 344, 13.5, INK, "bold")
    scale = (base - top - 16) / vmax
    n = len(data)
    slot = (right - left) / n
    bw = min(44, slot * 0.6)
    c.line(left, base, right, base, INK2, 1)
    vals = [v for _, v in data]
    if sp.get("ref"):   # 基準の値の点線（#46 の U01：元の売価）。棒と数より先に描き、数の白い縁取りで線が隠れるようにする
        ry = base - sp["ref"]["value"] * scale
        c.line(left, ry, right, ry, INK, 1.4, "5 4")   # 何の線かは note に書く（線には文字を置かない）
    hi, lo = max(vals), min(vals)
    for i, (lab, v) in enumerate(data):
        cx = left + slot * (i + 0.5)
        color = BLUE if v in (hi, lo) and sp.get("mark_extremes") else SOFT
        c.rect(cx - bw / 2, base - v * scale, bw, v * scale, color, rx=3)
        c.add(f'<text x="{cx:.1f}" y="{base - v * scale - 6:.1f}" font-size="12.5" fill="{INK}" text-anchor="middle" font-weight="bold" '
              f'stroke="{BG}" stroke-width="4" paint-order="stroke">{esc(fmt(v) + unit)}</text>')
        for k, ln in enumerate(wrap(lab, slot - 4, 11.5)):
            c.text(cx, base + 16 + k * 14, ln, 11.5, INK2, "middle")
    if sp.get("between"):   # 棒と棒の間の言葉（倍率など。#46 の U01）
        for i, lab in enumerate(sp["between"]):
            x = left + slot * (i + 1)
            yv = base - max(data[i][1], data[i + 1][1]) * scale - 26
            c.add(f'<text x="{x:.1f}" y="{yv:.1f}" font-size="12.5" fill="{ORANGE}" text-anchor="middle" font-weight="bold" '
                  f'stroke="{BG}" stroke-width="4" paint-order="stroke">{esc(lab)}</text>')
    if "mean" in sp:
        m = Fraction(str(sum(Fraction(str(v)) for v in vals))) / n
        my = base - float(m) * scale
        c.line(left, my, right, my, ORANGE, 2, "6 4")
        c.line(right - 112, 15, right - 88, 15, ORANGE, 2, "6 4")
        c.text(right, 20, f"平均 {fmt(float(m))}{unit}", 12.5, ORANGE, "end", "bold")
    y = base + 16 + 14 * max(len(wrap(lab, slot - 4, 11.5)) for lab, _ in data) + 8
    if sp.get("mark_extremes"):
        r = Fraction(str(hi)) / Fraction(str(lo))
        y = c.para(8, y, f"最大 {fmt(hi)}{unit} ÷ 最小 {fmt(lo)}{unit} ≒ {float(r):.1f}倍", 344, 13, INK, "bold")
    if sp.get("note"):
        y = c.para(8, y + 2, sp["note"], 344, 12.5, INK2)
    return c.done(y + 4)


def _num(v) -> str:
    """図の中の数。負の印は本文と同じ「−」（U+2212。独立審査 2026-12-14 の R9C-10：箱ひげ図の「柵 -1」が本文の「−1」と違う字だった）"""
    s = f"{v:.3f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s.replace("-", "−")


# ---- 組合せを並べる（何通りか・その中の何通りか） ----
def pairs(sp: dict) -> str:
    from itertools import combinations
    c = Canvas()
    items, k, mark = sp["items"], sp["k"], sp.get("mark")
    combos = list(combinations(items, k))
    hit = [cb for cb in combos if mark in cb]
    y = c.para(8, 22, sp.get("title", f"{len(items)}つから{k}つを選ぶ：全部で{len(combos)}通り"), 344, 13.5, INK, "bold")
    per = 5
    bw, bh, gx = 62, 34, 8
    x0 = (W - (per * bw + (per - 1) * gx)) / 2
    y += 4
    for i, cb in enumerate(combos):
        x = x0 + (i % per) * (bw + gx)
        yy = y + (i // per) * (bh + 8)
        on = mark in cb
        c.rect(x, yy, bw, bh, BLUE if on else SURFACE, rx=8, stroke=BLUE)
        c.text(x + bw / 2, yy + 22, "・".join(cb), 13.5, SURFACE if on else INK, "middle", "bold")
    y += ((len(combos) - 1) // per + 1) * (bh + 8) + 16
    if mark:
        p = Fraction(len(hit), len(combos))
        y = c.para(8, y, f"{mark} を含む選び方（色付き）：{len(hit)}通り → 確率 {len(hit)}/{len(combos)}＝{p.numerator}/{p.denominator}", 344, 13, INK)
    if sp.get("note"):
        y = c.para(8, y + 2, sp["note"], 344, 12.5, INK2)
    return c.done(y + 4)


# ---- かけ算で数える（各段の通り数を掛ける） ----
def product(sp: dict) -> str:
    c = Canvas()
    fs = sp["factors"]
    total = 1
    for _, n in fs:
        total *= n
    y = c.para(8, 22, sp.get("title", "それぞれの選び方を掛ける"), 344, 13.5, INK, "bold")
    bw, gap = 64, 26
    x0 = 10
    for i, (lab, n) in enumerate(fs):
        x = x0 + i * (bw + gap)
        c.rect(x, y + 4, bw, 56, LIGHT, rx=8, stroke=BLUE)
        c.text(x + bw / 2, y + 26, lab, 12.5, INK2, "middle")
        c.text(x + bw / 2, y + 48, f"{n}通り", 14, BLUE, "middle", "bold")
        c.text(x + bw + gap / 2, y + 40, "×" if i < len(fs) - 1 else "＝", 16, INK, "middle", "bold")
    x = x0 + len(fs) * (bw + gap)
    c.text(min(x, W - 8), y + 40, f"{total}通り", 15, ORANGE, "end" if x > W - 70 else "start", "bold")
    y += 80
    if sp.get("note"):
        y = c.para(8, y, sp["note"], 344, 12.5, INK2)
    return c.done(y + 4)


# ---- 捕獲再捕獲（印の割合で全体を推し量る） ----
def capture(sp: dict) -> str:
    c = Canvas()
    M, n, m = sp["marked"], sp["second"], sp["recaught"]
    r = Fraction(m, n)
    N = Fraction(M) / r
    panels = [(f"1回目：{M}匹に印", M, M), (f"2回目：{n}匹を捕まえる", n, m)]
    for p, (title, cnt, mk) in enumerate(panels):
        x0 = 8 + p * 178
        c.para(x0, 22, title, 168, 12.5, INK, "bold")
        cols = 10
        for i in range(cnt):
            cx = x0 + 9 + (i % cols) * 16
            cy = 56 + (i // cols) * 16
            c.circle(cx, cy, 6, ORANGE if i < mk else SURFACE, stroke=ORANGE if i < mk else INK2, width=1.2)
    y = 56 + ((max(M, n) - 1) // 10 + 1) * 16 + 10
    c.circle(16, y - 4, 6, ORANGE, stroke=ORANGE); c.text(28, y, "印あり", 12, INK2)
    y += 22
    y = c.para(8, y, f"2回目の中の印の割合：{m}/{n}＝{r.numerator}/{r.denominator}", 344, 13, INK)
    y = c.para(8, y, f"池全体でも印の{M}匹が{r.numerator}/{r.denominator}なら：{M}÷({r.numerator}/{r.denominator})＝約{int(N)}匹", 344, 13, INK, "bold")
    if sp.get("note"):
        y = c.para(8, y + 2, sp["note"], 344, 12.5, INK2)
    return c.done(y + 4)


# ---- 有限母集団修正の係数 ----
def fpc(sp: dict) -> str:
    c = Canvas()
    N, n = sp["N"], sp["n"]
    k = (N - n) / (N - 1)
    y = c.para(8, 22, f"係数 (N−n)/(N−1)：N＝{N:,} のとき", 344, 13.5, INK, "bold")
    left, right, top, base = 44, 344, y + 6, y + 150
    X = lambda v: left + v / N * (right - left)  # noqa: E731
    Y = lambda v: base - v * (base - top)        # noqa: E731
    for t in (0, 0.5, 1):
        c.line(left, Y(t), right, Y(t), GRID, 1)
        c.text(left - 6, Y(t) + 4, _num(t), 11.5, INK2, "end")
    for t, a in ((0, "middle"), (N // 2, "middle"), (N, "end")):
        c.text(X(t), base + 16, f"{t:,}", 11.5, INK2, a)
    c.text(right, base + 32, "選ぶ数 n", 11.5, INK2, "end")
    c.poly([(X(0), Y(1)), (X(N), Y(0))], BLUE, 2)
    c.line(left, Y(1), right, Y(1), INK2, 1, "4 3")
    c.text(right, Y(1) - 6, "戻して選ぶ＝1（修正なし）", 11.5, INK2, "end")
    c.circle(X(n), Y(k), 5, ORANGE, stroke=SURFACE, width=2)
    c.text(X(n) + 9, Y(k) + 18, f"n＝{n}：{k:.3f}", 13, ORANGE, weight="bold")
    y = base + 48
    y = c.para(8, y, f"分散は約{k:.2f}倍、標準偏差は √{k:.3f}≒{k ** 0.5:.2f}倍。n が N に近づくほど係数は0に近づく。", 344, 12.5, INK2)
    return c.done(y + 4)


# ---- 四分位数（ラボ・本文と同じ定義：中央値を除いた下半分・上半分の中央値） ----
def _median(s):
    n = len(s)
    return s[(n - 1) // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def five(values):
    s = sorted(values)
    n, h = len(s), len(s) // 2
    q1, q2, q3 = _median(s[:h]), _median(s), _median(s[n - h:])
    iqr = q3 - q1
    lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    inside = [x for x in s if lo <= x <= hi]
    return {"min": s[0], "max": s[-1], "q1": q1, "q2": q2, "q3": q3, "iqr": iqr, "lo": lo, "hi": hi,
            "wlo": inside[0], "whi": inside[-1], "out": [x for x in s if x < lo or x > hi], "mean": sum(s) / n}


def _box(c, F, y, X, color=BLUE, fence=False, label=None, mean=None):
    if label:
        c.text(8, y - 22, label, 12.5, INK, weight="bold")   # 柵の点線（y−16から）と箱に重ならない高さ
    if fence:
        for v in (F["lo"], F["hi"]):
            c.line(X(v), y - 16, X(v), y + 16, RED, 1.2, "3 3")
    c.line(X(F["wlo"]), y, X(F["q1"]), y, color, 2); c.line(X(F["q3"]), y, X(F["whi"]), y, color, 2)
    for v in (F["wlo"], F["whi"]):
        c.line(X(v), y - 7, X(v), y + 7, color, 2)
    c.rect(X(F["q1"]), y - 11, max(1, X(F["q3"]) - X(F["q1"])), 22, color, rx=3, opacity=0.15)
    c.add(f'<rect x="{X(F["q1"]):.1f}" y="{y - 11}" width="{max(1, X(F["q3"]) - X(F["q1"])):.1f}" height="22" rx="3" fill="none" stroke="{color}" stroke-width="2"/>')
    c.line(X(F["q2"]), y - 11, X(F["q2"]), y + 11, color, 3)
    for v in F["out"]:
        c.circle(X(v), y, 4.5, SURFACE, stroke=RED, width=2)
    if mean is not None:                                       # 平均の位置（▲）。中央値（箱の中の線）との違いを見せる
        m = X(mean)
        c.add(f'<path d="M{m:.1f} {y + 13} l-5 8 h10 z" fill="{INK}"/>')
        c.text(m, y + 32, f"平均 {_num(round(mean, 2))}", 11, INK, "middle")


def _axis(c, lo, hi, y, step, X):
    c.line(16, y, W - 16, y, INK2, 1)
    t = lo
    while t <= hi + 1e-9:
        c.text(X(t), y + 15, _num(t), 11, INK2, "middle")
        t += step


# ---- 標準化の物差し（集団ごとの数直線を、z の数直線にそろえる。目盛りの数は marks に書いた z の所だけ） ----
def zscale(sp: dict) -> str:
    c = Canvas()
    rows = sp["rows"]                         # [{label, mean, sd, x}]
    zs = sp.get("marks", [0, 2])              # 数を書く z
    zlo, zhi = int(sp.get("zlo", -3)), int(sp.get("zhi", 3))
    X = lambda z: 24 + (z - zlo) / (zhi - zlo) * (W - 48)  # noqa: E731
    y = 8
    if sp.get("title"):
        y = c.para(8, 22, sp["title"], 344, 13.5, INK, "bold") - 8
    top = y + 14
    colors = [BLUE, ORANGE]
    ys = []
    rows = [dict(r) for r in rows]
    for r in rows:                            # data：平均とデータの標準偏差（n で割る）を図を作るときに計算する（丸めない。第10章 R10A-25）
        if "data" in r:
            d = [Fraction(str(v)) for v in r["data"]]
            m = sum(d) / len(d)
            r["mean"], r["sd"] = float(m), math.sqrt(float(sum((v - m) ** 2 for v in d) / len(d)))
    for k, r in enumerate(rows):
        yy = top + 26 + k * 52
        ys.append(yy)
        col = colors[k % len(colors)]
        unit = sp.get("unit", "")
        # sd_decimals：標準偏差が割り切れないとき、本文と同じ桁で見せる（「約1.20」を 1.195 と書かない。第10章 10.1）
        sdd = sp.get("sd_decimals")
        sd_s = _num(r["sd"]) if sdd is None else f'{r["sd"]:.{int(sdd)}f}'
        sdn = sp.get("sd_name", "標準偏差")     # 何で割った標準偏差か（第10章：データの標準偏差。R10Z-35）
        c.text(8, yy - 12, f'{r["label"]}（{unit}平均{_num(r["mean"])}・{sdn}{"約" if sdd is not None else ""}{sd_s}）', 12, INK, weight="bold")
        c.line(16, yy, W - 16, yy, INK2, 1)
        for z in range(zlo, zhi + 1):
            c.line(X(z), yy - 4, X(z), yy + 4, INK2, 1)
        for z in sp.get("row_marks", zs):         # 元の目盛りに値を書く z（割り切れない標準偏差では平均だけにする）
            v = r["mean"] + z * r["sd"]
            vs = _num(v) if (sdd is None or z == 0) else f"{v:.{int(sdd)}f}".replace("-", "−")
            if "row_marks" in sp and z in zs:     # 点線と重ならないよう、線の右に寄せて書く（第10章 10.1 の図。G3）
                c.text(X(z) + 4, yy + 17, vs, 11.5, INK2, "start")
            else:
                c.text(X(z), yy + 17, vs, 11.5, INK2, "middle")
        if "x" in r:
            zx = (r["x"] - r["mean"]) / r["sd"]
            c.circle(X(zx), yy, 6, col)
            if sp.get("show_x"):                  # 点の上に元の値（第10章 10.1：目盛りに平均しか書かないとき）
                if sp.get("x_right"):              # 見出しに掛からないよう、点の右に書く（第10章 R10Z-15）
                    c.text(X(zx) + 9, yy + 4, _num(r["x"]), 11.5, INK, "start", "bold")
                else:
                    c.text(X(zx), yy - 10, _num(r["x"]), 11.5, INK, "middle", "bold")
    zy = top + 26 + len(rows) * 52
    c.text(8, zy - 12, "z（平均から標準偏差いくつ分か）", 12, INK, weight="bold")
    c.line(16, zy, W - 16, zy, INK2, 1.5)
    for z in range(zlo, zhi + 1):
        c.line(X(z), zy - 5, X(z), zy + 5, INK2, 1.5)
        if z in zs:
            c.text(X(z), zy + 18, _num(z), 12, INK, "middle", "bold")
    for z in zs:
        if sp.get("short_guides"):            # 点線を各段の線の近くだけにし、見出しの字に掛けない（第10章 R10Z-15）
            for yy in ys + [zy]:
                c.line(X(z), yy - 6, X(z), yy + 6, INK2, 1, "4 3")
        else:
            c.line(X(z), top + 22, X(z), zy, INK2, 1, "4 3")
    for k, r in enumerate(rows):                              # z の目盛りの上にも、各集団の値の点を重ねて打つ
        if "x" in r:
            zx = (r["x"] - r["mean"]) / r["sd"]
            c.circle(X(zx), zy - 9 * k, 6, colors[k % len(colors)])
            if sp.get("z_labels"):                # z の目盛りの上の点に、どの行の点かを添える（第10章 R10A-14）
                lab = r["label"] + (f'（{_num(r["x"])}{sp.get("x_unit", "")}）' if sp.get("x_unit") else "")
                c.text(X(zx) + 9, zy - 14 * k - 6, lab, 11, INK, "start")
    y = zy + 30
    if sp.get("note"):
        y = c.para(8, y + 4, sp["note"], 344, 12.5, INK2)
    return c.done(y + 6)


# ---- 代表値の位置（点を数直線に積み、平均・中央値・最頻値に縦線。数は図を作るときに計算する） ----
def centers(sp: dict) -> str:
    if (drawn := _drawn(sp, "centers")):   # 画面と同じ math-lab の関数で描く（D3a。#577）
        return drawn
    c = Canvas()
    d = sorted(sp["data"]); n = len(d)
    lo, hi = sp.get("lo", min(d)), sp.get("hi", max(d))
    X = lambda v: 24 + (v - lo) / (hi - lo) * (W - 48)  # noqa: E731
    mean = Fraction(sum(Fraction(str(v)) for v in d), n)
    med = (Fraction(str(d[(n - 1) // 2])) + Fraction(str(d[n // 2]))) / 2
    cnt = {}
    for v in d:
        cnt[v] = cnt.get(v, 0) + 1
    top = max(cnt.values()); modes = [v for v in cnt if cnt[v] == top]
    y = 8
    if sp.get("title"):
        y = c.para(8, 22, sp["title"], 344, 13.5, INK, "bold") - 8
    marks = [("平均", float(mean), BLUE, None)]
    if sp.get("median", True):
        marks.append(("中央値", float(med), ORANGE, "6 4"))
    if sp.get("mode", True):                                 # 最頻値が2つ以上なら、全部に線を引く
        for mv in sorted(modes):
            marks.append(("最頻値", float(mv), VIOLET, "2 3"))
    base = y + 30 + 12 * top
    seen = {}
    for v in d:
        seen[v] = seen.get(v, 0) + 1
        c.circle(X(v), base - 8 - (seen[v] - 1) * 12, 5, INK2)
    for name, v, col, dash in marks:                          # 線は点の上に重ね、名前は下の凡例に置く
        c.line(X(v), y + 14, X(v), base, col, 2.5, dash)
    c.line(16, base, W - 16, base, INK2, 1)
    for t in sp.get("ticks", []):
        c.text(X(t), base + 15, _num(t), 11, INK2, "middle")
    y = base + 22
    for name, v, col, dash in marks:
        c.line(10, y + 10, 30, y + 10, col, 2.5, dash)
        c.text(36, y + 14, f"{name} {_num(round(v, 2))}", 12, INK2)
        y += 18
    if sp.get("axis_label"):
        y = c.para(8, y + 14, sp["axis_label"], 344, 12, INK2)   # 凡例の最後の行に重ならないよう1行下げる（math-lab と同じ。#577）
    if sp.get("note"):
        y = c.para(8, y + 4, sp["note"], 344, 12.5, INK2)
    return c.done(y + 6)


# ---- ヒストグラム（階級・度数。幅が違えば度数密度。箱ひげ図を下に付けられる） ----
def hist(sp: dict) -> str:
    if (drawn := _drawn(sp, "hist")):   # 画面と同じ math-lab の関数で描く（D3a。#577）
        return drawn
    c = Canvas()
    if "data" in sp:                        # データと階級の幅から数える
        a0, w, top = sp["start"], sp["width"], max(sp["data"])
        cls, a = [], a0
        while a <= top:
            cls.append([a, a + w, sum(1 for x in sp["data"] if a <= x < a + w)])
            a += w
    else:
        cls = sp["classes"]                 # [[下限, 上限, 度数], …]
    dens = sp.get("density", False)
    lo, hi = cls[0][0], cls[-1][1]
    X = lambda v: 16 + (v - lo) / (hi - lo) * (W - 32)  # noqa: E731
    y = 8
    if sp.get("title"):
        y = c.para(8, 22, sp["title"], 344, 13.5, INK, "bold") - 8
    top, base = y + 26, y + 170
    hts = [(n / (b - a) if dens else n) for a, b, n in cls]
    mx = max(hts) or 1
    total = sum(n for _, _, n in cls)
    mark = sp.get("mark")
    for i, ((a, b, n), h) in enumerate(zip(cls, hts)):
        hh = h / mx * (base - top - 18)
        col = ORANGE if mark is not None and i == mark else BLUE
        c.rect(X(a), base - hh, X(b) - X(a) - 1.5, hh, col, opacity=0.8)
        lab = (f"{_num(round(h, 3))}" if dens else f"{n}")
        c.add(f'<text x="{(X(a) + X(b)) / 2:.1f}" y="{base - hh - 5:.1f}" font-size="12" fill="{INK}" text-anchor="middle" font-weight="bold" '
              f'stroke="{BG}" stroke-width="4" paint-order="stroke">{esc(lab)}</text>')
    ticks = sorted({v for a, b, _ in cls for v in (a, b)})
    c.line(16, base, W - 16, base, INK2, 1)
    for t in ticks:
        c.text(X(t), base + 15, _num(t), 11, INK2, "middle")
    y = base + 24
    if sp.get("axis_label"):
        c.text(W - 16, base + 31, sp["axis_label"], 11, INK2, "end"); y = base + 46
    if dens:
        y += 8
        for a, b, n in cls:
            y = c.para(8, y + 4, f"{_num(a)}〜{_num(b)}：度数{n}÷幅{_num(b - a)}{'＝' if exact(n / (b - a), 3) else '≒'}高さ{_num(round(n / (b - a), 3))}（面積＝{n}）", 344, 12.5, INK)
    elif sp.get("cumulative"):
        y += 8
        cum = 0
        row = []
        for a, b, n in cls:
            cum += n
            row.append(f"{_num(b)}未満 {cum / total:.2f}")
        y = c.para(8, y + 4, "累積相対度数：" + "、".join(row), 344, 12.5, INK)
    if sp.get("box"):
        F = five(sp["box"])
        y += 40
        _box(c, F, y, X, ORANGE, fence=True)
        y += 26
        y = c.para(8, y + 10, f"箱ひげ図：Q₁ {_num(F['q1'])}・中央値 {_num(F['q2'])}・Q₃ {_num(F['q3'])}。柵 {_num(F['lo'])}〜{_num(F['hi'])} の外（○）が外れ値候補", 344, 12, INK2)
    if sp.get("note"):
        y = c.para(8, y + 10, sp["note"], 344, 12.5, INK2)
    return c.done(y + 6)


# ---- 箱ひげ図（データから5つの数を計算して描く。複数並べられる） ----
def boxplot(sp: dict) -> str:
    if (drawn := _drawn(sp, "boxplot")):   # 画面と同じ math-lab の関数で描く（D3a。#577）
        return drawn
    c = Canvas()
    rows = sp["rows"]                       # [{label, data}]
    Fs = [five(r["data"]) for r in rows]
    lo = sp.get("lo", min(min(r["data"]) for r in rows))
    hi = sp.get("hi", max(max(max(r["data"]) for r in rows), max(F["hi"] for F in Fs) if sp.get("fence") else 0))
    step = sp.get("step", 10)
    lo, hi = step * (lo // step), step * -(-hi // step)
    X = lambda v: 16 + (v - lo) / (hi - lo) * (W - 32)  # noqa: E731
    y = 8
    if sp.get("title"):
        y = c.para(8, 22, sp["title"], 344, 13.5, INK, "bold") - 8
    y += 38
    for r, F in zip(rows, Fs):
        mean = sum(r["data"]) / len(r["data"]) if sp.get("mean") else None
        _box(c, F, y, X, BLUE, fence=sp.get("fence"), label=r.get("label"), mean=mean)
        y += 64 if mean is not None else 52
    _axis(c, lo, hi, y - 22, step, X)
    y += 6
    for r, F in zip(rows, Fs):
        head = f"{r['label']}：" if r.get("label") else ""
        out = "・".join(_num(v) for v in F["out"]) or "なし"
        y = c.para(8, y + 4, f"{head}Q₁ {_num(F['q1'])}・中央値 {_num(F['q2'])}・Q₃ {_num(F['q3'])}" + (f"・IQR {_num(F['iqr'])}" if sp.get('iqr', True) else ""), 344, 12.5, INK)
        if sp.get("fence"):
            y = c.para(8, y, f"柵 {_num(F['lo'])} と {_num(F['hi'])} → 外れ値候補：{out}", 344, 12.5, RED if F["out"] else INK2)
    if sp.get("note"):
        y = c.para(8, y + 4, sp["note"], 344, 12.5, INK2)
    return c.done(y + 6)


# ---- 折れ線（時系列。幾何平均の率で結んだ線・指数平滑の線を計算して重ねられる） ----
def line(sp: dict) -> str:
    if (drawn := _drawn(sp, "line")):   # 画面と同じ math-lab の関数で描く（D3b。#577）
        return drawn
    c = Canvas()
    series = [dict(s) for s in sp["series"]]           # [{label, values}]
    labels = sp.get("labels") or [str(i + 1) for i in range(len(series[0]["values"]))]
    first = series[0]["values"]
    extra = []
    if sp.get("geom"):                                    # 最初と最後を同じ倍率で結ぶ（平均成長率の線）
        m = len(first) - 1
        g = (first[-1] / first[0]) ** (1 / m)
        r = round((g - 1) * 100, 2)
        rate = ("＋" if r > 0 else "−" if r < 0 else "") + _num(abs(r))
        extra.append({"label": f"毎期 {_num(round(g, 4))}倍（{rate}%）の線（倍率の幾何平均）", "values": [first[0] * g ** i for i in range(m + 1)], "dash": "6 4"})
    if sp.get("smooth") is not None:                      # 指数平滑 S_t＝αx_t＋(1−α)S_{t−1}
        a, sm = sp["smooth"], [first[0]]
        for x in first[1:]:
            sm.append(a * x + (1 - a) * sm[-1])
        extra.append({"label": f"指数平滑（α＝{_num(a)}）", "values": sm, "dash": "6 4"})
    if sp.get("ma") is not None:                          # 中央移動平均（窓が端からはみ出す時点は None で描かない）
        m, h = sp["ma"], (sp["ma"] - 1) // 2
        mv = [None if i < h or i + h >= len(first) else sum(first[i - h:i + h + 1]) / m for i in range(len(first))]
        extra.append({"label": f"中央{m}点移動平均", "values": mv, "dash": "6 4"})
    allv = [v for s in series + extra for v in s["values"] if v is not None]
    lo, hi = min(allv), max(allv)
    if sp.get("zero"):
        lo = 0
    pad = (hi - lo) * 0.15 or 1
    lo, hi = lo - (0 if sp.get("zero") else pad), hi + pad
    y = 8
    if sp.get("title"):
        y = c.para(8, 22, sp["title"], 344, 13.5, INK, "bold") - 8
    top, base = y + 22, y + 170
    n = len(labels)
    X = lambda i: 30 + i * (W - 60) / max(1, n - 1)            # noqa: E731
    Y = lambda v: base - (v - lo) / (hi - lo) * (base - top)  # noqa: E731
    c.line(16, base, W - 16, base, INK2, 1)
    colors = [BLUE, ORANGE, VIOLET]
    alls = series + extra
    def above(k, i):   # ふだんは点の上。同じ時点のほかの線の点が上に近く（18px 以内）にあるときだけ、低い方の字を下に（横軸の名前に入らないときは上）
        v = alls[k]["values"][i]
        if Y(v) + 19 > base - 6:
            return True
        return not any(j != k and i < len(o["values"]) and o["values"][i] is not None and o["values"][i] > v and Y(v) - Y(o["values"][i]) < 18
                       for j, o in enumerate(alls))
    for k, s in enumerate(series + extra):
        col = colors[k % len(colors)]
        pts = [(X(i), Y(v), i) for i, v in enumerate(s["values"]) if v is not None]
        c.poly([(px, py) for px, py, _ in pts], col, 2.5, dash=s.get("dash"))
        for px, py, i in pts:
            c.circle(px, py, 4, col)
            if k == 0 or s.get("show_values", True):
                c.add(f'<text x="{px:.1f}" y="{(py - 9) if above(k, i) else (py + 19):.1f}" font-size="12" fill="{INK}" text-anchor="middle" font-weight="bold" '
                      f'stroke="{BG}" stroke-width="4" paint-order="stroke">{esc(_num(round(s["values"][i], 2)))}</text>')
    for i, t in enumerate(labels):
        c.text(X(i), base + 16, t, 11.5, INK2, "middle")
    y = base + 32
    for k, s in enumerate(series + extra):
        col = colors[k % len(colors)]
        c.line(10, y - 4, 30, y - 4, col, 2.5, s.get("dash"))
        y = c.para(36, y, s.get("label", ""), 316, 12, INK2)
    if sp.get("note"):
        y = c.para(8, y + 4, sp["note"], 344, 12.5, INK2)
    return c.done(y + 6)


# ---- 偏差（平均からのずれ）を行ごとに線で見せる。偏差平方和・分散は図を作るときに計算する ----
def dev(sp: dict) -> str:
    c = Canvas()
    rows = sp["rows"]                       # [{label, data}]
    allv = [v for r in rows for v in r["data"]]
    step = sp.get("step", 2)
    lo, hi = step * (min(allv) // step), step * -(-max(allv) // step)
    X = lambda v: 16 + (v - lo) / (hi - lo) * (W - 32)  # noqa: E731
    y = 8
    if sp.get("title"):
        y = c.para(8, 22, sp["title"], 344, 13.5, INK, "bold") - 8
    y += 14
    colors = [BLUE, ORANGE, RED]
    grand = sp.get("grand")                 # 群に分けたデータ：全体の平均の線と、群の平均から全体の平均までの太い線（群間）を足す
    G = Fraction(sum(Fraction(str(v)) for v in allv), len(allv))
    top0 = y
    ssb = ssw = Fraction(0)
    for k, r in enumerate(rows):
        d = r["data"]; n = len(d); m = Fraction(sum(Fraction(str(v)) for v in d), n)
        ss = sum((Fraction(str(v)) - m) ** 2 for v in d)
        ssb += n * (m - G) ** 2; ssw += ss
        col = colors[k % len(colors)]
        c.text(8, y + 4, r["label"], 12.5, INK, weight="bold")
        y0 = y + 14
        c.line(X(float(m)), y0 - 4, X(float(m)), y0 + 12 * n, INK2, 1.5)
        if grand:
            c.add(f'<line x1="{X(float(G)):.1f}" y1="{y0 - 6}" x2="{X(float(m)):.1f}" y2="{y0 - 6}" stroke="{INK}" stroke-width="4"/>')
        for i, v in enumerate(d):
            yy = y0 + 4 + i * 12
            c.add(f'<line x1="{X(float(m)):.1f}" y1="{yy}" x2="{X(v):.1f}" y2="{yy}" stroke="{col}" stroke-width="2" stroke-dasharray="4 3"/>')
            c.circle(X(v), yy, 4, col)
        y = y0 + 12 * n + 6
        if grand or sp.get("plain"):   # plain：平均だけを書く（教科書の第8章。平方和はまだ習っていない。#719）
            y = c.para(8, y + 8, f"平均 {_num(float(m))}", 344, 12.5, INK) + 4
        else:
            y = c.para(8, y + 8, f"平均 {_num(float(m))}・偏差平方和 {_num(float(ss))}・分散（n）{_num(float(ss / n))}・不偏分散 {_num(float(ss / (n - 1)))}", 344, 12.5, INK) + 4
    if grand:
        c.add(f'<line x1="{X(float(G)):.1f}" y1="{top0}" x2="{X(float(G)):.1f}" y2="{y}" stroke="{INK}" stroke-width="1.5" stroke-dasharray="6 4"/>')
    _axis(c, lo, hi, y + 2, step, X)
    y += 26
    if grand:
        y = c.para(8, y + 4, f"点線の縦線は全体の平均 {_num(float(G))}。太い線（群の平均と全体の平均のずれ）から群間の平方和 {_num(float(ssb))}、細い点線（各値と群の平均のずれ）から群内の平方和 {_num(float(ssw))}", 344, 12.5, INK) + 2
    if sp.get("note"):
        y = c.para(8, y + 4, sp["note"], 344, 12.5, INK2)
    return c.done(y + 6)


# ---- 散布図（cov：平均の点からの偏差の積を長方形で。resid：平均の線からの偏差と、回帰直線からの残差） ----
def _scatter_fit(sp: dict) -> str:
    c = Canvas()
    xs, ys = sp["x"], sp["y"]
    L, R = 40, W - 14
    y = 8
    if sp.get("title"):
        y = c.para(8, 22, sp["title"], 344, 13.5, INK, "bold") - 8
    T = y + 20; B = T + 210; P = 12
    X = lambda v: L + P + (float(v) - xs["lo"]) / (xs["hi"] - xs["lo"]) * (R - L - 2 * P)  # noqa: E731
    Y = lambda v: B - P - (float(v) - ys["lo"]) / (ys["hi"] - ys["lo"]) * (B - T - 2 * P)  # noqa: E731
    for t in range(int(ys["lo"]), int(ys["hi"]) + 1, ys.get("step", 1)):
        c.line(L, Y(t), R, Y(t), GRID, 1)
        c.text(L - 6, Y(t) + 4, _num(t), 11, INK2, "end")
    for t in range(int(xs["lo"]), int(xs["hi"]) + 1, xs.get("step", 1)):
        c.text(X(t), B + 15, _num(t), 11, INK2, "middle")
    c.line(L, B, R, B, INK2, 1)
    cols = [BLUE, ORANGE, VIOLET]; dashes = [None, "6 4", "2 3"]; lines = []
    for k, st in enumerate(sp["sets"]):
        if st.get("adjust") is not None:     # 点が (x, z, y) の組なら、y から adjust×z を引いた値を縦にとる（重回帰で、もう1つの変数の分を除いた見え方）
            c_adj = Fraction(str(st["adjust"]))
            pts = [(Fraction(str(a)), Fraction(str(v)) - c_adj * Fraction(str(z))) for a, z, v in st["points"]]
        else:
            pts = [(Fraction(str(a)), Fraction(str(b))) for a, b in st["points"]]
        n = len(pts); mx = sum(p[0] for p in pts) / n; my = sum(p[1] for p in pts) / n
        sxy = sum((a - mx) * (b - my) for a, b in pts); sxx = sum((a - mx) ** 2 for a, _ in pts); syy = sum((b - my) ** 2 for _, b in pts)
        b1 = sxy / sxx; a1 = my - b1 * mx; r = float(sxy) / (float(sxx) * float(syy)) ** 0.5
        col = cols[k % 3]
        c.line(X(xs["lo"]), Y(a1 + b1 * xs["lo"]), X(xs["hi"]), Y(a1 + b1 * xs["hi"]), col, 2, dashes[k % 3])
        for a, b in pts:
            if k % 2:
                c.add(f'<rect x="{X(a) - 4:.1f}" y="{Y(b) - 4:.1f}" width="8" height="8" fill="{col}"/>')
            else:
                c.circle(X(a), Y(b), 4.5, col)
        ratio = (float(syy) / float(sxx)) ** 0.5
        if sp.get("slope_only"):
            lines.append((col, dashes[k % 3], k % 2, f"{st['label']}：傾き {_num(round(float(b1), 2))}"))
        else:
            lines.append((col, dashes[k % 3], k % 2, f"{st['label']}：相関係数 {_num(round(r, 2))}×標準偏差の比 {_num(round(ratio, 2))}＝傾き {_num(float(b1))}"))
    y = B + 34
    c.text(R, y, xs["label"], 11.5, INK2, "end")
    c.text(L, T - 4, ys["label"], 11.5, INK2)
    y += 12
    for col, dash, sq, t in lines:            # 凡例は線の見本と点の印（丸・四角）の両方
        c.line(10, y + 4, 30, y + 4, col, 2.5, dash)
        if sq:
            c.add(f'<rect x="{36:.1f}" y="{y:.1f}" width="8" height="8" fill="{col}"/>')
        else:
            c.circle(40, y + 4, 4.5, col)
        y = c.para(50, y + 8, t, 302, 12.5, INK) + 2
    if sp.get("note"):
        y = c.para(8, y + 4, sp["note"], 344, 12.5, INK2)
    return c.done(y + 6)


def scatter(sp: dict) -> str:
    if (drawn := _drawn(sp, "scatter")):   # 画面と同じ math-lab の関数で描く（D3b。#577）
        return drawn
    c = Canvas()
    if sp.get("show") == "fit":             # 2つ以上の組を重ね、組ごとの回帰直線を引く（傾きと相関係数を下に出す）
        return _scatter_fit(sp)
    pts = [(Fraction(str(a)), Fraction(str(b))) for a, b in sp["points"]]
    n = len(pts)
    mx = sum(p[0] for p in pts) / n; my = sum(p[1] for p in pts) / n
    sxy = sum((a - mx) * (b - my) for a, b in pts); sxx = sum((a - mx) ** 2 for a, _ in pts)
    xs, ys = sp["x"], sp["y"]               # {label, lo, hi, step}
    L, R, T, B = 40, W - 14, 0, 0
    y = 8
    if sp.get("title"):
        y = c.para(8, 22, sp["title"], 344, 13.5, INK, "bold") - 8
    T = y + 20; B = T + 210
    P = 12                                  # 端の点が枠に重ならないよう、内側に余白を取る
    X = lambda v: L + P + (float(v) - xs["lo"]) / (xs["hi"] - xs["lo"]) * (R - L - 2 * P)  # noqa: E731
    Y = lambda v: B - P - (float(v) - ys["lo"]) / (ys["hi"] - ys["lo"]) * (B - T - 2 * P)  # noqa: E731
    for t in range(int(ys["lo"]), int(ys["hi"]) + 1, ys.get("step", 1)):
        c.line(L, Y(t), R, Y(t), GRID, 1)
        c.text(L - 6, Y(t) + 4, _num(t), 11, INK2, "end")
    for t in range(int(xs["lo"]), int(xs["hi"]) + 1, xs.get("step", 1)):
        c.text(X(t), B + 15, _num(t), 11, INK2, "middle")
    c.line(L, B, R, B, INK2, 1)
    mode = sp.get("show", "cov")
    lines = []
    if mode == "cov":
        for a, b in pts:                    # 偏差の積の長方形：積が正は data-hi、負は data-1（相関ラボの --pos・--neg と同じ色）
            pr = (a - mx) * (b - my)
            if pr == 0:
                continue
            col = ORANGE if pr > 0 else BLUE
            x0, x1 = sorted([X(mx), X(a)]); y0, y1 = sorted([Y(my), Y(b)])
            c.add(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" fill="{col}" fill-opacity="0.18" stroke="{col}" stroke-width="1"/>')
        c.line(X(mx), T, X(mx), B, INK2, 1.5, "5 4"); c.line(L, Y(my), R, Y(my), INK2, 1.5, "5 4")  # 平均の点を通る縦・横の線
        if sp.get("unbiased"):              # 単元の形（n−1 で割る共分散）に合わせるとき
            lines.append(f"平均の点（{_num(float(mx))}, {_num(float(my))}）・偏差の積の和 {_num(float(sxy))}・共分散（n−1 で割る）{_num(float(sxy / (n - 1)))}")
        else:
            lines.append(f"平均の点（{_num(float(mx))}, {_num(float(my))}）・偏差の積の平均（共分散）{_num(float(sxy / n))}")
        lines.append("右上・左下の長方形は偏差の積が正（同じ向き）、左上・右下は負（逆の向き）")
    else:
        b1 = sxy / sxx; a1 = my - b1 * mx
        c.line(L, Y(my), R, Y(my), INK2, 1.5, "5 4")
        c.line(X(xs["lo"]), Y(a1 + b1 * xs["lo"]), X(xs["hi"]), Y(a1 + b1 * xs["hi"]), BLUE, 2)
        sst = sse = Fraction(0)
        for a, b in pts:
            f = a1 + b1 * a
            sst += (b - my) ** 2; sse += (b - f) ** 2
            c.line(X(a) - 4, Y(b), X(a) - 4, Y(my), INK3, 2, "3 3")
            c.line(X(a) + 4, Y(b), X(a) + 4, Y(f), ORANGE, 2.5)
        if sp.get("values", True):          # values: false で2乗の和を出さない（概念図で、例題の答えを先に見せない）
            lines.append(f"点線（各点の左）：平均 {_num(float(my))} からの偏差。2乗の和 {_num(float(sst))}")
            lines.append(f"実線（各点の右）：直線からの残差。2乗の和 {_num(round(float(sse), 4))}")
        else:
            lines.append("点線（各点の左）：平均からの偏差。2乗の和が SST")
            lines.append("実線（各点の右）：直線からの残差。2乗の和が SSE")
        if sp.get("r2"):                    # 決定係数と相関係数の2乗を並べる（REL-corr-r2）
            syy = sum((b - my) ** 2 for _, b in pts); r = float(sxy) / (float(sxx) * float(syy)) ** 0.5
            lines.append(f"R²＝1−SSE÷SST＝{_num(round(1 - float(sse) / float(sst), 4))}、相関係数 r＝{_num(round(r, 4))} の2乗と同じ")
    for a, b in pts:
        c.circle(X(a), Y(b), 4.5, INK)
    y = B + 34
    c.text(R, y, xs["label"], 11.5, INK2, "end")
    c.text(L, T - 4, ys["label"], 11.5, INK2)
    y += 12
    for t in lines:
        y = c.para(8, y + 8, t, 344, 12.5, INK) + 2
    if sp.get("note"):
        y = c.para(8, y + 4, sp["note"], 344, 12.5, INK2)
    return c.done(y + 6)


def _nice_ticks(lo: float, hi: float, most: int = 6) -> list[float]:
    """目盛りの値（1・2・5 の 10 の累乗倍の刻みで、データの範囲を含む。目盛りは most 個以下）。原本に目盛りを書かないので、データを替えても合う"""
    if lo == hi:
        lo, hi = lo - 1, hi + 1
    span = hi - lo
    e = math.floor(math.log10(span / (most - 1)))
    for k in range(3 * 3):
        step = (1, 2, 5)[k % 3] * 10.0 ** (e + k // 3)
        a, b = math.floor(lo / step + 1e-9), math.ceil(hi / step - 1e-9)
        if b - a + 1 <= most:
            return [round(v * step, 9) for v in range(a, b + 1)]
    raise ValueError(f"目盛りを決められない：{lo}〜{hi}")


def _step_ticks(lo: float, hi: float, step: float) -> list[float]:
    """決めた刻みの目盛り（曜日の波を読む図は7刻み。第14章）。データの範囲を含む"""
    return [float(k * step) for k in range(math.floor(lo / step + 1e-9), math.ceil(hi / step - 1e-9) + 1)]


def _dots_groups(p: dict) -> list[tuple[str, list[tuple[float, float]]]]:
    out = []
    for g in p["groups"]:
        if "x" not in g:                         # 時系列：横は時点の番号（1から）。ma＝移動平均の幅（place: back で後方、書かなければ中央）、acf＝ラグ1〜acf の自己相関（第14章）
            v = [float(q) for q in g["y"]]; n = len(v); xs = list(range(1, n + 1))
            if g.get("ma"):
                m = g["ma"]; first = m if g.get("place") == "back" else (m + 1) // 2
                if first != m and m % 2 == 0:
                    raise ValueError("中央移動平均の幅は奇数")
                v = [sum(v[i:i + m]) / m for i in range(n - m + 1)]; xs = list(range(first, first + len(v)))
            if g.get("acf"):
                mu = sum(v) / n; d = [q - mu for q in v]; c0 = sum(q * q for q in d)
                v = [sum(d[t] * d[t + k] for t in range(n - k)) / c0 for k in range(1, g["acf"] + 1)]; xs = list(range(1, g["acf"] + 1))
            out.append((g.get("label", ""), list(zip(map(float, xs), v))))
            continue
        if len(g["x"]) != len(g["y"]):
            raise ValueError(f"散布図の組 {g.get('label', '')}：x が{len(g['x'])}個・y が{len(g['y'])}個で、組にできない")
        out.append((g.get("label", ""), [(float(a), float(b)) for a, b in zip(g["x"], g["y"])]))
    return out


def _fit(pts: list[tuple[float, float]]) -> tuple[float, float]:
    """最小二乗の直線の（切片, 傾き）"""
    n = len(pts); mx = sum(a for a, _ in pts) / n; my = sum(b for _, b in pts) / n
    b1 = sum((a - mx) * (b - my) for a, b in pts) / sum((a - mx) ** 2 for a, _ in pts)
    return my - b1 * mx, b1


def _dots_panel(c: Canvas, p: dict, x0: float, width: float, top: float, height: float, axes: tuple) -> None:
    """1つの枠（目盛り・点・線）を描く。axes は（横の目盛り, 縦の目盛り）"""
    xt, yt = axes
    L, R, T, B, P = x0 + 32, x0 + width - 6, top, top + height, 10
    X = lambda v: L + P + (v - xt[0]) / (xt[-1] - xt[0]) * (R - L - 2 * P)  # noqa: E731
    Y = lambda v: B - P - (v - yt[0]) / (yt[-1] - yt[0]) * (B - T - 2 * P)  # noqa: E731
    for t in yt:
        c.line(L, Y(t), R, Y(t), GRID, 1)
        c.text(L - 5, Y(t) + 4, _num(t), 11, INK2, "end")
    gap = (X(xt[1]) - X(xt[0])); skip = 2 if gap < 7 * max(len(_num(t)) for t in xt) + 6 else 1   # 字が触れる幅なら1つおきに出す
    for k, t in enumerate(xt):
        if k % skip == 0:
            c.text(X(t), B + 15, _num(t), 11, INK2, "middle")
    c.line(L, B, R, B, INK2, 1)
    if p.get("zero_line"):                       # 残差の図の0の線
        c.line(L, Y(0), R, Y(0), INK2, 1.5, "5 4")
    groups = _dots_groups(p); cols = [BLUE, ORANGE, VIOLET]
    if p.get("cross"):                           # 平均の十字（全部の点の平均）
        every = [q for _, g in groups for q in g]
        mx = sum(a for a, _ in every) / len(every); my = sum(b for _, b in every) / len(every)
        c.line(X(mx), T, X(mx), B, INK2, 1.5, "5 4"); c.line(L, Y(my), R, Y(my), INK2, 1.5, "5 4")
    if p.get("fit") or p.get("line"):            # 最小二乗の直線（fit: all＝全部の点・first＝1つ目の組だけ）か、式を渡した直線（line: [切片, 傾き]）。枠の中だけに引く
        every = [q for _, g in groups for q in g]
        a1, b1 = (float(v) for v in p["line"]) if p.get("line") else _fit(every if p["fit"] == "all" else groups[0][1])
        xs = [q[0] for q in every]; u, v = (xt[0], xt[-1]) if p.get("fit_wide", True) else (min(xs), max(xs))
        if b1:                                   # 縦の枠からはみ出さない所まで
            ends = sorted([(yt[0] - a1) / b1, (yt[-1] - a1) / b1]); u, v = max(u, ends[0]), min(v, ends[1])
        seg = [(u, v, None)]
        if p.get("beyond"):                      # 当てはめに使った範囲の外（外挿）は点線にする（S13-07）
            used = [q[0] for q in (every if p.get("fit") == "all" else groups[0][1])]; lo, hi = max(u, min(used)), min(v, max(used))
            seg = [(u, lo, "5 4"), (lo, hi, None), (hi, v, "5 4")]
        for s0, s1, dash in seg:
            if s1 > s0:
                c.line(X(s0), Y(a1 + b1 * s0), X(s1), Y(a1 + b1 * s1), INK, 2, dash)
    for k, (_, pts) in enumerate(groups):
        col = cols[k % 3] if groups[k][0] else INK   # 名前のない組は中立の色（分けた図の「1つ目の組」と取り違えない）
        if p.get("connect"):
            c.add(f'<polyline points="{" ".join(f"{X(a):.1f},{Y(b):.1f}" for a, b in pts)}" fill="none" stroke="{col}" stroke-width="{2.5 if k else 1.5}"{' stroke-dasharray="7 4"' if k == 2 else ""} stroke-linejoin="round"/>')
        if p.get("stem"):                        # コレログラム：0の線から値までの縦の線
            for a, b in pts:
                c.line(X(a), Y(0), X(a), Y(b), col, 3)
        r = 2.5 if p.get("connect") else 3 if p.get("resid") and width < 200 else 4.5   # 小さい枠で残差の線を出すときは、短い線が点に隠れないよう印を小さく（S13-08）
        seen: dict = {}
        for a, b in pts:
            seen[(a, b)] = seen.get((a, b), 0) + 1
        for (a, b), m in seen.items():           # 印の形も組で変える（色だけに頼らない）。同じ点が重なる所は個数を添える
            if p.get("connect") and k:
                continue                         # 2本目からの折れ線は線だけ（ならした線など）
            if k % 3 == 1:
                c.add(f'<rect x="{X(a) - r:.1f}" y="{Y(b) - r:.1f}" width="{2 * r:g}" height="{2 * r:g}" fill="{col}"/>')
            elif k % 3 == 2:
                c.add(f'<path d="M{X(a):.1f},{Y(b) - r - 1:.1f} L{X(a) + r + 1:.1f},{Y(b) + r:.1f} L{X(a) - r - 1:.1f},{Y(b) + r:.1f} Z" fill="{col}"/>')
            else:
                c.circle(X(a), Y(b), r, col)
            if m > 1:
                c.text(X(a) + 7, Y(b) - 5, f"{m}個", 11, INK2)
    if p.get("resid"):                           # 残差：点から直線までの縦の線。短い残差が点に隠れないよう、点の上に描く
        for a, b in every:
            c.line(X(a), Y(b), X(a), Y(a1 + b1 * a), ORANGE, 2.5)


def dots(sp: dict) -> str:
    """点を打っただけの散布図（第12〜14章。issue 946）。組ごとに印の形と色を変え、枠を1つか2つ並べる。目盛りはデータから決める。
    panels: [{title, x: 横の名前, y: 縦の名前, groups: [{label, x: [...], y: [...]}], cross, fit, zero_line, connect}]
    cross＝平均の十字、fit: all＝全部の点に当てた最小二乗の直線（first＝1つ目の組だけに当てる）、line: [切片, 傾き]＝式を渡した直線、resid＝残差の縦の線、stem＝0の線から点までの縦の線（コレログラム）、beyond＝直線の、当てはめに使った範囲の外を点線にする、zero_line＝0の線（残差の図）、connect＝横の順に線で結ぶ（長い時系列。値の字は出さない）、x_step＝横の目盛りの刻み、say＝読み上げの文に足す要点（図には描かない）。
    side: true で2つの枠を横に並べる。share: true で目盛りをそろえる。偏差の積の長方形・偏差と残差を並べた線は scatter（show: cov・resid）を使う"""
    c = Canvas()
    ps = sp["panels"]; share = sp.get("share"); side = sp.get("side") and len(ps) == 2
    rng = []
    for p in ps:
        every = [q for _, g in _dots_groups(p) for q in g]
        xs, ys = [q[0] for q in every], [q[1] for q in every]
        if p.get("zero_line"):
            ys = ys + [0.0]
        if p.get("y_zero"):
            ys = ys + [0.0]
        if p.get("fit") == "all":                # 直線の、データの範囲の両端も枠に入れる（途中で切れて「負の見込み」が見えなくなるのを防ぐ）
            a1, b1 = _fit([q for _, g in _dots_groups(p) for q in g]); ys = ys + [a1 + b1 * min(xs), a1 + b1 * max(xs)]
        rng.append((min(xs), max(xs), min(ys), max(ys)))
    if share:
        one = (min(r[0] for r in rng), max(r[1] for r in rng), min(r[2] for r in rng), max(r[3] for r in rng)); rng = [one] * len(ps)
    y = 10.0; h = 150 if side else (190 if len(ps) == 1 else 150)
    wid = 172 if side else 352
    for i, p in enumerate(ps):
        x0 = 4 + (180 if side and i else 0)
        top = y
        if p.get("title"):
            top = c.para(x0 + 4, y + 12, p["title"], wid - 8, 12.5, INK, "bold") - 6
        c.text(x0 + 4, top + 12, p["y"], 11.5, INK2)
        r = rng[i]; axes = (_step_ticks(r[0], r[1], p["x_step"]) if p.get("x_step") else _nice_ticks(r[0], r[1], 5 if side else 8), _nice_ticks(r[2], r[3], 6))
        _dots_panel(c, p, x0, wid, top + 20, h, axes)
        c.text(x0 + wid - 6, top + 20 + h + 31, p["x"], 11.5, INK2, "end")
        if not side or i:
            y = top + h + 62
    labels: list[str] = []
    for p in ps:
        for k, (lab, _) in enumerate(_dots_groups(p)):
            if lab and (k, lab) not in labels:
                labels.append((k, lab))
    cols = [BLUE, ORANGE, VIOLET]; line = any(p.get("connect") for p in ps)
    y += 8 if labels else 0
    # 横に2つ並べて、右の枠だけに組の名前があるときは、凡例を右の枠の下に置く（左の図の色と読み違えないように。S12-09）
    ox = 180 if side and not any(lab for lab, _ in _dots_groups(ps[0])) else 0
    for k, lab in labels:
        if line:
            c.line(ox + 10, y - 4, ox + 26, y - 4, cols[k % 3], 2.5 if k else 1.5, "7 4" if k == 2 else None)
        elif k % 3 == 1:
            c.add(f'<rect x="{ox + 13.5}" y="{y - 8.5:.1f}" width="9" height="9" fill="{cols[1]}"/>')
        elif k % 3 == 2:
            c.add(f'<path d="M{ox + 18},{y - 9.5:.1f} L{ox + 23.5},{y + 0.5:.1f} L{ox + 12.5},{y + 0.5:.1f} Z" fill="{cols[2]}"/>')
        else:
            c.circle(ox + 18, y - 4, 4.5, cols[0])
        y = c.para(ox + 32, y, lab, 320 - ox, 12, INK)
    for t in sp.get("lines") or []:
        y = c.para(8, y + 2, t, 344, 12.5, INK)
    if sp.get("note"):
        y = c.para(8, y + 2, sp["note"], 344, 12, INK2)
    return c.done(y + 2)


def _line_say(p: dict) -> str:
    """直線の読み上げ：左右の図で直線が違うことが伝わるように、式を言う（本文にまだ出ていない数にならないよう、小数第3位まで）"""
    if not (p.get("fit") or p.get("line")):
        return ""
    groups = _dots_groups(p)
    a, b = (float(v) for v in p["line"]) if p.get("line") else _fit([q for _, g in groups for q in g] if p["fit"] == "all" else groups[0][1])
    a, b = round(a, 3), round(b, 3)
    return f"直線が1本引いてある（縦＝{_num(a)}{'−' if b < 0 else '＋'}{_num(abs(b))}×横）。"+("直線は、使った範囲の外では点線になっている。" if p.get("beyond") else "")


def _span_say(pts: list) -> str:
    """点が多い組の読み上げ：全部は言わず、最初と最後、いちばん低い点と高い点だけを言う（同じ値が2つ以上あれば、位置を全部言う）"""
    v = [b for _, b in pts]; lo, hi = min(v), max(v)
    at = lambda t: "と".join(_num(a) for a, b in pts if b == t)  # noqa: E731
    return f"。最初は{_num(round(v[0], 1))}、最後は{_num(round(v[-1], 1))}、いちばん低いのは横{at(lo)}の{_num(round(lo, 1))}、いちばん高いのは横{at(hi)}の{_num(round(hi, 1))}。"


def dots_alt(sp: dict) -> str:
    """読み上げの代わりの文：枠ごと・組ごとの点の数と、点が12個以下（コレログラムは24個以下）なら座標を全部言う"""
    out = []
    for p in sp["panels"]:
        t = f"{p['title']}。" if p.get("title") else ""
        t += f"横は{p['x']}、縦は{p['y']}。"
        for lab, pts in _dots_groups(p):
            t += (f"{lab}：" if lab else "") + f"{len(pts)}個の点" + (_span_say(pts) if len(pts) > (12 if not p.get("stem") else 24) else "（" + "、".join(f"{_num(round(a, 3))}と{_num(round(b, 2 if p.get('stem') else 3))}" for a, b in pts) + "）。")
        # 点のほかに引いた線（組み合わせは枠の設定どおりに言う）
        t += "".join(say for on, say in ((p.get("cross"), "平均を通る縦と横の線がある。"), (p.get("fit") or p.get("line"), _line_say(p)),
                                         (p.get("resid"), "点ごとに、直線までの縦の線がある。"), (p.get("zero_line"), "0の高さに横の線がある。")) if on)
        t += f"{p['say']}。" if p.get("say") else ""   # 図で見てほしい要点（原本に書く。図には描かない）
        out.append(t)
    return "".join(out) + "".join(f"{t}。" for t in sp.get("lines") or [])


def _grid_pick(kind: str, rows: int, cols: int) -> set:
    """選び方の名前から、塗る升を決める（位置は固定の並びで、図ごとに同じ。数を原本に書かない）。"""
    if kind == "strat":                     # 各行から1つずつ（行ごとに位置をずらす）
        return {(r, (r * 7 + 3) % cols) for r in range(rows)}
    if kind == "cluster":                   # 1行を丸ごと
        return {(rows // 2, q) for q in range(cols)}
    if kind == "systematic":                # 名簿の同じ位置（各行の同じ列）
        return {(r, cols // 3) for r in range(rows)}
    if kind == "half":                      # 全体の半分（くじで2群に分けた形。固定の並び）
        return {((i * 37 + 11) % (rows * cols) // cols, (i * 37 + 11) % cols) for i in range(rows * cols // 2)}
    if kind == "all":                       # 全部（全数調査。第2章 2.3）
        return {(r, q) for r in range(rows) for q in range(cols)}
    if kind == "upper":                     # 上の半分の行を丸ごと（決まり方が行の性質と関わる形。観察研究で、大きい店ほど自分から始めた。第3章 3.1）
        return {(r, q) for r in range(rows // 2) for q in range(cols)}
    if kind == "graded":                    # 上の行ほど多く（大きい店ほど手を挙げやすい。行0は全部、下の行ほど減る。第3章 3.1。外部レビュー BLK-A7-08）
        out = set()
        for r in range(rows):
            k = max(0, min(cols, round(cols * (0.95 - 0.9 * r / max(1, rows - 1)))))
            out |= {(r, (q * 3 + r) % cols) for q in range(k)}
        return out
    if kind == "lottery":                   # くじで半分（種を決めた乱数。ちょうど上下半分ずつにはならない。くじで残るたまたまの違いを見せる。BLK-A7-08）
        import random
        return {(i // cols, i % cols) for i in random.Random(1).sample(range(rows * cols), rows * cols // 2)}
    if kind == "srs":                       # 全体からばらばらに（固定の並び）
        return {((i * 37 + 11) % (rows * cols) // cols, (i * 37 + 11) % cols) for i in range(rows)}
    raise ValueError(f"grid の pick が分からない：{kind}")


# ---- 格子で抽出の選び方を並べる（行＝地域などのまとまり、塗った升＝選んだ要素）。層化と集落を見比べる ----
def grid(sp: dict) -> str:
    c = Canvas()
    rows, cols = sp["rows"], sp["cols"]
    y = 8
    if sp.get("title"):
        y = c.para(8, 22, sp["title"], 344, 13.5, INK, "bold") - 8
    panels = sp["panels"]                   # [{label, pick: [[行, 列], …]}]
    gap = 16; cell = min(14, (W - 16 - gap * (len(panels) - 1)) / len(panels) / cols)
    pw = cell * cols
    x0 = (W - (pw * len(panels) + gap * (len(panels) - 1))) / 2
    # 枠の名は枠の幅で折り返す（長い名が隣の枠の名と重なった。渡辺さんの実機 2026-12-19。外部レビュー BLK-A8-02 の直しで名が長くなった）
    heads = [wrap(pn["label"], pw, 12.5) for pn in panels]
    lh = 16
    top = y + 14 + lh * max(len(h) for h in heads)
    cols_c = [BLUE, ORANGE, VIOLET]
    for k, pn in enumerate(panels):
        px = x0 + k * (pw + gap)
        for i, ln in enumerate(heads[k]):
            c.text(px + pw / 2, top - 8 - lh * (len(heads[k]) - 1 - i), ln, 12.5, INK, "middle", "bold")
        picked = _grid_pick(pn["pick"], rows, cols)
        col = cols_c[0] if sp.get("same_color") else cols_c[k % 3]   # same_color：どの枠も同じ色（同じ意味の升を枠ごとに違う色にしない。画面の原則 8）
        for r in range(rows):
            for q in range(cols):
                on = (r, q) in picked
                fill = col if on else ((cols_c[1] if sp.get("same_color") else cols_c[(k + 1) % 3]) if pn.get("rest") else SURFACE)
                op = ' fill-opacity="0.45"' if (not on and pn.get("rest")) else ""
                c.add(f'<rect x="{px + q * cell:.1f}" y="{top + r * cell:.1f}" width="{cell - 1.5:.1f}" height="{cell - 1.5:.1f}" rx="2" '
                      f'fill="{fill}"{op} stroke="{GRID}" stroke-width="0.8"/>')
    y = top + rows * cell + 18
    if sp.get("row_label"):
        y = c.para(8, y, sp["row_label"], 344, 12, INK2) + 2
    if sp.get("note"):
        y = c.para(8, y + 4, sp["note"], 344, 12.5, INK2)
    return c.done(y + 6)


# ---- 確率分布の概念図（棒か曲線。期待値の▲・±標準偏差・確率の面積） ----
def _pmf(sp: dict):
    import math
    f = sp["family"]
    if f == "table":
        return list(zip(sp["values"], sp["probs"]))
    if f == "binom":
        n, p = sp["n"], sp["p"]
        top = sp["kmax"] if sp.get("kmax") is not None else n   # kmax：棒を出す範囲（解説付き再生でラボと共有）。n より先は0（上限が見える）
        return [(k, math.comb(n, k) * p ** k * (1 - p) ** (n - k) if k <= n else 0.0) for k in range(sp.get("kmin", 0), top + 1)]
    if f == "mix":   # 日によって p が ps のどれか（どれも同じ確率）に決まる n 回のうちの回数（第19章 19.4。二項分布の平均をとった分布）
        each = [_pmf({**sp, "family": "binom", "p": p}) for p in sp["ps"]]
        return [(rows[0][0], sum(q for _, q in rows) / len(rows)) for rows in zip(*each)]
    if f == "poisson":
        lam = sp["lam"]
        return [(k, math.exp(-lam) * lam ** k / math.factorial(k)) for k in range(sp["kmax"] + 1)]
    if f == "geom":   # r 回目の成功が k 回目（r＝1 で幾何分布）。k は r から kmax まで
        p, r = sp["p"], sp.get("r", 1)
        return [(k, math.comb(k - 1, r - 1) * p ** r * (1 - p) ** (k - r)) for k in range(r, sp["kmax"] + 1)]
    if f == "hyper":  # N 個中 K 個が当たり、戻さず n 個
        N, K, n = sp["N"], sp["K"], sp["n"]
        top = sp["kmax"] if sp.get("kmax") is not None else n
        return [(k, math.comb(K, k) * math.comb(N - K, n - k) / math.comb(N, n) if 0 <= n - k <= N - K and k <= K else 0.0)
                for k in range(top + 1)]
    raise ValueError(f"family {f}")


def _pdf(sp: dict):
    import math
    f = sp["family"]
    if f == "normal":
        mu, s = sp["mu"], sp["sigma"]
        return (lambda x: math.exp(-((x - mu) / s) ** 2 / 2) / (s * math.sqrt(2 * math.pi))), mu, s
    if f == "uniform":
        a, b = sp["a"], sp["b"]
        return (lambda x: 1 / (b - a) if a <= x <= b else 0.0), (a + b) / 2, (b - a) / math.sqrt(12)
    if f == "expo":
        lam = sp["lam"]
        return (lambda x: lam * math.exp(-lam * x) if x >= 0 else 0.0), 1 / lam, 1 / lam
    if f == "t":   # t 分布（#47 の U20）
        k = sp["df"]
        c = math.exp(math.lgamma((k + 1) / 2) - math.lgamma(k / 2)) / math.sqrt(k * math.pi)
        return (lambda x: c * (1 + x * x / k) ** (-(k + 1) / 2)), 0.0, (math.sqrt(k / (k - 2)) if k > 2 else float("nan"))
    if f == "f":   # F 分布（#47 の U20）。分子の自由度1は 0 の近くで限りなく大きいので（2 は 0 で最大）、図の縦は x＝0.5 の密度の 2.5 倍で切る
        a_, b_ = sp["d1"], sp["d2"]
        lc = math.lgamma(a_ / 2) + math.lgamma(b_ / 2) - math.lgamma((a_ + b_) / 2)
        g = (lambda x: math.exp(0.5 * (a_ * math.log(a_ * x) + b_ * math.log(b_) - (a_ + b_) * math.log(a_ * x + b_)) - math.log(x) - lc) if x > 0 else 0.0)
        if a_ <= 2:
            cap = 2.5 * g(0.5)
            return (lambda x: min(g(x), cap)), (b_ / (b_ - 2) if b_ > 2 else float("nan")), 1.0
        return g, (b_ / (b_ - 2) if b_ > 2 else float("nan")), 1.0
    if f == "chi2":   # カイ二乗分布（#47 の U23 の概念図）
        k = sp["df"]
        lc = (k / 2) * math.log(2) + math.lgamma(k / 2)
        return (lambda x: math.exp((k / 2 - 1) * math.log(x) - x / 2 - lc) if x > 0 else 0.0), float(k), math.sqrt(2 * k)
    if f == "xbar_expo":   # 平均 mu の指数分布から n 個の平均（形 n・率 n/mu のガンマ分布。#47 の U19。場面 clt と同じ）
        mu, n = sp["mu"], sp["n"]
        lg = math.lgamma(n)
        return ((lambda x: math.exp(n * math.log(n / mu) + (n - 1) * math.log(x) - n * x / mu - lg) if x > 0 else (n / mu if n == 1 and x == 0 else 0.0)),
                mu, mu / math.sqrt(n))
    raise ValueError(f"family {f}")


# ---- math-lab の描く関数で作る図（#582 の D0。#188 の 01b）----
# 画面と同じ関数（docs/math-lab/draw.mjs の写し）で SVG を作る。node の呼び出しは1回にまとめる（prefetch）。
# math-lab で描けない設定（重ねる分布・帯・境目・二項分布でない分布）は、下の Python の描き方のまま（D1 以降で移す）。
_DRAWN: dict[str, str] = {}
_ML_TYPES = ("dist", "hist", "boxplot", "centers", "scatter", "line", "bars", "bands", "pie")   # math-lab で描ける型（dist は設定しだい。D3a でデータの図、D3b で散布図・折れ線を足した。#577。棒・帯・円は #696）


def _drawn(sp: dict, typ: str) -> str:
    """math-lab で描いた図（描けない設定は空。Python で描く）"""
    full = {**sp, "type": typ}
    prefetch([full])
    return _DRAWN.get(_key(full)) or ""


def _key(sp: dict) -> str:
    import json
    return json.dumps(sp, sort_keys=True, ensure_ascii=False)


def prefetch(sps: list[dict]) -> None:
    import json
    import subprocess
    todo = [sp for sp in sps if sp.get("type") in _ML_TYPES and _key(sp) not in _DRAWN]
    if not todo:
        return
    r = subprocess.run(["node", str(ROOT / "build" / "draw_svg.mjs")], input=json.dumps([{"id": i, "spec": sp} for i, sp in enumerate(todo)]),
                       capture_output=True, text=True, check=True, timeout=120)
    for row in json.loads(r.stdout):
        _DRAWN[_key(todo[row["id"]])] = row["svg"]   # 描けない設定は空（Python で描く）


def dist(sp: dict) -> str:
    if (drawn := _drawn(sp, "dist")):
        return drawn
    import math
    c = Canvas()
    unit = sp.get("unit", "")
    y = 8
    if sp.get("title"):
        y = c.para(8, 22, sp["title"], 344, 13.5, INK, "bold") - 8
    top, base, left, right = y + (44 if sp.get("band") else 26), y + 190, 20, 340
    discrete = sp["family"] in ("table", "binom", "mix", "poisson", "geom", "hyper")
    curve = None
    if discrete:
        pmf = _pmf(sp)
        if sp["family"] == "binom":      # 棒を途中で切っても、平均・標準偏差は分布の値を使う
            mean, sd = sp["n"] * sp["p"], math.sqrt(sp["n"] * sp["p"] * (1 - sp["p"]))
        elif sp["family"] == "mix":   # 分散＝決まったあとの分散の平均＋期待値の散らばり
            n, ps = sp["n"], sp["ps"]
            mean = n * sum(ps) / len(ps)
            sd = math.sqrt(sum(n * p * (1 - p) + (n * p - mean) ** 2 for p in ps) / len(ps))
        elif sp["family"] == "poisson":
            mean, sd = sp["lam"], math.sqrt(sp["lam"])
        elif sp["family"] == "geom":
            r = sp.get("r", 1)
            mean, sd = r / sp["p"], math.sqrt(r * (1 - sp["p"])) / sp["p"]
        elif sp["family"] == "hyper":
            q = sp["K"] / sp["N"]
            mean = sp["n"] * q
            sd = math.sqrt(sp["n"] * q * (1 - q) * (sp["N"] - sp["n"]) / (sp["N"] - 1))
        else:
            mean = sum(x * p for x, p in pmf)
            sd = math.sqrt(sum(x * x * p for x, p in pmf) - mean ** 2)
        lo, hi = pmf[0][0] - 0.5, pmf[-1][0] + 0.5
        X = lambda v: left + (v - lo) / (hi - lo) * (right - left)  # noqa: E731
        curve = sp.get("overlay") if (sp.get("overlay") or {}).get("family") == "normal" else None   # 正規分布の曲線を重ねる
        ov = dict(_pmf({**sp["overlay"], "kmax": pmf[-1][0]})) if sp.get("overlay") and not curve else None   # 重ねる分布の棒（同じ範囲）
        pmax = max([p for _, p in pmf] + (list(ov.values()) if ov else [])
                   + ([1 / (curve["sigma"] * math.sqrt(2 * math.pi))] if curve else []))
        scale = (base - top - 18) / pmax
        slot = (right - left) / len(pmf)
        bw = min(40, slot * (0.36 if ov else 0.62))
        dec = sp.get("decimals", 2)
        hl = set(sp.get("highlight") or [])   # 数と目盛りを必ず付ける棒
        fill = hl | ({x for x, _ in pmf if x <= sp["upto"]} if sp.get("upto") is not None else set())   # 塗る棒（upto：k 以下を全部。数は付けない）
    else:
        f, mean, sd = _pdf(sp)
        lo, hi, step = sp["ticks"]
        X = lambda v: left + (v - lo) / (hi - lo) * (right - left)  # noqa: E731
        xs = [lo + (hi - lo) * i / 240 for i in range(241)]
        # 正規分布の曲線を重ねる（#47 の U18 の概念図：1個の分布と、n 個の平均の分布を同じ縦の物差しで）
        curve = sp.get("overlay") if (sp.get("overlay") or {}).get("family") == "normal" else None
        g = _pdf(curve)[0] if curve else None
        pmax = max([f(x) for x in xs] + ([g(x) for x in xs] if g else []))
        scale = (base - top - 18) / pmax
    k = sp.get("band")
    if k:   # 期待値±k標準偏差の帯（後ろに薄く）
        a, b = max(lo, mean - k * sd), min(hi, mean + k * sd)
        c.rect(X(a), top - 4, X(b) - X(a), base - top + 4, LIGHT)
        c.line(X(a), top - 14, X(b), top - 14, BLUE, 1.5)
        c.text(X(mean), top - 20, sp.get("band_label") or ("±標準偏差" if k == 1 else f"±{_num(k)}標準偏差") + f"（{_num(round(mean - k * sd, 2))}〜{_num(round(mean + k * sd, 2))}）", 11.5, BLUE, "middle", "bold")
    c.line(left, base, right, base, INK2, 1)
    if discrete:
        for x, p in pmf:
            cx = X(x) - (bw / 2 + 1 if ov else 0)
            col = ORANGE if x in fill else SOFT
            c.rect(cx - bw / 2, base - p * scale, bw, p * scale, col, rx=3)
            if ov:   # 重ねる分布は点線の枠（ラボと同じ見せ方）
                q = ov.get(x, 0.0)
                c.add(f'<rect x="{cx + bw / 2 + 2:.1f}" y="{base - q * scale:.1f}" width="{bw:.1f}" height="{q * scale:.1f}" rx="2" '
                      f'fill="none" stroke="{INK}" stroke-width="1.2" stroke-dasharray="3 2"/>')
                cx = X(x)
            if (p * scale > 1.5 and not ov and len(pmf) <= 12) or x in hl:
                c.add(f'<text x="{cx:.1f}" y="{base - p * scale - 5:.1f}" font-size="11.5" fill="{INK}" text-anchor="middle" '
                      f'stroke="{BG}" stroke-width="4" paint-order="stroke">{esc(f"{p:.{dec}f}")}</text>')
            every = max(1, math.ceil(len(pmf) / 12))   # 棒が多いときは目盛りを間引く
            if (x - pmf[0][0]) % every == 0 or x in hl:
                c.text(cx, base + 15, f"{_num(x)}{unit}", 11.5, INK2, "middle")
        if sp.get("upto") is not None:   # 連続修正の境目 k＋0.5 の点線（#47 の U19。ラボの bin と同じ見せ方）
            xb = (X(sp["upto"]) + X(sp["upto"] + 1)) / 2
            c.line(xb, top - 4, xb, base, INK2, 1.2, dash="4 3")
            c.text(xb + 4, top + 8, _num(sp["upto"] + 0.5), 11.5, INK2)
        if curve:
            mu, sg = curve["mu"], curve["sigma"]
            xs2 = [lo + (hi - lo) * i / 160 for i in range(161)]
            d = "M" + " L".join(f"{X(x):.1f},{base - math.exp(-((x - mu) / sg) ** 2 / 2) / (sg * math.sqrt(2 * math.pi)) * scale:.1f}" for x in xs2)
            c.add(f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="1.6" stroke-dasharray="4 3"/>')
    else:
        for sh in sp.get("shade") or []:
            if "outside" in sh:
                parts = [(lo, sh["outside"][0]), (sh["outside"][1], hi)]
                col, op = ORANGE, 0.55
            else:
                parts = [(sh["from"], sh["to"])]
                col, op = BLUE, 0.35
            for a, b in parts:
                a, b = max(a, lo), min(b, hi)   # 裾だけを拡大した図（#48 の U25）では、範囲の外の部分を描かない
                if b <= a:
                    continue
                pts = [a + (b - a) * i / 80 for i in range(81)]
                d = f"M{X(a):.1f},{base} " + " ".join(f"L{X(x):.1f},{base - f(x) * scale:.1f}" for x in pts) + f" L{X(b):.1f},{base} Z"
                c.add(f'<path d="{d}" fill="{col}" fill-opacity="{op}"/>')
            if sh.get("label"):
                if "outside" in sh:
                    c.text(right, base - 62, sh["label"], 11.5, ORANGE, "end", "bold")
                else:
                    mid = (sh["from"] + sh["to"]) / 2
                    c.add(f'<text x="{X(mid):.1f}" y="{base - f(mid) * scale * 0.45:.1f}" font-size="12.5" fill="{INK}" text-anchor="middle" font-weight="bold" '
                          f'stroke="{BG}" stroke-width="4" paint-order="stroke">{esc(sh["label"])}</text>')
        d = "M" + " L".join(f"{X(x):.1f},{base - f(x) * scale:.1f}" for x in xs)
        c.add(f'<path d="{d}" fill="none" stroke="{BLUE}" stroke-width="2.2"/>')
        for i, mk in enumerate(sp.get("marks") or []):   # 縦の点線と名前（点の位置を比べる。#47 の U20 の概念図）
            c.line(X(mk["x"]), top - 4 + i * 16, X(mk["x"]), base, INK2, 1.2, dash="4 3")
            c.text(X(mk["x"]) + 4, top + 6 + i * 16, mk["label"], 11.5, INK2)
        if g:
            d = "M" + " L".join(f"{X(x):.1f},{base - g(x) * scale:.1f}" for x in xs)
            c.add(f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="1.6" stroke-dasharray="4 3"/>')
        t = lo
        while t <= hi + 1e-9:
            c.text(X(t), base + 15, _num(t), 11, INK2, "middle")
            t += step
    if discrete and sp.get("overlay") and sp["family"] == "binom" and not curve and sp["n"] < pmf[-1][0]:   # 二項の上限 n（そこから先は0）
        xl = (X(sp["n"]) + X(sp["n"] + 1)) / 2
        c.line(xl, top - 4, xl, base, INK2, 1.2, dash="4 3")
        c.text(xl + 4, top + 8, f"二項の上限 n＝{sp['n']}", 11.5, INK2)
    if sp.get("mark_mean", True):   # 期待値＝重心の▲
        mx = X(mean)
        c.add(f'<path d="M{mx:.1f},{base + 20} l-7,12 h14 z" fill="{ORANGE}"/>')
        c.text(mx, base + 46, f"{'期待値' if discrete else '平均'} {_num(round(mean, 2))}{unit}", 12, ORANGE, "middle", "bold")
    y = base + 58
    if sp.get("overlay") or sp.get("label"):   # 凡例・分散・差の最大（解説付き再生の静止図）
        if discrete:
            c.rect(8, y + 2, 12, 12, SOFT, rx=2)
        else:
            c.line(8, y + 8, 20, y + 8, BLUE, 2.2)
        c.text(24, y + 12, sp.get("label", "棒"), 12, INK2)
        if sp.get("overlay"):
            ox = 190
            if len(sp.get("label", "棒")) > 14:   # 長い凡例は次の行へ（重ならないように）
                y += 20
                ox = 8
            if curve:
                c.line(ox, y + 8, ox + 12, y + 8, INK, 1.6, dash="4 3")
            else:
                c.add(f'<rect x="{ox}" y="{y + 2}" width="12" height="12" rx="2" fill="none" stroke="{INK}" stroke-dasharray="3 2"/>')
            c.text(ox + 16, y + 12, sp["overlay"].get("label", "重ねる分布"), 12, INK2)
        y += 20
        for line in sp.get("lines") or []:   # 数の行（例：分散 二項 2.1 ／ ポアソン 3）
            c.text(8, y + 12, line, 12.5, INK)
            y += 20
        if sp.get("maxdiff") is not None:
            dec = sp.get("decimals", 3)
            md = f"{10 ** -dec:.{dec}f}未満" if sp["maxdiff"] < 10 ** -dec else f"{sp['maxdiff']:.{dec}f}"   # 丸めて0に見せない
            c.text(8, y + 12, f"{sp.get('maxdiff_label', '棒どうしの差の最大')} {md}", 12.5, INK, weight="bold")
            y += 20
    if sp.get("note"):
        y = c.para(8, y + 10, sp["note"], 344, 12.5, INK2)
    return c.done(y + 6)


def paths(sp: dict) -> str:
    """n 回中ちょうど k 回成功する並びを全部書き出す（塗った丸＝成功・白抜きの丸＝失敗。ラボと同じ印。絵文字にしない）。並び1つの確率×並びの数＝ちょうど k 回の確率。"""
    import itertools
    import math
    n, k, p = sp["n"], sp["k"], sp["p"]
    dec = sp.get("decimals", 4)
    rows = [c for c in itertools.product([1, 0], repeat=n) if sum(c) == k]
    c = Canvas()
    y, r, gap = 42, 9, 24
    c.text(16, 18, f"n＝{n} 回のうち ちょうど {k} 回成功する並び（{len(rows)} 通り）", 12.5, INK2)
    for row in rows:
        y += gap
        for j, x in enumerate(row):   # ラボと同じ印（math-lab の並びの書き出し：成功は注目の色で塗る・失敗は白抜き）
            c.circle(25 + j * 26, y - 5, r, fill=ORANGE if x else "none", stroke=None if x else INK3, width=2)
        pr = "×".join(_num(round(p if x else 1 - p, 6)) for x in row)
        c.text(36 + n * 26, y, pr, 12, INK2)
    path = p ** k * (1 - p) ** (n - k)
    ncr = math.comb(n, k)
    y += 30
    sup = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")   # ラボと同じ書き方（0.3²×0.7²・₄C₂）
    sub = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")
    c.text(16, y, f"並び1つの確率 {_num(round(p, 6))}{str(k).translate(sup)}×{_num(round(1 - p, 6))}{str(n - k).translate(sup)}＝{path:.{dec}f}", 12.5, INK)
    y += 20
    c.text(16, y, f"並びの数 {str(n).translate(sub)}C{str(k).translate(sub)}＝{ncr} 通り", 12.5, INK)
    y += 22
    c.text(16, y, f"ちょうど {k} 回＝{ncr}×{path:.{dec}f}＝{ncr * path:.{dec}f}", 13.5, INK, weight="bold")
    c.circle(22, 34, 6, fill=ORANGE)
    c.text(32, 38, f"成功（確率 {_num(round(p, 6))}）", 11.5, INK2)
    x2 = 190   # 2つ目の凡例は右半分の始めに置く（字の幅を数えない）
    c.circle(x2, 34, 6, stroke=INK3, width=2)
    c.text(x2 + 10, 38, f"失敗（確率 {_num(round(1 - p, 6))}）", 11.5, INK2)
    return c.done(y + 14)


def _leaves(node) -> list[list[str]]:
    """listing の枝分かれ（辞書＝次の段がある、並び＝最後の段）を、枝の先までの道すじに開く"""
    if isinstance(node, dict):
        return [[str(k), *rest] for k, v in node.items() for rest in _leaves(v)]
    return [[str(x)] for x in node]


def listing(sp: dict) -> str:
    """樹形図で書き出して数える（第15章 15.1・15.2。issue 1034）。確率を付けない枝分かれで、枝の先が1通り。枝の数は段ごとに違ってよい。
    sp：{stages: [段の名前…], branches: {選んだ物: {…} か [最後の段の物…]}}。右の番号と下の「全部で何通り」は図の中で数える"""
    stages, root = sp["stages"], sp["branches"]
    leaves = _leaves(root)
    assert all(len(p) == len(stages) for p in leaves) and len({tuple(p) for p in leaves}) == len(leaves)
    c = Canvas()
    x0, right, top, row = 14, 316, 52, 27
    colw = (right - x0 - 26) / len(stages)
    xs = [x0 + 26 + k * colw for k in range(len(stages))]
    for x, name in zip(xs, stages):
        c.text(x, 20, name, 12.5, INK2)
    c.text(right, 20, "番号", 12.5, INK2, "middle")
    num = [0]

    def draw(node, depth: int) -> float:
        """枝を描き、この節の高さ（枝の先の真ん中）を返す"""
        items = list(node.items()) if isinstance(node, dict) else [(str(v), None) for v in node]
        ys = []
        for name, sub in items:
            if sub is None:
                y = top + num[0] * row
                num[0] += 1
                c.text(right, y + 4.5, str(num[0]), 13, BLUE, "middle", "bold")
            else:
                y = draw(sub, depth + 1)
            c.text(xs[depth], y + 4.5, str(name), 14, INK, weight="bold")
            if sub is not None:   # 名前の右端から、次の段の名前の左まで
                x1 = xs[depth] + sum(_w(ch) for ch in str(name)) * 14 + 6
                for y2 in kids.pop():
                    c.add(f'<line x1="{x1:.1f}" y1="{y:.1f}" x2="{xs[depth + 1] - 6:.1f}" y2="{y2:.1f}" stroke="{INK3}" stroke-width="1.4"/>')
            ys.append(y)
        kids.append(ys)
        return (ys[0] + ys[-1]) / 2

    kids: list[list[float]] = []
    y0 = draw(root, 0)
    for y in kids.pop():
        c.add(f'<line x1="{x0}" y1="{y0:.1f}" x2="{xs[0] - 6:.1f}" y2="{y:.1f}" stroke="{INK3}" stroke-width="1.4"/>')
    y = top + len(leaves) * row + 8
    c.text(14, y, f"全部で{len(leaves)}通り", 13.5, INK, weight="bold")
    return c.done(y + 12)


def _ordergrid_counts(n: int) -> list[tuple[str, str, int]]:
    """n 種類から2個：数え方・数えるマス・数。式でなく、マスを数えて出す"""
    cells = [(i, j) for i in range(n) for j in range(n)]
    pick = [("順番を区別する・何度でも", "全部", lambda i, j: True), ("順番を区別する・1回まで", "斜めを除く", lambda i, j: i != j),
            ("区別しない・1回まで", "右上だけ", lambda i, j: i < j), ("区別しない・何度でも", "右上と斜め", lambda i, j: i <= j)]
    return [(a, b, sum(1 for i, j in cells if f(i, j))) for a, b, f in pick]


def ordergrid(sp: dict) -> str:
    """n 種類から2個を選ぶ n×n のマス（第15章 15.5。issue 1034）。1個目を縦、2個目を横に取り、斜め（同じ種類）・右上・左下（右上の順番を逆にしたもの）を塗り分け、
    4つの数え方が、どのマスを数えるかを下に並べる。sp：{items: [種類…], first: 縦の名, second: 横の名}"""
    items = sp["items"]
    n = len(items)
    c = Canvas()
    x0, top, h = 56, 52, 44
    w = (344 - x0) / n
    c.text(x0 + n * w / 2, 18, sp["second"], 12.5, INK2, "middle")
    c.text(12, top - 8, sp["first"], 12.5, INK2)
    for j, name in enumerate(items):
        c.text(x0 + (j + 0.5) * w, top - 8, name, 13, INK, "middle", "bold")
    for i, a in enumerate(items):
        c.text(12, top + (i + 0.5) * h + 4.5, a, 13, INK, weight="bold")
        for j, b in enumerate(items):
            col, op = (ORANGE, 0.28) if i == j else (BLUE, 0.22) if i < j else (SURFACE, 1)
            c.add(f'<rect x="{x0 + j * w + 1:.1f}" y="{top + i * h + 1:.1f}" width="{w - 2:.1f}" height="{h - 2}" rx="4" fill="{col}" fill-opacity="{op}" stroke="{INK3}" stroke-width="1"/>')
            c.text(x0 + (j + 0.5) * w, top + (i + 0.5) * h + 4.5, f"{a}→{b}", 12, INK, "middle")
    y = top + n * h + 24
    for a, b, k in _ordergrid_counts(n):
        c.text(12, y, a, 12.5, INK)
        c.text(196, y, b, 12.5, INK2)
        c.text(344, y, f"{k}通り", 13, INK, "end", "bold")
        y += 22
    return c.done(y - 6)


def _dice_hit(sp: dict, a: int, b: int) -> bool:
    """塗るマスか：any（どちらかの目がその数）か sum（目の和がその数）のどちらか1つだけを書く"""
    return (sp["any"] in (a, b)) if "any" in sp else (a + b == sp["sum"])


def dicegrid(sp: dict) -> str:
    """さいころ2個の 6×6 のマス（第16章 16.1・16.3。issue 1035）。縦に大きいさいころの目、横に小さいさいころの目を取り、当てはまるマスを塗る。塗るマスは数えて決める。
    sp：{any: 6} か {sum: 7}。sum のときは、マスに目の和を書く"""
    c = Canvas()
    x0, top, w, h = 64, 52, 46, 34
    c.text(x0 + 3 * w, 18, "小さいさいころ", 12.5, INK2, "middle")
    c.text(12, top - 8, "大きい", 12.5, INK2)
    for b in range(1, 7):
        c.text(x0 + (b - 0.5) * w, top - 8, str(b), 13, INK, "middle", "bold")
    k = 0
    for a in range(1, 7):
        c.text(36, top + (a - 0.5) * h + 4.5, str(a), 13, INK, "middle", "bold")
        for b in range(1, 7):
            on = _dice_hit(sp, a, b)
            k += on
            x, y = x0 + (b - 1) * w, top + (a - 1) * h
            c.add(f'<rect x="{x + 1:.1f}" y="{y + 1:.1f}" width="{w - 2}" height="{h - 2}" rx="4" fill="{BLUE if on else SURFACE}" fill-opacity="{0.3 if on else 1}" stroke="{BLUE if on else INK3}" stroke-width="{2 if on else 1}"/>')
            c.text(x + w / 2, y + h / 2 + 4.5, str(a + b) if "sum" in sp else f"{a}・{b}", 12.5, INK if on else INK2, "middle", "bold" if on else None)
    y = top + 6 * h + 22
    # 和の注は長いので、左の「大きい」の位置から書く（字の幅が広い端末で右の端にかからないように）
    if "sum" in sp:
        c.text(12, y, f"色のマスは{k}、全部で{6 * 6}（マスの中の数は、目の和）", 12.5, INK)
    else:
        c.text(x0, y, f"色のマスは{k}、全部で{6 * 6}", 12.5, INK)
    return c.done(y + 12)


def dicegrid_alt(sp: dict) -> str:
    """さいころ2個のマスの図の読み上げの代わりの文"""
    hit = [(a, b) for a in range(1, 7) for b in range(1, 7) if _dice_hit(sp, a, b)]
    what = f"目の和が{sp['sum']}" if "sum" in sp else f"{sp['any']}が少なくとも1個"
    return f"大きいさいころの目を縦、小さいさいころの目を横にとった、36マスの表。{what}のマスに色がある。大きいさいころの目・小さいさいころの目の順に、" + "、".join(f"{a}と{b}" for a, b in hit) + f"の{len(hit)}マス。"


def crowd(sp: dict) -> str:
    """人を1マスずつ並べた絵（第16章 16.4・16.5・16.7。issue 1035）。組を左右に分け、組の中で当てはまる人を下の行から塗る。
    1つの列が10人なので、塗った段の高さが組の中の割合になる（段がそろえば独立）。sp：{hit: 買った客, panels: [{title, only: 組の名, groups: [{name, n, hit}]}]}。
    only を書くと、その組だけを残し、ほかの組を薄くする（条件付き確率の分母）。union（名前）を書くと、左の組の全部と、ほかの組の塗ったマスを太い線で囲む（または）"""
    c = Canvas()
    rows, s, gap, y = 10, 14.5, 30, 8
    for p in sp["panels"]:
        if p.get("title"):
            y += 16
            c.text(16, y, p["title"], 13, INK, weight="bold")
        y += 20
        x = 16
        for g in p["groups"]:
            cols = g["n"] // rows
            if g["n"] % rows or g["hit"] % cols:
                raise ValueError(f"crowd：{g['name']} の人数が、10人ずつの列と、列にそろった段に分けられない")
            up, off = g["hit"] // cols, "only" in p and p["only"] != g["name"]
            c.text(x, y, f"{g['name']} {g['n']}人", 12.5, INK3 if off else INK)
            for r in range(rows):
                for k in range(cols):
                    on = rows - r <= up
                    fill = "none" if off else BLUE if on else SURFACE
                    c.add(f'<rect x="{x + k * s:.1f}" y="{y + 8 + r * s:.1f}" width="{s - 2}" height="{s - 2}" rx="2" fill="{fill}" fill-opacity="0.75" stroke="{GRID if off else BLUE if on else INK3}" stroke-width="0.8"/>')
            if sp.get("union"):   # 色だけに頼らず、重なりを1回だけ数えた範囲を線で示す
                h = rows if g is p["groups"][0] else up
                c.add(f'<rect x="{x - 3:.1f}" y="{y + 5 + (rows - h) * s:.1f}" width="{cols * s + 4:.1f}" height="{h * s + 4:.1f}" rx="4" fill="none" stroke="{INK}" stroke-width="2.4"/>')
            c.text(x, y + 8 + rows * s + 15, "分母から外れる" if off else f"{sp['hit']} {g['hit']}人", 12.5, INK3 if off else INK, weight=None if off else "bold")
            x += cols * s + gap
        y += 8 + rows * s + 24
    c.add(f'<rect x="16" y="{y + 1}" width="{s - 2}" height="{s - 2}" rx="2" fill="{BLUE}" fill-opacity="0.75" stroke="{BLUE}" stroke-width="0.8"/>')
    c.text(36, y + 12, f"{sp['hit']}（1マスが1人）", 12.5, INK2)
    if sp.get("union"):
        y += 20
        c.add(f'<rect x="16" y="{y + 1}" width="{s - 2}" height="{s - 2}" rx="3" fill="none" stroke="{INK}" stroke-width="2.4"/>')
        c.text(36, y + 12, f"太い線の中が、{sp['union']}", 12.5, INK2)
    return c.done(y + 26)


def crowd_alt(sp: dict) -> str:
    """人を並べた絵の読み上げの代わりの文"""
    out = []
    for p in sp["panels"]:
        t = f"{p['title']}：" if p.get("title") else ""
        out.append(t + "、".join(f"{g['name']}{g['n']}人は、薄くして分母から外してある" if "only" in p and p["only"] != g["name"]
                                 else f"{g['name']}{g['n']}人のうち{sp['hit']}が{g['hit']}人で、下から{g['hit'] * 10 // g['n']}段目まで色がある" for g in p["groups"]))
    un = f"太い線で、{sp['union']}に当たるマスを囲んである。" if sp.get("union") else ""
    return "1マスを1人として、10段に並べた絵。" + "。".join(out) + "。" + un


def caught(sp: dict) -> str:
    """1個を1マスで並べ、2つの組に塗り分けた絵（第17章 17.2。issue 1036）。引っかかった品だけを並べ、分母が何かを見せる。
    sp：{title, unit, hit, miss, n（hit の数）, m（miss の数）}。1行に14マス。色だけに頼らず、組の境で行を替え、組ごとに名前と数を書く"""
    c = Canvas()
    s, y = 22, 20
    c.text(16, y, f"{sp['title']} {sp['n'] + sp['m']}{sp['unit']}", 13, INK, weight="bold")
    for name, k, on in ((sp["hit"], sp["n"], True), (sp["miss"], sp["m"], False)):
        y += 22
        c.text(16, y, f"{name} {k}{sp['unit']}", 12.5, INK, weight="bold" if on else None)
        for i in range(k):
            c.add(f'<rect x="{16 + i % 14 * s}" y="{y + 8 + i // 14 * s}" width="{s - 4}" height="{s - 4}" rx="3" fill="{ORANGE if on else SURFACE}" fill-opacity="0.75" stroke="{ORANGE if on else INK3}" stroke-width="0.8"/>')
        y += 8 + -(-k // 14) * s
    return c.done(y + 8)


def caught_alt(sp: dict) -> str:
    """並べた絵の読み上げの代わりの文"""
    return f"{sp['title']}{sp['n'] + sp['m']}{sp['unit']}を1マスずつ並べた絵。{sp['hit']}が{sp['n']}マス、{sp['miss']}が{sp['m']}マス。"


def _post(p: float, se: float, fp: float) -> float:
    return p * se / (p * se + (1 - p) * fp)


def posterior(sp: dict) -> str:
    """もとの割合（横）と、結果を見たあとの確率（縦）の曲線（第17章 17.4。issue 1036）。at の点に値を書く。sp：{sens, fpr, at: [0.02, …], x, y}"""
    c = Canvas()
    l, r, top, base = 46, W - 20, 40, 226
    X = lambda p: l + p * (r - l)            # noqa: E731
    Y = lambda v: base - v * (base - top)    # noqa: E731
    c.text(8, 18, f"縦：{sp['y']}", 12.5, INK2)
    for k in range(0, 101, 25):
        c.line(l, Y(k / 100), r, Y(k / 100), INK2 if k == 0 else GRID, 1)
        c.text(l - 6, Y(k / 100) + 4, f"{k}%", 11.5, INK2, "end")
        c.text(X(k / 100), base + 17, f"{k}%", 11.5, INK2, "middle")
    c.poly([(X(i / 200), Y(_post(i / 200, sp["sens"], sp["fpr"]))) for i in range(201)], BLUE, 2.5)
    for p in sp["at"]:
        v = _post(p, sp["sens"], sp["fpr"])
        c.circle(X(p), Y(v), 4.5, BLUE)
        c.text(X(p) + 9, Y(v) + 15, f"{_num(round(p * 100, 1))}%なら約{round(v * 100)}%", 12, INK)
    c.text((l + r) / 2, base + 36, f"横：{sp['x']}", 12.5, INK2, "middle")
    return c.done(base + 46)


def posterior_alt(sp: dict) -> str:
    """曲線の読み上げの代わりの文"""
    return f"横が{sp['x']}、縦が{sp['y']}の曲線。初めに急に上がり、あとはゆるやかに100%へ近づく。" + "、".join(f"{_num(round(p * 100, 1))}%なら約{round(_post(p, sp['sens'], sp['fpr']) * 100)}%" for p in sp["at"]) + "。"


def ordergrid_alt(sp: dict) -> str:
    """マスの図の読み上げの代わりの文"""
    items = sp["items"]
    cells = {"全部": "全部のマス", "斜めを除く": "斜めを除いたマス", "右上だけ": "右上のマスだけ", "右上と斜め": "右上と斜めのマス"}
    return (f"{sp['first']}を縦、{sp['second']}を横にとった表。どちらも{'・'.join(items)}で、マスは{len(items) ** 2}。"
            + "。".join(f"{a}なら、{cells[b]}を数えて{k}通り" for a, b, k in _ordergrid_counts(len(items))) + "。")


def listing_alt(sp: dict) -> str:
    """樹形図の読み上げの代わりの文：枝の先までの道すじを全部言う"""
    leaves = _leaves(sp["branches"])
    return (f"樹形図。{'、'.join(sp['stages'])}の順に枝が分かれる。" + "、".join(f"{k}は{'→'.join(p)}" for k, p in enumerate(leaves, 1)) + f"。全部で{len(leaves)}通り。")


def arrange_alt(sp: dict) -> str | None:
    """並べた一覧（役割あり）の読み上げの代わりの文：帯ごとの組と、帯の中の並べ方を言う。全部を出せない人数・役割なしは説明を読む"""
    import itertools
    import math
    n, r = sp["n"], sp["r"]
    if sp.get("role") != "あり" or math.comb(n, r) > 6:
        return None
    gs = list(itertools.combinations("ABCDEFGHIJ"[:n], r))
    return (f"{n}人から{r}人を順番に並べた一覧。同じ{r}人の組ごとに帯が1本あり、帯は{len(gs)}本。"
            + "".join(f"{'・'.join(g)}の帯には、{'、'.join('→'.join(p) for p in itertools.permutations(g))}。" for g in gs)
            + f"1つの組の中の並べ方は{math.factorial(r)}通り、全部で{math.perm(n, r)}通り。")


def arrange(sp: dict) -> str:
    """並べて数える（#45 の U09。解説付き再生の静止図）：n 人から r 人。組（帯1本）ごとに、役割ありならその中の並べ方、なしなら組を1つ。
    画面の場面（math-lab の list）と同じ書き出し（組は役割ありで 6、なしで 18 まで）。下に順列・組合せの数の行。"""
    import itertools
    import math
    n, r, role = sp["n"], min(sp["r"], sp["n"]), sp.get("role") == "あり"
    names = "ABCDEFGHIJ"[:n]
    groups = list(itertools.combinations(names, r))
    perm, comb, rf = math.perm(n, r), math.comb(n, r), math.factorial(r)
    c = Canvas()
    head = sp.get("title") or f"{n} 人から {r} 人。役割を{'区別する' if role else '区別しない'}"   # title：教科書は「順番」で言う（第15章）
    c.text(16, 18, f"{head}（{perm if role else comb} 通り）", 12.5, INK2)
    y = 26
    shown = groups[:6] if role else groups[:18]
    if role:
        per = 6 if r <= 2 else 3   # 1行に並べる数（横にはみ出さない。A→B→C→D でも3つで 300px ほど）
        for g in shown:
            rows = ["→".join(p) for p in itertools.permutations(g)]
            lines = [rows[i:i + per] for i in range(0, len(rows), per)]
            top = y + 8
            c.add(f'<rect x="12" y="{top}" width="324" height="{len(lines) * 20 + 6}" rx="6" fill="{BLUE}" fill-opacity="0.08" stroke="{GRID}"/>')
            for ln in lines:
                y += 20
                c.text(20, y + 3, "　".join(ln), 12.5, INK)
            y += 10
    else:
        # 組は1つずつ列に置く（1行の文にすると、字の幅の見積もりが図の幅を越える。issue 901 の図の字の確かめ）。
        # 1行の数は、組の字の幅から決める（6 まで。5人から4人の {A,B,C,D} なら 5 つ）
        items = ["{" + ",".join(g) + "}" for g in shown]
        iw = max(sum(_w(ch) for ch in t) for t in items) * 12.5
        per = max(1, min(6, int(330 // (iw + 6))))
        cw = 330 / per
        for i in range(0, len(items), per):
            y += 24
            for k, t in enumerate(items[i:i + per]):
                c.text(18 + k * cw, y, t, 12.5, INK)
    if len(groups) > len(shown):
        y += 20
        c.text(18, y, f"ほか {len(groups) - len(shown)} 組", 11.5, INK2)
    sub = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")
    y += 28   # 今の数え方の数だけを出す（段の文より先の数を図に出さない。学習者役の指摘 #45）
    if role:
        c.text(16, y, f"1つの組の中の並べ方 {r}!＝{rf}", 12.5, INK)
        y += 20
        c.text(16, y, f"順列 {str(n).translate(sub)}P{str(r).translate(sub)}＝{perm} 通り", 13.5, INK, weight="bold")
    else:
        c.text(16, y, f"組合せ {str(n).translate(sub)}C{str(r).translate(sub)}＝{perm}÷{r}!＝{comb} 通り", 13.5, INK, weight="bold")
    return c.done(y + 14)


def sets(sp: dict) -> str:
    """標本空間の結果を横に並べ、2つの事象 A・B の印を付ける（#45 の U10 の概念図）。A は上の帯、B は下の帯、両方に入る結果は太字。
    下に「両方」「または」の結果と、加法定理の数の行。sp：{outcomes: [1..6], a: [...], b: [...], name_a, name_b}"""
    from fractions import Fraction
    out, A, B = sp["outcomes"], set(sp["a"]), set(sp["b"])
    na, nb = sp.get("name_a", "A"), sp.get("name_b", "B")
    c = Canvas()
    w, ox, oy = 46, 24, 40
    c.text(ox, 18, f"標本空間 Ω＝{{{', '.join(map(str, out))}}}（{len(out)} 通り）", 12.5, INK2)
    for i, o in enumerate(out):
        x = ox + i * w
        if o in A:
            c.add(f'<rect x="{x + 2}" y="{oy}" width="{w - 4}" height="10" rx="3" fill="{BLUE}" fill-opacity="0.8"/>')
        c.add(f'<rect x="{x + 4}" y="{oy + 14}" width="{w - 8}" height="34" rx="6" fill="{SURFACE}" stroke="{INK2 if (o in A and o in B) else GRID}" stroke-width="{2 if (o in A and o in B) else 1}"/>')
        c.text(x + w / 2, oy + 37, str(o), 15, INK, "middle", "bold" if (o in A and o in B) else "normal")
        if o in B:
            c.add(f'<rect x="{x + 2}" y="{oy + 52}" width="{w - 4}" height="10" rx="3" fill="{ORANGE}" fill-opacity="0.8"/>')
    y = oy + 84
    c.add(f'<rect x="{ox}" y="{y - 9}" width="14" height="8" rx="2" fill="{BLUE}" fill-opacity="0.8"/>')
    c.text(ox + 20, y, f"上の帯：{na} {{{', '.join(str(o) for o in out if o in A)}}}", 12, INK)
    y += 20
    c.add(f'<rect x="{ox}" y="{y - 9}" width="14" height="8" rx="2" fill="{ORANGE}" fill-opacity="0.8"/>')
    c.text(ox + 20, y, f"下の帯：{nb} {{{', '.join(str(o) for o in out if o in B)}}}", 12, INK)
    both = [o for o in out if o in A and o in B]
    either = [o for o in out if o in A or o in B]
    n = len(out)
    y += 24
    c.text(ox, y, f"両方（太い枠）{{{', '.join(map(str, both))}}}　または {{{', '.join(map(str, either))}}}", 12.5, INK)
    y += 22
    c.text(ox, y, f"{len(A)}/{n}＋{len(B)}/{n}−{len(both)}/{n}＝{len(either)}/{n}", 13.5, INK, weight="bold")
    assert Fraction(len(A), n) + Fraction(len(B), n) - Fraction(len(both), n) == Fraction(len(either), n)
    return c.done(y + 14)


def tree(sp: dict) -> str:
    """袋から2回引く樹形図（#45 の U11 の概念図）。1回目の枝・2回目の枝に確率、道すじの先に両方の確率（乗法定理）。
    sp：{red, blue, replace: false, highlight: [赤, 赤]}（道が2本以上なら [[赤, 赤], [青, 赤]]）。people を書くと、1回目・2回目を1人目・2人目と呼び、細い枝も暗い画面で見える色にする（教科書 第16章）。戻さないと2回目の確率は1回目の結果で変わる（条件付き確率）"""
    from fractions import Fraction as F
    r, b = sp["red"], sp["blue"]
    rep = sp.get("replace", False)
    hl = sp.get("highlight") or []
    hl = [tuple(h) for h in hl] if hl and isinstance(hl[0], list) else [tuple(hl)]
    n, who = r + b, sp.get("people")
    first_, second_, thin = ("1人目", "2人目", INK3) if who else ("1回目", "2回目", GRID)
    c = Canvas()
    c.text(12, 18, f"赤 {r} 個・青 {b} 個の袋から{'戻して' if rep else '戻さずに'}{'2人が順に' if who else '2回'}引く", 12.5, INK2)
    x0, y0, x1, x2 = 12, 140, 92, 168
    first = [("赤", F(r, n)), ("青", F(b, n))]
    ys1 = {"赤": 80, "青": 200}
    row = 0
    for c1, p1 in first:
        on1 = any(h[:1] == (c1,) for h in hl)
        c.add(f'<line x1="{x0}" y1="{y0}" x2="{x1}" y2="{ys1[c1]}" stroke="{BLUE if on1 else thin}" stroke-width="{3 if on1 else 1.5}"/>')
        c.text((x0 + x1) / 2 - 8 + (0 if not who else -12 if c1 == "赤" else 8), (y0 + ys1[c1]) / 2 - 6 - (2 if who else 0), f"{r if c1 == '赤' else b}/{n}", 12, INK)
        c.text(x1 + 6, ys1[c1] + 4, c1, 13, INK, weight="bold")
        rr, bb = (r, b) if rep else ((r - 1, b) if c1 == "赤" else (r, b - 1))
        m = rr + bb
        for c2, k2 in (("赤", rr), ("青", bb)):
            p2 = F(k2, m)
            y2 = ys1[c1] + (-30 if c2 == "赤" else 30)
            on2 = (c1, c2) in hl
            c.add(f'<line x1="{x1 + 22}" y1="{ys1[c1]}" x2="{x2}" y2="{y2}" stroke="{BLUE if on2 else thin}" stroke-width="{3 if on2 else 1.5}"/>')
            c.text((x1 + 22 + x2) / 2 - 4 + (0 if not who else -10 if c2 == "赤" else 6), (ys1[c1] + y2) / 2 - 5 - (2 if who else 0), f"{k2}/{m}", 11.5, INK2)
            both = p1 * p2
            c.text(x2 + 6, y2 - 3, f"{c1}→{c2}", 11.5, INK, weight="bold" if on2 else "normal")
            if sp.get("products") != "highlight" or on2:   # products: highlight なら、掛けた確率は太くした道すじだけ（問題の答えを先に見せない）
                c.text(x2 + 6, y2 + 12, f"{r if c1 == '赤' else b}/{n}×{k2}/{m}＝{both.numerator}/{both.denominator}", 11.5, INK, weight="bold" if on2 else "normal")
            row += 1
    y = 262
    c.text(12, y, f"{second_}の枝の確率は、{first_}の結果で変わる（条件付き確率）" if not rep else "戻すので、2回目の枝の確率は1回目の結果によらない（独立）", 12, INK2)
    return c.done(y + 14)


def tree_alt(sp: dict) -> str | None:
    """袋の樹形図の読み上げの代わりの文（people の図だけ。ほかは説明を読む）：道ごとに枝の数と、太い道を言う"""
    if not sp.get("people"):
        return None
    r, b = sp["red"], sp["blue"]
    n, out = r + b, []
    for c1, k1 in (("赤", r), ("青", b)):
        for c2 in ("赤", "青"):
            k2 = (r if c2 == "赤" else b) - (c1 == c2 and not sp.get("replace"))
            m = n - (not sp.get("replace"))
            out.append(f"{c1}→{c2}は{k1}/{n}×{k2}/{m}")
    return f"樹形図。赤{r}個・青{b}個の袋から、1人目、2人目の順に枝が分かれる。" + "、".join(out) + "。太い線は、" + "と".join("→".join(h) for h in sp["highlight"]) + "の道。"


def count_tree(sp: dict) -> str:
    """1000 個で数える樹形図（#45 の U12 の概念図）。1段目に原因（該当・非該当）の個数、2段目に結果の個数。
    結果ありの2本を太くし、下に全確率と事後確率の行。sp：{n: 1000, prior: 0.02, sens: 0.9, fpr: 0.05, name, other, event}"""
    n, se, fp = sp.get("n", 1000), sp["sens"], sp["fpr"]
    p = sp["cause"] / n if "cause" in sp else sp["prior"]   # cause：原因に当たる個数（割合が割り切れないとき）
    nm, ot, ev = sp.get("name", "不良"), sp.get("other", "良品"), sp.get("event", "検出")
    hit, miss = sp.get("hit", f"{ev}あり"), sp.get("miss", f"{ev}なし")   # 2回の検査なら「2回とも検出あり」と「それ以外」
    num = lambda v: f"{round(v, 2):g}"  # noqa: E731
    a, b = n * p, n * (1 - p)
    rows = [(nm, a, [(hit, a * se, True), (miss, a * (1 - se), False)]),
            (ot, b, [(hit, b * fp, True), (miss, b * (1 - fp), False)])]
    c = Canvas()
    c.text(12, 18, f"{num(n)} 個で数える", 12.5, INK2)
    x0, y0, x1, x2 = 12, 130, 92, 176
    ys1 = [74, 190]
    for (lab, cnt, kids), y1 in zip(rows, ys1):
        c.add(f'<line x1="{x0}" y1="{y0}" x2="{x1}" y2="{y1}" stroke="{INK3}" stroke-width="1.5"/>')
        c.text(x1 + 4, y1 - 4, lab, 12.5, INK, weight="bold")
        c.text(x1 + 4, y1 + 12, f"{num(cnt)}個", 12, INK)
        for (klab, kc, on), dy in zip(kids, (-26, 26)):
            y2 = y1 + dy
            c.add(f'<line x1="{x1 + 46}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{BLUE if on else INK3}" stroke-width="{3 if on else 1.5}"/>')
            c.text(x2 + 6, y2 + 4, f"{klab} {num(kc)}個", 12, INK, weight="bold" if on else "normal")
    tp, fpn = a * se, b * fp
    y = 232
    if sp.get("lines", True):   # 解説の段の図は道すじの個数だけ（全確率・事後確率は段の文で言う。文より先に数を見せない）
        y += 18
        c.text(12, y, f"{hit}＝{num(tp)}＋{num(fpn)}＝{num(tp + fpn)}個（{num((tp + fpn) / n * 100)}%）", 12.5, INK)
        y += 20
        c.text(12, y, f"{hit}のうち{nm}＝{num(tp)}÷{num(tp + fpn)}≒{num(tp / (tp + fpn) * 100)}%（事後確率）", 13, INK, weight="bold")
    return c.done(y + 14)


def count_tree_alt(sp: dict) -> str:
    """数える樹形図の読み上げの代わりの文（枝の個数を言う）"""
    n = sp.get("n", 1000)
    p = sp["cause"] / n if "cause" in sp else sp["prior"]
    num = lambda v: f"{round(v, 2):g}"  # noqa: E731
    ev = sp.get("event", "検出")
    hit, miss = sp.get("hit", f"{ev}あり"), sp.get("miss", f"{ev}なし")
    return f"{num(n)}個を分ける樹形図。" + "".join(f"{nm}{num(k)}個は、{hit}{num(k * r)}個と、{miss}{num(k * (1 - r))}個に分かれる。"
                                          for nm, k, r in ((sp.get("name", "不良"), n * p, sp["sens"]), (sp.get("other", "良品"), n * (1 - p), sp["fpr"])))


def joint(sp: dict) -> str:
    """2つの「する（1）・しない（0）」の同時確率の表（2×2）。各ますに確率と「独立なら」の値。下に数の行（解説付き再生の静止図）。"""
    q11, q10, q01 = sp["p11"], sp["p10"], sp["p01"]
    q00 = 1 - q11 - q10 - q01
    px, py = q11 + q10, q11 + q01
    c = Canvas()
    cw, ch, ox, oy = 110, 46, 82, 30
    pc = lambda v: f"{round(v * 100, 2):g}%"  # noqa: E731
    nx, ny = sp.get("names") or ["X", "Y"]   # 量の名前（解説の版の nameX・nameY。事象なら A・B）
    ev = sp.get("events")   # 2つの事象として見る（#45 の U10）：見出しを A／Aᶜ、下を P(A)
    hy1, hy0, hx1, hx0 = (ny, f"{ny}ᶜ", nx, f"{nx}ᶜ") if ev else (f"{ny}＝1", f"{ny}＝0", f"{nx}＝1", f"{nx}＝0")
    c.text(ox + cw / 2, oy - 10, hy1, 12, INK, "middle")
    c.text(ox + cw * 1.5, oy - 10, hy0, 12, INK, "middle")
    c.text(ox - 8, oy + ch / 2 + 4, hx1, 12, INK, "end")
    c.text(ox - 8, oy + ch * 1.5 + 4, hx0, 12, INK, "end")
    for r, cc, q, e in ((0, 0, q11, px * py), (0, 1, q10, px * (1 - py)), (1, 0, q01, (1 - px) * py), (1, 1, q00, (1 - px) * (1 - py))):
        x, y = ox + cc * cw, oy + r * ch
        c.add(f'<rect x="{x}" y="{y}" width="{cw}" height="{ch}" fill="{BLUE}" fill-opacity="{0.08 + q * 0.9:.3f}" stroke="{GRID}"/>')
        c.text(x + cw / 2, y + 20, pc(q), 13.5, INK, "middle", "bold")
        c.text(x + cw / 2, y + 37, f"独立なら {pc(e)}", 10.5, INK2, "middle")
    y = oy + 2 * ch + 20
    px_l, py_l = (f"P({nx})", f"P({ny})") if ev else (f"P({nx}＝1)", f"P({ny}＝1)")
    c.text(ox + cw, y, f"{px_l}＝{pc(px)}　{py_l}＝{pc(py)}", 12, INK2, "middle")
    for line in sp.get("lines") or []:
        y += 20
        c.text(8, y, line, 12.5, INK)
    return c.done(y + 12)


def distrows(sp: dict) -> str:
    """いくつかの確率分布を、同じ横の目盛りで縦に並べる（第18章 18.3・18.4・18.7。issue 1037）。棒の高さも、どの行も同じ物差し。
    ▲が期待値、その下の線が期待値±標準偏差。sp：{unit, rows: [{label, values, probs}]}。期待値・標準偏差は、値と確率から計算する"""
    c = Canvas()
    u, rows = sp.get("unit", ""), sp["rows"]
    vs = [v for r in rows for v in r["values"]]
    lo, hi = min(vs) - 0.5, max(vs) + 0.5
    left, right = 16, W - 16
    X = lambda v: left + (v - lo) / (hi - lo) * (right - left)   # noqa: E731
    pmax, bw, y = max(p for r in rows for p in r["probs"]), min(38, (right - left) / (hi - lo) * 0.6), 4
    for r in rows:
        m, sd = _rv(r)
        c.text(8, y + 16, r["label"], 13, INK, weight="bold")
        base = y + 122
        c.line(left, base, right, base, INK2, 1)
        for v in range(min(vs), max(vs) + 1):
            c.text(X(v), base + 15, f"{_num(v)}{u}", 11.5, INK2, "middle")
        for v, p in zip(r["values"], r["probs"]):
            h = p / pmax * 74
            c.rect(X(v) - bw / 2, base - h, bw, h, SOFT, rx=3)
            c.text(X(v), base - h - 5, _pnum(p), 11.5, INK, "middle")
        c.line(X(m - sd), base + 30, X(m + sd), base + 30, ORANGE, 2)
        for e in (m - sd, m + sd):
            c.line(X(e), base + 26, X(e), base + 34, ORANGE, 2)
        c.add(f'<path d="M{X(m):.1f},{base + 20} l-6,10 h12 z" fill="{ORANGE}"/>')
        c.text(W / 2, base + 50, _rv_say(m, sd, u), 12, INK, "middle")
        y = base + 62
    return c.done(y)


def _pnum(p: float) -> str:
    """棒の確率。小数第3位で0になっても、起こりうるなら0と書かない（第19章 19.5 の 0.0003）"""
    return _num(p) if p == 0 or _num(p) != "0" else f"{p:.4f}".rstrip("0").rstrip(".")


def _rv(r: dict) -> tuple[float, float]:
    m = sum(v * p for v, p in zip(r["values"], r["probs"]))
    return m, sum((v - m) ** 2 * p for v, p in zip(r["values"], r["probs"])) ** 0.5


def _rv_say(m: float, sd: float, u: str) -> str:
    near = "" if abs(sd - round(sd, 2)) < 1e-9 else "約"
    return f"期待値 {_num(round(m, 2))}{u}　標準偏差 {near}{_num(round(sd, 2))}{u}"


def distrows_alt(sp: dict) -> str:
    """並べた確率分布の読み上げの代わりの文"""
    u = sp.get("unit", "")
    return "".join(f"{r['label']}：" + "、".join(f"{_num(v)}{u}が{_pnum(p)}" for v, p in zip(r["values"], r["probs"])) + f"。{_rv_say(*_rv(r), u)}。" for r in sp["rows"])


def jointgrid(sp: dict) -> str:
    """2つの確率変数の同時分布の表（値が3つ以上でもよい。第18章 18.5・18.6。issue 1037）。行が x、列が y。右と下に、行・列の和を書く。
    sp：{x, y, unit, xs, ys, probs: [[行ごと]]}"""
    c = Canvas()
    u, xs, ys, q = sp.get("unit", ""), sp["xs"], sp["ys"], sp["probs"]
    ox, oy, ch = 82, 46, 38
    cw = (W - 8 - ox) / (len(ys) + 1)
    c.text(ox + cw * len(ys) / 2, 16, sp["y"], 12.5, INK, "middle", "bold")
    c.text(8, oy - 8, sp["x"], 12.5, INK, weight="bold")
    for j, v in enumerate(ys):
        c.text(ox + cw * (j + 0.5), oy - 8, f"{_num(v)}{u}", 12, INK, "middle")
    c.text(ox + cw * (len(ys) + 0.5), oy - 8, "足すと", 12, INK2, "middle")
    for i, v in enumerate(xs):
        yy = oy + i * ch
        c.text(ox - 10, yy + ch / 2 + 4, f"{_num(v)}{u}", 12, INK, "end")
        for j, p in enumerate(q[i]):
            c.add(f'<rect x="{ox + j * cw:.1f}" y="{yy}" width="{cw:.1f}" height="{ch}" fill="{BLUE}" fill-opacity="{0.06 + p * 1.6:.3f}" stroke="{GRID}"/>')
            c.text(ox + cw * (j + 0.5), yy + ch / 2 + 5, f"{p:.2f}", 13.5, INK, "middle", "bold")
        c.text(ox + cw * (len(ys) + 0.5), yy + ch / 2 + 5, _num(round(sum(q[i]), 4)), 12.5, INK2, "middle")
    yy = oy + len(xs) * ch
    c.text(ox - 10, yy + 20, "足すと", 12, INK2, "end")
    for j in range(len(ys)):
        c.text(ox + cw * (j + 0.5), yy + 20, _num(round(sum(r[j] for r in q), 4)), 12.5, INK2, "middle")
    c.text(ox + cw * (len(ys) + 0.5), yy + 20, _num(round(sum(map(sum, q)), 4)), 12.5, INK2, "middle")
    return c.done(yy + 30)


def jointgrid_alt(sp: dict) -> str:
    """同時分布の表の読み上げの代わりの文"""
    u = sp.get("unit", "")
    return f"{sp['x']}を縦、{sp['y']}を横にとった確率の表。" + "".join(
        f"{sp['x']}が{_num(x)}{u}の行は、" + "、".join(f"{sp['y']}が{_num(y)}{u}で{p:.2f}" for y, p in zip(sp["ys"], r)) + f"、足すと{_num(round(sum(r), 4))}。" for x, r in zip(sp["xs"], sp["probs"]))


def _crosstab_ratio(sp: dict) -> tuple[float, float, str]:
    """focus の割られる数・割る数と「＝25%」「≒46%」（図の式の行と、読み上げの代わりの文で同じ数を使う）"""
    vals = [[float(v) for v in r[1]] for r in sp["rows"]]
    f = sp["focus"]
    fr, fc = f["cell"]
    num = vals[fr][fc]
    den = {"row": sum(vals[fr]), "col": sum(v[fc] for v in vals), "total": sum(map(sum, vals))}[f["by"]]
    if den <= 0:
        raise ValueError("crosstab：割る数が 0")
    q = Fraction(str(num)) * 100 / Fraction(str(den))
    return num, den, (f"＝{_num(float(q))}%" if q.denominator == 1 else f"≒{round(float(q)):g}%")


def crosstab_alt(sp: dict) -> str:
    """読み上げの代わりの文（外部レビュー R11。issue 945）：図の中の数を、行ごと・列の合計・総数の順に全部言う。
    印（枠・塗り・地）は色と形なので、何を何で割ったかを言葉で言う"""
    cats, rows, unit = sp["cats"], sp["rows"], sp.get("unit", "")
    vals = [[float(v) for v in r[1]] for r in rows]
    head = sp.get("head", "行")
    parts = [f"クロス集計表。行は{head}、列は{'・'.join(map(str, cats))}。数の単位は{unit}。" if unit else
             f"クロス集計表。行は{head}、列は{'・'.join(map(str, cats))}。"]
    for r, v in zip(rows, vals):
        parts.append(f"{r[0]}：" + "・".join(f"{c}{_num(x)}" for c, x in zip(cats, v)) + f"、合計{_num(sum(v))}。")
    parts.append("合計の行：" + "・".join(f"{c}{_num(sum(v[j] for v in vals))}" for j, c in enumerate(cats)) + f"、総数{_num(sum(map(sum, vals)))}。")
    f = sp.get("focus")
    if f:
        num, den, pct = _crosstab_ratio(sp)
        fr, fc = f["cell"]
        whole = {"row": f"{rows[fr][0]}の行の合計", "col": f"{cats[fc]}の列の合計", "total": "総数"}[f["by"]]
        parts.append(f"{rows[fr][0]}の{cats[fc]}の{_num(num)}を、{whole}{_num(den)}で割る。{_num(num)}÷{_num(den)}{pct}"
                     + (f"（{sp['note']}）。" if sp.get("note") else "。"))
    return "".join(parts)


def bars_alt(sp: dict) -> str | None:
    """棒グラフの読み上げの代わりの文（採点 S11-08。issue 945）：棒の名前と、棒の上の数を全部言う。
    言葉にしていない設定（平均・基準の線・累積など）が付いた図は None（一部だけを言わず、説明を読む）"""
    if set(sp) - {"type", "bars", "unit", "decimals", "title", "note"}:
        return None
    dec, unit = sp.get("decimals"), sp.get("unit", "")
    vals = "、".join(f"{n} {f'{float(v):.{dec}f}' if dec is not None else _num(float(v))}{unit}" for n, v in sp["bars"])
    return "棒グラフ。" + (f"{sp['title']}。" if sp.get("title") else "") + f"{vals}。" + (f"{sp['note']}。" if sp.get("note") else "")


def bands_alt(sp: dict) -> str | None:
    """帯グラフの読み上げの代わりの文（同上）：帯ごとの内訳の割合を、図と同じ丸め（小数第1位まで）で全部言う。全体の帯を足す図は None"""
    if set(sp) - {"type", "cats", "rows", "total", "lines"} or sp.get("total") is not False:
        return None
    parts = [f"帯グラフ。帯は{'・'.join(str(r[0]) for r in sp['rows'])}、内訳は{'・'.join(map(str, sp['cats']))}。"]
    for name, vals in sp["rows"]:
        v = [Fraction(str(x)) for x in vals]
        parts.append(f"{name}：" + "・".join(f"{c}{_num(math.floor(x * 1000 / sum(v) + Fraction(1, 2)) / 10)}%" for c, x in zip(sp["cats"], v)) + "。")
    return "".join(parts) + "".join(f"{ln}。" for ln in sp.get("lines") or [])


def scatter_alt(sp: dict) -> str | None:
    """平均で4つに分けた散布図（show: cov）の読み上げの代わりの文（BLK-B-12-17。issue 946）：平均の線・4つの区切り・長方形と、点を全部言う。
    図にない数（相関係数）は言わない。平均からの偏差と残差の図（show: resid）は、2種類の線と点ごとの長さを言う。ほかの show は None（説明を読む）"""
    if sp.get("show", "cov") == "resid" and sp.get("values", True) and not sp.get("r2"):
        pts = [(float(a), float(b)) for a, b in sp["points"]]
        a1, b1 = _fit(pts); my = sum(b for _, b in pts) / len(pts)
        return (f"散布図。横軸は{sp['x']['label']}、縦軸は{sp['y']['label']}。縦軸の平均{_num(round(my, 3))}を通る横の線と、最小二乗法の直線がある。点ごとに、平均からの偏差が点線、直線からの残差が実線で引いてある。"
                + "、".join(f"({_num(a)}, {_num(b)})は偏差{_num(round(b - my, 3))}・残差{_num(round(b - a1 - b1 * a, 3))}" for a, b in pts) + "。")
    if sp.get("show", "cov") != "cov":
        return None
    pts = [(Fraction(str(a)), Fraction(str(b))) for a, b in sp["points"]]
    mx = sum(a for a, _ in pts) / len(pts); my = sum(b for _, b in pts) / len(pts)
    where = lambda a, b: "平均の点" if a == mx and b == my else (f"縦の線に乗り、横の線より{'上' if b > my else '下'}") if a == mx else (f"横の線に乗り、縦の線より{'右' if a > mx else '左'}") if b == my else ("右" if a > mx else "左") + ("上" if b > my else "下")  # noqa: E731
    return (f"散布図。横軸は{sp['x']['label']}、縦軸は{sp['y']['label']}。横軸の平均{_num(float(mx))}を通る縦の線と、縦軸の平均{_num(float(my))}を通る横の線で、4つに分けてある。"
            f"点は{len(pts)}個で、" + "、".join(f"({_num(float(a))}, {_num(float(b))})は{where(a, b)}" for a, b in pts)
            + "。線の上にない点と平均の点を向かい合う角にした長方形があり、面積が偏差の積の大きさを表す。右上・左下の長方形は積が正、左上・右下は負。偏差の積の平均（共分散）は"
            + _num(float(sum((a - mx) * (b - my) for a, b in pts) / len(pts))) + "。")


ALT = {"tree": tree_alt, "count_tree": count_tree_alt, "scatter": scatter_alt, "crosstab": crosstab_alt, "bars": bars_alt, "bands": bands_alt, "dots": dots_alt, "listing": listing_alt, "ordergrid": ordergrid_alt, "dicegrid": dicegrid_alt, "crowd": crowd_alt, "caught": caught_alt, "posterior": posterior_alt, "distrows": distrows_alt, "jointgrid": jointgrid_alt, "arrange": arrange_alt}   # 図の中の数が説明（caption）にない型だけ。ほかの型は説明を読み上げる


def fig_alt(spec: dict) -> str | None:
    """読み上げの代わりの文（ない型・言葉にできない設定は None。画面は caption を使う。kn-book 改訂10）"""
    fn = ALT.get((spec or {}).get("type"))
    return fn(spec) if fn else None


def crosstab(sp: dict) -> str:
    """クロス集計表（第11章。issue 945）。行・列の合計と総数は図の中で計算する。本文の表は3列までなので、2次元の表はこの図で出す。
    focus: {cell: [行の番号, 列の番号], by: row|col|total} で、割られる数（枠）・割る数（行・列の合計か総数。濃い塗り）・
    全体にする行か列（薄い地）を示し（太字は読みやすくする補いで、印の意味にしない）、下に「割られる数÷割る数＝割合」と、note（何を全体にした割合かの言葉）と、印の意味の1行を出す。
    例：{type: crosstab, head: 年代, unit: 人, cats: [弁当, 惣菜], rows: [[20代, [25, 5]], [60代, [15, 30]]], focus: {cell: [1, 1], by: row}, note: 60代の客のうち惣菜}"""
    cats, rows = sp["cats"], sp["rows"]
    vals = [[float(v) for v in r[1]] for r in rows]
    if not cats or not rows or any(len(v) != len(cats) for v in vals) or any(x < 0 for v in vals for x in v):
        raise ValueError("crosstab：rows の度数は cats と同じ数の、0 以上の値")
    rsum = [sum(v) for v in vals]
    csum = [sum(v[j] for v in vals) for j in range(len(cats))]
    tot = sum(rsum)
    c = Canvas()
    lw = 64
    cw = (W - 8 - lw) / (len(cats) + 1)   # 品の列と合計の列を同じ幅に
    rh, oy = 34, 26
    cx = lambda j: 8 + lw + cw * (j + 0.5)  # noqa: E731（j＝len(cats) が合計の列）
    head = sp.get("head", "")
    unit = sp.get("unit", "")
    c.text(8, oy - 8, head, 11.5, INK2)
    for j, name in enumerate([*cats, "合計"]):
        c.text(cx(j), oy - 8, str(name), 11.5, INK2, "middle")
    c.line(0, oy, W, oy, GRID, 1)
    f = sp.get("focus") or {}
    fr, fc = (f.get("cell") or [None, None])
    by = f.get("by")
    if f and (by not in ("row", "col", "total") or not (0 <= fr < len(rows) and 0 <= fc < len(cats))):
        raise ValueError("crosstab：focus は cell: [行, 列]（0 から）と by: row・col・total")
    nrow = len(rows) + 1   # 最後の行が合計
    for i in range(nrow):
        y = oy + i * rh
        if i == len(rows):
            c.line(0, y, W, y, GRID, 1)
        if by == "row" and i == fr:
            c.rect(2, y + 3, W - 4, rh - 6, WARM_BG)
        if by == "col" and i < nrow:
            c.rect(8 + lw + cw * fc + 2, y + (3 if i == 0 else 0), cw - 4, rh - (3 if i == 0 else 0) - (3 if i == nrow - 1 else 0), WARM_BG)
        cells = [*vals[i], rsum[i]] if i < len(rows) else [*csum, tot]
        label = rows[i][0] if i < len(rows) else "合計"
        c.text(8, y + rh / 2 + 5, str(label), 13, INK if i < len(rows) else INK2)
        for j, v in enumerate(cells):
            hot = f and ((i, j) == (fr, fc))
            div = f and ((by == "row" and i == fr and j == len(cats)) or (by == "col" and i == len(rows) and j == fc)
                         or (by == "total" and i == len(rows) and j == len(cats)))
            if div:
                c.rect(cx(j) - cw / 2 + 4, y + 4, cw - 8, rh - 8, WARM, opacity=0.55)
            if hot:
                c.add(f'<rect x="{cx(j) - cw / 2 + 4:.1f}" y="{y + 4}" width="{cw - 8:.1f}" height="{rh - 8}" rx="4" fill="none" stroke="{WARM}" stroke-width="2.2"/>')
            # 塗りの上の字は濃い字（灰の字は濃い塗りの上で 4.5:1 に届かない。外部レビュー R12）
            c.text(cx(j), y + rh / 2 + 5, _num(v), 13, INK if (i < len(rows) or div) else INK2, "middle", "bold" if (hot or div) else None)
    y = oy + nrow * rh + 20
    if f:
        num, den, pct = _crosstab_ratio(sp)
        # 式の行は濃い字（橙の字は白地で 4.5:1 に届かない。再審査 N5）。橙は図の中の印だけに使う
        c.text(8, y, f"{_num(num)}÷{_num(den)}{pct}" + (f"（{sp['note']}）" if sp.get("note") else ""), 13, INK, weight="bold")
        y += 20
        # 印の意味を図の中に書く（色だけに頼らない。枠・塗り・地の3つを分ける。外部レビュー R05・BLKB-17・18）
        rng = {"row": "薄い地＝全体にする行", "col": "薄い地＝全体にする列"}.get(by)
        for t in ("枠＝割られる数　濃い塗り＝割る数（合計）", rng):   # 太字は印の意味にしない（割られる数も太字。再審査 N2・R2-04）   # 1行に収まらないので、印ごとに行を分ける（語の途中で折らない）
            if t:
                c.text(8, y, t, 11.5, INK2)
                y += 17
    if unit:
        c.text(8, y, f"表の数の単位：{unit}", 11.5, INK2)
        y += 18
    for ln in sp.get("lines") or []:
        y = c.para(8, y, ln, 344, 12.5, INK2)
    return c.done(y + 4)


def frame(sp: dict) -> str:
    """母集団・抽出枠・標本の入れ子（#47 の U17 の概念図）。外の四角が母集団、中の四角が抽出枠、その中の丸が標本。
    枠の外の要素は選ばれる確率0、枠の中の要素は単純無作為抽出で n÷N。sp：{pop: {label, n}, frame: {label, n}, sample: {label, n}}"""
    from fractions import Fraction as F
    pop, fr, smp = sp["pop"], sp["frame"], sp["sample"]
    out = pop["n"] - fr["n"]
    assert out >= 0 and 0 < smp["n"] <= fr["n"]
    pi = F(smp["n"], fr["n"])
    u = sp.get("unit", "")
    pis = str(float(pi)) if pi.denominator in (2, 4, 5, 8, 10, 20, 25, 50, 100) else f"{pi.numerator}/{pi.denominator}"
    c = Canvas()
    # 母集団（外の四角）
    c.rect(8, 8, 344, 252, LIGHT, rx=12, stroke=BLUE)
    c.text(22, 32, f"母集団：{pop['label']}（{pop['n']}{u}）", 14, BLUE, weight="bold")
    c.text(22, 52, "結論を広げたい範囲", 12, INK2)
    # 抽出枠（中の四角）
    c.add(f'<rect x="22" y="66" width="230" height="180" rx="10" fill="{SURFACE}" stroke="{INK2}" stroke-width="1.5" stroke-dasharray="6 4"/>')
    c.text(34, 88, f"抽出枠：{fr['label']}（{fr['n']}{u}）", 13.5, INK, weight="bold")
    c.text(34, 106, f"どの要素も選ばれる確率 {smp['n']}÷{fr['n']}＝{pis}", 12, INK2)
    # 標本（丸）
    c.circle(137, 176, 54, fill=WARM_BG, stroke=WARM, width=1.8)
    c.text(137, 172, f"標本：{smp['label']}", 13, WARM, "middle", "bold")
    c.text(137, 192, f"（{smp['n']}{u}）", 12.5, WARM, "middle")
    # 枠の外
    if out:
        c.text(304, 140, f"枠の外", 13, RED, "middle", "bold")
        c.text(304, 160, f"{out}{u}", 14, RED, "middle", "bold")
        c.text(304, 180, "選ばれる確率 0", 11.5, RED, "middle")
    y = 284
    y = c.para(8, y, f"結論を言えるのは抽出枠の{fr['n']}{u}まで。", 344, 12.5, INK2)
    if out:
        y = c.para(8, y, f"枠の外の{out}{u}は、標本を大きくしても入らない", 344, 12.5, INK2)
    return c.done(y + 4)


def targets(sp: dict) -> str:
    """偏りとばらつきの的（#47 の U21 の概念図）。的を2×2に並べ、取り直した推定値を点で打つ。
    sp：{items: [{label, bias: 0/1, spread: 0/1, note}]}。点の位置は決まった散らし方（乱数を使わない）"""
    import math
    c = Canvas()
    offs = [(0.0, 0.0), (0.8, 0.3), (-0.6, 0.7), (0.4, -0.8), (-0.9, -0.3), (0.2, 0.9), (-0.3, -0.6), (0.9, -0.4)]
    for i, it in enumerate(sp["items"]):
        cx, cy = 92 + (i % 2) * 176, 92 + (i // 2) * 186
        for r, fill in ((62, LIGHT), (42, SURFACE), (22, LIGHT)):
            c.circle(cx, cy, r, fill=fill, stroke=GRID, width=1)
        c.circle(cx, cy, 3, fill=INK2)
        bx, by = (26, -20) if it.get("bias") else (0, 0)
        k = 34 if it.get("spread") else 9
        for ox, oy in offs:
            c.circle(cx + bx + ox * k, cy + by + oy * k, 4.2, fill=ORANGE, stroke=BG, width=1)
        c.text(cx, cy + 82, it["label"], 13, INK, "middle", "bold")
        if it.get("note"):
            c.text(cx, cy + 98, it["note"], 11.5, INK2, "middle")
    y = 92 + 186 + 110
    if sp.get("caption_line"):
        y = c.para(8, y, sp["caption_line"], 344, 12.5, INK2)
    return c.done(y)


def intervals(sp: dict) -> str:
    """取り直した信頼区間を横に並べ、動かない母数の線と比べる（#47 の U22 の概念図）。
    sp：{count: 本数, miss: 外す本数, param: 母数の名前}。外す行と区間の位置・幅は決まった並び（乱数を使わない）"""
    c = Canvas()
    n = sp["count"]
    miss = {(n * (2 * j + 1) * 2 // (3 * (2 * sp.get("miss", 0) or 1))) % n for j in range(sp.get("miss", 0))}
    offs = [0.35, -0.5, 0.1, 0.62, -0.2, -0.7, 0.45, -0.05, 0.28, -0.4, 0.7, -0.15, 0.05, -0.62, 0.5, -0.3, 0.2, 0.55, -0.45, 0.15]
    cx, half, top, row = 180, 70, 30, 14
    for i in range(n):
        y = top + i * row
        if i in miss:
            m = cx + (1.25 if i % 2 == 0 else -1.25) * half
            col = ORANGE
        else:
            m = cx + offs[i % len(offs)] * half
            col = BLUE
        w = half * (0.9 + 0.2 * ((i * 7) % 5) / 4)
        c.line(m - w, y, m + w, y, col, 3)
        c.circle(m, y, 3.2, fill=col)
    bottom = top + (n - 1) * row
    c.line(cx, top - 14, cx, bottom + 12, INK, 2, dash="5 3")
    c.text(cx, top - 18, f"{sp.get('param', 'μ')}（動かない）", 12.5, INK, "middle", "bold")
    k = n - len(miss)
    y = bottom + 34
    c.text(8, y, f"青：{sp.get('param', 'μ')} を含む区間 {k}本", 12.5, BLUE, "start", "bold")
    c.text(8, y + 18, f"橙：{sp.get('param', 'μ')} を外す区間 {len(miss)}本", 12.5, ORANGE, "start", "bold")
    y += 18
    if sp.get("caption_line"):
        y = c.para(8, y + 10, sp["caption_line"], 344, 12.5, INK2)
    return c.done(y + 8)


def ci_bar(sp: dict) -> str:
    """1本の信頼区間を横の棒で（#47 の U22 の解説の静止図。ラボの平均の区間と同じ見せ方。曲線は描かない）。
    sp：{lo, hi, center, ticks: [始め, 終わり, 刻み], center_label, label, lines}"""
    c = Canvas()
    a, b, step = sp["ticks"]
    L, R = 16, 344
    X = lambda x: L + (min(b, max(a, x)) - a) / (b - a) * (R - L)
    y = 72
    c.line(L, y + 26, R, y + 26, INK2, 1)
    t = a
    while t <= b + 1e-9:
        c.line(X(t), y + 22, X(t), y + 30, INK2, 1)
        c.text(X(t), y + 46, _num(t), 11.5, INK2, "middle")
        t += step
    if sp.get("zero"):   # 0 の縦の点線（差の区間が 0 を含むかを読む。#47 の U23）。端の数の行にかからない高さから
        c.line(X(0), y - 8, X(0), y + 26, INK2, 1.4, dash="4 3")
    c.line(X(sp["lo"]), y, X(sp["hi"]), y, BLUE, 7)
    c.circle(X(sp["center"]), y, 6, fill=ORANGE, stroke=BG, width=2)
    # 端の数は、区間の外向きに書く（下の端は左へ、上の端は右へ）。内向きだと、区間が目盛りに比べて狭いとき
    # 2つの数と真ん中の名が重なった（U23 の対応ありの区間。issue 901 の図の字の確かめ）。真ん中の名は1段上
    lo_t = _num(round(sp["lo"], sp.get("decimals", 3)))
    hi_t = _num(round(sp["hi"], sp.get("decimals", 3)))
    tw = lambda t: sum(_w(ch) for ch in t) * 12
    c.text(X(sp["center"]), y - 34, sp.get("center_label", ""), 12.5, ORANGE, "middle", "bold")
    lx = X(sp["lo"])
    c.text(lx, y - 14, lo_t, 12, INK, "end") if lx - tw(lo_t) >= 2 else c.text(2, y - 14, lo_t, 12, INK, "start")
    hx = X(sp["hi"])
    c.text(hx, y - 14, hi_t, 12, INK, "start") if hx + tw(hi_t) <= W - 2 else c.text(W - 2, y - 14, hi_t, 12, INK, "end")
    yy = y + 70
    if sp.get("label"):
        c.text(8, yy, sp["label"], 12.5, BLUE, "start", "bold")
        yy += 18
    for ln in sp.get("lines") or []:
        yy = c.para(8, yy, ln, 344, 12.5, INK2)
    return c.done(yy + 6)



def bands(sp: dict) -> str:
    """クロス集計表の帯グラフ（行ごとの割合を100%の横帯に。#48 の U27）。最後に全体の帯を足し、全体の区切りを点線で全部の帯に通す。
    rows: [[名前, [度数, …]], …]、cats: [列の名前, …]。割合は図を作るときに度数から計算する。"""
    if (drawn := _drawn(sp, "bands")):   # 画面と同じ math-lab の関数で描く（#696。total: false で全体の帯を足さない）
        return drawn
    rows, cats = sp["rows"], sp["cats"]
    tot = [sum(r[1][j] for r in rows) for j in range(len(cats))]
    allrows = [*rows, [sp.get("total_label", "全体"), tot]]
    c = Canvas()
    left, right, top, bh, gap = 64, 344, 34, 30, 14
    cols = [BLUE, SOFT, ORANGE, VIOLET]
    for j, name in enumerate(cats):   # 凡例
        x = left + j * 92
        c.rect(x, 10, 14, 14, cols[j % len(cols)], rx=2)
        c.text(x + 19, 22, name, 12, INK)
    cut, acc = [], 0
    for v in tot[:-1]:
        acc += v
        cut.append(acc / sum(tot))
    for i, (name, vals) in enumerate(allrows):
        y = top + i * (bh + gap) + (gap if i == len(rows) else 0)
        n = sum(vals)
        c.text(left - 8, y + bh / 2 + 5, name, 12.5, INK, "end", "bold" if i == len(rows) else None)
        x = left
        for j, v in enumerate(vals):
            w = (right - left) * v / n
            c.rect(x, y, w, bh, cols[j % len(cols)], opacity=0.85)
            if w > 30:
                c.add(f'<text x="{x + w / 2:.1f}" y="{y + bh / 2 + 5:.1f}" font-size="12.5" fill="{INK}" text-anchor="middle" font-weight="bold" '
                      f'stroke="{BG}" stroke-width="3" paint-order="stroke">{esc(_num(round(v / n * 100, 1)) + "%")}</text>')
            x += w
    ybot = top + len(allrows) * (bh + gap) + gap
    for q in cut:
        x = left + (right - left) * q
        c.line(x, top - 4, x, ybot - gap, INK, 1.4, "4 3")
    y = ybot + 4
    for ln in sp.get("lines") or []:
        y = c.para(8, y, ln, 344, 12.5, INK)
    return c.done(y + 4)


def pie(sp: dict) -> str:
    """円グラフ（#696）：math-lab の drawPie だけで描く（Python の描き方はない）。parts: [[名前, 量], …]、割合は描くときに合計で割る"""
    if (drawn := _drawn(sp, "pie")):
        return drawn
    raise ValueError("円グラフ（pie）は math-lab の描く関数で描く。docs/math-lab/draw.mjs を取り込む（python3 build/sync_schema.py --update）")


def sqsplit(sp: dict) -> str:
    """(Σx)² の正方形を x₁, x₂, … で区切り、対角の小さな正方形（Σx²）に色を塗る（#46 の U02）。
    values: [x₁, …]。和・2乗・合計は図を作るときに計算する。"""
    vals = sp["values"]
    if not vals or any(v <= 0 for v in vals):
        raise ValueError("sqsplit の values は正の数だけ（負の値・0 では正方形を区切れない）")
    tot = sum(vals)
    c = Canvas()
    side, ox, oy = 220, 70, 16
    k = side / tot
    c.rect(ox, oy, side, side, GRID, stroke=INK2)   # 対角以外の長方形（組の積）はラボと同じ中立の色
    acc = 0
    for v in vals[:-1]:
        acc += v
        c.line(ox + acc * k, oy, ox + acc * k, oy + side, INK2, 1)
        c.line(ox, oy + acc * k, ox + side, oy + acc * k, INK2, 1)
    acc = 0
    for v in vals:
        x = ox + acc * k
        c.rect(x, oy + acc * k, v * k, v * k, BLUE, opacity=0.85)   # 対角（Σx²）はラボの --acc と同じ色
        if v * k >= 22:   # 小さい四角には数を置かない（ラボと同じ）
            c.add(f'<text x="{x + v * k / 2:.1f}" y="{oy + acc * k + v * k / 2 + 5:.1f}" font-size="12.5" fill="{INK}" text-anchor="middle" font-weight="bold" '
                  f'stroke="{BG}" stroke-width="3" paint-order="stroke">{esc(_num(v * v))}</text>')
        c.text(x + v * k / 2, oy - 4, _num(v), 11.5, INK2, "middle")
        acc += v
    if not sp.get("products"):
        c.text(ox - 6, oy + side / 2 + 4, f"{_num(tot)}", 11.5, INK2, "end")
    cross = sum(vals) ** 2 - sum(v * v for v in vals)   # 対角以外の長方形の面積の和（違う番号どうしの積の和の2倍）
    if sp.get("products"):   # 対角以外の長方形に積を書き、左の辺にも区切りの値を書く（第4章 4.2。外部レビュー BLK-A の R25）
        ax = 0
        for i, vi in enumerate(vals):
            ay = 0
            for j, vj in enumerate(vals):
                if i != j and vi * k >= 16 and vj * k >= 16:
                    c.text(ox + ax * k + vi * k / 2, oy + ay * k + vj * k / 2 + 4, _num(vi * vj), 11, INK2, "middle")
                ay += vj
            c.text(ox - 6, oy + ax * k + vi * k / 2 + 4, _num(vi), 11.5, INK2, "end")
            ax += vi
    y = oy + side + 22
    c.text(8, y, f"正方形の全体＝(Σxᵢ)²＝{_num(tot)}²＝{_num(tot * tot)}", 12.5, INK)
    y += 20
    c.text(8, y, f"対角の正方形＝Σxᵢ²＝{'＋'.join(_num(v * v) for v in vals)}＝{_num(sum(v * v for v in vals))}", 12.5, BLUE, weight="bold")
    y += 22
    if sp.get("products"):
        c.text(8, y, f"対角以外の長方形＝{_num(tot * tot)}−{_num(sum(v * v for v in vals))}＝{_num(cross)}", 12.5, INK)
        y += 22
    for ln in sp.get("lines") or []:
        y = c.para(8, y, ln, 344, 12.5, INK2)
    return c.done(y + 6)


# ---- 2つの正の値の3つの平均を半円の長さで並べる（第8章 8.7） ----
def means_semicircle(sp: dict) -> str:
    """直径 a＋b の半円。直径を a と b に分ける点 P に立てた垂線が幾何平均 G＝√(ab)、半径が算術平均 x̄＝(a＋b)/2、
    垂線の上の端 D から中心 O への線に P から下ろした垂線の足 E と D の間が調和平均 H＝G²/x̄。長さで H≦G≦x̄ が見える。
    values: [a, b]（正の数、a≦b）。長さは図を作るときに計算する"""
    a, b = (float(v) for v in sp["values"])
    if a <= 0 or b <= 0 or a > b:
        raise ValueError("means_semicircle の values は 0 より大きい [小さい方, 大きい方]")
    import math
    c = Canvas()
    x0, x1, base = 30, 330, 196
    k = (x1 - x0) / (a + b)
    R = (a + b) / 2 * k
    ox, px = x0 + R, x0 + a * k
    g = math.sqrt(a * b)
    dx, dy = px, base - g * k                                   # 垂線の上の端 D（半円の上）
    ux, uy = (ox - dx) / R, (base - dy) / R                     # D から O への向き（長さは半径）
    t = (px - dx) * ux + (base - dy) * uy                       # P を DO に下ろした足 E までの長さ（＝H）
    ex, ey = dx + ux * t, dy + uy * t
    pts = " ".join(f"{ox + R * math.cos(math.pi * i / 60):.1f},{base - R * math.sin(math.pi * i / 60):.1f}" for i in range(61))
    c.add(f'<polyline points="{pts}" fill="none" stroke="{INK3}" stroke-width="1.5"/>')
    c.line(x0, base, px, base, VIOLET, 4)                       # 小さい方の値 a
    c.line(px, base, x1, base, INK2, 4)                         # 大きい方の値 b
    c.line(ox, base, ox, base - R, ORANGE, 3.5)                 # 算術平均＝半径
    c.line(dx, dy, ox, base, INK3, 1.2, "4 3")                  # D から中心への半径
    c.line(px, base, ex, ey, INK3, 1.2, "4 3")                  # P から DO への垂線
    c.line(px, base, dx, dy, BLUE, 3.5)                         # 幾何平均＝垂線
    c.line(dx, dy, ex, ey, RED, 3.5)                            # 調和平均＝D から E
    for (x, y) in ((px, base), (ox, base), (dx, dy), (ex, ey)):
        c.circle(x, y, 2.6, INK)
    lab = lambda x, y, s, col, anc="middle": c.add(f'<text x="{x:.1f}" y="{y:.1f}" font-size="12.5" fill="{col}" text-anchor="{anc}" font-weight="bold" stroke="{BG}" stroke-width="3" paint-order="stroke">{esc(s)}</text>')
    lab((x0 + px) / 2, base + 18, f"a＝{_num(a)}", VIOLET)
    lab((px + x1) / 2, base + 18, f"b＝{_num(b)}", INK2)
    lab(ox + 6, base - R * 0.55, f"x̄＝{_num((a + b) / 2)}", ORANGE, "start")
    lab(px - 6, (base + dy) / 2 + 10, f"G＝{_num(g)}", BLUE, "end")
    lab((dx + ex) / 2 - 6, (dy + ey) / 2 - 6, f"H＝{_num(g * g / ((a + b) / 2))}", RED, "end")
    y = base + 44
    for ln in sp.get("lines") or []:
        y = c.para(8, y, ln, 344, 12.5, INK2)
    return c.done(y + 6)

TYPES = {"crosstab": crosstab, "dots": dots, "means_semicircle": means_semicircle, "sqsplit": sqsplit, "bands": bands, "popsample": popsample, "frame": frame, "targets": targets, "intervals": intervals, "ci_bar": ci_bar, "ladder": ladder, "bars": bars, "pie": pie, "pairs": pairs, "product": product,
         "centers": centers, "zscale": zscale, "scatter": scatter, "grid": grid, "capture": capture, "fpc": fpc, "hist": hist, "boxplot": boxplot, "line": line, "dev": dev, "dist": dist, "paths": paths, "joint": joint, "arrange": arrange, "ordergrid": ordergrid, "dicegrid": dicegrid, "crowd": crowd, "caught": caught, "posterior": posterior, "distrows": distrows, "jointgrid": jointgrid, "listing": listing, "sets": sets, "tree": tree, "count_tree": count_tree}


def specs(course: Course) -> dict[str, dict]:
    """図ID → {spec, caption, where, source}（source は数の照合に使う文）。"""
    out = {}
    for uid, u in course.units.items():
        body = "\n".join(t or "" for t in u["bodies"].values())
        for f in u.get("figures") or []:
            out[f["id"]] = {"spec": f.get("spec") or {}, "caption": f.get("caption", ""), "where": f"{uid}:{f['id']}",
                            "source": body, "used_by": [uid]}
        for qid, q in u["problems"].items():
            if q.get("figure"):
                f = q["figure"]
                # 問題文・答え・選択肢と、同じ単元の本文（「例題Aの表で」のように本文を指す問題があるため）
                src = " ".join([q.get("prompt", ""), q.get("answer", ""), " ".join(map(str, q.get("choices") or [])), body])
                out[f"FIG-{qid}"] = {"spec": f, "caption": f.get("caption", ""), "where": qid, "source": src,
                                     "used_by": [uid]}
    from tour import figure_specs   # 解説付き再生の段ごとの静止図（数は段階データから計算する）
    out.update(figure_specs(course))
    from book import chapter_figures   # 教科書の章の静止図（数は章の本文にある数だけ。#719）
    out.update(chapter_figures(course))
    return out


LAYOUT_KEYS = ("type", "plain", "family", "band", "mark_mean", "highlight_label", "caption", "scale", "mark", "density", "cumulative", "fence", "step", "decimals", "k", "whole", "mean", "mark_extremes", "geom", "zero", "dash", "show_values", "side", "share", "cross", "fit", "fit_wide", "beyond", "zero_line", "y_zero", "connect", "stem", "place", "x_step")


def _strings(v):
    if isinstance(v, dict):
        for k, x in v.items():
            if k not in LAYOUT_KEYS:
                yield from _strings(x)
    elif isinstance(v, list):
        for x in v:
            yield from _strings(x)
    elif isinstance(v, (int, float)) and not isinstance(v, bool):
        yield str(v)
    elif isinstance(v, str):
        yield v


def validate_figures(course: Course) -> list[str]:
    err = []
    try:
        prefetch([f["spec"] for f in specs(course).values()])
    except Exception as e:  # noqa: BLE001
        err.append(f"math-lab の描く関数で図を作れない（{type(e).__name__}: {e}）")
    for fid, f in specs(course).items():
        sp = f["spec"]
        if sp.get("type") not in TYPES:
            err.append(f"{f['where']}: 図の type {sp.get('type')} がない（{', '.join(TYPES)}）")
            continue
        if not f["caption"]:
            err.append(f"{f['where']}: 図の caption（説明文）がない")
        if fid in course.figures and not course.figures[fid].get("generated"):
            err.append(f"{f['where']}: 図ID {fid} が assets.yaml の図と重なる")
        # 数として比べる（本文の 2.700 と、YAML が数として読んだ 2.7 は同じ数。#47 の U23）
        src = set() if f["source"] is None else {float(y) for y in numbers(f["source"])}
        extra = set() if f["source"] is None else {x for s in _strings(sp) for x in numbers(s) if float(x) not in src} - {"0", "1"}
        if extra:
            err.append(f"{f['where']}: 図に、問題文・答えにない数 {sorted(extra, key=float)} がある")
        ov = sp.get("overlay")
        if isinstance(ov, dict) and set(ov) - {"family", "mu", "sigma", "n", "p", "lam", "N", "K", "kmax", "label"}:
            # YAML のフロー形式 {…} の値にカンマを入れると、名前が切れて知らない項目ができる（#47 の U19。label: 正規分布 N(50, 5²)）
            err.append(f"{f['where']}: overlay に知らない項目 {sorted(set(ov) - {'family', 'mu', 'sigma', 'n', 'p', 'lam', 'N', 'K', 'kmax', 'label'})}（値にカンマがあるなら引用符で囲む）")
        try:
            TYPES[sp["type"]](sp)
        except Exception as e:  # noqa: BLE001
            err.append(f"{f['where']}: 図を作れない（{type(e).__name__}: {e}）")
    return err


def register(course: Course) -> None:
    """作る図を course.figures に加える（本文の {{fig:…}} と公開で同じ扱いにする）。"""
    for fid, f in specs(course).items():
        course.figures.setdefault(fid, {"id": fid, "file": str((OUT / f"{fid}.svg").relative_to(ROOT)),
                                        "caption": f["caption"], "used_by": f["used_by"], "generated": True})


def build_figures(course: Course) -> list[str]:
    OUT.mkdir(parents=True, exist_ok=True)
    prefetch([f["spec"] for f in specs(course).values()])
    made = []
    for fid, f in specs(course).items():
        (OUT / f"{fid}.svg").write_text(TYPES[f["spec"]["type"]](f["spec"]), encoding="utf-8")
        made.append(fid)
    return made


if __name__ == "__main__":   # 試しに全部作る：python3 build/figures.py
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from model import load_course
    c = load_course()
    print("\n".join(validate_figures(c)) or "OK")
    print(build_figures(c))
