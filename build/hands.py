"""体験ノート（content/hands.yaml）を読み、教科書の部品（kn-book の hands）にする。issue 1085。

確かめること（errors）：必須の項目がある・「つまり」の枠の親の概念が用語にある・章の本文がちょうど1回ずつ指す・同じ節の「つまり」の枠がちょうど1つ、この体験ノートを受ける。
場面の数の名前（when・rec・read）と、手順が最後まで進めるかは、画面の部品の側の試験で確かめる（場面の計算が画面にあるため）。
"""
from __future__ import annotations

import re
from functools import lru_cache

from model import ROOT, load_yaml

PATH = ROOT / "content" / "hands.yaml"
NEED = ("aha", "title", "form", "scene", "set", "task", "steps", "read", "gist", "check")
GUESS = ("ask", "options", "correct", "answer")  # 予想（任意。4つ一緒に置く）
FORMS = ("予想して確かめる", "動かして気づく", "並べて比べる", "作って理解する", "判断して使う")
REF = re.compile(r"\{\{hands:([^}]+)\}\}")


@lru_cache(maxsize=1)
def hands() -> dict[str, dict]:
    return load_yaml(PATH) or {}


def _expand(x, where: str):
    from datasets import _calc, expand_text
    if isinstance(x, dict):
        return {k: _expand(v, where) for k, v in x.items()}
    if isinstance(x, list):
        return [_expand(v, where) for v in x]
    if isinstance(x, str):
        if x.startswith("="):
            v = _calc(x[1:], where)
            return list(v) if isinstance(v, (list, tuple)) else v
        return expand_text(x, where)
    return x


def block(hid: str) -> dict:
    """教科書の部品（kn-book 改訂11）。親の概念と「つまり」の題は、教科書の「つまり」の枠から book.export が付ける。aha・correct は作る側のメモなので出さない（画面の原則 14）"""
    h = hands().get(hid)
    if h is None:
        raise ValueError(f"体験ノート {hid} が content/hands.yaml にない")
    steps = [{**s, "when": [list(w) for w in s["when"]]} for s in h["steps"]]
    out = _expand({k: h[k] for k in NEED + GUESS if k in h and k not in ("aha", "correct", "steps")}, hid)
    if h.get("wait"):
        out["wait"] = True
    # when の「=」は比べ方で、式の印ではない。比べる相手（3つ目）だけを展開する
    out["steps"] = [{"do": _expand(s["do"], hid), "when": [[k, op, _expand(v, hid)] for k, op, v in s["when"]], "rec": s["rec"], **({"decide": s["decide"]} if s.get("decide") else {})} for s in steps]
    return {"t": "hands", "id": hid, **out}


def errors(terms: dict, bodies: list[tuple[str, str]]) -> list[str]:
    """bodies：（場所, 節の原稿）"""
    err = []
    at: dict[str, list[str]] = {}
    box: dict[str, list[str]] = {}
    from model import parse_blocks, walk
    for where, src in bodies:
        for b in walk(parse_blocks(src)[0]):
            if b.kind == "line" and b.text.startswith("つまり、"):
                err.append(f"{where}：「つまり、」で始まる段落は、::: gist 題 {{TERM-…}} の枠に書く")
            if b.name == "gist":
                if b.concept and b.concept not in terms:
                    err.append(f"{where}：つまり「{b.title}」の親の概念 {b.concept} が用語にない")
                if b.hands:
                    box.setdefault(b.hands, []).append(where)
                    if b.hands not in hands():
                        err.append(f"{where}：つまり「{b.title}」の {b.hands} が content/hands.yaml にない")
        for hid in REF.findall(src):
            at.setdefault(hid, []).append(where)
            if hid not in hands():
                err.append(f"{where}：体験ノート {hid} が content/hands.yaml にない")
    for hid, h in hands().items():
        lack = [k for k in NEED if not h.get(k)]
        if lack:
            err.append(f"体験ノート {hid}：{'・'.join(lack)} がない")
            continue
        extra = sorted(set(h) - set(NEED) - set(GUESS) - {"wait", "checks"})
        if extra:
            err.append(f"体験ノート {hid}：知らない項目 {'・'.join(extra)}")
        if h["form"] not in FORMS:
            err.append(f"体験ノート {hid}：form の「{h['form']}」は {'・'.join(FORMS)} のどれでもない")
        guess = [k for k in GUESS if k in h]
        if guess and len(guess) < len(GUESS) or h["form"] == FORMS[0] and not guess:
            err.append(f"体験ノート {hid}：予想は {'・'.join(GUESS)} の4つを一緒に置く（「{FORMS[0]}」では必ず）")
        elif guess and h["correct"] not in h["options"]:
            err.append(f"体験ノート {hid}：correct の「{h['correct']}」が options にない（正解の選び肢がない問いになる）")
        if set(h["check"]) != {"ask", "answer"}:
            err.append(f"体験ノート {hid}：check は ask と answer の2つ")
        if re.search(r"[0-9]", str(h["check"])) and not h.get("checks"):
            err.append(f"体験ノート {hid}：check に数があるのに checks（検算の式）がない")
        from datasets import _calc
        for c in h.get("checks") or []:
            try:
                ok = _calc(str(c), f"体験ノート {hid} の checks")
            except Exception as ex:  # 式の書き間違いも、止めて場所を言う
                ok, c = False, f"{c}（{ex}）"
            if not ok:
                err.append(f"体験ノート {hid}：検算が合わない → {c}")
        n = len(at.get(hid, []))
        if n != 1:
            err.append(f"体験ノート {hid}：教科書の節からちょうど1回指す（今は{n}回{'：' + '・'.join(at[hid]) if n else ''}）")
        if box.get(hid, []) != at.get(hid, []):
            err.append(f"体験ノート {hid}：同じ節に、これを受ける「つまり」の枠（::: gist 題 {{TERM-… {hid}}}）がちょうど1つ要る（今は{len(box.get(hid, []))}つ）")
    return err
