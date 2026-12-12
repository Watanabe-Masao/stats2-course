"""教科書の語の結びの一覧（issue 821 の段0。読むだけで、結びは変えない）。

生成した out/site/book/stats2.json から、章ごとに「どの語が、どの概念に、何か所で結ばれたか」と、前後2字を並べる。
語の結びを字の一致から ID で指す形へ移す（段3）前に、今の結びを章ごとに見て、意味の違う結び（R6Z-01・R8Z-01・R9Z-14 など）を拾うため。
印（目印。止めない）：
  数字の直後  … 「2度数えて」の「度数」（R6Z-01）の形
  総称の語    … 同じ語が、章の中で別の意味でも使われやすい語（平均・割合・倍率・範囲・独立・度数）

使い方：python3 build/build.py のあとで python3 build/link_list.py [章ID…]（out/link_list.md に書き、要約を出す）
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOOK = ROOT / "out" / "site" / "book" / "stats2.json"
OUT = ROOT / "out" / "link_list.md"
LINK = re.compile(r"\[\[stats2:(TERM-[^|\]]+)\|([^\]]+)\]\]")
GENERIC = {"平均", "割合", "倍率", "範囲", "独立", "度数"}


def _strip(s: str) -> str:
    return LINK.sub(lambda m: m.group(2), s)


def rows(chapter: dict):
    """(節, 概念, 語, 前2字, 後2字) を返す。前後は結びを外した字で見る"""
    for sec in chapter.get("sections", []):
        text = json.dumps(sec, ensure_ascii=False)
        for m in LINK.finditer(text):
            before = _strip(text[max(0, m.start() - 40):m.start()])[-2:]
            after = _strip(text[m.end():m.end() + 40])[:2]
            yield sec.get("id", "?"), m.group(1), m.group(2), before, after


def main(only: list[str]) -> int:
    if not BOOK.exists():
        print("先に python3 build/build.py を走らせる（out/site/book/stats2.json がない）")
        return 1
    book = json.loads(BOOK.read_text(encoding="utf-8"))
    lines = ["# 教科書の語の結びの一覧（読むだけ。issue 821 の段0）", ""]
    for ch in book["chapters"]:
        if only and ch["id"] not in only:
            continue
        rs = list(rows(ch))
        by = defaultdict(list)
        for r in rs:
            by[(r[1], r[2])].append(r)
        marks = Counter()
        lines += [f"## {ch['id']}（結び {len(rs)} か所・{len({r[1] for r in rs})} 語）", "",
                  "| 概念 | 語 | か所 | 印 | 例（前2字〔語〕後2字・節） |", "| --- | --- | --- | --- | --- |"]
        for (tid, word), rr in sorted(by.items(), key=lambda kv: (-len(kv[1]), kv[0])):
            ms = set()
            if any(re.search(r"[0-9０-９]$", r[3]) for r in rr):
                ms.add("数字の直後")
            if word in GENERIC:
                ms.add("総称の語")
            marks.update(ms)
            ex = "、".join(f"{r[3]}〔{r[2]}〕{r[4]}・{r[0]}" for r in rr[:3])
            lines.append(f"| {tid} | {word} | {len(rr)} | {'・'.join(sorted(ms))} | {ex} |")
        lines.append("")
        print(f"{ch['id']}：結び {len(rs)} か所・{len({r[1] for r in rs})} 語。印 {dict(marks) or 'なし'}")
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"→ {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
