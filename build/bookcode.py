"""教科書のコピーして動く式・コード（issue 760。渡辺さん 2026-12-09「コピペで動く数式やコードが参考にあれば助かる」）。

原稿の書き方（章の .md の中。折りたたみの中にも置ける）：

    ```python
    import numpy as np
    buy = [{{list:buy10}}]
    print(np.percentile(buy, 75))
    => {{val:statistics.quantiles(buy10, n=4, method='inclusive')[2]}}
    ```

- 種類は excel・r・python。`=> ` で始まる行は結果（照らすためだけに書く。書き出しには出さない。どの塊も同じ値になるのが前提なので、
  本文で「どれでも○○になることを確かめよう」と1回言う。渡辺さん 2026-12-09）。結果の行は上から順に、
  Python なら print の行、Excel なら式の行、R なら値を返す行（代入でない行）に対応する
- 結果の行は本文と同じ {{val:…}} で書く（本文の数と同じ計算から入れる）。build が式・コードを動かして結果と照らす：
  Python は実際に走らせる（python3 -I、時間の上限つき）。Excel と R はこの環境で動かせないので、関数ごとの実装（下の表。
  教材の datasets の計算とは別に、定義から書いた）で式を評価する。表にない関数は止める（確かめられない式を載せない）
  読む書き方は、配列 {数,…}・c(…)・名前・表の関数・四則と累乗（^）・ROUND／round だけ（式の木で評価する。2026-12-09、
  範囲の MAX−MIN と R の「偏差の2乗の平均」を書くために広げた）。添字・print・名前の . などは止める。1行は1つの値を返す
  そのうえで、式の形が SHAPES（8節で使う形）にあるものだけを通す（外部レビュー 2026-12-09。Python の構文として読めれば
  Excel・R で動かない書き方も通るおそれがあった）
- 照らし方：道具が画面に出す文字と、結果の文字が同じか。Python は印字した文字、R は有効数字7桁、Excel は有効数字15桁
  （_shown）。丸めて見せたいときは、式・コードの中で ROUND・round を書く（丸めを明示する。照らす側で勝手に丸めない）
- 分位・四分位の番号が範囲の外なら止める（Excel・R でエラーになる式を載せない）
"""
from __future__ import annotations

import ast
import math
import re
import subprocess
import sys
import tempfile

LANGS = ("excel", "r", "python")


def split(lang: str, lines: list[str]) -> dict:
    """塊の行 → 書き出しの部品（code・out）"""
    code = [x for x in lines if not x.startswith("=> ")]
    out = [x[3:] for x in lines if x.startswith("=> ")]
    item = {"t": "code", "lang": lang, "code": "\n".join(code).strip("\n")}
    if out:
        item["out"] = "\n".join(out)
    return item


# ---- 関数の表（Excel・R）。定義から書く（教材の datasets の計算と同じ誤りを共有しない） ----
def _q7(xs: list[float], p: float) -> float:
    """1＋p(n−1) 番目を補間（Excel の .INC、R の type 7、numpy の linear）。p が 0〜1 の外は止める（Excel は #NUM!、R はエラー。
    2026-12-09 の外部レビュー：PERCENTILE.INC({1,2,3},1.1) を最大値 3 として通していた）"""
    if not 0 <= p <= 1:
        raise ValueError(f"分位 {p} が 0〜1 の外（Excel は #NUM!）")
    s = sorted(xs)
    h = 1 + p * (len(s) - 1)
    lo = math.floor(h)
    if lo >= len(s):
        return s[-1]
    return s[lo - 1] + (h - lo) * (s[lo] - s[lo - 1])


def _q6(xs: list[float], p: float) -> float:
    """p(n＋1) 番目を補間（Excel の .EXC、R の type 6）。範囲の外は止める"""
    if not 0 < p < 1:
        raise ValueError(f"分位 {p} が 0〜1 の外（両端を含まない。Excel は #NUM!）")
    s = sorted(xs)
    h = p * (len(s) + 1)
    if h < 1 or h > len(s):
        raise ValueError("位置が 1〜n の外（Excel は #NUM!）")
    lo = math.floor(h)
    if lo >= len(s):
        return s[-1]
    return s[lo - 1] + (h - lo) * (s[lo] - s[lo - 1])


def _mean(xs):
    return sum(xs) / len(xs)


def _ss(xs):
    m = _mean(xs)
    return sum((x - m) ** 2 for x in xs)


def _zsum(xs, k: int, ddof: int) -> float:
    """標準化した値の k 乗の和。ddof＝0 は n で割る標準偏差、1 は n−1（第10章 10.4・10.5）。標準偏差0は Excel では #DIV/0!"""
    n = len(xs)
    if n - ddof <= 0 or _ss(xs) == 0:
        _no("標準偏差が0か、値が足りない（Excel では #DIV/0!）")
    m, s = _mean(xs), math.sqrt(_ss(xs) / (n - ddof))
    return sum(((x - m) / s) ** k for x in xs)


def _skew_s(xs):
    """Excel の SKEW：n/((n−1)(n−2))×Σ((x−x̄)/s)³（s は n−1 で割る。3個未満は #DIV/0!）。式は Microsoft の SKEW 関数の説明の図。
    scipy.stats.skew(bias=False) と pandas の skew と同じ値になる（第10章 G2 で数で照らした）"""
    n = len(xs)
    if n < 3:
        _no("SKEW は3個以上（Excel では #DIV/0!）")
    return n / ((n - 1) * (n - 2)) * _zsum(xs, 3, 1)


def _kurt_s(xs):
    """Excel の KURT：n(n＋1)/((n−1)(n−2)(n−3))×Σ((x−x̄)/s)⁴ − 3(n−1)²/((n−2)(n−3))。3を引き、補正した値（4個未満は #DIV/0!）。
    scipy.stats.kurtosis(bias=False) と pandas の kurt と同じ値になる（第10章 G2 で数で照らした）"""
    n = len(xs)
    if n < 4:
        _no("KURT は4個以上（Excel では #DIV/0!）")
    return n * (n + 1) / ((n - 1) * (n - 2) * (n - 3)) * _zsum(xs, 4, 1) - 3 * (n - 1) ** 2 / ((n - 2) * (n - 3))


def _cross(xs, ys) -> float:
    """偏差の積の和（第12章 12.2。同じ番目どうしが1組。個数が違えば Excel の CORREL は #N/A、R の cov・cor はエラー）"""
    if len(xs) != len(ys) or not xs:
        _no("2つの並びの個数が違う")
    mx, my = _mean(xs), _mean(ys)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys))


def _corr(xs, ys) -> float:
    """相関係数（片方の値が全部同じなら Excel は #DIV/0!、R は NA）"""
    if _ss(xs) == 0 or _ss(ys) == 0:
        _no("片方の値が全部同じ（Excel では #DIV/0!）")
    return _cross(xs, ys) / math.sqrt(_ss(xs) * _ss(ys))


def _slope(xs, ys) -> float:
    """最小二乗の直線の傾き（x の値が全部同じなら Excel は #DIV/0!）"""
    if _ss(xs) == 0:
        _no("x の値が全部同じ（Excel では #DIV/0!）")
    return _cross(xs, ys) / _ss(xs)


def _mode1(xs):
    """最頻値（1つに決まらなければ止める。Excel の MODE.SNGL は最初に出た値を返すが、本文はその場合を例にしない）"""
    cnt = {x: xs.count(x) for x in xs}
    top = max(cnt.values())
    ms = [x for x in cnt if cnt[x] == top]
    if len(ms) != 1 or top == 1:
        raise ValueError("最頻値が1つに決まらない")
    return ms[0]


def _count(n: float, r: float, same: bool) -> float:
    """n 個から r 個（same＝順番を区別しない）。1段ずつ掛け、区別しないなら 1〜r で割る（教材の math.perm・math.comb とは別に、数え方から書く）"""
    if n != int(n) or r != int(r) or not 0 <= r <= n:
        raise ValueError(f"場合の数の n＝{n:g}・r＝{r:g} は 0≦r≦n の整数（Excel は #NUM!）")
    out = 1
    for k in range(int(r)):
        out = out * (int(n) - k)
        if same:
            out //= k + 1
    return float(out)


def _dist(at, k: float, cum: float) -> float:
    """確率分布の関数（第19章）。at(j)＝ちょうど j になる確率。cum が TRUE なら 0〜k の和、FALSE ならちょうど k"""
    if k != int(k) or k < 0:
        raise ValueError(f"回数 {k:g} は0以上の整数（Excel は #NUM!）")
    return sum(at(j) for j in range(int(k) + 1)) if cum else at(int(k))


def _p01(p: float) -> float:
    return p if 0 <= p <= 1 else _no("確率が 0〜1 の外（Excel は #NUM!、R は NaN）")


def _binom(k, n, p, cum=0.0):
    """n 回のうち k 回（第19章 19.2）。並びの数×並び1つの確率"""
    return _dist(lambda j: _count(n, j, True) * _p01(p) ** j * (1 - p) ** (n - j), k, cum)


def _hyper(k, hit, miss, n, cum=0.0):
    """当たり hit 個・外れ miss 個から、戻さずに n 個取ったときの当たりが k 個（第19章 19.5）"""
    ways = lambda a, b: _count(a, b, True) if 0 <= b <= a else 0.0   # noqa: E731
    return _dist(lambda j: ways(hit, j) * ways(miss, n - j) / _count(hit + miss, n, True), k, cum)


def _pois(k, lam, cum=0.0):
    """平均 lam 件のときの k 件（第19章 19.6）。1つ前の確率×lam÷j で進める"""
    def at(j):
        v = math.exp(-lam)
        for i in range(1, j + 1):
            v *= lam / i
        return v
    return _dist(at, k, cum) if lam > 0 else _no("平均は0より大きい数")


def _nbinom(f, r, p, cum=0.0):
    """r 回目の成功までの、外れが f 回（第19章 19.7。Excel・R とも、成功した回は数えない）"""
    return _dist(lambda j: _count(j + r - 1, j, True) * _p01(p) ** r * (1 - p) ** j, f, cum)


def _quart(k: float, lo: int, hi: int) -> float:
    """QUARTILE の k（整数 lo〜hi だけを認める。Excel は小数を切り捨てるが、本文はその書き方をしない）"""
    if k != int(k) or not lo <= k <= hi:
        raise ValueError(f"四分位の番号 {k:g} は {lo}〜{hi} の整数（Excel は #NUM!）")
    return k / 4


def _geomean(xs):
    """幾何平均（正の値だけ。Excel は 0 以下があれば #NUM!）"""
    if any(x <= 0 for x in xs):
        raise ValueError("幾何平均に 0 以下の値（Excel は #NUM!）")
    return math.prod(xs) ** (1 / len(xs))


def _median(xs):
    s, n = sorted(xs), len(xs)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


class _Tab(dict):
    """R の table（値 → 回数。値の小さい順）。最頻値を書くためだけに読む（issue 760。R には最頻値の関数がない）"""


def _table(xs) -> "_Tab":
    v = _vec(xs)
    return _Tab((k, float(v.count(k))) for k in sorted(set(v)))


def _rname(k: float) -> str:
    return f"{k:.15g}"


def _vec(v) -> list[float]:
    """関数に渡すのは値の並び（1つの数も並びとして受ける。table は回数の並び）"""
    if isinstance(v, _Tab):
        return list(v.values())
    return list(v) if isinstance(v, list) else [v]


EXCEL = {
    "AVERAGE": lambda xs: _mean(_vec(xs)),
    "MEDIAN": lambda xs: _median(_vec(xs)),
    "MODE.SNGL": lambda xs: _mode1(_vec(xs)),
    "QUARTILE.INC": lambda xs, k: _q7(_vec(xs), _quart(k, 0, 4)),
    "QUARTILE.EXC": lambda xs, k: _q6(_vec(xs), _quart(k, 1, 3)),
    "PERCENTILE.INC": lambda xs, p: _q7(_vec(xs), p),
    "PERCENTILE.EXC": lambda xs, p: _q6(_vec(xs), p),
    "VAR.S": lambda xs: _ss(_vec(xs)) / (len(_vec(xs)) - 1),
    "VAR.P": lambda xs: _ss(_vec(xs)) / len(_vec(xs)),
    "STDEV.S": lambda xs: math.sqrt(_ss(_vec(xs)) / (len(_vec(xs)) - 1)),
    "STDEV.P": lambda xs: math.sqrt(_ss(_vec(xs)) / len(_vec(xs))),
    "MAX": lambda xs: max(_vec(xs)),
    "MIN": lambda xs: min(_vec(xs)),
    "SUM": lambda xs: sum(_vec(xs)),
    "COUNT": lambda xs: len(_vec(xs)),
    "GEOMEAN": lambda xs: _geomean(_vec(xs)),
    "SQRT": lambda x: _sqrt(x),
    "ABS": lambda x: abs(x),
    # STANDARDIZE(x, 平均, 標準偏差)＝(x−平均)÷標準偏差。標準偏差が0以下なら Excel は #NUM!（Microsoft の STANDARDIZE 関数の説明）。
    # 標準偏差は引数で受け取るので、n で割るか n−1 で割るかは渡した側で決まる（第10章 10.1）
    # 歪度・尖度（第10章 10.4・10.5）。SKEW.P は n で割る標準偏差の z の3乗の平均（この本の歪度）。Excel に3を引かない尖度の関数はない
    "SKEW.P": lambda xs: _zsum(_vec(xs), 3, 0) / len(_vec(xs)) if len(_vec(xs)) >= 3 else _no("SKEW.P は3個以上（Excel では #DIV/0!）"),
    "SKEW": lambda xs: _skew_s(_vec(xs)),
    "KURT": lambda xs: _kurt_s(_vec(xs)),
    "STANDARDIZE": lambda x, m, s: (x - m) / s if s > 0 else _no("STANDARDIZE の標準偏差が0以下（Excel では #NUM!）"),
    # 2つの並びの関数（第12章 12.2・12.3）。COVARIANCE.P は n で割る（この本のデータの共分散）
    "COVARIANCE.P": lambda xs, ys: _cross(_vec(xs), _vec(ys)) / len(_vec(xs)),
    "CORREL": lambda xs, ys: _corr(_vec(xs), _vec(ys)),
    # 回帰直線（第13章）。並びは y が先・x が後（逆に書くと別の直線になる）
    "SLOPE": lambda ys, xs: _slope(_vec(xs), _vec(ys)),
    "RSQ": lambda ys, xs: _corr(_vec(xs), _vec(ys)) ** 2,
    # 場合の数（第15章 15.4）。0≦r≦n の整数だけを認める（Excel は r＞n や負の数で #NUM!。小数は切り捨てるが、本文はその書き方をしない）
    "FACT": lambda n: _count(n, n, False),   # 階乗（第15章 15.4）
    "PERMUT": lambda n, r: _count(n, r, False),
    "COMBIN": lambda n, r: _count(n, r, True),
    # 確率分布（第19章）。引数の順は Microsoft の各関数の説明のとおり。最後の TRUE は「k 以下」、FALSE は「ちょうど k」
    "BINOM.DIST": _binom,
    "HYPGEOM.DIST": lambda k, n, hit, total, cum: _hyper(k, hit, total - hit, n, cum),
    "POISSON.DIST": _pois,
    "NEGBINOM.DIST": _nbinom,
    "ROUND": lambda x, d: _excel_round(x, int(d)),   # 丸めは式の中で明示する（照らす側で勝手に丸めない）
}
R = {
    "c": lambda *xs: [v for x in xs for v in _vec(x)],
    "mean": lambda xs: _mean(_vec(xs)),
    "median": lambda xs: _median(_vec(xs)),
    "quantile": lambda xs, p: _q7(_vec(xs), p),
    "var": lambda xs: _ss(_vec(xs)) / (len(_vec(xs)) - 1),
    "sd": lambda xs: math.sqrt(_ss(_vec(xs)) / (len(_vec(xs)) - 1)),
    "max": lambda xs: max(_vec(xs)),
    "min": lambda xs: min(_vec(xs)),
    "sum": lambda xs: sum(_vec(xs)),
    "length": lambda xs: len(_vec(xs)),
    "prod": lambda xs: math.prod(_vec(xs)),
    "IQR": lambda xs: _q7(_vec(xs), 0.75) - _q7(_vec(xs), 0.25),
    "range": lambda xs: [min(_vec(xs)), max(_vec(xs))],
    "diff": lambda xs: [b - a for a, b in zip(_vec(xs), _vec(xs)[1:])],
    "cor": lambda xs, ys: _corr(_vec(xs), _vec(ys)),
    "cov": lambda xs, ys: _cross(_vec(xs), _vec(ys)) / (len(_vec(xs)) - 1) if len(_vec(xs)) > 1 else _no("cov は組が1つだと NA"),   # n−1 で割る
    "choose": lambda n, r: _count(n, r, True),   # 場合の数（第15章 15.4）
    "factorial": lambda n: _count(n, n, False),
    "dbinom": _binom,   # 確率分布（第19章）。実際の R（webR）でも照らす
    "dhyper": _hyper,
    "dpois": _pois,
    "ppois": lambda k, lam: _pois(k, lam, 1.0),
    "dgeom": lambda f, p: _nbinom(f, 1, p),
    "sqrt": lambda x: [_sqrt(v) for v in x] if isinstance(x, list) else _sqrt(x),
    "abs": lambda x: [abs(v) for v in x] if isinstance(x, list) else abs(x),
    "round": lambda x, d: round(x, int(d)),   # R の round は偶数への丸め（IEC 60559）。Python の round と同じ
    "table": _table,
    "which": lambda tb: _Tab((k, 1.0) for k, b in tb.items() if b) if isinstance(tb, _Tab) else _no("which は table の比べた結果だけ"),
    "names": lambda tb: [_rname(k) for k in tb] if isinstance(tb, _Tab) else _no("names は table だけ"),
}
_R_RESERVED = {"if", "else", "repeat", "while", "function", "for", "next", "break", "TRUE", "FALSE", "NULL", "Inf", "NaN", "NA", "in"}


def _no(msg: str):
    raise ValueError(f"確かめられない書き方：{msg}")


def _sqrt(x):
    if x < 0:
        raise ValueError("負の数の平方根")
    return math.sqrt(x)


def _arith(op, a, b):
    """四則と累乗。並びと数・同じ長さの並びどうしは要素ごと（R・Excel の配列と同じ）"""
    f = {ast.Add: lambda x, y: x + y, ast.Sub: lambda x, y: x - y, ast.Mult: lambda x, y: x * y,
         ast.Div: lambda x, y: x / y, ast.Pow: lambda x, y: x ** y}[type(op)]
    if isinstance(a, list) or isinstance(b, list):
        A, B = _vec(a), _vec(b)
        if len(A) != len(B) and 1 not in (len(A), len(B)):
            raise ValueError("長さの違う並びどうしの計算（R は繰り返して合わせるが、教材では書かない）")
        n = max(len(A), len(B))
        return [f(A[k % len(A)], B[k % len(B)]) for k in range(n)]
    return f(a, b)


def _eval(node, fns: dict, env: dict, what: str):
    """式の木を、表の関数と名前だけで評価する（ほかの書き方は止める：確かめられない式を載せない）"""
    if isinstance(node, ast.Expression):
        return _eval(node.body, fns, env, what)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        v = _eval(node.operand, fns, env, what)
        return _arith(ast.Mult(), v, -1.0) if isinstance(node.op, ast.USub) else v
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow)):
        return _arith(node.op, _eval(node.left, fns, env, what), _eval(node.right, fns, env, what))
    if isinstance(node, ast.Compare) and len(node.ops) == 1 and isinstance(node.ops[0], ast.Eq):
        a, b = _eval(node.left, fns, env, what), _eval(node.comparators[0], fns, env, what)
        if isinstance(a, _Tab) and not isinstance(b, (list, _Tab)):   # table(x) == max(table(x))：回数がいちばん多い値
            return _Tab((k, c == b) for k, c in a.items())
        raise ValueError("確かめられない書き方：== は table と1つの数の比べだけ")
    if isinstance(node, ast.List):
        return [float(_eval(e, fns, env, what)) for e in node.elts]
    if isinstance(node, ast.Name):
        if node.id not in env:
            raise ValueError(f"定義していない名前：{node.id}")
        return env[node.id]
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
        name = node.func.id.replace("__", ".")
        fn = fns.get(name)
        if not fn:
            raise ValueError(f"確かめる表にない関数：{name}（build/bookcode.py の {what} に定義から足す）")
        return fn(*[_eval(a, fns, env, what) for a in node.args])
    raise ValueError(f"確かめられない書き方：{ast.unparse(node) if hasattr(ast, 'unparse') else type(node).__name__}")


def _scalar(v, line: str) -> float:
    if isinstance(v, _Tab):
        raise ValueError(f"1つの値を返さない行：{line}（table は値と回数の表が出る）")
    if isinstance(v, list):
        if len(v) != 1:
            raise ValueError(f"1つの値を返さない行：{line}（画面に複数の値が出る。差や平均などで1つにする）")
        return v[0]
    return v


# ---- 載せてよい書き方（式の形）。外部レビュー 2026-12-09：Python の構文として読めれば通していたので、Excel・R に貼ると
# 動かない書き方（Python だけの演算など）まで通るおそれがあった。全部の文法を作らず、8節で使う形だけを許し、ほかは止める。
# 形は、数を N、配列を A、名前を X、表の集計関数（1つの値を返す）を F に置き換えた文字。新しい形が要るときは、ここに足し、
# その形が実物の Excel・R で動くことを確かめる
_AGG_EXCEL = {k for k in ("AVERAGE", "MEDIAN", "MODE.SNGL", "QUARTILE.INC", "QUARTILE.EXC", "PERCENTILE.INC", "PERCENTILE.EXC",
                          "VAR.S", "VAR.P", "STDEV.S", "STDEV.P", "MAX", "MIN", "SUM", "COUNT", "GEOMEAN",
                          "SKEW.P", "SKEW", "KURT")}
_AGG_R = {"mean", "median", "quantile", "var", "sd", "max", "min", "sum", "length", "IQR"}
SHAPES = {
    "excel": {"F(A)", "F(A, N)", "ROUND(F(A), N)", "F(A) - F(A)",
              "COVARIANCE.P(A, A)", "ROUND(CORREL(A, A), N)",   # 第12章 12.2・12.3
              "ROUND(SLOPE(A, A), N)", "ROUND(RSQ(A, A), N)",   # 第13章 13.2・13.4
              "ROUND(F(A) - N, N)",
              "FACT(N)", "PERMUT(N, N)", "COMBIN(N, N)", "N ** N",   # 第15章 15.4
              "ROUND(N - (N - N) ** N, N)",   # 第16章 16.8（少なくとも1回）
              "ROUND(N * N / (N * N + (N - N) * N), N)",   # 第17章 17.2（ベイズの定理）
              "ROUND(BINOM.DIST(N, N, N, FALSE), N)", "ROUND(HYPGEOM.DIST(N, N, N, N, FALSE), N)",   # 第19章 19.2・19.5
              "ROUND(POISSON.DIST(N, N, FALSE), N)", "ROUND(N - POISSON.DIST(N, N, TRUE), N)", "ROUND(NEGBINOM.DIST(N, N, N, FALSE), N)",   # 第19章 19.6・19.7
              "ROUND(STANDARDIZE(N, F(A), F(A)), N)"},   # z得点（第10章 10.1）   # 平均成長率＝倍率の幾何平均−1（第6章 6.5。issue 780）
    "r": {"c(N*)", "F(X)", "F(X, N)", "round(F(X), N)", "F(X) - F(X)", "F((X - F(X)) ** N)",
          "round(sqrt(F((X - F(X)) ** N)), N)", "prod(X) ** (N / F(X))",
          "F((X - F(X)) * (X - F(X)))", "round(cor(X, X), N)",   # 第12章 12.2・12.3
          "round(cov(X, X) / F(X), N)", "round(cor(X, X) ** N, N)",   # 第13章 13.2・13.4
          "choose(N, N)", "choose(N, N) * factorial(N)", "factorial(N)", "N ** N",   # 第15章 15.4
          "round(N - (N - N) ** N, N)",   # 第16章 16.8（少なくとも1回）
          "round(N * N / (N * N + (N - N) * N), N)",   # 第17章 17.2（ベイズの定理）
          "round(dbinom(N, N, N), N)", "round(dhyper(N, N, N, N), N)", "round(dpois(N, N), N)", "round(N - ppois(N, N), N)", "round(dgeom(N, N), N)",   # 第19章
          "names(which(table(X) == F(table(X))))",
          "round(prod(X) ** (N / F(X)) - N, N)",
          "round((N - F(X)) / sqrt(F((X - F(X)) ** N)), N)",
          "round(F(((X - F(X)) / sqrt(F((X - F(X)) ** N))) ** N), N)"},   # 歪度・尖度＝z の3乗・4乗の平均（第10章 10.4・10.5）   # z得点（n で割るデータの標準偏差で割る。第10章 10.1）   # 平均成長率（第6章 6.5。issue 780）
}


def _shape(node, lang: str) -> str:
    agg = _AGG_EXCEL if lang == "excel" else _AGG_R

    class T(ast.NodeTransformer):
        def visit_Call(self, n):
            name = n.func.id.replace("__", ".") if isinstance(n.func, ast.Name) else "?"
            if lang == "r" and name == "c" and all(isinstance(a, (ast.Constant, ast.UnaryOp)) for a in n.args):
                return ast.Name(id="c(N*)", ctx=ast.Load())
            n.args = [self.visit(x) for x in n.args]   # 関数の名前は残す（表の集計関数だけ F にする）
            n.func = ast.Name(id="F" if name in agg else name, ctx=ast.Load())
            return n

        def visit_Constant(self, n):
            return ast.Name(id="N", ctx=ast.Load())

        def visit_UnaryOp(self, n):
            return ast.Name(id="N", ctx=ast.Load()) if isinstance(n.operand, ast.Constant) else self.generic_visit(n)

        def visit_List(self, n):
            return ast.Name(id="A", ctx=ast.Load())

        def visit_Name(self, n):
            return n if n.id in ("N", "A", "F") or lang == "excel" and n.id in ("TRUE", "FALSE") else ast.Name(id="X", ctx=ast.Load())

    tree = T().visit(ast.parse(ast.unparse(node), mode="eval"))
    return ast.unparse(tree)


def _check_shape(tree, lang: str, line: str) -> None:
    s = _shape(tree, lang)
    if s not in SHAPES[lang]:
        raise ValueError(f"載せてよい形でない：{line}（形 {s}。build/bookcode.py の SHAPES にある形だけ）")


def run_excel(code: str) -> list[float]:
    """式の行（=…）ごとの値。配列 {数,…}・表の関数・四則と累乗・ROUND だけを読む"""
    out = []
    for line in code.splitlines():
        s = line.strip()
        if not s:
            continue
        if not s.startswith("="):
            raise ValueError(f"= で始まらない式：{line}")
        if re.search(r"[\[\]]|\*\*|//", s):   # Python だけの書き方（[…]・**・//）は Excel では動かない
            raise ValueError(f"Excel で動かない書き方：{line}")
        py = re.sub(r"\b([A-Z]+)\.([A-Z]+)\(", r"\1__\2(", s[1:])   # VAR.P → VAR__P（Python の名前にする）
        py = py.replace("{", "[").replace("}", "]").replace("^", "**")
        try:
            tree = ast.parse(py, mode="eval")
        except SyntaxError:
            raise ValueError(f"読めない式：{line}") from None
        _check_shape(tree, "excel", line)
        out.append(_scalar(_eval(tree, EXCEL, {"TRUE": 1.0, "FALSE": 0.0}, "EXCEL"), line))
    return out


def run_r(code: str) -> list[float]:
    """代入（名前 <- 式）と、値を返す行（式）ごとの値。c(…)・表の関数・四則と累乗・round だけを読む"""
    env, out = {}, []
    for line in code.splitlines():
        s = line.split("#")[0].strip()
        if not s:
            continue
        m = re.fullmatch(r"(\S+)\s*<-\s*(.+)", s)
        if m and not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", m.group(1)):   # 名前は英字で始まる単純な名前だけ（外部レビュー：_x を通していた）
            raise ValueError(f"R の名前にできない：{m.group(1)}（英字で始まる単純な名前）")
        if m and m.group(1) in _R_RESERVED:
            raise ValueError(f"R の予約語は名前にできない：{m.group(1)}")
        expr = (m.group(2) if m else s).replace("^", "**")
        if re.search(r"[A-Za-z_][\w]*\.[A-Za-z]", expr):
            raise ValueError(f"確かめられない書き方：{line}（名前に . を使わない）")
        try:
            tree = ast.parse(expr, mode="eval")
        except SyntaxError:
            raise ValueError(f"読めない行：{line}") from None
        _check_shape(tree, "r", line)
        v = _eval(tree, R, env, "R")
        if m:
            env[m.group(1)] = v
        else:
            out.append(_scalar(v, line))
    return out


def run_python(code: str) -> list[str]:
    with tempfile.TemporaryDirectory() as d:
        r = subprocess.run([sys.executable, "-I", "-c", code], cwd=d, capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise ValueError(f"走らせると止まった：{(r.stderr.strip().splitlines() or ['?'])[-1]}")
    return r.stdout.strip("\n").splitlines()


def _exact(got: str, want: str) -> bool:
    """Python は印字した文字がそのまま読者に見えるので、文字で照らす（2026-12-09：np.percentile(buy, 90) が
    6.199999999999996 と出るのに、桁で丸めて照らしたので 6.2 として通した。渡辺さんがコピーして貼った版で見つかった）"""
    return got.strip() == want.strip()


def _excel_round(v: float, d: int) -> float:
    """Excel の ROUND（0.5 は 0 から遠い方へ）"""
    q = 10 ** d
    return math.copysign(math.floor(abs(v) * q + 0.5 + 1e-9) / q, v)


def _shown(v, lang: str) -> str:
    """その道具が画面に出す文字：R は有効数字7桁（print の初めの設定）、Excel は有効数字15桁（式の値。セルの幅で
    短く見えることはある）。2026-12-09 の外部レビュー：前は「結果の桁で丸めて」照らしたので、AVERAGE({2,2,3})＝2.333… を
    結果 2 として通した。丸めて見せたいなら、式・コードの中で ROUND・round を書く（丸めを明示する）"""
    if isinstance(v, str):
        return f'"{v}"' if lang == "r" else v.strip()   # R は文字を " で囲んで出す（names(…) の結果）
    s = f"{v:.{7 if lang == 'r' else 15}g}"
    return s


def _same(got, want: str, lang: str) -> bool:
    """道具が画面に出す文字と、結果の文字が同じか"""
    return _shown(got, lang) == want.strip()


def errors(item: dict, where: str) -> list[str]:
    """部品（code）を動かして、結果の行と照らす"""
    want = item.get("out", "").split("\n") if item.get("out") else []
    if not want:
        return [f"{where}：コードの塊に結果（=> の行）がない。動かした結果を {{{{val:…}}}} で書く"]
    try:
        got = {"excel": run_excel, "r": run_r, "python": run_python}[item["lang"]](item["code"])
    except subprocess.TimeoutExpired:
        return [f"{where}：{item['lang']} のコードが時間内に終わらない"]
    except Exception as e:   # noqa: BLE001（確かめられない理由をそのまま書く）
        return [f"{where}：{item['lang']} の式・コードを確かめられない：{e}"]
    if len(got) != len(want):
        return [f"{where}：{item['lang']} の結果の行の数が違う（動かすと {len(got)}・書いたのは {len(want)}）"]
    lang = item["lang"]
    return [f"{where}：{lang} の {i + 1} 行目の結果が違う（画面に出るのは {g if lang == 'python' else _shown(g, lang)}・書いたのは {w}）"
            for i, (g, w) in enumerate(zip(got, want)) if not (_exact(g, w) if lang == "python" else _same(g, w, lang))]


def strip_out(data: dict) -> None:
    """照らしたあと、書き出しから結果の行を外す（画面は塊ごとに結果を出さない）"""
    def walk(blocks):
        for b in blocks:
            if b.get("t") == "code":
                b.pop("out", None)
            elif b.get("t") == "box":
                walk(b.get("blocks") or [])
    for ch in data.get("chapters") or []:
        for s in ch.get("sections") or []:
            walk(s.get("blocks") or [])


def run_r_real(codes: list[str]) -> list:
    """実際の R（webR。build/webr_run.mjs）で動かし、代入でない式ごとに R が画面に出す値を返す（コードごとに並び、
    止まったら {"error": …}）。webR が入っていなければ止める（npm ci で入る。package.json の webr）"""
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    if not (root / "node_modules" / "webr").exists():
        raise RuntimeError("実際の R（webR）が入っていない。npm ci で入れる")
    r = subprocess.run(["node", str(root / "build" / "webr_run.mjs")], input=json.dumps(codes), capture_output=True,
                       text=True, timeout=300, cwd=root)
    if r.returncode:
        raise RuntimeError(f"webR が止まった：{(r.stderr.strip().splitlines() or ['?'])[-1]}")
    return json.loads(r.stdout)


def walk_errors(data: dict) -> list[str]:
    """書き出した教科書の全部のコードの塊。R は関数の表で評価したうえで、実際の R（webR）でも動かして照らす
    （2026-12-09、渡辺さんが webr.sh を示した。外部レビューは webR に貼って8節が一致することを確かめていた）"""
    err, rs = [], []

    def walk(blocks, where):
        for b in blocks:
            if b.get("t") == "code":
                err.extend(errors(b, where))
                if b.get("lang") == "r":
                    rs.append((b, where))
            elif b.get("t") == "box":
                walk(b.get("blocks") or [], f"{where}（{b.get('title', '')}）")

    for ch in data.get("chapters") or []:
        for s in ch.get("sections") or []:
            walk(s.get("blocks") or [], f"教科書 {ch['id']} {s.get('no', '')} {s['id']}")
    if rs:
        try:
            real = run_r_real([b["code"] for b, _ in rs])
        except Exception as e:   # noqa: BLE001
            return err + [f"実際の R で確かめられない：{e}"]
        for (b, where), got in zip(rs, real):
            want = b.get("out", "").split("\n") if b.get("out") else []
            if isinstance(got, dict):
                err.append(f"{where}：実際の R で止まった：{got.get('error')}")
            elif got != want:
                err.append(f"{where}：実際の R の画面の値が違う（R は {got}・書いたのは {want}）")
    return err
