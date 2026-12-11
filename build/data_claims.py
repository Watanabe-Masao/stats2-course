"""このデータでたまたま成り立つ文を止める（Tally 設計レビューの段 3 の試し。渡辺さん 2026-12-11。型 C：条件の書き忘れ）。

datasets.yaml の assumptions は、書いた条件だけを守る。書き忘れた条件に頼る文は、データを替えても止まらない。ここでは、
assumptions を満たしたまま値を1つずつ替えた「替えたデータ」を作り、本文の数がどう動くかを見て、次の3つの形を止める。

1. つまり（概念の gist）にデータの数がある：つまりは場面の一般の言い方。1つのデータの数を一般の線にすると、
   ほかのデータでは成り立たない（V-01：「差が 0.4万円より小さいときは増減を言えない」）
2. 「一致しない・違う」と言う2つの数が、替えたデータで同じ表示になる：文が表示と食い違う（R7-G4-11：12→39 で 29.0 と 29.0）
3. 手で書いた数が、同じ段落の計算した数（同じ単位）と今は同じで、替えたデータでは違う：手で書いた数を守る条件がない
   （R7-04：「55万円の1日だけ」。条件が max≥55 だけなら、最大を 56 にしても通る）

見るのは、教科書の章の原稿（content/textbook/CH-*/）と概念の文（terms.yaml）。替えたデータは、値を1つだけ近くの数・
元の値の中の数・倍・半分に替えたもの（全部の組み合わせは見ない。見つけられるのは、1つの値で崩れる文だけ）。
止めたくない文は、shared.yaml の data_claims_ok に「場所: 理由」で書く（誤って止めた数として数える）。
"""
from __future__ import annotations

import re
import statistics
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
TOKEN = re.compile(r"\{\{(val|list|data):([^{}|]+?)(?:\|([^{}]+))?\}\}")
NEQ = re.compile(r"一致しない|違う|ずれる|異なる|食い違")
UNIT = r"(万円|千円|円|人|日|点|個|%|パック|本|件|回|kg|g|cm|分|秒)"
HAND = re.compile(r"(?<![\w.{|:])(\d+(?:\.\d+)?)" + UNIT)
SECTION_SCOPE = False   # 試し：節の全体で手で書いた数を見る（段落だけより拾う。誤って止める数も数える）
TERM_FIELDS = ("gist", "definition", "principle", "example", "counterexample")


def _names(s: str, ds: dict) -> set[str]:
    return {n for m in TOKEN.finditer(s) for n in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", m.group(2)) if n in ds}


def _env(data: dict) -> dict:
    from model import CHECK_ENV
    return {"__builtins__": {}, **CHECK_ENV, "mean": statistics.mean, "median": statistics.median,
            "mode": statistics.mode, "fmean": statistics.fmean, "set": set, **data}


def _render(m: re.Match, env: dict) -> str | None:
    from datasets import _fmt
    from model import _guard
    kind, arg, spec = m.group(1), m.group(2).strip(), (m.group(3) or "").strip() or None
    if kind != "val":
        return None
    try:
        return _fmt(eval(_guard(arg), env), spec)  # noqa: S307
    except Exception:  # noqa: BLE001（替えたデータで求められない式は、その替え方を見ない）
        return None


def _holds(name: str, data: dict, ds: dict) -> bool:
    from model import _guard
    env = _env(data)
    for a in ds[name].get("assumptions") or []:
        try:
            if not eval(_guard(a["expr"]), env):  # noqa: S307
                return False
        except Exception:  # noqa: BLE001
            return False
    return True


def variants(name: str, ds: dict, base: dict) -> list[tuple[str, dict]]:
    """データ name の値を1つだけ替え、assumptions を満たすものを（説明, データ全体）で返す"""
    v = base[name]
    out = []
    if isinstance(v, list):
        ints = all(float(x).is_integer() for x in v)
        cands = set()
        for x in v:
            for d in (1, 2, 5, 10):
                cands |= {x + d, x - d}
            cands |= {x * 2, x / 2}
        cands |= set(v)
        cands = {round(c) if ints else round(c, 6) for c in cands}
        for i, x in enumerate(v):
            for c in sorted(cands):
                if c == x or (ints and c < 0 <= min(v)):
                    continue
                w = list(v)
                w[i] = c
                d = {**base, name: w}
                if _holds(name, d, ds):
                    out.append((f"{name}[{i}] {x}→{c}", d))
    else:
        for c in {v + 1, v - 1, v + 5, v * 2}:
            d = {**base, name: c}
            if _holds(name, d, ds):
                out.append((f"{name} {v}→{c}", d))
    return out


def _sentences(par: str) -> list[str]:
    """文に分ける（。と改行で。表の行・式の行も1つの文）"""
    return [s for s in re.split(r"(?<=。)|\n", par) if s.strip()]


def _texts() -> list[tuple[str, str, str]]:
    """（場所, 欄, 文）。教科書の章の原稿は節ごと（段落をまたいで比べる文がある）、概念は欄ごと"""
    out = []
    for f in sorted((ROOT / "content" / "textbook").glob("CH-*/*.md")):
        out.append((f"{f.parent.name} {f.stem}", "本文", f.read_text(encoding="utf-8")))
    with open(ROOT / "content" / "terms.yaml", encoding="utf-8") as fh:
        for t in yaml.safe_load(fh) or []:
            for k in TERM_FIELDS:
                if isinstance(t.get(k), str):
                    out.append((t["id"], k, t[k]))
    return out


def errors(shared: dict | None = None, texts: list | None = None, ds: dict | None = None) -> list[str]:
    """texts・ds を渡すと、それで確かめる（試験で、直す前の文・条件を入れ直すため）"""
    from datasets import data_env, datasets
    ds = ds or datasets()
    base = {**data_env(), **{k: (v["value"] if "value" in v else list(v["values"])) for k, v in ds.items()}}
    ok = {str(k) for k in ((shared or {}).get("data_claims_ok") or {})}
    env0 = _env(base)
    err = []
    cache: dict[str, list] = {}   # データごとの替えたデータ（1回の確かめの中で作り直さない）
    for where, field, text in (texts if texts is not None else _texts()):
        names = _names(text, ds)
        if not names:
            continue
        key = f"{where} {field}"
        if any(key.startswith(o) for o in ok):
            continue
        # 1. つまりにデータの数
        if field == "gist":
            err.append(f"{key}：つまりにデータの数がある（{'・'.join(sorted(names))}）。つまりは一般の言い方にし、データの数は例・本文に置く（V-01 の型）")
            continue
        for n in names - cache.keys():
            cache[n] = [(desc, _env(d)) for desc, d in variants(n, ds, base)]
        vs = [x for n in sorted(names) for x in cache[n]]
        # 2. 「一致しない・違う」と言う2つの数が、替えたデータで同じ表示になる
        sents = _sentences(text)
        for j, s in enumerate(sents):
            for k in NEQ.finditer(s):
                # 数どうしを比べる言い方だけ：直前の計算した数から8字以内、問い・仮定・可能性（なら・か・ことがある）でない
                if re.match(r"(なら|か[。、？]|ことがある|のは)", s[k.end():k.end() + 5]):
                    continue
                win = (sents[j - 1] if j else "") + s[:k.start()]
                ms = [m for m in TOKEN.finditer(win) if m.group(1) == "val"]
                if len(ms) < 2 or len(re.sub(r"\*", "", win[ms[-1].end():])) > 8:
                    continue
                last, others = ms[-1], ms[:-1]
                o_last = _render(last, env0)
                pair = [m for m in others if (m.group(3) or "") == (last.group(3) or "") and _render(m, env0) != o_last]
                if not pair:
                    continue
                for desc, env in vs:
                    now = _render(last, env)
                    same = [m for m in pair if now is not None and _render(m, env) == now]
                    if same:
                        err.append(f"{key}：「{k.group(0)}」と言う2つの数が、{desc} で同じ表示（{now}）になる"
                                   f"（{same[0].group(0)} と {last.group(0)}）。桁を増やすか、違いを守る条件を assumptions に書く（R7-G4-11 の型）")
                        break
                else:
                    continue
                break
        # 3. 手で書いた数が、同じ段落の計算した数（同じ単位）と今は同じで、替えたデータでは違う
        for par in [text] if SECTION_SCOPE else re.split(r"\n\s*\n", text):
            plain = TOKEN.sub("", re.sub(r"\$[^$]*\$", "", par))
            hand = set(HAND.findall(plain))
            calc = [(m, re.match(UNIT, par[m.end():m.end() + 3])) for m in TOKEN.finditer(par) if m.group(1) == "val"]
            for m, u in [(m, u.group(1)) for m, u in calc if u]:
                o = _render(m, env0)
                if (o, u) not in hand:
                    continue
                for desc, env in vs:
                    now = _render(m, env)
                    if now is not None and now != o:
                        msg = (f"{key}：手で書いた「{o}{u}」は、同じ段落の計算した {m.group(0)} と今は同じだが、{desc} で {now}{u} になる"
                               f"（手で書いた数を守る条件が assumptions にない。R7-04 の型）")
                        if msg not in err:
                            err.append(msg)
                        break
    return err


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(ROOT / "build"))
    e = errors(yaml.safe_load(open(ROOT / "content" / "shared.yaml", encoding="utf-8")))
    print("\n".join(e) or "なし")
    print(f"{len(e)} 件")
