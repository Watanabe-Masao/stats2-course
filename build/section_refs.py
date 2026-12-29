#!/usr/bin/env python3
"""教科書の章と節を ID で指す部品 {{sec:…}} を、番号の字に開く（issue 1066 の続き）。

本文に「第7章7.7」と手で書くと、途中に節を足したときに別の節を指す。書き手は節の ID を書き、番号の字はここで付ける。
- {{sec:CH-07#s-qual}} → 第7章7.7（ほかの章）
- {{sec:s-qual}} → 7.7（同じ章）
- {{sec:CH-07#s-qual|no}} → 7.7（ほかの章の番号だけ。「第7章7.2・7.3」の2つ目に使う）

教科書の原稿と章の YAML を読む所は、必ず read_text か open_refs を通す。通さずに読むと、番号の指しを見る検査が何も読まずに通る。
節の題まで出す {{book:…}}（単元から章を指す。render_notion.py）とは別の部品"""
from __future__ import annotations

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
BOOK = ROOT / "content" / "textbook"
SEC = re.compile(r"\{\{sec:(?:(CH-\d+)#)?([a-z0-9-]+)(\|no)?\}\}")
# 章の番号の付いた指し。「第7章7.2・7.3」「第7章7.2〜7.4」の続きも読む
CH_NO = re.compile(r"第(\d+)章の?\s?(\d+\.\d+(?:\s?[・、〜～と]\s?\d+\.\d+)*)|第(\d+)章の?(\d+)節")
# 手で書いた指しの止めが読む形。CH_NO のほかに「7章7.7」「第7・8章7.7」「第7章の第7節」と、括弧の中が同じ章の番号の「第7章（7.7）」も拾う
# （「第8章（3.5点の例）」は値なので拾わない）
HAND = re.compile(CH_NO.pattern + r"|\d+章(?:\s?の)?\s?(?:\d+\.\d+|第?\d+節)|(?P<c>\d+)章\s?[（(](?P=c)\.\d+")

_cache: dict[str, str] | None = None


def section_numbers() -> dict[str, str]:
    """「CH-07#s-qual」→「7.7」。目次と同じ章の YAML の sections から読む（予定の節 planned_sections は指せない）"""
    global _cache
    if _cache is None:
        got = {}   # 途中で YAML が読めずに落ちたとき、半分の表を残さない（残すと、次から部品のまま通る）
        for f in sorted(BOOK.glob("CH-*.yaml")):
            for s in (yaml.safe_load(f.read_text(encoding="utf-8")) or {}).get("sections") or []:
                if s.get("id") and s.get("number"):
                    got[f"{f.stem}#{s['id']}"] = str(s["number"])
        _cache = got
    return _cache


def open_refs(text: str, own: str | None) -> str:
    """{{sec:…}} を番号の字に開く。own はこの文のある章（CH-07）。行き先のない部品はそのまま残す（errors が場所を言って止める）"""
    if "{{sec:" not in text:
        return text
    nums = section_numbers()

    def one(m):
        no = nums.get(f"{m.group(1) or own}#{m.group(2)}")
        if no is None:
            return m.group(0)
        return no if not m.group(1) or m.group(3) else f"第{int(m.group(1)[3:])}章{no}"
    return SEC.sub(one, text)


def open_tree(o, own: str | None):
    """YAML を読んだあとの値の中の文を、全部開く"""
    if isinstance(o, dict):
        return {k: open_tree(v, own) for k, v in o.items()}
    if isinstance(o, list):
        return [open_tree(v, own) for v in o]
    return open_refs(o, own) if isinstance(o, str) else o


def own_chapter(f: Path) -> str | None:
    """原稿の道 → その章（content/textbook/CH-07/s-qual.md も CH-07.yaml も CH-07）"""
    return next((m.group(0) for p in (f.stem, f.parent.name) if (m := re.fullmatch(r"CH-\d+", p))), None)


def read_text(f: Path) -> str:
    """教科書の原稿・章の YAML を、指しを番号に開いて読む"""
    return open_refs(f.read_text(encoding="utf-8"), own_chapter(f))


def sources() -> list[Path]:
    return sorted(BOOK.glob("CH-*/*.md")) + sorted(BOOK.glob("CH-*.yaml"))


def _plain(f: Path, line: str) -> str:
    return re.sub(r"(^|\s)#\s.*$", "", line) if f.suffix == ".yaml" else line   # YAML の注記は作る側のメモ


def errors(files: dict[Path, str] | None = None) -> list[str]:
    """原稿の指しの書き方：行き先のない {{sec:…}} と、章の番号を手で書いた「第7章7.7」を止める。
    同じ章の「7.7」は値の 7.7 と見分けられないので、止めずに notices で知らせる。
    files は試験で1か所だけ替えて読ませるための入口"""
    nums = section_numbers()
    err = []
    for f, text in (files or {f: f.read_text(encoding="utf-8") for f in sources()}).items():
        own = own_chapter(f)
        for i, line in enumerate(text.splitlines(), 1):
            line = _plain(f, line)
            where = f"{f.relative_to(ROOT)}:{i}"
            for m in re.finditer(r"\{\{sec:[^}]*\}\}", line):
                k = SEC.fullmatch(m.group(0))
                if not k:
                    err.append(f"{where}：{m.group(0)} の形が読めない（{{{{sec:CH-07#s-qual}}}} か、同じ章なら {{{{sec:s-qual}}}}）")
                elif f"{k.group(1) or own}#{k.group(2)}" not in nums:
                    err.append(f"{where}：{m.group(0)} の節がない（章の YAML の sections の id で書く。消した節は、文に合う今の節を選んで書き直す）")
                elif k.group(1) == own and not k.group(3):
                    err.append(f"{where}：{m.group(0)} は同じ章の節（章を付けずに {{{{sec:{k.group(2)}}}}} と書く）")
            if "sec:" in re.sub(r"\{\{sec:[^}]*\}\}", "", line):   # 波括弧を1つ落とすと部品と読めず、字のまま読む人に出る
                err.append(f"{where}：「sec:」が部品の形になっていない（波括弧は2つずつ。{{{{sec:s-qual}}}}）")
            for m in HAND.finditer(line):
                err.append(f"{where}：「{m.group(0)}」と節の番号を手で書いている（節を足すと別の節を指す。{{{{sec:CH-xx#節の id}}}} で書く）")
    return err


def notices() -> list[str]:
    """同じ章の節の番号と同じ数を、手で書いた所。値の 7.7 と見分けられないので、止めずに知らせる"""
    from book import number_places
    nums = section_numbers()
    out = []
    for f in sources():
        mine = {v for k, v in nums.items() if k.startswith(f"{own_chapter(f)}#")}
        out += [f"{at}：{no}" for no, ats in number_places({f: f.read_text(encoding="utf-8")}).items() if no in mine for at in ats]
    return out


def places(target: str) -> list[tuple[str, str]]:
    """この節を {{sec:…}} か {{book:…}} で指している所：[（道:行, その行の文）]。節の話を移す・大きく書き直すときに読む"""
    cid, _, sid = target.partition("#")
    out = []
    for f in sorted(p for p in (ROOT / "content").rglob("*") if p.suffix in (".md", ".yaml")):
        own = own_chapter(f) if f.is_relative_to(BOOK) else None
        for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            hit = any((m.group(1) or own) == cid and m.group(2) == sid for m in SEC.finditer(line))
            if hit or re.search(r"\{\{book:" + re.escape(target) + r"\}\}", line):
                out.append((f"{f.relative_to(ROOT)}:{i}", open_refs(line.strip(), own)))
    return out


if __name__ == "__main__":
    import sys
    if len(sys.argv) != 2 or sys.argv[1] not in section_numbers():
        print("使い方：python3 build/section_refs.py CH-07#s-qual（この節を指している所を出す）")
        if len(sys.argv) == 2:
            print(f"❌ {sys.argv[1]} という節がない")
        sys.exit(1)
    got = places(sys.argv[1])
    print(f"{sys.argv[1]}（{section_numbers()[sys.argv[1]]}）を指している行 {len(got)}")
    for w, t in got:
        print(f"{w}\t{t}")
