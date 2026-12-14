"""文の言う統計量と {{val:}} の式を、別の計算で照らす（issue 855。試験の照らし表の順3、外部の表の E5）。

{{val:式}} はデータとつながっていても、式そのものが文の言う統計量とは限らない（外部の X9：8.3 の「中央値は」の式を mean に替えても
「中央値は4千円」で通った。第6章の R6-R2-01 も同じ根）。ここでは「中央値は{{val:…}}」のように、統計量の語のすぐ後ろ（は・が）に
数が1つ入る所だけを見て、式が使うデータから、その語の統計量を statistics を使わずに計算し直し、値と照らす。

見る所（ほかは見ない）：
- 語：平均・中央値・最頻値・範囲・データの分散・データの標準偏差（n で割る方だけ）・不偏分散・標準偏差（n と n−1 のどちらかに合えばよい）
- 式が使うデータが1つだけ（替えた値など別のデータと組む式は、その統計量そのものではないので見ない）
- 式が f(並び) の形か、並びのデータを1つだけ使う形。式の全体の round(…, n) は同じ桁で丸めて照らす
- 数のすぐ後ろが ÷・×・−・＋・＝ など（「平均は 合計÷個数」の1段目）は見ない
語の形に合って照らさなかった所は、理由ごとに skipped（Counter）に数える。build がその数を1行で出す（黙って飛ばさない。
独立審査 2026-12-14・issue 868）。「四分位範囲は」は「範囲は」として読まない（前は式の形でたまたま見ていなかった）。
確かめられないこと：語と数の間に別の言葉がある文（「平均は1人あたり…」）、表の中の数、部分の並び（下半分など）の統計量
"""
from __future__ import annotations

import ast
import math
import re
from fractions import Fraction as F

# 合計・最大・最小と「いちばん多い〇は」（外の試験の点検 2026-12-13 の N03：第1章の「合計は{{val:sum(…)}}人」を max にしても通った。
# 「いちばん多い」「いちばん少ない」は、すぐ後ろの1字の名詞〔日・人・店・月・値・回〕まで読む）
PAT = re.compile(r"(データの分散|データの標準偏差|不偏分散|標準偏差|中央値|最頻値|平均|(?<!分位)範囲|合計|最大値|最小値|最大|最小|"
                 r"いちばん多い(?:日|人|店|月|値|回)?|いちばん少ない(?:日|人|店|月|値|回)?)(?:は|が)(?:\*\*)?\{\{val:([^{}|]+?)(?:\|[^{}]+)?\}\}")
# 値のすぐ後ろがこの字なら、途中の式の1段目として照らさない。「（」は入れない（「平均は5（人）」の単位の括弧で照らしを飛ばしていた。
# 独立審査その2の S1C-07・2026-12-14）
STEP = tuple("÷×−＋-+/＝=")


def _f(v) -> F:
    return F(str(v))


def _mean(x):
    return sum(_f(v) for v in x) / len(x)


def _median(x):
    s = sorted(_f(v) for v in x)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def _mode(x):
    c: dict = {}
    for v in x:
        c[v] = c.get(v, 0) + 1
    top = max(c.values())
    ks = [k for k, v in c.items() if v == top]
    return [_f(ks[0])] if len(ks) == 1 else []


def _ss(x):
    m = _mean(x)
    return sum((_f(v) - m) ** 2 for v in x)


def _skip(c, why: str) -> None:
    if c is not None:
        c[why] += 1


WORDS = {
    "平均": lambda x: [_mean(x)],
    "中央値": lambda x: [_median(x)],
    "最頻値": _mode,
    "範囲": lambda x: [_f(max(x)) - _f(min(x))],
    "合計": lambda x: [sum(_f(v) for v in x)],
    "最大": lambda x: [_f(max(x))],
    "最小": lambda x: [_f(min(x))],
    "データの分散": lambda x: [_ss(x) / len(x)],
    "不偏分散": lambda x: [_ss(x) / (len(x) - 1)] if len(x) > 1 else [],
    "データの標準偏差": lambda x: [math.sqrt(_ss(x) / len(x))],   # n で割る方だけ（第9章が分けたい区別。独立審査 2026-12-14 の E1・S1-07）
    "標準偏差": lambda x: [math.sqrt(_ss(x) / len(x))] + ([math.sqrt(_ss(x) / (len(x) - 1))] if len(x) > 1 else []),
}


def errors(raw: str, where: str, skipped=None) -> list[str]:
    import datasets
    from model import _guard
    ds = datasets.datasets()
    env = datasets._env()
    err = []
    for m in PAT.finditer(raw):
        word, expr = m.group(1), m.group(2).strip()
        said = word
        word = {"最大値": "最大", "最小値": "最小"}.get(word, "最大" if word.startswith("いちばん多い") else "最小" if word.startswith("いちばん少ない") else word)
        if raw[m.end():m.end() + 4].lstrip("*").startswith(STEP):
            _skip(skipped, "途中の式の1段目（すぐ後ろが÷・＝など）")
            continue
        r = datasets._outer_round(expr)
        inner, nd = (r[0], r[1]) if r else (expr, None)
        if word in ("合計", "最大", "最小") and not re.fullmatch(r"[a-z_.]+\(\s*[a-z][a-z0-9_]*\s*\)", inner):
            # 合計・最大・最小は、1つのデータの関数（sum(x)・max(x) など）のときだけ照らす。仮の場面の計算
            # （「全員が最小なら、合計は min(x) * len(x)」）はデータの合計ではない
            _skip(skipped, "合計・最大・最小が1つのデータの関数でない（仮の場面の計算など）")
            continue
        try:
            tree = ast.parse(inner, mode="eval").body
        except SyntaxError:
            _skip(skipped, "式が読めない")
            continue
        if (isinstance(tree, ast.BinOp) and isinstance(tree.op, (ast.Mult, ast.Div))
                and isinstance(tree.right, ast.Constant) and tree.right.value != 1):
            # 単位を替えたデータの統計量（「円で表すと、データの分散は … * 1000000」）。替えたあとのデータは原本にないので照らせない。
            # 前は後ろの「（円²）」の「（」で途中の式として飛ばしていた（S1C-07 で「（」を外した）。数は silent_counts に出す
            _skip(skipped, "単位を替えた値（式の最後が定数の×・÷）")
            continue
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id in ds}
        if len(names) != 1:
            _skip(skipped, "式のデータが1つでない")
            continue
        if isinstance(tree, ast.Call) and len(tree.args) == 1:
            arg = ast.unparse(tree.args[0])
        elif "values" in ds[next(iter(names))] and "[" not in inner:
            arg = next(iter(names))
        else:
            _skip(skipped, "式が並びの統計量の形でない（部分の並び・添字）")
            continue
        try:
            xs, val = eval(_guard(arg), env), eval(_guard(expr), env)  # noqa: S307（原本は自分たちで管理）
        except Exception:  # noqa: BLE001
            _skip(skipped, "計算できない")
            continue
        if not isinstance(xs, (list, tuple)) or not xs or isinstance(val, bool):
            _skip(skipped, "式の引数が並びでない")
            continue
        _skip(skipped, "照らした")
        want = WORDS[word](list(xs))
        if want and not any(abs((round(float(c), nd) if nd is not None else float(c)) - float(val)) < 1e-9 for c in want):
            line = raw[:m.start()].count("\n") + 1
            err.append(f"{where}:{line}：「{said}は」の数 {datasets._fmt0(val, None)} が、式のデータ（{arg}）の{word}"
                       f"（{'・'.join(f'{float(c):g}' for c in want)}）と違う（式が別の統計量を指している。{{{{val:{expr}}}}}）")
    return err
