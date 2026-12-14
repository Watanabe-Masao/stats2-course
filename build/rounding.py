"""割り切れるかの判定の正本（独立審査 2026-12-14 の R9C-03・issue 868。渡辺さん「割り切れるかの判定を1か所にする」）。

前は3か所に別々にあった：表示の _fmt0（小数第3位で割り切れるか。1e-9 の許し）、data_claims の _exact（同じ許し）、
データの条件の式（round(x, k) != x と x == round(x) を浮動小数のまま比べる。許しなし）。最後の形は、
√7.84 が 2.8000000000000003 になるような計算の誤差で「割り切れない」と判定し、1, 2, 5, 5, 9 が条件を通って
「√7.84≒2.8」と書き出された（R9C-03）。

ここの exact を、表示・知らせ・条件の式・検算の式（model.CHECK_ENV）が同じものとして呼ぶ。条件の式で
round(x, k) を x と比べる形は model._guard が止める（exact(x, k) を使わせる）。
"""
from fractions import Fraction

# 許す誤差：桁を上げた値で 1e-9。教材の数の大きさ（およそ 1e-6〜1e6）での浮動小数の計算の誤差を消し、
# 本当の差（小数第10位より大きい差）は残す。_fmt0 の丸め（小数第12位より細かい差を消す）とは役が違う：
# あちらは丸める前に誤差を消す、こちらは「丸めても値が変わらないか」を決める
TOL = 1e-9


def exact(v, k: int = 0) -> bool:
    """v が小数第 k 位までで割り切れる（10**-k の整数倍）か。k=0 は整数か。Fraction は厳密に判定する"""
    if isinstance(v, bool):
        raise ValueError(f"exact の値が真偽 {v}（数を渡す）")
    if isinstance(v, (int, Fraction)):
        x = Fraction(v) * 10 ** k
        return x.denominator == 1
    x = float(v) * 10 ** k
    return abs(x - round(x)) < TOL


def tie(v, k: int) -> bool:
    """v が小数第 k 位への丸めの境目ちょうど（…5）か"""
    x = float(v) * 10 ** k
    return abs(abs(x - int(x)) - 0.5) < TOL
