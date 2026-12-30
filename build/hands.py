"""体験学習（content/hands.yaml）を読み、教科書の部品（kn-book の hands）にする。issue 1085。

確かめること（errors）：必須の項目がある・中心の概念が用語にある・章の本文がちょうど1回ずつ指す・文に展開の残りがない。
場面の数の名前（when・rec・read）と、手順が最後まで進めるかは、画面の部品の側の試験で確かめる（場面の計算が画面にあるため）。
"""
from __future__ import annotations

import re
from functools import lru_cache

from model import ROOT, load_yaml

PATH = ROOT / "content" / "hands.yaml"
NEED = ("aha", "title", "concept", "scene", "set", "task", "ask", "options", "steps", "read", "answer", "gist")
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
    """教科書の部品（kn-book 改訂11）。概念の教材名は書き出し（book.export）が付ける。aha は作る側のメモなので出さない（画面の原則 14）"""
    h = hands().get(hid)
    if h is None:
        raise ValueError(f"体験学習 {hid} が content/hands.yaml にない")
    steps = [{**s, "when": [list(w) for w in s["when"]]} for s in h["steps"]]
    out = _expand({k: h[k] for k in NEED if k not in ("aha", "steps", "concept")}, hid)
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
                err.append(f"{where}：体験学習 {hid} が content/hands.yaml にない")
    for hid, h in hands().items():
        lack = [k for k in NEED if not h.get(k)]
        if lack:
            err.append(f"体験学習 {hid}：{'・'.join(lack)} がない")
            continue
        extra = sorted(set(h) - set(NEED))
        if extra:
            err.append(f"体験学習 {hid}：知らない項目 {'・'.join(extra)}")
        if h["concept"] not in terms:
            err.append(f"体験学習 {hid}：concept の {h['concept']} が用語にない")
        n = len(at.get(hid, []))
        if n != 1:
            err.append(f"体験学習 {hid}：教科書の節からちょうど1回指す（今は{n}回{'：' + '・'.join(at[hid]) if n else ''}）")
    return err
