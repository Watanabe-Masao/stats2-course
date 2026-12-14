"""例題のデータを1か所に置き、本文・図・ラボ・作業台から参照する（#717 の第8章の見本。#714。渡辺さん 2026-12-05：
「条件の数は設定から、結果の数は計算から」）。

原本の書き方
- データ：content/datasets.yaml に `id: {name, unit, values}`。id は名前（英字・数字・_）
- 本文・yaml の文：`{{data:buy10}}` → 「1, 1, 2, …」（値を「, 」で並べる）。`{{data:buy10|json}}` → [1,1,2,…]（ラボの JS）
- 計算した数：`{{val:式}}`、計算した数の並び：`{{list:式}}`（sorted(buy10)[:5] など。`|sp` で空白でつなぐ）。式は検算の式と同じ関数（mean・median・mode・sum・len など）とデータの id（buy10 はその値の並び）。
  `{{val:式|.1f}}` のように書式も付けられる。書式がなければ、整数はそのまま、小数は余分な 0 を付けずに書く
- yaml の値：`{dataset: buy10}` → その値の並び（図の spec の data・作業台の values など）。`distinct: true` で重なりを除いて小さい順。
  値が `{{val:式}}` だけの文字列は数になる（ラボの expect など）
- 1つの数の条件は `id: {name, value}`（例：最大の値を替える先）
- `assumptions`：文章が成り立つ条件（expr・why・used_in）。数は値から替わっても文の言い方は替わらないので、データを替えて条件が崩れたら build が止める
- 書式なしの {{val:}} は小数第3位までで割り切れる数だけ（割り切れない数は |.1f などで丸めを決める）

読み込みのとき（model.load_yaml と単元の本文を読むとき）に展開するので、ほかの build（Notion・知識ネットワーク・ラボ・
検算・lint）は展開した文だけを見る。データを1か所直すと、本文・図・ラボの数がいっしょに変わる。
"""
from __future__ import annotations

import ast
import json
import re
import statistics
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PATH = ROOT / "content" / "datasets.yaml"
TOKEN = re.compile(r"\{\{(data|val|list|say):([^{}|]+?)(?:\|([^{}]+))?\}\}")


@lru_cache(maxsize=1)
def datasets() -> dict[str, dict]:
    if not PATH.exists():
        return {}
    with open(PATH, encoding="utf-8") as f:
        d = yaml.safe_load(f) or {}
    for k, v in d.items():
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", k):
            raise ValueError(f"datasets.yaml：id {k} は英字・数字・_ だけ（式の中で名前として使う）")
        if "value" in v:   # 1つの数の条件（例：最大の値を替える先）
            if not isinstance(v["value"], (int, float)) or isinstance(v["value"], bool):
                raise ValueError(f"datasets.yaml：{k} の value は数")
            continue
        if not isinstance(v.get("values"), list) or not v["values"]:
            raise ValueError(f"datasets.yaml：{k} に values（数の並び）か value（1つの数）がない")
    return d


from rounding import exact  # noqa: E402  割り切れるかの判定の正本（issue 868）

def _fmt(v, spec: str | None) -> str:
    """数を文に書く形。負の数の印は本文と同じ「−」（U+2212）"""
    return _fmt0(v, spec).replace("-", "−")


def _fmt0(v, spec: str | None) -> str:
    if spec:
        m = re.fullmatch(r"\.(\d)f", spec)
        if m and not isinstance(v, bool):
            # 表示の丸め：小数第 n 位への四捨五入（半分は切り上げ）。format() は2進の小数の都合で 3.755 を 3.75 にし、学校の四捨五入（3.76）と
            # 食い違う（第7章の自己レビュー 2026-12-08）。計算は元の精度のまま行い、ここは表示だけを決める。
            # 許す誤差：小数第12位より細かい差（3.7549999999999994 のような計算の誤差）だけを消してから丸める。2.3449999996 のような
            # 本当の差は残す（第7章の外部レビュー R7-G4-19。前は小数第9位で消していて、2.35 と出た）
            # 適用範囲：教材の数の大きさ（およそ 1e-6 〜 1e6）で使う。任意の精度の十進数に厳密な四捨五入を保証する方式ではないので、
            # とても小さな確率や細かい桁を扱う章で再評価する（外部レビュー R7-G5-03）
            from decimal import ROUND_HALF_UP, Decimal
            return str(Decimal(repr(round(float(v), 12))).quantize(Decimal(1).scaleb(-int(m.group(1))), rounding=ROUND_HALF_UP))
        return format(float(v), spec)
    if isinstance(v, bool):
        raise ValueError(f"{{{{val:…}}}} の値が真偽 {v}（数を返す式にする）")
    f = float(v)
    if f.is_integer():
        return str(int(f))
    if not exact(f, 3):   # 割り切れない数を書式なしで書くと、表示と計算がずれる（R-03。#719）
        raise ValueError(f"{{{{val:…}}}} の値 {f} は小数第3位で割り切れない。書式（|.1f など）を付けて丸めを決める")
    return f"{round(f, 3):.15g}"   # 小数第3位まで、桁数で丸めない（1234.567 を 1234.57 にしない。V05-12）


def assumption_errors() -> list[str]:
    """データに書いた「文章が成り立つ条件」（assumptions）が、今の値で成り立つか（R-03。#719）。
    数は値から自動で替わるが、文の言い方（「偶数個なので真ん中2つの平均」「最頻値は1つ」）は替わらない。
    データを替えて条件が崩れたら止め、その条件に頼る文を書き直させる"""
    from model import _guard
    env = _env()
    err = []
    for k, v in datasets().items():
        for a in v.get("assumptions") or []:
            try:
                ok = bool(eval(_guard(a["expr"]), env))  # noqa: S307
            except Exception as ex:  # noqa: BLE001
                ok, a = False, {**a, "why": f"{a.get('why', '')}（式のエラー {ex}）"}
            if not ok:
                err.append(f"datasets.yaml {k}：文章が成り立つ条件が崩れた → {a['expr']}。{a.get('why', '')}"
                           f"（この条件に頼る文：{', '.join(a.get('used_in') or ['書いていない'])}）")
    return err


def data_env() -> dict:
    """データの id → 値（検算の式からも使う）"""
    return {k: v["value"] if "value" in v else list(v["values"]) for k, v in datasets().items()}


def _env() -> dict:
    from model import CHECK_ENV   # 検算の式と同じ関数で計算する（別の計算の道具を増やさない）
    env = {"__builtins__": {}, **CHECK_ENV, "mean": statistics.mean, "median": statistics.median,
           "mode": statistics.mode, "fmean": statistics.fmean, "set": set}
    env.update(data_env())
    return env


def expand_text(s: str, where: str = "") -> str:
    if "{{data:" not in s and "{{val:" not in s and "{{list:" not in s and "{{say:" not in s:
        return s
    ds = datasets()

    def one(m):
        kind, arg, spec = m.group(1), m.group(2).strip(), (m.group(3) or "").strip() or None
        if kind == "data":
            if arg not in ds:
                raise ValueError(f"{where}：データ {arg} が content/datasets.yaml にない")
            if "value" in ds[arg]:
                return _fmt(ds[arg]["value"], spec)
            vals = ds[arg]["values"]
            if spec == "json":
                return json.dumps(vals, separators=(",", ":"))
            if spec:
                raise ValueError(f"{where}：{{{{data:{arg}|{spec}}}}} の書式は json だけ")
            return ", ".join(_fmt(x, None) for x in vals)
        from model import _guard
        if kind == "say":   # 文と、それが成り立つ式を一緒に書く（issue 846 の A2）。画面には文だけが出る。式が偽なら止める
            if not spec:
                raise ValueError(f"{where}：{{{{say:{arg}}}}} に文がない（{{{{say:式|文}}}} の形）")
            try:
                ok = eval(_guard(arg), _env())  # noqa: S307
            except Exception as ex:  # noqa: BLE001
                raise ValueError(f"{where}：{{{{say:…|{spec}}}}} の式を計算できない（{ex}）→ {arg}") from None
            if ok is not True:
                raise ValueError(f"{where}：「{spec}」を支える式が成り立たない → {arg}（今のデータでは {ok}）")
            say_errors(arg, spec, where)
            return spec
        try:
            v = eval(_guard(arg), _env())  # noqa: S307
        except ValueError:
            raise
        except Exception as ex:  # noqa: BLE001（0で割るなど。跡でなく場所と式を言う。R9C-07）
            raise ValueError(f"{where}：{{{{{kind}:{arg}}}}} を計算できない（{type(ex).__name__}：{ex}）") from None
        if kind == "list":   # 数の並びを「, 」でつないで書く（下半分の値など）。|sp は空白でつなぐ（幹葉図の葉。第7章 7.6）、|c は空白なしの「,」（Excel の配列。issue 760）
            if spec == "sp":
                return " ".join(_fmt(x, None) for x in v)
            if spec == "c":   # 空白なしの「,」でつなぐ（Excel の配列 {1,2,3} に入れる。issue 760）
                return ",".join(_fmt(x, None) for x in v)
            return ", ".join(_fmt(x, spec) for x in v)
        _round_guard(v, spec, m, where)
        return _fmt(v, spec)  # noqa: S307（原本は自分たちで管理。_guard が _ で始まる名前を止める）

    return TOKEN.sub(one, s)


# {{say:式|文}} の文と式を照らす（独立審査 2026-12-14 の S1-01。issue 868）。
# 1. 文の数が式に出る。単位で読み方を決める：「8割」は 0.8、「20%」は 0.2（Fraction(20, 100) の値でよい）、単位のない数はその数か Fraction の分母・分子（前は単位を見ず、
#    どの数も n・n/10・n/100 のどれかに合えばよく、「8割」→「8%」や、式の「×2」に「20%」が合った）
# 2. 不等号に写せる言葉（渡辺さん 2026-12-14：超える・以上・未満・以下。満たない・下回る・上回る・より大きい・より小さいも）が数のすぐ後ろにあれば、その数を片側に持つ比べが、
#    同じ向きで式にある（「8割を超える」→ … > 0.8）。数のない言葉（「半分以下」）は、その向きの比べが式のどこかにある
# 3. 計算のない、数どうしだけの比べ（0.8 == 0.8）は止める（式が文を支えていない）
# 確かめられないこと：写せない強さの言葉（だけ・ほとんど・ずっと。レビューの目に残す）、「届かない」「方が大きい」などの言い方、
# 漢数字、式が文の言うデータを使っているか（別のデータの式）
_SAY_NUM = re.compile(r"(\d+(?:\.\d+)?)\s?(割|%|％|パーセント)?")
_SAY_DIR = {"を超える": ">", "を超え": ">", "以上": ">=", "未満": "<", "以下": "<=", "に満たない": "<", "を下回る": "<", "を上回る": ">",
            "より大きい": ">", "より小さい": "<"}
_SAY_WORD = re.compile(r"(?:(\d+(?:\.\d+)?)\s?(割|%|％|パーセント)?\s?)?(を超え(?:る)?|以上|未満|以下|に満たない|を下回る|を上回る|より大きい|より小さい)")
# 向きの言葉のすぐ後ろの否定（「8割を超えない」「以上ではない」）。式の向きと文の向きが逆になるので止める（独立審査その2 の S1C-01）。
# 否定の文は、否定しない向きの言葉で書く（「8割以下」）
_SAY_NEG = ("ない", "なかっ", "ず", "ことはな", "ことがな", "ではな", "でな", "とはいえな", "とは言えな")
# 文より強い式は通す（「8割以上」の文に > の式。ちょうど 8割の場合を式が外しているだけで、文は成り立つ）
_WEAKER = {">=": {">=", ">"}, "<=": {"<=", "<"}, ">": {">"}, "<": {"<"}}
_MIRROR = {">": "<", ">=": "<=", "<": ">", "<=": ">="}
_OPS = {ast.Gt: ">", ast.GtE: ">=", ast.Lt: "<", ast.LtE: "<="}


def _say_values(x: str, unit: str | None) -> tuple[float, ...]:
    v = float(x)
    return (v / 10,) if unit == "割" else (v / 100,) if unit in ("%", "％", "パーセント") else (v,)


def _bare(node) -> set[float]:
    """式の中の、Fraction の外に書いた数（「20 * Fraction('1.05') == 21」の 20）"""
    inside = {id(a) for n in ast.walk(node) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "Fraction"
              for a in n.args}
    out = {float(n.value) for n in ast.walk(node) if isinstance(n, ast.Constant) and isinstance(n.value, (int, float))
           and not isinstance(n.value, bool) and id(n) not in inside}
    for n in ast.walk(node):   # Fraction('3.4') は1つの数（「100 − 96.6 ＝ 3.4」のポイントの計算）
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "Fraction" and len(n.args) == 1
                and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str)):
            try:
                out.add(float(n.args[0].value))
            except ValueError:
                pass
    return out


def _consts(node, whole: bool = False) -> set[float]:
    """式の中の数。whole：Fraction(a, b) を1つの値 a/b としてだけ読む（割・% の数を照らすとき。分母と分子を別の数として読むと、
    「9%未満」が Fraction(9, 1) の 9 に乗った。S1C-01）。whole でないときは a・b・a/b のどれでもよい（「34÷20」の文）"""
    out = set()
    skip = set()
    for n in ast.walk(node):
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "Fraction" and len(n.args) == 2
                and all(isinstance(a, ast.Constant) and isinstance(a.value, int) for a in n.args)):
            out.add(n.args[0].value / n.args[1].value)
            if whole:
                skip.update(id(a) for a in n.args)
    for n in ast.walk(node):
        if id(n) in skip:
            continue
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            out.add(float(n.value))
        elif isinstance(n, ast.Constant) and isinstance(n.value, str):
            try:
                out.add(float(n.value))
            except ValueError:
                pass
    return out


def say_errors(arg: str, spec: str, where: str) -> None:
    """{{say:式|文}} の文と式の照らし（上の 1〜3）。誤りなら ValueError"""
    tree = ast.parse(arg, mode="eval")
    lits, wholes, bare = _consts(tree), _consts(tree, whole=True), _bare(tree)
    for m in _SAY_NUM.finditer(re.sub(r"(?<=\d),(?=\d{3})", "", spec)):
        # 割・% の数は、0.1 倍・0.01 倍の値か、その数そのもの（Fraction の分母・分子は数えない）。単位のない数は、分母・分子も数える
        # 割・% の数は、0.1 倍・0.01 倍の値か、Fraction の外に書いたその数そのもの（「20 * 1.05 == 21」のポイントの計算）
        if m.group(2):
            pool = {abs(w) for w in wholes}
            cand = _say_values(m.group(1), m.group(2)) + ((float(m.group(1)),) if float(m.group(1)) in {abs(b) for b in bare} else ())
        else:
            pool, cand = lits, _say_values(m.group(1), m.group(2))
        if not any(abs(c - w) < 1e-9 for w in pool | ({float(m.group(1))} if m.group(2) else set()) for c in cand):
            raise ValueError(f"{where}：「{spec}」の数 {m.group(0).strip()} が式に出ない（文の数を替えたら式も替える。"
                             f"割は 0.1 倍、% は 0.01 倍で読む）→ {arg}")
    pairs = []   # 式の比べ：（左の数の集まり, 向き, 右の数の集まり）。数えるのは、式の全体か、いちばん外の and でつないだ項の比べだけ
    # （or の中や、別の計算の中の比べは、式の真偽を決めないので、文の向きを支えない。「… > 0.8 or … <= 0.8」が通った。S1C-01）

    def top(n):
        if isinstance(n, ast.BoolOp) and isinstance(n.op, ast.And):
            for v in n.values:
                yield from top(v)
        else:
            yield n
    for n in top(tree.body):
        if isinstance(n, ast.Compare):
            sides = [n.left] + list(n.comparators)
            for op, l, r in zip(n.ops, sides, sides[1:]):
                if type(op) in _OPS:
                    pairs.append((_consts(l), _OPS[type(op)], _consts(r), l, r))
    def live(n):   # 比べの相手の側が、データか計算を含む（「0.8 > 0 * 1」のように、数どうしの比べは文の向きを支えない）
        return any(isinstance(x, (ast.Name, ast.Call, ast.Subscript)) for x in ast.walk(n))
    for m in _SAY_WORD.finditer(spec):
        want = _SAY_DIR[re.sub(r"^を超え$", "を超える", m.group(3))]
        if spec[m.end():].startswith(_SAY_NEG):
            raise ValueError(f"{where}：「{spec}」の「{m.group(0)}」のすぐ後ろが否定で、文の向きが式と逆になる。否定しない向きの言葉で書く"
                             f"（「を超えない」→「以下」、「以上ではない」→「未満」）→ {arg}")
        ok_ops = _WEAKER[want]
        if m.group(1):
            vs = _say_values(m.group(1), m.group(2))
            hit = lambda side: any(abs(c - w) < 1e-9 for c in vs for w in side)  # noqa: E731
            ok = any((hit(rc) and not hit(lc) and live(ln) and op in ok_ops) or (hit(lc) and not hit(rc) and live(rn) and _MIRROR[op] in ok_ops)
                     for lc, op, rc, ln, rn in pairs)
            if not ok:
                raise ValueError(f"{where}：「{spec}」の「{m.group(0)}」の向き（{want} {m.group(1)}{m.group(2) or ''}）の比べが式にない → {arg}")
        elif not any(op in ok_ops and live(ln) for _, op, _, ln, _ in pairs):
            # 数のない言葉（「半分以下」）は、文の言う量を式の左に書く（逆向きの比べも通すと「半分以上」に替えても通った。S1C-01）
            raise ValueError(f"{where}：「{spec}」の「{m.group(3)}」の向きの比べ（文の言う量を左に、{want}）が式にない → {arg}")
    if not any(isinstance(n, (ast.BinOp, ast.Call, ast.Name, ast.UnaryOp)) for n in ast.walk(tree)):
        raise ValueError(f"{where}：「{spec}」の式は計算のない数どうしの比べで、文を支えていない → {arg}")


def _outer_round(expr: str) -> tuple[str, int] | None:
    """式の全体が round(中, n) なら (中, n)。round の括弧が式の全体を囲むときだけ（round(a) + b は違う）"""
    e = expr.strip()
    if not e.startswith("round(") or not e.endswith(")"):
        return None
    depth = 0
    for i, ch in enumerate(e[5:], 5):
        depth += ch == "("
        depth -= ch == ")"
        if depth == 0 and i != len(e) - 1:
            return None
    inner = e[6:-1]
    depth, cut = 0, None
    for i, ch in enumerate(inner):   # 最後の外側の「,」で桁と分ける
        depth += ch in "([{"
        depth -= ch in ")]}"
        if ch == "," and depth == 0:
            cut = i
    if cut is None:
        return inner, 0
    nd = inner[cut + 1:].strip()
    return (inner[:cut], int(nd)) if nd.isdigit() else None


def _round_guard(v, spec, m, where: str) -> None:
    """丸めて値が変わるのに、すぐ前が「＝」の文を止める（第7章の G4 の R7-G4-01。2026-12-08）：0.333… を「＝0.33」と書くと等しくない。「≒」にする。
    （丸め方そのものは _fmt0 が四捨五入に決める）。見るのは「＝」のすぐ後ろに、書式つきの {{val}} か、式の全体が round(…, n) の {{val}} がある形だけで、手で書いた数や、
    間に別の字がある形は見ない（外部レビュー R7-G4-20。数式の正しさ全体を保証するものではない）"""
    before = m.string[max(0, m.start() - 4):m.start()].replace("*", "").replace(" ", "")
    if isinstance(v, bool) or not before.endswith(("＝", "=")):
        return
    r = _outer_round(m.group(2))   # 式の中で round(…, n) と丸めた数（R9A の照らし直し：書式の形だけを見ていて、こちらは通った。issue 853）
    if r is not None:
        from model import _guard
        whole = eval(_guard(r[0]), _env())  # noqa: S307
        if not isinstance(whole, bool) and not exact(whole, r[1]):
            raise ValueError(f"{where}：round で丸めた値 {_fmt0(v, None)}（正確には {float(whole):.6g}）を「＝」で結んでいる。「≒」にする")
        return
    mm = re.fullmatch(r"\.(\d)f", spec or "")
    if not mm:
        return
    n, f = int(mm.group(1)), float(v)
    if not exact(f, n) and abs(f - float(_fmt0(f, spec))) > 1e-9:
        raise ValueError(f"{where}：丸めた値 {_fmt0(f, spec)}（正確には {f:.6g}）を「＝」で結んでいる。「≒」にする")


def _calc(expr: str, where: str):
    """部品の式を計算する。計算の誤り（0で割るなど）は場所と式を言う ValueError にする（跡を出さない。R9C-07）"""
    from model import _guard
    try:
        return eval(_guard(expr), _env())  # noqa: S307
    except ValueError:
        raise
    except Exception as ex:  # noqa: BLE001
        raise ValueError(f"{where}：{{{{val:{expr}}}}} を計算できない（{type(ex).__name__}：{ex}）") from None


def resolve(obj, where: str = ""):
    """yaml を読んだあとの値の中の {dataset: id} と {{data:}}・{{val:}} を展開する"""
    if isinstance(obj, dict):
        if "dataset" in obj and set(obj) <= {"dataset", "distinct"}:
            ds = datasets()
            if obj["dataset"] not in ds:
                raise ValueError(f"{where}：データ {obj['dataset']} が content/datasets.yaml にない")
            d = ds[obj["dataset"]]
            if "value" in d:
                return d["value"]
            return sorted(set(d["values"])) if obj.get("distinct") else list(d["values"])
        return {k: resolve(v, where) for k, v in obj.items()}
    if isinstance(obj, list):
        return [resolve(v, where) for v in obj]
    if isinstance(obj, str):
        m = TOKEN.fullmatch(obj.strip())
        if m and m.group(1) == "val" and not m.group(3):   # 値そのものが {{val:式}} なら数のまま（ラボの expect など）
            # 文に書く形（「−」・丸め）を通さず、式の値をそのまま使う（レビュー v0.5 の V05-12：負の数で止まり、丸めが入った）
            from model import _guard
            v = _calc(m.group(2).strip(), where)
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                raise ValueError(f"{where}：{obj.strip()} は数を返す式にする")
            v = float(v)
            return int(v) if v.is_integer() else v
        if m and m.group(1) == "list" and not m.group(3):   # 値そのものが {{list:式}} なら数の並びのまま（図のデータ：値を1つ変えたデータなど。第7章 G2）
            from model import _guard
            vs = list(_calc(m.group(2).strip(), where))
            if any(isinstance(x, bool) or not isinstance(x, (int, float)) for x in vs):
                raise ValueError(f"{where}：{obj.strip()} は数の並びを返す式にする")
            return [int(x) if float(x).is_integer() else float(x) for x in vs]
        return expand_text(obj, where)
    return obj
