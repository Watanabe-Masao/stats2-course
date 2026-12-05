"""教科書の入口（統計学テキスト。#717。渡辺さん 2026-12-05）の原本を確かめ、読む画面のデータを書き出す。

原本：content/textbook/index.yaml（章の並び）と CH-xx.yaml（章）。章の本文は単元の原稿の節をそのまま出す
（同じ説明を2か所に持たない。初学の説明の正本を章に一本化するのは、第8章の見本が通ってから）。

止めるもの（製本 ⑥ の 4）
- 章が教える概念（teaches）の、学ぶ順（learning_order）の前提知識が、前の章で教えておらず（by）、この章で補ってもいない（supplement）
- requires の by が前の章でない・その章の teaches にない。supplement の節がこの章にない
- 節の原稿・見出しがない、概念がない
後の章への予告や参照は止めない。章の並びを ⑥ と全く同じにする必要はない。

書き出し：out/site/book/<course>.json（型は knowledge-net の schema/kn-book-v1.json）。
本文は節ごとの部品（md・note・box・fig・lab・problem）の並び。md は画面が読む小さな markdown（段落・**太字**・箇条書き・表・$…$・$$…$$）。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from model import ROOT, TOKEN, Course, load_yaml, parse_blocks

BOOK = ROOT / "content" / "textbook"
OUT = ROOT / "out" / "site" / "book"


def load_book() -> dict | None:
    if not (BOOK / "index.yaml").exists():
        return None
    idx = load_yaml(BOOK / "index.yaml")
    chapters = []
    for c in idx.get("chapters") or []:
        ch = dict(c)
        if c.get("file"):
            ch.update(load_yaml(BOOK / c["file"]))
        chapters.append(ch)
    return {**idx, "chapters": chapters}


def _sections_of(src: str) -> list[tuple[str, str]]:
    """原稿を ### の見出しで分ける：[(見出し, 中身)]"""
    out, head, buf = [], None, []
    for line in src.splitlines():
        if line.startswith("### "):
            if head is not None:
                out.append((head, "\n".join(buf).strip("\n")))
            head, buf = line[4:].strip(), []
        elif head is not None:
            buf.append(line)
    if head is not None:
        out.append((head, "\n".join(buf).strip("\n")))
    return out


def _source(c: Course, sec: dict) -> tuple[str, str] | None:
    uid, _, sid = sec["from"].partition("/")
    body = (c.units.get(uid) or {}).get("bodies", {}).get(sid)
    if not body:
        return None
    hits = [(h, b) for h, b in _sections_of(body) if h.startswith(sec["heading"])]
    return hits[0] if len(hits) == 1 else None


def errors(c: Course, learning_order: list[dict]) -> list[str]:
    book = load_book()
    if not book:
        return []
    err = []
    ids = [ch["id"] for ch in book["chapters"]]
    if len(set(ids)) != len(ids):
        err.append("教科書：章の id が重なる")
    pos = {cid: i for i, cid in enumerate(ids)}
    prereq: dict[str, set[str]] = {}
    for e in learning_order:
        prereq.setdefault(e["to"].split(":")[-1], set()).add(e["from"].split(":")[-1])
    for ch in book["chapters"]:
        where = f"教科書 {ch['id']}"
        for t in ch.get("teaches") or []:
            if t not in c.terms:
                err.append(f"{where}：teaches の {t} が用語にない")
        if ch.get("status") == "planned":
            continue
        heads = []
        for sec in ch.get("sections") or []:
            src = _source(c, sec)
            if src is None:
                err.append(f"{where}：節 {sec.get('from')} の見出し「{sec.get('heading')}」が原稿に1つだけない")
            else:
                heads.append(sec["heading"])
        taught_before = {t for other in book["chapters"][:pos[ch["id"]]] for t in other.get("teaches") or []}
        covered = set()
        for r in ch.get("requires") or []:
            cid = r.get("concept")
            if cid not in c.terms:
                err.append(f"{where}：requires の {cid} が用語にない")
                continue
            if r.get("by"):
                b = r["by"]
                if b not in pos or pos[b] >= pos[ch["id"]]:
                    err.append(f"{where}：{cid} の by {b} が前の章でない（後の章への予告は requires に書かない）")
                elif cid not in (book["chapters"][pos[b]].get("teaches") or []):
                    err.append(f"{where}：{cid} の by {b} が、その章の teaches にない")
                else:
                    covered.add(cid)
            elif r.get("supplement"):
                if r["supplement"] not in heads:
                    err.append(f"{where}：{cid} を補う節「{r['supplement']}」がこの章にない")
                elif not r.get("why"):
                    err.append(f"{where}：{cid} を補う節に why（どう補うかの1文）がない")
                else:
                    covered.add(cid)
            else:
                err.append(f"{where}：{cid} に by（前の章）も supplement（この章で補う節）もない")
        teaches = set(ch.get("teaches") or [])
        for t in sorted(teaches):
            for p in sorted(prereq.get(t, set()) - teaches - taught_before - covered):
                err.append(f"{where}：{t} の前提知識 {p}（製本 ⑥ の学ぶ順）を、前の章で教えておらず、この章で補ってもいない"
                           f"（requires に by か supplement を書く。⑥ の 4）")
    return err


def _plain_inline(c: Course, text: str) -> str:
    def tok(m):
        kind, arg = m.group(1), m.group(2)
        if kind == "unit":
            u = c.units.get(arg) or {}
            return f"{arg}「{u['title']}」" if u.get("title") else arg
        if kind == "term":
            return (c.terms.get(arg) or {}).get("name", arg)
        if kind in ("power", "icon", "stage"):
            return ""
        if kind == "shared":
            return _plain_inline(c, c.shared[arg])
        if kind == "ref":
            return c.shared["refs"][arg]
        return m.group(0)
    return re.sub(r"[ 　]+$", "", TOKEN.sub(tok, text))


def _blocks(c: Course, t: dict, src: str) -> list[dict]:
    from labs import fig_url, fig_url_dark, lab_url
    base = t.get("site_base_url", "")
    blocks, _ = parse_blocks(src)
    out: list[dict] = []
    buf: list[str] = []

    def flush():
        md = "\n".join(buf).strip("\n")
        if md.strip():
            out.append({"t": "md", "md": md})
        buf.clear()

    for b in blocks:
        if b.kind == "container":
            flush()
            out.append({"t": "box", "kind": b.name, "title": _plain_inline(c, b.title),
                        "blocks": _blocks_inner(c, t, b.inner)})
        elif b.kind == "problem":
            flush()
            out.append({"t": "problem", "id": b.text})
        elif b.kind == "gray":
            flush()
            out.append({"t": "note", "md": _plain_inline(c, b.text)})
        else:
            m = TOKEN.fullmatch(b.text.strip())
            if m and m.group(1) == "fig":
                flush()
                fid, _, cap = m.group(2).partition("|")
                f = c.figures[fid]
                item = {"t": "fig", "id": fid, "src": fig_url(base, fid, c), "caption": _plain_inline(c, cap or f.get("caption", ""))}
                dark = fig_url_dark(base, fid, c)
                if dark:
                    item["dark"] = dark
                out.append(item)
            elif m and m.group(1) == "lab":
                flush()
                lid, _, pre = m.group(2).partition("@")
                p = ((c.labs[lid].get("presets") or {}).get(pre) or {}) if pre else {}
                item = {"t": "lab", "id": lid, "name": c.labs[lid].get("name", lid), "url": lab_url(base, c, m.group(2))}
                if p.get("task"):
                    item["task"] = _plain_inline(c, p["task"])
                out.append(item)
            else:
                buf.append(_plain_inline(c, b.text))
    flush()
    return out


def _blocks_inner(c: Course, t: dict, inner) -> list[dict]:
    src = "\n".join(("^ " + b.text) if b.kind == "gray" else b.text for b in inner)
    return _blocks(c, t, src)


def export(c: Course, t: dict, cid: str) -> dict | None:
    book = load_book()
    if not book:
        return None
    chapters = []
    for ch in book["chapters"]:
        item = {"id": ch["id"], "title": ch["title"], "status": ch.get("status", "planned")}
        if ch.get("status") != "planned":
            item["version"] = ch.get("version", 1)
            item["goal"] = ch.get("goal", "")
            item["teaches"] = [f"{cid}:{x}" for x in ch.get("teaches") or []]
            secs = []
            for i, sec in enumerate(ch.get("sections") or [], 1):
                head, body = _source(c, sec)
                title = sec.get("title") or re.sub(r"^\S+｜", "", _plain_inline(c, head)).strip()
                secs.append({"id": f"s-{i}", "title": title, "from": sec["from"], "blocks": _blocks(c, t, body)})
            item["sections"] = secs
            if ch.get("practice"):
                item["practice"] = ch["practice"]
        chapters.append(item)
    return {"schema": "kn-book-v1", "course": cid, "id": book["id"], "title": book["title"], "chapters": chapters}


SCHEMA = ROOT / "docs" / "knowledge-net" / "schema" / "kn-book-v1.json"   # 写し（元は knowledge-net。sync_schema.py で取り込む）


def schema_errors(data: dict) -> list[str]:
    """書き出しを型（kn-book-v1）で照らす。画面が読めない部品を出さない"""
    from jsonschema import Draft202012Validator
    v = Draft202012Validator(json.loads(SCHEMA.read_text(encoding="utf-8")))
    return [f"教科書の書き出し {'/'.join(map(str, e.absolute_path))}：{e.message}" for e in v.iter_errors(data)]


def write(data: dict) -> str:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{data['course']}.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return str(path.relative_to(ROOT))
