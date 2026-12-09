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
- 照らし方：道具が画面に出す文字と、結果の文字が同じか。Python は印字した文字、R は有効数字7桁、Excel は有効数字15桁
  （_shown）。丸めて見せたいときは、式・コードの中で ROUND・round を書く（丸めを明示する。照らす側で勝手に丸めない）
- 分位・四分位の番号が範囲の外なら止める（Excel・R でエラーになる式を載せない）
"""
from __future__ import annotations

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


def _mode1(xs):
    """最頻値（1つに決まらなければ止める。Excel の MODE.SNGL は最初に出た値を返すが、本文はその場合を例にしない）"""
    cnt = {x: xs.count(x) for x in xs}
    top = max(cnt.values())
    ms = [x for x in cnt if cnt[x] == top]
    if len(ms) != 1 or top == 1:
        raise ValueError("最頻値が1つに決まらない")
    return ms[0]


def _quart(k: float, lo: int, hi: int) -> float:
    """QUARTILE の k（整数 lo〜hi だけを認める。Excel は小数を切り捨てるが、本文はその書き方をしない）"""
    if k != int(k) or not lo <= k <= hi:
        raise ValueError(f"四分位の番号 {k:g} は {lo}〜{hi} の整数（Excel は #NUM!）")
    return k / 4


def _median(xs):
    s, n = sorted(xs), len(xs)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


EXCEL = {
    "AVERAGE": lambda xs: _mean(xs),
    "MEDIAN": lambda xs: _median(xs),
    "MODE.SNGL": lambda xs: _mode1(xs),
    "QUARTILE.INC": lambda xs, k: _q7(xs, _quart(k, 0, 4)),
    "QUARTILE.EXC": lambda xs, k: _q6(xs, _quart(k, 1, 3)),
    "PERCENTILE.INC": lambda xs, p: _q7(xs, p),
    "PERCENTILE.EXC": lambda xs, p: _q6(xs, p),
    "VAR.S": lambda xs: _ss(xs) / (len(xs) - 1),
    "VAR.P": lambda xs: _ss(xs) / len(xs),
    "STDEV.S": lambda xs: math.sqrt(_ss(xs) / (len(xs) - 1)),
    "STDEV.P": lambda xs: math.sqrt(_ss(xs) / len(xs)),
    "MAX": lambda xs: max(xs),
    "MIN": lambda xs: min(xs),
    "SUM": lambda xs: sum(xs),
    "COUNT": lambda xs: len(xs),
}
R = {
    "mean": lambda xs: _mean(xs),
    "median": lambda xs: _median(xs),
    "quantile": lambda xs, p: _q7(xs, p),
    "var": lambda xs: _ss(xs) / (len(xs) - 1),
    "sd": lambda xs: math.sqrt(_ss(xs) / (len(xs) - 1)),
    "max": lambda xs: max(xs),
    "min": lambda xs: min(xs),
    "sum": lambda xs: sum(xs),
    "length": lambda xs: len(xs),
    "IQR": lambda xs: _q7(xs, 0.75) - _q7(xs, 0.25),
}
_R_RESERVED = {"if", "else", "repeat", "while", "function", "for", "next", "break", "TRUE", "FALSE", "NULL", "Inf", "NaN", "NA", "in"}
_NUMS = r"[-+]?\d+(?:\.\d+)?(?:\s*,\s*[-+]?\d+(?:\.\d+)?)*"


def _nums(s: str) -> list[float]:
    return [float(x) for x in s.split(",")]


def _args(s: str) -> list[float]:
    return [float(x) for x in s.split(",") if x.strip()] if s.strip() else []


def run_excel(code: str) -> list[float]:
    """式の行（=関数({数,…}[,数])）ごとの値"""
    out = []
    for line in code.splitlines():
        if not line.strip():
            continue
        s, digits = line.strip(), None
        r = re.fullmatch(r"=ROUND\((.+),\s*(\d+)\)", s)   # 丸めは式の中で明示する（=ROUND(関数(…),桁)）
        if r:
            s, digits = "=" + r.group(1), int(r.group(2))
        m = re.fullmatch(rf"=([A-Z.]+)\(\{{({_NUMS})\}}((?:\s*,\s*[-+]?\d+(?:\.\d+)?)*)\)", s)
        if not m:
            raise ValueError(f"確かめられる形でない式：{line}（=関数({{数,…}})・=関数({{数,…}},数)・=ROUND(それ,桁)）")
        fn = EXCEL.get(m.group(1))
        if not fn:
            raise ValueError(f"確かめる表にない関数：{m.group(1)}（build/bookcode.py の EXCEL に定義から足す）")
        v = fn(_nums(m.group(2)), *_args(m.group(3).lstrip(" ,")))
        out.append(_excel_round(v, digits) if digits is not None else v)
    return out


def run_r(code: str) -> list[float]:
    """代入（名前 <- c(数,…)）と、値を返す行（関数(名前[, 数])）ごとの値"""
    env, out = {}, []
    for line in code.splitlines():
        s = line.split("#")[0].strip()
        if not s:
            continue
        m = re.fullmatch(rf"([A-Za-z][A-Za-z0-9_]*)\s*<-\s*c\(({_NUMS})\)", s)   # 名前は英字で始まる単純な名前だけ（外部レビュー：_x を通していた）
        if m and m.group(1) in _R_RESERVED:
            raise ValueError(f"R の予約語は名前にできない：{m.group(1)}")
        if m:
            env[m.group(1)] = _nums(m.group(2))
            continue
        digits = None
        r = re.fullmatch(r"round\((.+),\s*(\d+)\)", s)   # 丸めはコードの中で明示する（round(関数(名前), 桁)）
        if r:
            s, digits = r.group(1), int(r.group(2))
        m = re.fullmatch(r"([A-Za-z][\w.]*)\(([A-Za-z_][\w.]*)((?:\s*,\s*[-+]?\d+(?:\.\d+)?)*)\)", s)
        if not m:
            raise ValueError(f"確かめられる形でない行：{line}（名前 <- c(数,…)・関数(名前[, 数])・round(それ, 桁)）")
        fn = R.get(m.group(1))
        if not fn:
            raise ValueError(f"確かめる表にない関数：{m.group(1)}（build/bookcode.py の R に定義から足す）")
        if m.group(2) not in env:
            raise ValueError(f"定義していない名前：{m.group(2)}")
        v = fn(env[m.group(2)], *_args(m.group(3).lstrip(" ,")))
        out.append(round(v, digits) if digits is not None else v)   # R の round は偶数への丸め（IEC 60559）。Python の round と同じ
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
        return v.strip()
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


def walk_errors(data: dict) -> list[str]:
    """書き出した教科書の全部のコードの塊"""
    err = []

    def walk(blocks, where):
        for b in blocks:
            if b.get("t") == "code":
                err.extend(errors(b, where))
            elif b.get("t") == "box":
                walk(b.get("blocks") or [], f"{where}（{b.get('title', '')}）")

    for ch in data.get("chapters") or []:
        for s in ch.get("sections") or []:
            walk(s.get("blocks") or [], f"教科書 {ch['id']} {s.get('no', '')} {s['id']}")
    return err
