"""教科書の本文の語を概念につなぐ（stats2-course #723。渡辺さん 2026-12-06）。

本文に出てくる概念の名前を、出てくるたびに `[[教材名:TERM-…|本文の語]]` にする。画面（knowledge-net の BookPage）は
これを薄い波線の語にし、長押しで「ちょっと見る」（図・名前・定義1文）、押すとひと目を出す。

- 辞書：概念の名前（「平均（算術平均）」の括弧の外）と別名（terms.yaml の `aliases`。製本 ① の 2：どの文脈でも置き換えられる名前）。
  定義1文か説明のある語だけ。同じ言い方が2つの概念に当たると、どちらか決められないので build を止める
- 長い言い方を先に当てる（「幾何平均」の中の「平均」、「標準偏差」の中の「偏差」を別の語にしない）
- 結ばない所：式（$…$・$$…$$）・リンク・見出しの行・その語自身を定める定義の箱の中（箱の中で太字にした語）
- 本文で太字にしたのに辞書にない語は、「辞書にない本文の用語」として数える（波線を消すかの目安。#723）
"""
from __future__ import annotations

import re

# 守る所：式・リンク・すでに結んだ語
_PROTECT = re.compile(r"\$\$.*?\$\$|\$[^$\n]+\$|\[\[[^\]]*\]\]|\[[^\]]*\]\([^)]*\)", re.S)
_BOLD = re.compile(r"\*\*(.+?)\*\*", re.S)


def _core(name: str) -> str:
    return re.sub(r"（[^）]*）", "", name).strip()


def dictionary(c) -> tuple[list[tuple[str, str]], list[str]]:
    """(言い方, 概念 id) を長い順に。と、同じ言い方が2つの概念に当たる誤り。"""
    seen: dict[str, str] = {}
    errs: list[str] = []
    skip = set(c.shared.get("book_link_skip") or [])   # ふだんの言葉でも使う語（shared.yaml）
    for tid, t in c.terms.items():
        if not (t.get("short") or t.get("definition")) or tid in skip:
            continue
        # case_names：概念の基準の定義の中の場合の名前（尺度の名義尺度など）。① の 2 で互いの別名ではないが、教科書では
        # その概念へ結ぶ（#726 の進め方 2。画面の別名には出さない）
        words = {t["name"], _core(t["name"]), *(t.get("aliases") or []), *(t.get("case_names") or [])}
        for w in words:
            w = str(w).strip()
            if len(w) < 2:
                continue
            if w in seen and seen[w] != tid:
                errs.append(f"教科書の語の辞書：「{w}」が {seen[w]} と {tid} の両方に当たる（別名を見直す。製本 ① の 2）")
            seen.setdefault(w, tid)
    return sorted(seen.items(), key=lambda x: -len(x[0])), errs


_KANJI = re.compile(r"[\u4e00-\u9fff々]")
_COMPOUNDS: tuple[str, ...] = ()   # link_book が shared.yaml の book_link_compounds を入れる


def _link_plain(text: str, words: list[tuple[str, str]], cid: str, skip: set[str]) -> str:
    """辞書の語を結ぶ。辞書にない複合語の一部は結ばない（「調和平均」の「平均」を算術平均に結ばない。レビュー v0.5 の V05-02）：
    - 語の直前が漢字なら、辞書にない漢字の複合語（調和平均・母平均・加重平均・名義尺度）の後ろの部分とみなす
    - 送り仮名を含む複合語（重み付き平均）は shared.yaml の book_link_compounds に書き、語全体を結ばずに残す"""
    out: list[str] = []
    i = 0
    while i < len(text):
        comp = next((w for w in _COMPOUNDS if text.startswith(w, i)), None)
        hit = next(((w, tid) for w, tid in words if text.startswith(w, i)), None)
        if comp and not (hit and len(hit[0]) > len(comp)):   # 辞書の語のほうが長ければ、そちら（「確率密度関数」を「確率密度」で止めない。issue 934）
            out.append(comp)
            i += len(comp)
            continue
        inside = hit and i > 0 and _KANJI.match(text[i - 1])
        if hit and hit[1] is not None and hit[1] not in skip and not inside:
            out.append(f"[[{cid}:{hit[1]}|{hit[0]}]]")
            i += len(hit[0])
        elif hit:
            out.append(hit[0])
            i += len(hit[0])
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def link_md(md: str, words: list[tuple[str, str]], cid: str, skip: set[str] = frozenset()) -> str:
    lines = []
    for line in md.split("\n"):
        if line.lstrip().startswith("#"):   # 見出しの行は結ばない
            lines.append(line)
            continue
        parts, last = [], 0
        for m in _PROTECT.finditer(line):
            parts.append(_link_plain(line[last:m.start()], words, cid, skip))
            parts.append(m.group(0))
            last = m.end()
        parts.append(_link_plain(line[last:], words, cid, skip))
        lines.append("".join(parts))
    # $$…$$ が行をまたぐ形は、行ごとに見ると式の中を結ぶので、まとめて守り直す
    joined = "\n".join(lines)
    return re.sub(r"\$\$.*?\$\$", lambda m: re.sub(r"\[\[[^|\]]*\|([^\]]*)\]\]", r"\1", m.group(0)), joined, flags=re.S)


def _bold_terms(blocks: list[dict]) -> list[str]:
    out = []
    for b in blocks:
        if b.get("t") == "md":
            out += [re.sub(r"\[\[[^|\]]*\|([^\]]*)\]\]", r"\1", x) for x in _BOLD.findall(b["md"])]
        out += _bold_terms(b.get("blocks") or [])
    return out


def _placed_bold_terms(blocks: list[dict]) -> list[tuple[str, bool]]:
    """太字の語と、行頭・項目の頭にあるか。項目の頭の太字は、語の定義（「- **名義尺度**：…」）のことも、
    見方の見出し（「- **山の数**：…」）のこともあり、機械では見分けられない（docs/production/03 の 4.1。
    build/typography.py の T4 と同じ置き場所の見分け方。包括レビュー 12/10 の ST-03）"""
    out = []
    for b in blocks:
        if b.get("t") == "md":
            for line in b["md"].split("\n"):
                for m in _BOLD.finditer(line):
                    pre = line[:m.start()].strip()
                    head = pre in ("", "-", "・") or bool(re.fullmatch(r"\d+\.", pre))
                    out.append((re.sub(r"\[\[[^|\]]*\|([^\]]*)\]\]", r"\1", m.group(1)), head))
        if not (b.get("kind") == "toggle" and str(b.get("title", "")).startswith("答え")):   # 答えの中の太字は結論・値（03 の 4.1。T4 と同じ）
            out += _placed_bold_terms(b.get("blocks") or [])
    return out


def link_blocks(blocks: list[dict], words: list[tuple[str, str]], cid: str, skip: set[str] = frozenset()) -> None:
    by_word = dict(words)
    for b in blocks:
        if b.get("t") == "md":
            b["md"] = link_md(b["md"], words, cid, skip)
        elif b.get("t") == "note":
            b["md"] = link_md(b["md"], words, cid, skip)
        elif b.get("t") == "box":
            inner_skip = set(skip)
            if b.get("kind") == "def":   # その語自身を定める箱の中では、定める語（太字）を結ばない
                inner_skip |= {by_word[w] for w in _bold_terms(b.get("blocks") or []) + [b.get("title", "")] if w in by_word}
            link_blocks(b.get("blocks") or [], words, cid, inner_skip)


_CHREF = re.compile(r"第([0-9]+)章")


def link_chapters(md: str, chapters: set[str], self_id: str) -> str:
    """「第7章」を目次にある章へつなぐ（#723）。目次にない章・自分の章はつながない。式・リンク・結んだ語の中は触らない。"""
    def one(text: str) -> str:
        def rep(m):
            cid = f"CH-{int(m.group(1)):02d}"
            return f"[[book:{cid}|{m.group(0)}]]" if cid in chapters and cid != self_id else m.group(0)
        return _CHREF.sub(rep, text)
    out, last = [], 0
    for m in _PROTECT.finditer(md):
        out.append(one(md[last:m.start()]))
        out.append(m.group(0))
        last = m.end()
    out.append(one(md[last:]))
    return "".join(out)


def _walk_md(blocks: list[dict], fn) -> None:
    for b in blocks:
        if b.get("t") in ("md", "note"):
            b["md"] = fn(b["md"])
        _walk_md(b.get("blocks") or [], fn)


def link_book(c, data: dict) -> list[str]:
    """data（book.export の書き出し）の本文を結ぶ。誤り（辞書の重なり）を返す。"""
    words, errs = dictionary(c)
    if errs:
        return errs
    global _COMPOUNDS
    _COMPOUNDS = tuple(sorted(c.shared.get("book_link_compounds") or [], key=len, reverse=True))
    ids = {ch["id"] for ch in data["chapters"]}
    from book import load_book
    src = {ch["id"]: ch for ch in (load_book() or {}).get("chapters", [])}
    errs: list[str] = []
    for ch in data["chapters"]:
        w, e = chapter_words(c, words, src.get(ch["id"], {}).get("link_as") or {}, ch["id"])
        errs += e
        for sec in ch.get("sections") or []:
            link_blocks(sec["blocks"], w, data["course"])
            _walk_md(sec["blocks"], lambda md, ch=ch: link_chapters(md, ids, ch["id"]))
    return errs


LINKS = None   # docs/book-links.json（link_lock_errors が読む。試験で替える）
_LINK = re.compile(r"\[\[[^:|\]]+:([^|\]]+)\|([^\]]+)\]\]")


def link_counts(data: dict) -> dict:
    """節ごとの結んだ語の数 {章: {節: {"語→概念": 数}}}（下書き・公開の章）"""
    def walk(blocks, acc):
        for b in blocks:
            for k in ("md", "title"):
                for m in _LINK.finditer(str(b.get(k) or "")):
                    key = f"{m.group(2)}→{m.group(1)}"
                    acc[key] = acc.get(key, 0) + 1
            walk(b.get("blocks") or [], acc)
    out = {}
    for ch in data["chapters"]:
        if ch.get("status") == "planned":
            continue
        for sec in ch.get("sections") or []:
            acc: dict = {}
            walk(sec.get("blocks") or [], acc)
            if acc:
                out.setdefault(ch["id"], {})[sec["id"]] = dict(sorted(acc.items()))
    return out


def link_lock_errors(data: dict) -> list[str]:
    """節に新しく結んだ語（台帳 docs/book-links.json より数が増えた「語→概念」）を止める（06 §8。独立審査 2026-12-14 の R9C-01・02：
    直した文に新しく入った「平均」「倍率」が、別の量のカードを開いた。R9Z-14・R9A-11・17 に続く3回目）。
    結びは字の一致で決まるので、意味が合うかは目で見るしかない。ここは「見ていない新しい結び」を残さない。
    台帳より減った結びも止める（台帳は書き出しと等しいことで守る。減った分を残すと、あとで同じ数だけ結び直しても「増えていない」で
    通るため。独立審査その2の S1C-06・2026-12-14）。直し方：意味が合えば python3 build/build.py --lock-links で台帳を更新する。
    合わなければ文を直すか、章の link_as で読み替える"""
    import json
    from pathlib import Path
    f = LINKS or Path(__file__).resolve().parent.parent / "docs" / "book-links.json"
    if not f.exists():
        return [f"教科書の語の結び：台帳 {f.name} がない（python3 build/build.py --lock-links で作る）"], []
    lock = json.loads(f.read_text(encoding="utf-8"))
    now = link_counts(data)
    err = []
    for cid, secs in now.items():
        for sid, ws in secs.items():
            old = (lock.get(cid) or {}).get(sid) or {}
            for w, n in ws.items():
                if n > old.get(w, 0):
                    err.append(f"{cid} {sid}：新しく結んだ「{w}」（{old.get(w, 0)}→{n}）")
    for cid, secs in lock.items():
        for sid, ws in secs.items():
            for w, n in ws.items():
                if n > ((now.get(cid) or {}).get(sid) or {}).get(w, 0):
                    err.append(f"{cid} {sid}：台帳より減った「{w}」（{n}→{((now.get(cid) or {}).get(sid) or {}).get(w, 0)}）")
    return err


def chapter_words(c, words: list[tuple[str, str]], link_as: dict, chid: str) -> tuple[list[tuple[str, str]], list[str]]:
    """章ごとの読み替え（章の YAML の link_as：{言い方: 概念 id}）。文脈で指すものが決まる語を、その章ではその概念に結ぶ
    （第9章の「分散」はデータの分散。確率変数の分散のカードを開かない。#740 の G4 で3役の AI と独立の数学検証が指摘。
    同じ型は #732 の2回目にも出た）。別名（aliases）はどの文脈でも置き換えられる名前なので、文脈の読み替えは章に書く（製本 ① の 2）"""
    if not link_as:
        return words, []
    # 値が null（~）の言い方は、その章では結ばない（引用した名前「分散（n-1で割る）」の中の語を、読み替えた概念に結ばない）
    errs = [f"教科書 {chid}：link_as の {t}（「{w}」）が用語にない" for w, t in link_as.items() if t is not None and t not in c.terms]
    over = {str(w): t for w, t in link_as.items() if t is None or t in c.terms}
    merged = [(w, t) for w, t in words if w not in over] + list(over.items())
    return sorted(merged, key=lambda x: -len(x[0])), errs


def joined(c, data: dict) -> list[str]:
    """結んだ語のすぐ後ろに漢字が続く所（「偏差平方和」の「偏差」のように、複合語の前の部分だけを結んだかもしれない所）。
    shared.yaml の book_link_joined_ok にある形は除く。語全体を結ばずに残すなら book_link_compounds へ（レビュー v0.6）"""
    ok = set(c.shared.get("book_link_joined_ok") or [])
    found: set[str] = set()
    for ch in data["chapters"]:
        for sec in ch.get("sections") or []:
            def look(md):
                for m in re.finditer(r"\[\[[^|\]]+\|([^\]]+)\]\]([\u4e00-\u9fff々]+)", md):
                    w = m.group(1) + m.group(2)
                    if not any(w.startswith(x) for x in ok):
                        found.add(w)
                return md
            _walk_md(sec["blocks"], look)
    return sorted(found)


_NOT_TERM = re.compile(r"[0-9０-９=＝≦≧<>＜＞、。：:！？!?「」()（）{}\[\]$]")


_KANA = re.compile(r"[ぁ-ん]")


def unlinked_groups(c, data: dict) -> dict:
    """辞書にない本文の用語を、直し方の違いで分ける（包括レビュー 12/10 の ST-03：52 件に、まだ説明のない概念・意図して結ばない語・
    句やふだんの言葉が混ざり、先頭の 30 件しか出ていなかった）。
    - "pending"：同じ名前の概念はあるが、定義1文も説明もまだ（概念を書けば結ばれる）
    - "skip"：意図して結ばない語（shared.yaml の book_link_skip の概念の名前・book_link_compounds）
    - "missing"：{章の id: [語]}。文中の太字で、どの概念にもない（概念にするか、辞書だけの語にするか。#726）
    - "heads"：{章の id: [語]}。行頭・項目の頭の太字で、どの概念にもない（語の定義なら上と同じ。見方の見出しなら語ではない）
    - "keep"：{組: [語]}。太字のまま結ばないと決めた語（shared.yaml の book_bold_keep。範囲外（参考）・説明の言葉・見方の見出し。#726）。
      同じ名前の概念ができたら、そちらに結ぶ（ここには数えない）"""
    names: dict[str, str] = {}
    for tid, t in c.terms.items():
        for w in {t["name"], _core(t["name"]), *(t.get("aliases") or [])}:
            names.setdefault(str(w).strip(), tid)
    skip_ids = set(c.shared.get("book_link_skip") or [])
    compounds = set(c.shared.get("book_link_compounds") or []) | set(_COMPOUNDS)
    known = {w for w, _ in dictionary(c)[0]}
    keep = {str(w): k for k, ws in (c.shared.get("book_bold_keep") or {}).items() for w in ws or []}
    out: dict = {"pending": [], "skip": [], "missing": {}, "heads": {}, "keep": {}}
    seen: set[str] = set()
    from book import load_book
    src = {ch["id"]: ch for ch in (load_book() or {}).get("chapters", [])}
    for ch in data["chapters"]:
        # その章の読み替え（link_as）で概念に結んだ言い方は、結ばれている（第5章の「中央の段階」→ 中央値。#726）
        local = {str(w) for w, t in (src.get(ch["id"], {}).get("link_as") or {}).items() if t}
        for sec in ch.get("sections") or []:
            for w, head in _placed_bold_terms(sec["blocks"]):
                raw = w.strip()
                if raw in seen or raw in known or raw in local or not (2 <= len(raw) <= 10) or _NOT_TERM.search(raw) or " " in raw or "　" in raw:
                    continue
                if len(_KANA.findall(raw)) >= 3:
                    continue
                seen.add(raw)
                tid = names.get(raw)
                if raw in keep and not tid:
                    out["keep"].setdefault(keep[raw], []).append(raw)
                elif raw in compounds or (tid in skip_ids):
                    out["skip"].append(raw)
                elif tid:
                    out["pending"].append(raw)
                else:
                    out["heads" if head else "missing"].setdefault(ch["id"], []).append(raw)
    return out


# ---- 知識ネットワークの文の下の語の札（概念・単元の words。型 v2 の改訂24。issue 934） ----
# 画面（knowledge-net の termsIn）は名前の字の一致で札を作っていて、母集団の定義「結論を広げたい範囲で」の「範囲」を統計量の〈範囲〉に結んだ。
# 札を教科書と同じ辞書・同じ決まり（長い語を先に・前が漢字なら複合語の後ろ・book_link_compounds・book_link_skip）で build が決め、
# 公開データに文ごとの id の並びとして書く。文脈で指すものが決まる語は、概念の link_as（章の link_as と同じ形）で読み替える。
NET_FIELDS = ("gist", "short", "definition", "principle", "example", "counterexample")
_GID = re.compile(r"\[\[([^|\]]+)\|[^\]]*\]\]")
_PAIR = re.compile(r"\[\[([^|\]]+)\|([^\]]*)\]\]")


def _ids_in(linked: str, self_id: str | None) -> list[str]:
    out: list[str] = []
    for g in _GID.findall(linked):
        if g != self_id and g not in out:
            out.append(g)
    return out


def net_dictionary(c) -> tuple[list[tuple[str, str]], list[str]]:
    """教科書の辞書に、文脈の見出し（heading_of。母平均・母分散など）を足す。見出しは定義1文を持たないので教科書のカード（ちょっと見る）には
    出せないが、ネットワークのひと目は対応の文（correspondence）を出せる（字の一致の札では結ばれていた。外すと札が減るだけになる）"""
    words, errs = dictionary(c)
    seen = dict(words)
    for tid, t in c.terms.items():
        if not t.get("heading_of"):
            continue
        for w in {t["name"], _core(t["name"]), *(t.get("aliases") or [])}:
            w = str(w).strip()
            if len(w) < 2:
                continue
            if w in seen and seen[w] != tid:   # 黙って捨てない（#941 の NW-06）。許す優先の関係ができたら、ここに置き場を作る
                errs.append(f"語の札の辞書：見出し {tid} の言い方「{w}」が {seen[w]} にも当たる（名前・aliases を見直す。製本 ① の 2）")
            seen.setdefault(w, tid)
    return sorted(seen.items(), key=lambda x: -len(x[0])), errs


def net_texts(net: dict):
    """札を出す全部の文：(持ち主の id, 欄, 文)。欄は公開データの words の欄（誤解は misconceptions.番号）。
    生成（net_words）・台帳（net_link_counts）・知らせ（net_joined）は、これと net_parse だけを通る（#941 の ①。前は3か所で
    欄を別々に並べていて、知らせだけが correspondence を見ていなかった）"""
    for x in net["concepts"]:
        for k in NET_FIELDS:
            if x.get(k):
                yield x["id"], k, x[k]
        corr = (x.get("heading_of") or {}).get("correspondence")
        if corr:
            yield x["id"], "correspondence", corr
        for i, m in enumerate(x.get("misconceptions") or []):
            yield x["id"], f"misconceptions.{i}", f"{m['misconception']} {m['correction']}"
    for u in net["course"].get("units") or []:
        if u.get("goal"):
            yield u["id"], "goal", u["goal"]


_HIT = re.compile(r"\[\[([^|\]]+)\|([^\]]*)\]\]([\u4e00-\u9fff々]*)")


def net_parse(c, net: dict) -> tuple[list[dict], list[str]]:
    """全部の文を1回だけ読む。[{owner, field, text, hits: [(語, id, 後ろに続く漢字)]}]（自分への当たりは除く）と、誤り。
    効く辞書は、教科書の辞書＋文脈の見出し（net_dictionary）に、持ち主の概念の link_as を重ねたもの"""
    words, errs = net_dictionary(c)
    if errs:
        return [], errs
    global _COMPOUNDS
    _COMPOUNDS = tuple(sorted(c.shared.get("book_link_compounds") or [], key=len, reverse=True))
    cid = net["course"]["id"]
    eff: dict[str, list] = {}
    out = []
    for owner, field, text in net_texts(net):
        if owner not in eff:
            tid = owner.split(":", 1)[-1]
            la = (c.terms.get(tid) or {}).get("link_as") or {}
            errs += [f"概念 {tid}：link_as の {t}（「{w}」）が用語にない" for w, t in la.items() if t is not None and t not in c.terms]
            eff[owner] = chapter_words(c, words, la, tid)[0] if la else words
        hits = [(s, g, after) for g, s, after in _HIT.findall(link_md(text, eff[owner], cid)) if g != owner]
        out.append({"owner": owner, "field": field, "text": text, "hits": hits})
    return out, errs


def net_words(c, net: dict) -> list[str]:
    """net（export_v2 の書き出し）の概念と単元に words を書く（文ごとの id の並び。同じ id は1つ）。誤りを返す"""
    parsed, errs = net_parse(c, net)
    if errs:
        return errs
    by: dict[str, dict] = {}
    for p in parsed:
        ids = list(dict.fromkeys(g for _, g, _ in p["hits"]))
        w = by.setdefault(p["owner"], {})
        if p["field"].startswith("misconceptions."):
            w.setdefault("misconceptions", []).append(ids)   # net_texts は誤解を順に出す
        else:
            w[p["field"]] = ids
    for x in net["concepts"]:
        if x["id"] in by:
            x["words"] = by[x["id"]]
    for u in net["course"].get("units") or []:
        if u["id"] in by:
            u["words"] = by[u["id"]]
    return []


def net_link_counts(c, net: dict) -> dict:
    """概念・単元の文ごとの、語が当たった回数（出現の単位）{持ち主: {欄: {"語→概念": 回数}}}（台帳 docs/net-links.json と照らす）。
    画面の札は同じ id を1つにまとめる（札の単位）ので、札の数とは違う"""
    out: dict = {}
    for p in net_parse(c, net)[0]:
        acc: dict = {}
        for s, g, _ in p["hits"]:
            k = f"{s}→{g.split(':', 1)[-1]}"
            acc[k] = acc.get(k, 0) + 1
        if acc:
            out.setdefault(p["owner"], {})[p["field"]] = dict(sorted(acc.items()))
    return dict(sorted(out.items()))


def net_joined(c, net: dict) -> list[str]:
    """札にした語のすぐ後ろに漢字が続く所（教科書の joined と同じ見方）。生成と同じ解析結果から（link_as・correspondence・自分を外す）"""
    ok = set(c.shared.get("book_link_joined_ok") or [])
    found = {s + after for p in net_parse(c, net)[0] for s, _, after in p["hits"] if after}
    return sorted(w for w in found if not any(w.startswith(x) for x in ok))


def net_words_errors(net: dict) -> list[str]:
    """公開前の words の整合（#941 の ②）。画面（wordsFor）は無い id を黙って外し、words のない概念は字の一致に戻るので、
    書き出す側で止める：札の id が書き出す概念にある・札を出す文ごとに欄がある（文のない欄はない）・誤解の組の数が同じ"""
    ids = {x["id"] for x in net["concepts"]}
    want: dict[str, set] = {}
    mis: dict[str, int] = {}
    for owner, field, _ in net_texts(net):
        if field.startswith("misconceptions."):
            mis[owner] = mis.get(owner, 0) + 1
            field = "misconceptions"
        want.setdefault(owner, set()).add(field)
    err = []
    for x in [*net["concepts"], *(net["course"].get("units") or [])]:
        w = x.get("words")
        need = want.get(x["id"], set())
        if not w:
            if need:
                err.append(f"{x['id']}：札を出す文（{'・'.join(sorted(need))}）があるのに words がない（画面が字の一致に戻る）")
            continue
        if set(w) != need:
            err.append(f"{x['id']}：words の欄 {sorted(w)} が、札を出す文の欄 {sorted(need)} と違う")
        if len(w.get("misconceptions") or []) != mis.get(x["id"], 0):
            err.append(f"{x['id']}：words の誤解の組 {len(w.get('misconceptions') or [])} が、誤解 {mis.get(x['id'], 0)} と違う")
        for k, v in w.items():
            for g in (sum(v, []) if k == "misconceptions" else v):
                if g not in ids:
                    err.append(f"{x['id']} の {k}：札の {g} が書き出す概念にない")
    return err


NET_LINKS = None   # docs/net-links.json（試験で替える）


def net_link_lock_errors(c, net: dict) -> list[str]:
    """台帳と違う札（増えた・減った「語→概念」）を止める。教科書の台帳（link_lock_errors）と同じ考え方：結びは字の一致で決まるので、
    意味が合うかは目で見るしかない。見ていない新しい札を公開に残さない"""
    import json
    from pathlib import Path
    f = NET_LINKS or Path(__file__).resolve().parent.parent / "docs" / "net-links.json"
    if not f.exists():
        return [f"知識ネットワークの語の札：台帳 {f.name} がない（python3 build/build.py --lock-links で作る）"]
    lock = json.loads(f.read_text(encoding="utf-8"))
    now = net_link_counts(c, net)
    err = []
    for a, b, word in ((now, lock, "新しく結んだ"), (lock, now, "台帳より減った")):
        for owner, ks in a.items():
            for k, ws in ks.items():
                for w, n in ws.items():
                    m = ((b.get(owner) or {}).get(k) or {}).get(w, 0)
                    if n > m:
                        err.append(f"{owner.split(':', 1)[-1]} の {k}：{word}「{w}」（{m if a is now else n}→{n if a is now else m}）")
    return err
