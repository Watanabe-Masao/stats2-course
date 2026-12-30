"""教科書の入口（統計学テキスト。#717・#719。渡辺さん 2026-12-05）の原本を確かめ、読む画面のデータを書き出す。

原本：content/textbook/index.yaml（章の並び）と CH-xx.yaml（章）。節の本文は章の原稿（content/textbook/CH-xx/<節の id>.md）。
初学の体系的な説明の正本は章で、単元（U06 など）は {{book:CH-08#s-mean}} で章の節を指す（#719 の R-04）。

止めるもの
- 節の印（id）が s-英小文字・数字でない・重なる。公開した印（docs/book-ids.json）が消えた（章の moved で送れば通る。R-01）
- 台帳にある節の番号が変わった（章の外で番号を手で書いた所が、別の節を指す。止めて、書いた所を一覧で出す。renumbered）
- 章の指しの「第7章7.7」を手で書いた（節の ID で {{sec:CH-07#s-qual}} と書く）・{{sec:…}} の行き先がない（build/section_refs.py）
- 前に消した節の印（台帳で null）を、別の節に付け直した（_reused）
- 製本 ⑥ の 4：章が教える概念の前提知識を、前の章で教えず、この章で補ってもいない。章の中で前提知識をあとの節で教えている。
  同じ章で補う（supplement）概念を、補う節より前の節で使っている（R-02）
- 公開の審査（status: published）では、まだ公開していない前の章に前提を頼れない。下書きは予定の章（planned）でよい（R-02）
- 章の checks を書く（使わない。言い切る文は {{say:式|文}} で式と一緒に書き、式が偽なら止まる。issue 846）
- 単元の道と同じ止め（issue 851。試験の照らし表の順1）：節の原稿の枠の誤り（閉じ忘れ・未知の枠・入れ子）、本文の部品
  （{{term:}}・{{book:}}・{{lab:…@版}}・{{fig:}} など）の行き先、問い（::: check）のすぐ後ろに答え（::: toggle）がない、
  章の節が台帳にない、節の number が章の番号と並びの順でない、表が3列を超える、practice の単元がない
- 「中央値は{{val:…}}」の式が、文の言う統計量と違う（build/stat_words.py。issue 855）
- 例のデータから決まる数（最大・最小・データの名前の個数）を手で書く（data_label_errors。issue 846 の A3。例外は shared.yaml の data_label_ok）
- 「第8章8.8」「（9.6）」の節がない・「推定の章で」「後の章（相関）」の話題を受ける単元・語がない（ref_errors。試験の照らし表の K12）
- 本文の「第N章」が目次（index.yaml）にない。まだ書いていない章は status: planned で目次に足す（ref_errors。TK-01。issue 901）
- 概念が、どの章（planned を含む）の teaches にもない・2つの章の teaches にある（term_chapter_errors。docs/production/11 の Z1）
- 章に目標（goal）がない・予定の章に中心の問い（question）がない（goal_errors。docs/production/11 の Z2）
- 章がどの塊にも入っていない・2つの塊に入る・塊に目標がない（block_errors。docs/production/11 の Z5）
- content/textbook/ にある章の YAML・原稿のフォルダが、目次にない（書いても生成されず、何も落ちなかった。orphan_errors。issue 901）
知らせるもの：節の teaches の語が、教える節より前の節の本文・図の説明に出る所（order_notices。試験の照らし表の順5。予告・案内は数えない）
  章が補う（supplement）概念を、前の公開済みの章がもう教えている所（stale_supplements。補いを by に替え、補いの文を縮める候補。issue 901）
  本文で結んだ語の概念を、前の章が教えているのに requires にない所（unlisted_requires。必須で使うなら by を書く。issue 901）
語と記号の台帳（content/book-words.yaml）の避ける言い方が本文にある所（words_notices。docs/production/11 の Z4）
手前の表を出す：python3 build/book.py --temae（docs/production/11 の Z3。予定の章も入れて、前提の置き場所の食い違いを出す）
答えに問いにない手書きの数は、tests/test_answers.py が計算し直しの一覧に載せることを求める（answer_new_numbers。issue 846）
後の章への予告や参照は止めない。章の並びを ⑥ と全く同じにする必要はない。

書き出し：out/site/book/<course>.json（型は knowledge-net の schema/kn-book-v1.json）。
本文は節ごとの部品（md・note・box・fig・lab・problem・code）の並び。code は ```excel・```r・```python の塊（build/bookcode.py が動かして結果と照らす）。md は画面が読む小さな markdown（段落・**太字**・箇条書き・表・$…$・$$…$$）。
節の印と番号を台帳に固定する：python3 build/book.py --lock-ids（すでにある節の番号が変わるときは、書き直さずに一覧を出して止まる）
番号を変えたとき、一覧の所を直したあとで台帳の番号を書き直す：python3 build/book.py --accept-renumber
"""
from __future__ import annotations

import json
import functools
import re
from pathlib import Path

import yaml

import section_refs
from section_refs import open_tree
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
            ch.update(open_tree(load_yaml(BOOK / c["file"]), c["id"]))   # {{sec:…}} を番号の字に開く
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


SEC_ID = re.compile(r"^s-[a-z0-9]+(?:-[a-z0-9]+)*$")
QIDS = ROOT / "docs" / "book-qids.json"   # 公開した章の問いの印（節ごと）。消した問いの印は残し、使い回さない（issue 868 の S2-01）
IDS = ROOT / "docs" / "book-ids.json"   # 節の印（URL の bs）→ 節の番号（消えて moved で送る印は null）。印が消えた・番号が変わったら止める（R-01。#719）


_OWN_KEEP = re.compile(r"\{\{.*?\}\}|\$\$.*?\$\$|\$[^$\n]+\$|\[\[[^\]]*\]\]|\[[^\]]*\]\([^)]*\)|^```.*?^```|^:::[^\n]*|^#[^\n]*", re.S | re.M)


def mark_own_sections(md: str, cid: str, numbers: set[str]) -> str:
    """同じ章の中の節の番号だけの指し（「7.2」）に、画面が押せる印（[[book:CH-07|7.2]]）を付ける（issue 1042）。
    必ず、部品（{{val:…}} など）を値に替える前の原稿に当てる：替えたあとでは、計算で入った 7.5 と節の番号 7.5 を見分けられない。
    付けるのは、その章に本当にある節の番号だけ。部品・式・コード・リンク・箱の題・「第9章9.4」の番号・単位や演算の付いた数には付けない。
    付けた所の数は docs/book-links.json の台帳に「7.2→CH-07」で残り、増減すると build が止まる（意味は目で見る。link_lock_errors）"""
    def one(text: str) -> str:
        return _OWN_NO.sub(lambda m: f"[[book:{cid}|{m.group(0)}]]" if m.group(0) in numbers else m.group(0), text)
    out, last = [], 0
    for m in _OWN_KEEP.finditer(md):
        out += [one(md[last:m.start()]), m.group(0)]
        last = m.end()
    return "".join(out) + one(md[last:])


def _source(c: Course, ch: dict, sec: dict, mark: bool = False) -> tuple[str, str] | None:
    """節の原稿：章の原稿（content/textbook/CH-xx/<節の id>.md）か、単元の原稿の節（from・heading）"""
    from datasets import expand_text
    if sec.get("from"):
        uid, _, sid = sec["from"].partition("/")
        body = (c.units.get(uid) or {}).get("bodies", {}).get(sid)
        if not body:
            return None
        hits = [(h, b) for h, b in _sections_of(body) if h.startswith(sec["heading"])]
        return hits[0] if len(hits) == 1 else None
    f = BOOK / ch["id"] / f"{sec['id']}.md"
    raw = read_section(f)
    if mark and raw is not None:   # 書き出しのときだけ（止めは印のない文を読む）
        raw = mark_own_sections(raw, ch["id"], {str(x["number"]) for x in ch.get("sections") or [] if x.get("number")})
    return (sec.get("title", ""), expand_text(raw, str(f))) if raw is not None else None


def _names(c: Course, cid: str) -> list[str]:
    """本文の中で概念を指す語（用語の名前と、括弧の中の別名）"""
    n = (c.terms.get(cid) or {}).get("name", "")
    m = re.match(r"^(.*?)（(.*?)）$", n)
    return [x for x in ([m.group(1), m.group(2)] if m else [n]) if x]


def _published(ch: dict) -> bool:
    return ch.get("status") == "published"


def errors(c: Course, learning_order: list[dict]) -> list[str]:
    """章の前提（製本 ⑥ の 4）と節。設計の審査（下書き）は、前の章に置く予定（planned）なら通す。
    公開の審査（status: published）は、前の章が公開済みか、この章で補ってあることを求める（R-02。#719）"""
    book = load_book()
    if not book:
        return []
    err = []
    ids = [ch["id"] for ch in book["chapters"]]
    if len(set(ids)) != len(ids):
        err.append("教科書：章の id が重なる")
    all_bodies: list[tuple[str, str]] = []   # 体験ノートの指し先を、章をまたいで数える
    pos = {cid: i for i, cid in enumerate(ids)}
    prereq: dict[str, set[str]] = {}
    for e in learning_order:
        prereq.setdefault(e["to"].split(":")[-1], set()).add(e["from"].split(":")[-1])
    for ch in book["chapters"]:
        where = f"教科書 {ch['id']}"
        for t in _teaches(ch):
            if t not in c.terms:
                err.append(f"{where}：teaches の {t} が用語にない")
        if ch.get("status") == "planned":
            continue
        pub = _published(ch)
        secs = ch.get("sections") or []
        sids = [s.get("id", "") for s in secs]
        for sid in sids:
            if not SEC_ID.match(sid):
                err.append(f"{where}：節の id「{sid}」は s-英小文字・数字（例 s-mean）。並び順から作らない（R-01）")
        if len(set(sids)) != len(sids):
            err.append(f"{where}：節の id が重なる")
        bodies = []
        for sec in secs:
            try:
                src = _source(c, ch, sec)
            except ValueError as ex:   # 数の部品が書き出せない（{{say:}} の式が偽など）
                err.append(f"{where}：{ex}")
                bodies.append("")
                continue
            if src is None:
                err.append(f"{where}：節 {sec.get('id')} の原稿がない（content/textbook/{ch['id']}/{sec.get('id')}.md か from・heading）")
                bodies.append("")
            else:
                bodies.append(src[1])
                all_bodies.append((f"{where} {sec.get('id')}", src[1]))
        sidx = {sid: i for i, sid in enumerate(sids)}
        before = book["chapters"][:pos[ch["id"]]]
        taught_before = {t for other in before if (_published(other) or not pub) for t in _teaches(other)}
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
                elif cid not in _teaches(book["chapters"][pos[b]]):
                    err.append(f"{where}：{cid} の by {b} が、その章の teaches にない")
                elif pub and not _published(book["chapters"][pos[b]]):
                    err.append(f"{where}：公開する章の前提 {cid} を、まだ公開していない {b} に頼っている。{b} を先に公開するか、この章で補う（R-02）")
                else:
                    covered.add(cid)
            elif r.get("supplement"):
                sup = r["supplement"]
                if sup not in sidx:
                    err.append(f"{where}：{cid} を補う節「{sup}」がこの章にない")
                elif not r.get("why"):
                    err.append(f"{where}：{cid} を補う節に why（どう補うかの1文）がない")
                else:
                    first = next((i for i, b in enumerate(bodies) if any(n in b for n in _names(c, cid))), None)
                    if first is not None and first < sidx[sup]:
                        err.append(f"{where}：{cid} を節 {sids[first]} で使っているが、補うのはそのあとの節 {sup}（使う前に補う。R-02）")
                    covered.add(cid)
            else:
                err.append(f"{where}：{cid} に by（前の章）も supplement（この章で補う節）もない")
        teaches = set(_teaches(ch))
        for t in sorted(teaches):
            for p in sorted(prereq.get(t, set()) - teaches - taught_before - covered):
                err.append(f"{where}：{t} の前提知識 {p}（製本 ⑥ の学ぶ順）を、前の章で教えておらず、この章で補ってもいない"
                           f"（requires に by か supplement を書く。⑥ の 4）")
        # 章の中の順：節ごとの teaches で、⑥ の前提知識を後の節で教えていないか
        at = {t: i for i, sec in enumerate(secs) for t in (sec.get("teaches") or [])}
        for t, i in sorted(at.items()):
            for p in sorted(prereq.get(t, set())):
                if p in at and at[p] > i:
                    err.append(f"{where}：節 {sids[i]} で教える {t} の前提知識 {p} を、あとの節 {sids[at[p]]} で教えている（⑥ の 4）")
    import hands
    err += hands.errors(c.terms, all_bodies)
    err += _id_errors(book)
    err += section_refs.errors()
    err += text_errors(c, book)
    err += data_label_errors(book)   # 例のデータから決まる数を手で書かない（issue 846 の A3）
    err += ref_errors(c, book)   # 節の番号・予告の行き先（試験の照らし表の K12）
    err += orphan_errors(book)   # 目次にない章の原本（issue 901）
    err += term_chapter_errors(set(c.terms), book)   # 全部の概念に、教える章がちょうど1つ（docs/production/11 の Z1）
    err += goal_errors(book)   # 全部の章に目標（予定の章は中心の問いも。docs/production/11 の Z2）
    err += block_errors(book)   # 全部の章が、ちょうど1つの塊に入る（docs/production/11 の Z5）
    for ch in book["chapters"]:   # 章の checks は使わない（文と離れた式は、文を替えても止まらなかった。issue 846）
        if "checks" in ch:
            err.append(f"教科書 {ch['id']}：章の checks は使わない。言い切る文は本文に {{{{say:式|文}}}} で式と一緒に書き、"
                       f"計算して出す数は {{{{val:…}}}} で、答えの数は tests/test_answers.py で確かめる（issue 846）")
    return err


_NOT_PLAIN = re.compile(r"\{\{[^{}]*\}\}|\$\$.*?\$\$|\$[^$]*\$|\[\[[^\]]*\]\]")


def _cols(line: str) -> int:
    """表の行の列の数（部品・式・結んだ語の中の | は数えない）"""
    return _NOT_PLAIN.sub("", line).strip().strip("|").count("|") + 1


_FWD = re.compile(r"次の節|あとの節|このあと|のちの節")


def orphan_errors(book: dict, names: list[str] | None = None) -> list[str]:
    """content/textbook/ の章の YAML（CH-xx.yaml）と原稿のフォルダ（CH-xx/）が、目次（index.yaml）にあるか（issue 901）。
    目次にない章は load_book が読まないので、書いても生成されず、どの止めも通らなかった。names は試験で替える入口"""
    if names is None:
        names = [f.name for f in BOOK.iterdir()] if BOOK.exists() else []
    listed = {ch["id"] for ch in book["chapters"]} | {str(ch.get("file", "")) for ch in book["chapters"]}
    out = []
    for n in sorted(names):
        m = re.fullmatch(r"(CH-\d+)(\.yaml)?", n)
        if m and n not in listed and m.group(1) not in listed:
            out.append(f"教科書：content/textbook/{n} が目次（index.yaml）にない（まだ書いていない章も status: planned で足す。issue 901）")
    return out


def term_chapter_errors(term_ids: set[str], book: dict) -> list[str]:
    """全部の概念に、教える章（planned を含む teaches）がちょうど1つあるか（docs/production/11 の Z1。2026-12-15）。
    ゴールから逆算する計画では、章の本文より先に、どの概念をどの章で教えるかを決める。教える章のない概念は、手前の表（Z3）で
    「どこにも無い物」になり、2つの章で教える概念は、同じ説明を2か所に持つことになる"""
    where: dict[str, list[str]] = {}
    for ch in book["chapters"]:
        for t in _teaches(ch):
            where.setdefault(t, []).append(ch["id"])
    err = [f"教科書：概念 {t} を教える章がない（content/textbook/index.yaml の planned の章の teaches か、章の teaches に書く）"
           for t in sorted(term_ids - set(where))]
    err += [f"教科書：概念 {t} を {'・'.join(chs)} の2つ以上の章が教える（1つの章にする）" for t, chs in sorted(where.items()) if len(chs) > 1]
    return err


def temae(book: dict, learning_order: list[dict]) -> list[dict]:
    """手前の表（docs/production/11 の Z3）：章ごとに、教える概念の学ぶ順の前の概念（前提知識）が、読む順でどこにあるか。
    予定の章（planned）も入れる。errors は書いた章だけを止めるが、ここは全部の章を並べて、本文を書く前に置き場所の食い違いを出す。
    返す行：{章, 概念, 前提, 状態, 教える章}。状態は「前の章」「同じ章」「章の中で補う」「後ろの章」「どこにも無い」。
    確かめられないこと：本文が使うのに teaches の前提でない概念（unlisted_requires が本文の側から見る）、名前を使わない言い方"""
    pre: dict[str, set[str]] = {}
    for e in learning_order:
        pre.setdefault(e["to"].split(":")[-1], set()).add(e["from"].split(":")[-1])
    chs = book["chapters"]
    at = {t: i for i, ch in enumerate(chs) for t in _teaches(ch)}
    rows = []
    for i, ch in enumerate(chs):
        sup = {r.get("concept") for r in ch.get("requires") or [] if r.get("supplement")}
        for t in _teaches(ch):
            for p in sorted(pre.get(t, ())):
                j = at.get(p)
                if p in sup:
                    st = "章の中で補う"
                elif j is None:
                    st = "どこにも無い"
                elif j < i:
                    st = "前の章"
                elif j == i:
                    st = "同じ章"
                else:
                    st = "後ろの章"
                rows.append({"章": ch["id"], "概念": t, "前提": p, "状態": st, "教える章": chs[j]["id"] if j is not None else "—"})
    return rows


WORDS = ROOT / "content" / "book-words.yaml"


def words_notices(book: dict, ledger: dict | None = None) -> list[str]:
    """語と記号の台帳（content/book-words.yaml。docs/production/11 の Z4）の avoid に当たる言い方が、本文にある所（止めない）。
    avoid は正規表現。scope があればその章だけ、allow の「CH-xx s-節」は説明のために使う所として数えない。
    確かめられないこと：言い方が台帳にない語（台帳に足すまで見ない）、正規表現で書けない言い換え"""
    if ledger is None:
        ledger = load_yaml(WORDS) if WORDS.exists() else {}
    out = []
    texts = book_texts(book)
    for w in ledger.get("words") or []:
        for av in w.get("avoid") or []:
            rx = re.compile(av["re"])
            scope = set(av.get("scope") or [])
            allow = {str(x) for x in av.get("allow") or []}
            for ch, sid, place, raw, _ in texts:
                if scope and ch["id"] not in scope:
                    continue
                if f"{ch['id']} {sid}" in allow:
                    continue
                plain = re.sub(r"\{\{[^{}]*\}\}|\$\$.*?\$\$|\$[^$]*\$", "", raw, flags=re.S)
                m = rx.search(plain)
                if m:
                    out.append(f"{ch['id']} {place}：「{m.group(0)}」（{w['word']}：{av.get('why', '')}）")
    return out

def block_errors(book: dict) -> list[str]:
    """塊（index.yaml の blocks。docs/production/11 の Z5）：全部の章がちょうど1つの塊に入り、塊が目次にある章だけを指し、
    塊に目標（goal）があるか。塊は、書く・整合を見る・外部レビューに出す単位（build/review_pack.py が読む）"""
    blocks = book.get("blocks") or []
    if not blocks:
        return []
    ids = [ch["id"] for ch in book["chapters"]]
    seen: dict[str, str] = {}
    err = []
    for b in blocks:
        if not str(b.get("goal") or "").strip():
            err.append(f"教科書の塊 {b.get('id')}：目標（goal）がない")
        for cid in b.get("chapters") or []:
            if cid not in ids:
                err.append(f"教科書の塊 {b.get('id')}：章 {cid} が目次にない")
            elif cid in seen:
                err.append(f"教科書の塊 {b.get('id')}：章 {cid} が塊 {seen[cid]} にも入っている")
            else:
                seen[cid] = b.get("id")
    err += [f"教科書：章 {cid} がどの塊にも入っていない（index.yaml の blocks）" for cid in ids if cid not in seen]
    return err


def goal_errors(book: dict) -> list[str]:
    """全部の章に目標（goal）があり、予定の章（planned）には中心の問い（question）もあるか（docs/production/11 の Z2。2026-12-16）。
    目標は本文より先に、後ろの章から書く。目標のない章は、手前の表（Z3）でその章が何を渡すかを決められない"""
    err = []
    for ch in book["chapters"]:
        if not str(ch.get("goal") or "").strip():
            err.append(f"教科書 {ch['id']}：目標（goal）がない（予定の章も、章の YAML に goal を書く。docs/production/11 の Z2）")
        if ch.get("status") == "planned" and not str(ch.get("question") or "").strip():
            err.append(f"教科書 {ch['id']}：予定の章の中心の問い（question）がない")
    return err


def stale_supplements(book: dict) -> list[str]:
    """章が補う（supplement）概念を、前の公開済みの章がもう教えている所（issue 901）。止めない：補いを残す判断もある
    （その章から読み始める人のため）。前の章を公開したあとに、補いを by に替え、補いの文を縮めるかを決める入口"""
    out = []
    chs = book["chapters"]
    for i, ch in enumerate(chs):
        if ch.get("status") == "planned":
            continue
        for r in ch.get("requires") or []:
            if not r.get("supplement"):
                continue
            by = next((o["id"] for o in chs[:i] if _published(o) and r["concept"] in _teaches(o)), None)
            if by:
                out.append(f"{ch['id']} {r['concept']}：{by} が教えている（by {by} に替えるか、補いを残す理由を why に書く）")
    return out


def unlisted_requires(book: dict, links: dict) -> list[tuple[str, str, str, str]]:
    """本文で結んだ語の概念を、前の章が教えているのに、その章の requires にない所（issue 901）。止めない。
    ⑥ の止め（errors）は、章が教える概念の前提と requires の行き先だけを見るので、本文が使う概念が requires になくても通る
    （第7〜9章が母集団・標本を前提欄なしで使っていた）。必須で使うなら by を書き、予告や一言の言及なら残してよい。
    links は語の結びの台帳と同じ形（book_terms.link_counts：{章: {節: {"語→概念": 数}}}）。
    確かめられないこと：結ばない語（link_as の null・book_link_skip）と、名前を使わずに同じ考えを言う所（1.2 の「客全体」）。
    返す形：（章, 概念, 教える前の章, 初めて結んだ節）"""
    out = []
    chs = book["chapters"]
    for i, ch in enumerate(chs):
        if ch.get("status") == "planned":
            continue
        listed = {r.get("concept") for r in ch.get("requires") or []} | set(_teaches(ch))
        earlier = {t: o["id"] for o in chs[:i] if o.get("status") != "planned" for t in _teaches(o)}
        seen = set()
        for sec in ch.get("sections") or []:
            for key in (links.get(ch["id"]) or {}).get(sec.get("id"), {}):
                cid = key.split("→")[-1]
                if cid in earlier and cid not in listed and cid not in seen:
                    seen.add(cid)
                    out.append((ch["id"], cid, earlier[cid], sec["id"]))
    return out


def order_notices(c: Course, book: dict) -> list[str]:
    """語の順（試験の照らし表の順5。外部の表の B1・F3）：節の teaches の語が、教える節より前の節の本文・図の説明に出る所を知らせる。
    止めない（章の頭の案内の節が名前だけを先に出すのは、筋道として選ぶことがある。どれを直すかは目で決める）。
    前の節ごとに、その語が初めて出る行だけを見る。その行が教える節かそれより後の節を番号で指す・「次の節」と言うなら、予告・案内として
    数えない（その節のあとの所は案内のつづき）。式の中は見ない"""
    out = []
    for ch in book["chapters"]:
        if ch.get("status") == "planned":
            continue
        no = int(re.sub(r"\D", "", ch["id"]) or 0)
        secs = ch.get("sections") or []
        texts = []
        for sec in secs:
            try:
                src = _source(c, ch, sec)
            except ValueError:
                src = None   # 書き出せない節は errors が止める
            t = src[1] if src else ""
            for m in re.finditer(r"\{\{fig:([^}|]+)", t):
                f = c.figures.get(m.group(1)) or {}
                t += "\n" + str(f.get("caption", "")) + "\n" + str((f.get("spec") or {}).get("title", ""))
            texts.append(re.sub(r"\$\$.*?\$\$|\$[^$]*\$", "", t, flags=re.S))
        for i, sec in enumerate(secs):
            for tid in sec.get("teaches") or []:
                for nm in _names(c, tid):
                    if len(nm) < 2:
                        continue
                    hit = None
                    for j in range(i):
                        for m in re.finditer(re.escape(nm), texts[j]):
                            ls = texts[j].rfind("\n", 0, m.start()) + 1
                            le = texts[j].find("\n", m.start())
                            line = texts[j][ls:le if le >= 0 else None]
                            later = [int(b) for a, b in re.findall(r"(?<![\d.])(\d+)\.(\d+)(?![\d.])", line) if int(a) == no]
                            if not (any(b - 1 >= i for b in later) or _FWD.search(line)):
                                hit = (j, m.start())
                            break   # その節で初めて出る所だけを見る（初めてを予告にしてあれば、あとの所は案内のつづき）
                        if hit:
                            break
                    if hit:
                        j, k = hit
                        around = texts[j][max(0, k - 10):k + len(nm) + 6].replace("\n", " ")
                        out.append(f"{ch['id']} {tid}「{nm}」：教える {sec['id']}（{sec.get('number')}）より前の {secs[j]['id']}（{secs[j].get('number')}）に出る …{around}…")
                        break
    return out


def _datasets_in(x) -> set[str]:
    """図の spec の中で指すデータ（{"dataset": 名前} と、式の中の名前）"""
    out = set()
    if isinstance(x, dict):
        for k, v in x.items():
            if k == "dataset" and isinstance(v, str):
                out.add(v)
            else:
                out |= _datasets_in(v)
    elif isinstance(x, list):
        for v in x:
            out |= _datasets_in(v)
    return out


def book_texts(book: dict) -> list[tuple[dict, str, str, str, set[str]]]:
    """本文の止め（data_label_errors・ref_errors・stat_words）が読む文の一覧：節の原稿と、章の YAML の文（goal・節の lead・
    図の caption と題）。前は md だけを読み、図の説明に手で書いた数や参照は止めの外だった（独立審査 2026-12-14 の S1-06。issue 868）。
    返す形：（章, 節の id か「章の YAML」, 場所の名前, 文, その文が使うデータの名前）。文は部品のまま（{{val}} を展開しない）。
    章の YAML の文は、load_book が部品を展開しデータの名前を値に替えるので、原本の YAML から読む（book の章と id で組む）"""
    import datasets
    ds = datasets.datasets()

    def used(t: str, extra=frozenset()) -> set[str]:
        names = {n for tok in re.findall(r"\{\{(?:val|list|data|say):([^}]*)\}\}", t) for n in re.findall(r"[a-z][a-z0-9_]*", tok)}
        return {n for n in names | set(extra) if n in ds and "values" in ds[n]}
    out = []
    for ch in book["chapters"]:
        if ch.get("status") == "planned":
            continue
        cid = ch["id"]
        f = BOOK / f"{cid}.yaml"
        raw_ch = (yaml.safe_load(read_section(f) or "") or {}) if f.exists() else {}
        if raw_ch.get("goal"):
            out.append((ch, "章の YAML", f"{cid}.yaml goal", str(raw_ch["goal"]), used(str(raw_ch["goal"]))))
        raw_secs = {x.get("id"): x for x in raw_ch.get("sections") or []}
        for sec in ch.get("sections") or []:
            sid = sec.get("id", "")
            raw = None if sec.get("from") else read_section(BOOK / cid / f"{sid}.md")
            if raw is not None:
                out.append((ch, sid, sid, raw, used(raw)))
            lead = (raw_secs.get(sid) or {}).get("lead")
            if lead:
                out.append((ch, "章の YAML", f"{cid}.yaml {sid} の lead", str(lead), used(str(lead))))
        for fg in raw_ch.get("figures") or []:
            spec = fg.get("spec") or {}
            t = str(fg.get("caption", "")) + "\n" + str(spec.get("title", ""))
            out.append((ch, "章の YAML", f"{cid}.yaml {fg.get('id')} の caption", t, used(t, _datasets_in(spec))))
    return out


_HAND_U = re.compile(r"(?<![A-Za-z0-9_.{|:])(\d+(?:\.\d+)?)\s?(万円|千円|円|人|日|点|個|パック|本|件|回|kg|g|cm|分|秒)(?!台)")


def data_label_errors(book: dict) -> list[str]:
    """例のデータから決まる数を手で書いた所（issue 846 の A3）：節が {{val}} で使うデータの最大・最小を同じ単位で手で書く所と、
    データの名前の「20日」「10人」と同じ個数を手で書く所。データを替えても文の数が替わらない。止める。データと関係のない数（別の例の
    「10人」など）は shared.yaml の data_label_ok に「章 節 数: 理由」で書く"""
    import datasets
    ds = datasets.datasets()
    ok = (load_yaml(ROOT / "content" / "shared.yaml") or {}).get("data_label_ok") or {}
    out = []
    for ch, sid, place, raw, used in book_texts(book):
        plain = re.sub(r"```.*?```", "", re.sub(r"\$[^$]*\$", "", re.sub(r"\{\{[^{}]*\}\}", "⟨⟩", raw)), flags=re.S)
        for m in _HAND_U.finditer(plain):
            v, u = float(m.group(1)), m.group(2)
            for n in sorted(used):
                d, vals = ds[n], ds[n]["values"]
                why = ("最大" if v == float(max(vals)) else "最小" if v == float(min(vals)) else None) if d.get("unit") == u else None
                if not why and v == len(vals) and f"{m.group(1)}{u}" in (d.get("name") or ""):
                    why = "個数"
                if why and f"{ch['id']} {sid} {m.group(0)}" in ok:
                    break
                if why:
                    out.append(f"{ch['id']} {place}「{m.group(0)}」：{n} の{why}と同じ数を手で書いている（{{{{val:…}}}} で出す）")
                    break
    return out


def silent_counts(c: Course, book: dict) -> list[str]:
    """止めが黙って飛ばす所の数（独立審査 2026-12-14・issue 868。渡辺さん「止めが黙って飛ばす所を数で出す」）。止めない。build が出す。
    - stat_words：文の {{val}} のうち、統計量の語のすぐ後ろの形で、照らした数と照らさなかった数（理由ごと）
    - strip_refs：答えの中で節の番号として計算し直しの数から外した所（教科書にない節の番号は、本当は答えの数かもしれない）
    - book_link_skip：意図して結ばない語のうち、章が教える語（教える節でもカードが開かない）"""
    import collections

    import stat_words
    nums = {int(re.sub(r"\D", "", ch["id"]) or 0): {str(x.get("number")) for x in ch.get("sections") or []} for ch in book["chapters"]}
    sw, nval, sec_out = collections.Counter(), 0, []
    for ch, sid, place, raw, _ in book_texts(book):
        nval += len(re.findall(r"\{\{val:", raw))
        stat_words.errors(raw, place, sw)
        for blk in re.findall(r"^::: toggle.*?^:::$", raw, flags=re.S | re.M):
            for m in _SECNUM.finditer(_NOT_PLAIN.sub("", blk)):
                cn, sn, bare = _secnum(m)
                if bare and cn not in nums:
                    continue
                sec_out.append((f"{ch['id']} {place}「{m.group(0)}」", sn in nums.get(cn, set())))
    out = []
    looked = sum(sw.values())
    rest = {k: v for k, v in sw.items() if k != "照らした"}
    out.append(f"統計量の語と式（stat_words）：{{{{val}}}} {nval} のうち、語のすぐ後ろの形 {looked}、照らした {sw['照らした']}"
               + (f"。照らさなかった {sum(rest.values())}：" + "・".join(f"{k} {v}" for k, v in sorted(rest.items())) if rest else ""))
    gone = [w for w, ok in sec_out if not ok]
    out.append(f"答えの中で節の番号として数から外した所（strip_refs）{len(sec_out)}、そのうち教科書にない節の番号 {len(gone)}"
               + (f"（{'、'.join(gone[:5])}{' ほか' if len(gone) > 5 else ''}）" if gone else ""))
    skip = set(c.shared.get("book_link_skip") or [])
    taught = [f"{t}（{ch['id']} {sec.get('number')}）" for ch in book["chapters"] if ch.get("status") != "planned"
              for sec in ch.get("sections") or [] for t in sec.get("teaches") or []
              if t in skip and t not in set((ch.get("link_as") or {}).values())]   # 教える章の link_as で結ぶなら開く（第9章の範囲）
    out.append(f"意図して結ばない語（book_link_skip）のうち、章が教える語 {len(taught)}" + (f"：{'・'.join(taught)}（教える節でもカードが開かない）" if taught else ""))
    return out


_REF_STRIP = re.compile(r"第\d+章\s?\d+\.\d+|第\d+章の?\d+節|(?<![\d.＝=≒約])(\d+\.\d+)(?=[）)])|(?<=[（(・])(\d+\.\d+)(?=[・、の])")


@functools.lru_cache(maxsize=1)
def _section_numbers() -> frozenset:
    return frozenset(str(x.get("number")) for ch in (load_book() or {}).get("chapters", []) for x in ch.get("sections") or [])


def strip_refs(t: str) -> str:
    """章・節の番号の参照を外した文（答えの数を数えるため）。外すのは「第N章N.M」「第N章のM節」と、かっこの中の教科書にある節の番号
    （「…。8.5）」「（8.9の…」「（9.6・9.7）」）の形だけ
    （独立審査その2 の S1C-03：参照の読み方 _SECNUM を共有すると、今ある節の番号と同じ形の値〔5.6・8.5・9.5〕が答えの数から外れた。
    単独の「N.M」は値として数える。前は _SEC_REF が小数＋（・、の を全部外した。S1-05）"""
    secs = _section_numbers()

    def drop(m):   # かっこの形の「N.M」は、教科書にある節の番号のときだけ外す（値の「（9.9）」は数える）
        n = m.group(1) or m.group(2)
        return " " if n is None or n in secs else m.group(0)
    return _REF_STRIP.sub(drop, t)


def answer_new_numbers(q: str, a: str) -> set[str]:
    """答えに手で書いた、問いにない数（0・1、章・節の番号は数えない）。tests/test_answers.py が、この数のある問いを計算し直しの一覧に
    載せることを求める（issue 846 の B1。前は build の知らせだった）"""
    from model import numbers
    return {n for n in numbers(strip_refs(a)) - numbers(strip_refs(q)) if n not in {"0", "1"}}


_REF_UNIT = r"(?:万円|千円|円|人|日|点|個|本|件|回|kg|g|cm|分|秒|倍|割|%|％|℃|℉|K|ポイント|番|年|歳|時間|m|度)"
# 節の番号の参照（独立審査 2026-12-14 の S1-04。issue 868）。前は「8.8」のすぐ後ろの字が「の・、）〜まで節で（」のときだけ、同じ章の番号だけを見た。
# 今は (1)「第8章8.8」(2)「第9章の2節」(3) 単独の「N.M」：前が値の印（は・が・＝・約・演算）でなく、後ろが単位・演算・上付き・小数の続きでなく、
# 参照らしい字（の・、）〜まで節で（とをにや・空白・表の縦線・行の終わり）が続く。(4)「（…は1.4）」のように、すぐ後ろが「）」。M は 1〜2桁で0で始まらない。N が教科書の章の番号なら、その章の節を見る
# 確かめられないこと：「くわしくは9.20。」（前が「は」の数は値として読む）、漢数字、指した節がその話をしているか（中身。目）
_SECNUM = re.compile(r"第(\d+)章\s?(\d+\.\d+)|第(\d+)章の?(\d+)節|(?<![\d.＝=≒÷×+\-−＋約はが])(\d+)\.([1-9]\d?)(?![\d.⁰¹²³⁴⁵⁶⁷⁸⁹])(?!\s?"
                     + _REF_UNIT + r")(?=[の・、）〜ま節で（とをにや]|\s|\||$)|(?<![\d.＝=≒÷×+\-−＋約])(\d+)\.([1-9]\d?)(?=）)", re.M)


def _secnum(m) -> tuple[int, str, bool]:
    """_SECNUM の当たり → （章の番号, 節の番号, 単独の「N.M」か）"""
    if m.group(1):
        return int(m.group(1)), m.group(2), False
    if m.group(3):
        return int(m.group(3)), f"{m.group(3)}.{m.group(4)}", False
    a, b = (m.group(5), m.group(6)) if m.group(5) else (m.group(7), m.group(8))
    return int(a), f"{a}.{b}", True
_FWDTOPIC = re.compile(r"([一-龥ァ-ヴー・や]+?)の章で|(?:後|あと)の章（([^）]+)）")


def ref_errors(c: Course, book: dict) -> list[str]:
    """本文の参照の行き先（試験の照らし表の K12。外部の表の I2・I3）：
    - 「第8章8.8」「（9.6）」の節の番号が、その章にある（章の番号で始まる番号だけ。小数は見ない）
    - 「推定の章で」「後の章（相関・回帰）」の予告の話題が、単元の題か語にある（教材の計画のどこかが受ける）
    受ける文が予告の中身を本当に扱うかは見ない（目）"""
    nums = {int(re.sub(r"\D", "", ch["id"]) or 0): {str(x.get("number")) for x in ch.get("sections") or []} for ch in book["chapters"]}
    topics = [str(u.get("title", "")) for u in getattr(c, "units", {}).values()] if isinstance(getattr(c, "units", None), dict) else []
    for t in c.terms.values():
        topics += [t.get("name", "")] + list(t.get("aliases") or [])
    titles = [str(ch.get("title", "")) for ch in book["chapters"]]
    skip = {"次", "前", "後", "この", "あと", "その", "同じ", "別"}
    listed = {ch["id"] for ch in book["chapters"]}
    err = []
    for ch, sid, place, raw, _ in book_texts(book):
        t = re.sub(r"\$\$.*?\$\$|\$[^$]*\$", "", re.sub(r"\{\{[^{}]*\}\}", "", raw), flags=re.S)
        where = f"教科書 {ch['id']} {place}"
        for m in _SECNUM.finditer(t):
            cn, sn, bare = _secnum(m)
            if bare and (cn not in nums or not (nums[cn] - {"None"})):
                continue   # 教科書に章のない番号（1.05 など）は値として読む
            if not sn.startswith(f"{cn}."):
                err.append(f"{where}：「{m.group(0)}」の節の番号が第{cn}章の番号でない")
            elif cn in nums and sn not in nums[cn]:
                err.append(f"{where}：「{m.group(0)}」の節が第{cn}章にない（節の番号を確かめる）")
        for m in re.finditer(r"第(\d+)章", t):   # 節の番号のない「第2章」も、目次（planned を含む）の章を指す（TK-01。issue 901）
            if f"CH-{int(m.group(1)):02d}" not in listed:
                err.append(f"{where}：「{m.group(0)}」が目次（content/textbook/index.yaml）にない（まだ書いていない章は status: planned で足す）")
        for m in _FWDTOPIC.finditer(t):
            words = re.split(r"[・、や]", m.group(1) or m.group(2))
            for w in (x.strip() for x in words):
                if not w or w in skip or any(w in x for x in titles):
                    continue
                if not any(w in x for x in topics):
                    err.append(f"{where}：予告「{m.group(0)}」の「{w}」を受ける単元・語がない（教材の計画にある話題で書く）")
    return err


def read_section(f: Path) -> str | None:
    """節の原稿・章の YAML の生の文（試験で1か所だけ替えて読ませるための入口）。節の指し {{sec:…}} だけは番号の字に開いて渡す：
    開かずに渡すと、番号の指しを見る止め（ref_errors・order_notices など）が何も読まずに通る"""
    return section_refs.read_text(f) if f.exists() else None


def text_errors(c: Course, book: dict) -> list[str]:
    """単元の道と同じ止めを、章の道にも通す（issue 851）"""
    from model import _check_token, numbers, walk
    err = []
    try:
        locked = json.loads(IDS.read_text(encoding="utf-8")) if IDS.exists() else {}
    except ValueError:
        locked = {}
    try:
        qlocked = json.loads(QIDS.read_text(encoding="utf-8")) if QIDS.exists() else {}
    except ValueError:
        qlocked = {}
    for ch in book["chapters"]:
        if ch.get("status") == "planned":
            continue
        cid, where = ch["id"], f"教科書 {ch['id']}"
        no = int(re.sub(r"\D", "", cid) or 0)
        if ch.get("practice") and ch["practice"] not in c.index:
            err.append(f"{where}：practice の単元 {ch['practice']} が一覧にない")
        # 番号は、まだ原稿のない節（planned_sections）も含めた章全体の並びで振る（第4章の G1 で、見本の 4.2 だけを先に書いた。
        # 原稿がそろって planned_sections から sections へ移しても、番号が変わらない）。予定の節がなければ、今までどおり並びの順
        nums = sorted([str(s.get("number", "")) for s in (ch.get("sections") or []) + (ch.get("planned_sections") or [])],
                      key=lambda x: [int(p) if p.isdigit() else 0 for p in x.split(".")])
        if nums != [f"{no}.{k + 1}" for k in range(len(nums))]:
            err.append(f"{where}：節の番号（予定の節を含む）が {no}.1 から1つずつの並びでない（{'・'.join(nums)}）")
        order = [nums.index(str(s.get("number", ""))) for s in ch.get("sections") or []]
        if order != sorted(order):
            err.append(f"{where}：sections が番号の順に並んでいない（並びの順が読む順）")
        for i, sec in enumerate(ch.get("sections") or []):
            sid = sec.get("id", "")
            if locked and not locked.get(cid, {}).get(sid):   # 見本（draft）の章も公開サイトで開けるので、印と番号を固定する
                err.append(f"{where}：節 {sid} が台帳 docs/book-ids.json にない（python3 build/book.py --lock-ids で載せる。R-01）")
            if sec.get("from"):
                continue   # 単元の原稿の節は、単元の検査が見る
            f = BOOK / cid / f"{sid}.md"
            raw = read_section(f)
            if raw is None:
                continue   # 原稿がないことは errors が止める
            rel = str(f.relative_to(ROOT))
            blocks, e = parse_blocks(raw, rel)
            err += e
            for m in TOKEN.finditer(raw):
                if m.group(1) not in ("val", "list", "data", "say"):
                    err += _check_token(c, rel, m.group(1), m.group(2))
            import stat_words   # 文の言う統計量と式を別の計算で照らす（issue 855）
            err += stat_words.errors(raw, rel)
            for k, line in enumerate(raw.splitlines(), 1):
                if line.startswith("|") and not re.fullmatch(r"\|[\s\-:|]+\|", line.strip()) and _cols(line) > 3:
                    err.append(f"{rel}:{k}：表が {_cols(line)} 列（3列まで。スマホで読むため）")
            lines, fence = raw.splitlines(), False
            for k, line in enumerate(lines, 1):   # 行頭の「|」は画面が表の行として読む。表は見出しの次の行が区切り（| --- |）（第4章 4.4 の G3 で、|xᵢ−a| で始まる段落が表になった。2026-12-16）
                if line.startswith("```"):
                    fence = not fence
                if fence or not line.startswith("|") or (k > 1 and lines[k - 2].startswith("|")):
                    continue
                nxt = lines[k] if k < len(lines) else ""
                if not re.match(r"\|\s*:?-{3,}", nxt):
                    err.append(f"{rel}:{k}：行頭が「|」だが表の区切りの行（| --- |）が続かない（画面が表として読む。段落なら「|」で始めない）")
            fence = False
            for k, line in enumerate(lines, 1):   # 太字の中に行内の式を置かない。画面は太字の「**」と式を別々に読み、「**」がそのまま出た（第4章 4.3。2026-12-17 の iPhone の録画）
                if line.startswith("```"):
                    fence = not fence
                if fence:
                    continue
                plain = re.sub(r"\{\{[^}]*\}\}", "0", line)   # {{val:x ** 2}} の「**」は累乗で、太字ではない（数の置き場は 0 にして、太字の組をずらさない）
                for m in re.finditer(r"\*\*([^*]+?)\*\*", plain):
                    if "$" in m.group(1):
                        err.append(f"{rel}:{k}：太字の中に行内の式（$…$）がある（画面は「**」をそのまま出す。式を太字の外に出す）：{m.group(0)[:40]}")
            top = [b for b in blocks if not (b.kind == "line" and not b.text.strip())]
            seen_q: dict[str, int] = {}
            for b in top:   # 問いの印（issue 868 の S2-01）：どの問いにもあり、節の中で重ならない。番号を振り直しても替えない
                if b.kind == "container" and b.name == "check":
                    if not b.qid:
                        err.append(f"{rel}:{b.line}：問い「{b.title}」に印がない（題の後ろに {{#q数}}。節の中で使っていない数にする。"
                                   f"番号を振り直しても印は替えない）")
                    elif b.qid in seen_q:
                        err.append(f"{rel}:{b.line}：問いの印 {b.qid} が {seen_q[b.qid]} 行目の問いと重なる")
                    else:
                        seen_q[b.qid] = b.line
                    if ch.get("status") == "published" and qlocked and b.qid and b.qid not in qlocked.get(cid, {}).get(sid, []):
                        err.append(f"{rel}:{b.line}：公開した章の問いの印 {b.qid} が台帳 docs/book-qids.json にない"
                                   f"（python3 build/book.py --lock-ids で載せる。前に消した問いの印を使い回していないか確かめる）")
            for j, b in enumerate(top):
                if b.kind != "container" or b.name != "check":
                    continue
                nx = top[j + 1] if j + 1 < len(top) else None
                if not (nx and nx.kind == "container" and nx.name == "toggle"):
                    err.append(f"{rel}:{b.line}：問い「{b.title}」のすぐ後ろに答え（::: toggle）がない")
                    continue
    import stat_words
    for ch, sid, place, raw, _ in book_texts(book):   # 章の YAML の文（図の説明・goal・lead）も本文と同じ照らしに（S1-06。issue 868）
        if sid == "章の YAML":
            err += stat_words.errors(raw, f"content/textbook/{place}")
    return err


def section_title(ref: str) -> str | None:
    """CH-08#s-mean → 「第8章 8.2 算術平均」（ない章・節なら None）"""
    cid, _, sid = ref.partition("#")
    book = load_book()
    ch = next((x for x in (book or {}).get("chapters", []) if x["id"] == cid and x.get("status") != "planned"), None)
    if not ch:
        return None
    no = f"第{int(cid[3:5])}章"
    if not sid:
        return f"{no}「{ch['title']}」"
    sec = next((x for x in ch.get("sections") or [] if x.get("id") == sid), None)
    return f"{no} {sec.get('number', '')} {sec['title']}".replace("  ", " ") if sec else None


def section_url(base: str, ref: str) -> str:
    cid, _, sid = ref.partition("#")
    return f"{base.rstrip('/')}/?b={cid}" + (f"&bs={sid}" if sid else "")


def chapter_figures(c: Course) -> dict[str, dict]:
    """章の静止図（章の figures）。図の中の数は、章の本文にある数だけ（単元の図と同じ止め）"""
    book = load_book()
    out = {}
    for ch in (book or {}).get("chapters", []):
        if ch.get("status") == "planned" or not ch.get("figures"):
            continue
        body = "\n".join((_source(c, ch, s) or ("", ""))[1] for s in ch.get("sections") or [])
        for f in ch["figures"]:
            from datasets import expand_text
            # 図の注記の数も datasets から計算する（{{val:}}。手で書いた数がデータの変更に置いていかれない。第9章の独立審査 R9-09）
            out[f["id"]] = {"spec": f.get("spec") or {}, "caption": expand_text(f.get("caption", ""), f"{ch['id']}:{f['id']}"), "where": f"{ch['id']}:{f['id']}",
                            "source": body, "used_by": [ch["id"]]}
    return out


def _teaches(ch: dict) -> list[str]:
    """章が教える概念：節ごとの teaches があればその和、なければ章の teaches"""
    per = [t for s in ch.get("sections") or [] for t in (s.get("teaches") or [])]
    return list(dict.fromkeys(per)) if per else list(ch.get("teaches") or [])


def _id_errors(book: dict) -> list[str]:
    """公開した節の印が消えていないか（R-01）。消すなら章の moved に 古い印: 新しい印 を書く。
    台帳の側からも見る（レビュー v0.5 の V05-10）：台帳がない・台帳の章が目次から消えた・今ある節の印を moved の移行元にした、を止める"""
    if not IDS.exists():
        if any(ch.get("status") in ("draft", "published") for ch in book["chapters"]):
            return [f"教科書：節の印の台帳 {IDS.relative_to(ROOT)} がない（書いた章がある。python3 build/book.py --lock-ids で作る）"]
        return []
    locked = json.loads(IDS.read_text(encoding="utf-8"))
    err = []
    chapters = {ch["id"]: ch for ch in book["chapters"]}
    for cid in locked:
        if cid not in chapters:
            err.append(f"教科書：台帳にある章 {cid} が目次にない（公開した章の URL が切れる）")
    for ch in book["chapters"]:
        now = {s.get("id") for s in ch.get("sections") or []}
        moved = ch.get("moved") or {}
        for old, new in moved.items():
            if new not in now:
                err.append(f"教科書 {ch['id']}：moved の {old} の行き先 {new} が節にない")
            if old in now:
                err.append(f"教科書 {ch['id']}：moved の移行元 {old} は今ある節の印（その節の URL が別の節へ送られる）")
        err += _reused(ch["id"], now, locked)
        for sid in locked.get(ch["id"], []):
            if sid not in now and moved.get(sid) not in now:
                err.append(f"教科書 {ch['id']}：公開した節の印 {sid} がない（URL の bs が切れる）。章の moved に {sid}: 新しい印 を書く（R-01）")
    changed = renumbered(book, locked)
    if changed:
        err.append("教科書：" + "\n  ".join(renumber_lines(changed, number_places())))
    return err


def _reused(cid: str, now: set, locked: dict) -> list[str]:
    """消した節の印（台帳の番号が null）を、別の節に付け直していないか。昔の URL が別の話の節へ着く"""
    return [f"教科書 {cid}：節の印 {sid} は、前に消した節の印（台帳で null）。別の印にする（昔の URL が別の節へ着く）"
            for sid, no in (locked.get(cid) or {}).items() if no is None and sid in now]


def renumbered(book: dict, locked: dict) -> list[tuple[str, str, str, str]]:
    """台帳と番号が違う節：[（章, 節の印, 前の番号, 今の番号。消えて moved で送った節は「なし（→ 送り先）」）]。
    教科書の指しは {{sec:…}} なので付いてくるが、語・単元・ラボの設定などの「第7章7.7」は番号で書くので、前の番号が別の節を指す。
    章の番号そのものが変わるときは見ない（章の印が番号そのもの）"""
    out = []
    for ch in book["chapters"]:
        now = {s.get("id"): str(s.get("number")) for s in ch.get("sections") or []}
        moved = ch.get("moved") or {}
        for sid, old in (locked.get(ch["id"]) or {}).items():
            if old and sid in now and now[sid] != old:
                out.append((ch["id"], sid, old, now[sid]))
            elif old and sid not in now and moved.get(sid) in now:
                out.append((ch["id"], sid, old, f"なし（→ {moved[sid]} {now[moved[sid]]}）"))
    return out


# 番号だけの指しの読み方（同じ章の中の「7.2」）。押せる印を付ける所（mark_own_sections）と、番号を変えたときの一覧（number_places）が同じ読み方を使う。値（7.5人・約7.5）を外す。「答えは5.7で」のような指しも拾うので、_SECNUM より広い
_OWN_NO = re.compile(r"(?<![\d.章＝=≒÷×+\-−＋約])\d+\.[1-9]\d?(?![\d.⁰¹²³⁴⁵⁶⁷⁸⁹＝=≒÷×＋])(?!\s?" + r"(?:万円|千円|円|人|日|点|個|本|件|回|kg|g|cm|分|秒|倍|割|%|％|℃|℉|K|ポイント|番|年|歳|時間|m|度)" + ")")
# 章の番号の付いた指し。「第7章7.2・7.3」「第7章7.2〜7.4」の続きも読む
_CH_NO = section_refs.CH_NO


def number_places(files: dict[Path, str] | None = None) -> dict[str, list[str]]:
    """節の番号を手で書いた所：{番号: [「道:行」…]}。番号を変えたときに直す所の一覧に使う。
    教科書の原稿と章の YAML は番号だけの指しも、ほかの原本（語・単元・問題・ラボの設定など）は「第N章N.M」の形だけを読む。
    {{sec:…}} で書いた指しは番号が自動で付くので入らない。教科書では、部品にしていない同じ章の「7.2」だけが残る。
    値がたまたま同じ数の所も混ざる（どれを直すかは読んで決める）。YAML の注記と、節の番号の定義は数えない。files は試験の入口"""
    out: dict[str, list[str]] = {}
    files = files or {f: f.read_text(encoding="utf-8") for d in ("content", "tools") for f in sorted((ROOT / d).rglob("*"))
                      if f.suffix in (".md", ".yaml") and "node_modules" not in f.parts}
    for f, text in files.items():
        own = next((p for p in f.relative_to(ROOT).parts if f.is_relative_to(BOOK) and re.match(r"CH-\d+", p)), None)
        own = str(int(own[3:5])) if own else None
        raw = re.sub(r"\{\{(?!say:).*?\}\}|\$\$.*?\$\$|\$[^$\n]+\$", lambda m: "\n" * m.group(0).count("\n") or " ", text, flags=re.S)
        for i, line in enumerate(raw.splitlines(), 1):
            if f.suffix == ".yaml":
                line = re.sub(r"(^|\s)#\s.*$|\bnumber:\s*\"?[\d.]+\"?", "", line)
            got = set()
            for m in _CH_NO.finditer(line):
                got |= set(re.findall(r"\d+\.\d+", m.group(2))) if m.group(2) else {f"{m.group(3)}.{m.group(4)}"}
            if own:
                got |= {m.group(0) for m in _OWN_NO.finditer(line) if m.group(0).split(".")[0] == own}
                got |= {_secnum(m)[1] for m in _SECNUM.finditer(line)}
            for no in got:
                out.setdefault(no, []).append(f"{f.relative_to(ROOT)}:{i}")
    return out


def renumber_lines(changed: list[tuple[str, str, str, str]], places: dict[str, list[str]]) -> list[str]:
    out = ["台帳にある節の番号が変わった。{{sec:…}} で書いた指しは自動で付いてくる。番号を手で書いた残り（下の一覧）が別の節を指していないかを読んで直し、そのあと "
           "python3 build/book.py --accept-renumber で台帳の番号を書き直す（直し始めると、直した所もこの一覧に混ざる。初めの一覧を残しておく）"]
    for cid, sid, old, new in changed:
        at = places.get(old, [])
        out.append(f"{cid} {sid}：{old} → {new}。{old} と書いた行 {len(at)}" + (f"：{'・'.join(at)}" if at else ""))
    return out


def lock_ids(accept: bool = False) -> list[str]:
    """台帳を書き直す。すでにある節の番号が変わるときは、accept（--accept-renumber）でなければ書かずに、直す所の一覧を返す。
    同じ命令で番号も書き直すと、番号が変わった知らせごと消えて、古い番号が残ったまま通る"""
    book = load_book() or {"chapters": []}
    now = json.loads(IDS.read_text(encoding="utf-8")) if IDS.exists() else {}
    reused = [e for ch in book["chapters"] for e in _reused(ch["id"], {s.get("id") for s in ch.get("sections") or []}, now)]
    if reused:   # ここで書くと null が新しい番号で上書きされ、消した印だったことが分からなくなる
        return reused
    changed = renumbered(book, now)
    if changed and not accept:
        return renumber_lines(changed, number_places())
    for ch in book["chapters"]:
        if ch.get("status") != "planned":
            secs = {s["id"]: str(s["number"]) for s in ch.get("sections") or []}
            now[ch["id"]] = {sid: secs.get(sid) for sid in sorted(set(now.get(ch["id"], {})) | set(secs))}
    IDS.write_text(json.dumps(now, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    q = json.loads(QIDS.read_text(encoding="utf-8")) if QIDS.exists() else {}
    for ch in book["chapters"]:
        if ch.get("status") != "published":
            continue
        for sec in ch.get("sections") or []:
            raw = read_section(BOOK / ch["id"] / f"{sec['id']}.md")
            if raw is None:
                continue
            got = [b.qid for b in parse_blocks(raw)[0] if b.kind == "container" and b.name == "check" and b.qid]
            if got:
                q.setdefault(ch["id"], {})[sec["id"]] = sorted(set(q.get(ch["id"], {}).get(sec["id"], [])) | set(got), key=lambda x: int(x[1:]))
    QIDS.write_text(json.dumps(q, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return []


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
        if kind == "book":
            return section_title(arg) or arg
        return m.group(0)
    return re.sub(r"[ 　]+$", "", TOKEN.sub(tok, text))


def _fig_alt(c: Course, fid: str) -> str | None:
    """図の型が読み上げの代わりの文を作れれば、その文（figures.ALT。ない型は None で、画面は説明を読む）"""
    from figures import fig_alt, specs
    if "_fig_specs" not in c.__dict__:   # 図の設定は1回だけ集める（本文の図ごとに集め直すと遅い）
        c.__dict__["_fig_specs"] = specs(c)
    f = c.__dict__["_fig_specs"].get(fid)
    return fig_alt(f["spec"]) if f else None


def _fig_size(c: Course, fid: str) -> tuple[int, int] | None:
    """図の SVG の幅と高さ（width・height。なければ viewBox）"""
    from labs import fig_bytes
    try:
        head = fig_bytes(c, fid)[:600].decode("utf-8", "ignore")
    except Exception:
        return None
    w, h = re.search(r'\swidth="([0-9.]+)"', head), re.search(r'\sheight="([0-9.]+)"', head)
    if w and h:
        return round(float(w.group(1))), round(float(h.group(1)))
    vb = re.search(r'viewBox="[0-9.\-]+ [0-9.\-]+ ([0-9.]+) ([0-9.]+)"', head)
    return (round(float(vb.group(1))), round(float(vb.group(2)))) if vb else None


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

    fence: list | None = None   # コードの塊（```lang … ```。issue 760。build/bookcode.py）：[種類, 行]
    for b in blocks:
        if fence is not None:
            if b.kind == "line" and b.text.strip() == "```":
                from bookcode import split
                out.append(split(fence[0], fence[1]))
                fence = None
            else:
                fence[1].append(b.text)
            continue
        if b.kind == "line" and b.text.startswith("```"):
            from bookcode import LANGS
            lang = b.text[3:].strip()
            if lang not in LANGS:
                raise ValueError(f"コードの塊の種類 {lang!r} は {'・'.join(LANGS)} のどれか")
            flush()
            fence = [lang, []]
            continue
        if b.kind == "container":
            flush()
            out.append({"t": "box", "kind": b.name, "title": _plain_inline(c, b.title),
                        **({"id": b.qid} if b.name == "check" and b.qid else {}),
                        **({"concept": b.concept} if b.concept else {}), **({"hands": b.hands} if b.hands else {}),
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
                from datasets import expand_text
                item = {"t": "fig", "id": fid, "src": fig_url(base, fid, c), "caption": _plain_inline(c, expand_text(cap or f.get("caption", ""), fid))}
                dark = fig_url_dark(base, fid, c)
                if dark:
                    item["dark"] = dark
                alt = _fig_alt(c, fid)
                if alt:   # 読み上げの代わりの文（図の中の数まで言う。外部レビュー R11。kn-book 改訂10。issue 945）
                    item["alt"] = alt
                size = _fig_size(c, fid)
                if size:   # 図の大きさ（画面が読み込む前に場所をとる。遅れて届く図で読む所がずれない。#723・#724）
                    item["w"], item["h"] = size
                out.append(item)
            elif m and m.group(1) == "lab":
                flush()
                lid, _, pre = m.group(2).partition("@")
                p = ((c.labs[lid].get("presets") or {}).get(pre) or {}) if pre else {}
                item = {"t": "lab", "id": lid, "name": c.labs[lid].get("name", lid), "url": lab_url(base, c, m.group(2))}
                if p.get("task"):
                    item["task"] = _plain_inline(c, p["task"])
                # 動く図の形（知識ネットワークのラボへの参照と同じ play。kn-book 改訂6。#792）。画面は部品で描けるモードなら「触る」で開き、
                # 描けなければ url の HTML のラボを開く。目標（seek）・「つまり」（gist）・ハンズオン（hands）のある版は、それが HTML のラボにしかないので、
                # play を渡さず HTML のラボを開く（第17章 17.4 が、部品の一般のラボで開いていた。issue 1036）
                from network import play_of
                play = play_of(lid, pre or None, p) if pre and not {"seek", "gist"} & set(p.get("set") or {}) and not p.get("hands") else None
                if play:
                    item["play"] = play
                out.append(item)
            elif m and m.group(1) == "hands":   # 体験ノート（content/hands.yaml。kn-book 改訂11。issue 1085）
                flush()
                from hands import block
                out.append(block(m.group(2)))
            else:
                buf.append(_plain_inline(c, b.text))
    if fence is not None:
        raise ValueError(f"コードの塊（```{fence[0]}）が閉じていない")
    flush()
    return out


def _with_course(blocks: list[dict], course: str) -> list[dict]:
    """教科書の「つまり」の親の概念に教材名を付け、体験ノートには、その「つまり」の題（goal）と親の概念を渡す（箱の中も。issue 1085）"""
    def flat(bs):
        for b in bs:
            yield b
            yield from flat(b.get("blocks") or [])
    of = {}
    for b in flat(blocks):
        if b["t"] == "box" and b.get("concept"):
            b["concept"] = f"{course}:{b['concept']}"
            if b.get("hands"):
                of[b["hands"]] = b
    for b in flat(blocks):
        if b["t"] == "hands":
            b["concept"], b["goal"] = of[b["id"]]["concept"], of[b["id"]]["title"]
    return blocks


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
        if ch.get("status") == "planned" and _teaches(ch):   # 準備中の章も教える概念を出す（本文の章の参照から、今学べる単元へ案内する。#723）
            item["teaches"] = [f"{cid}:{x}" for x in _teaches(ch)]
        if ch.get("status") != "planned":
            item["version"] = ch.get("version", 1)
            item["goal"] = ch.get("goal", "")
            item["teaches"] = [f"{cid}:{x}" for x in _teaches(ch)]
            secs = []
            for sec in ch.get("sections") or []:
                head, body = _source(c, ch, sec, mark=True)
                title = sec.get("title") or re.sub(r"^\S+｜", "", _plain_inline(c, head)).strip()
                item_s = {"id": sec["id"], "title": title, "blocks": _with_course(_blocks(c, t, body), cid)}
                if sec.get("number"):   # 原本は number（YAML の no は真偽になる）、書き出しは no
                    item_s["no"] = str(sec["number"])
                for k in ("lead", "from"):
                    if sec.get(k):
                        item_s[k] = str(sec[k])
                secs.append(item_s)
            item["sections"] = secs
            if ch.get("practice"):
                item["practice"] = ch["practice"]
            if ch.get("moved"):
                item["moved"] = dict(ch["moved"])
        chapters.append(item)
    return {"schema": "kn-book-v1", "course": cid, "id": book["id"], "title": book["title"], "chapters": chapters}


def leftover_errors(data: dict) -> list[str]:
    """書き出しの文に、展開されなかった部品の記号（{{・}}）が残っていないか（数式の中の }} は除く）。
    2026-12-05 に「6}}人」が残った（#719）"""
    err = []

    def walk(o, where):
        if isinstance(o, dict):
            for k, v in o.items():
                walk(v, f"{where}/{k}")
        elif isinstance(o, list):
            for i, v in enumerate(o):
                walk(v, f"{where}/{i}")
        elif isinstance(o, str):
            plain = re.sub(r"\$\$.*?\$\$|\$[^$]*\$", "", o, flags=re.S)
            if "{{" in plain or "}}" in plain:
                m = re.search(r".{0,20}(\{\{|\}\}).{0,20}", plain)
                err.append(f"教科書の書き出し {where}：部品の記号が残っている …{m.group(0) if m else ''}…")
    walk(data, "")
    return err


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


if __name__ == "__main__":
    import sys
    if "--temae" in sys.argv:   # 手前の表（docs/production/11 の Z3）。食い違い（後ろの章・どこにも無い）を先に出す
        net = json.loads((ROOT / "out" / "site" / "net" / "stats2.json").read_text(encoding="utf-8"))
        rows = temae(load_book(), net["learning_order"])
        bad = [r for r in rows if r["状態"] in ("後ろの章", "どこにも無い")]
        print(f"手前の表：{len(rows)} 行（食い違い {len(bad)}）。build/build.py のあとで読む")
        for r in bad + [r for r in rows if r not in bad]:
            print(f"{r['状態']}\t{r['章']}\t{r['概念']} ← {r['前提']}（{r['教える章']}）")
        sys.exit(0)
    if "--lock-ids" in sys.argv or "--accept-renumber" in sys.argv:
        changed = renumbered(load_book() or {"chapters": []}, json.loads(IDS.read_text(encoding="utf-8")) if IDS.exists() else {})
        stop = lock_ids(accept="--accept-renumber" in sys.argv)
        if stop:
            print("❌ " + "\n  ".join(stop))
            sys.exit(1)
        for cid, sid, old, new in changed:
            print(f"番号を書き直した：{cid} {sid} {old} → {new}")
        print(f"節の印と番号を固定した：{IDS.relative_to(ROOT)}")
