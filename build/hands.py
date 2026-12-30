"""体験ノート（content/hands.yaml）を読み、教科書の部品（kn-book の hands）にする。issue 1085。

確かめること（errors）：必須の項目がある・中心の概念が用語にある・章の本文がちょうど1回ずつ指す・文に展開の残りがない。
場面の数の名前（when・rec・read）と、手順が最後まで進めるかは、画面の部品の側の試験で確かめる（場面の計算が画面にあるため）。
"""
from __future__ import annotations

import re
from functools import lru_cache

from model import ROOT, load_yaml

PATH = ROOT / "content" / "hands.yaml"
NEED = ("aha", "title", "concept", "form", "scene", "set", "task", "steps", "read", "gist", "check")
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
    """教科書の部品（kn-book 改訂11）。概念の教材名は書き出し（book.export）が付ける。aha・correct は作る側のメモなので出さない（画面の原則 14）"""
    h = hands().get(hid)
    if h is None:
        raise ValueError(f"体験ノート {hid} が content/hands.yaml にない")
    steps = [{**s, "when": [list(w) for w in s["when"]]} for s in h["steps"]]
    out = _expand({k: h[k] for k in NEED + GUESS if k in h and k not in ("aha", "correct", "steps", "concept")}, hid)
    if h.get("wait"):
        out["wait"] = True
    # when の「=」は比べ方で、式の印ではないので、展開しない
    out["steps"] = [{"do": _expand(s["do"], hid), "when": s["when"], "rec": s["rec"]} for s in steps]
    return {"t": "hands", "id": hid, "concept": h["concept"], **out}


def errors(terms: dict, bodies: list[tuple[str, str]]) -> list[str]:
    """bodies：（場所, 節の原稿）"""
    err = []
    at: dict[str, list[str]] = {}
    for where, src in bodies:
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
        if h["concept"] not in terms:
            err.append(f"体験ノート {hid}：concept の {h['concept']} が用語にない")
        n = len(at.get(hid, []))
        if n != 1:
            err.append(f"体験ノート {hid}：教科書の節からちょうど1回指す（今は{n}回{'：' + '・'.join(at[hid]) if n else ''}）")
    return err
