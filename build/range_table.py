"""範囲表の写し（content/range/）が指す先が、原本にあるかを確かめる（issue 821 の段0 の下書き。渡辺さん 2026-12-12）。

範囲表の写しは、語ごとに教える概念（概念：TERM-…）と、扱う章（扱う章：「CH-01 s-word …」）を持つ。原本の側で概念や節の id が
変わったり、節を planned_sections から sections へ移すときに id がずれたりすると、写しの指す先が切れて誰も気づかない。
ここでは指す先が無いものを止める（意味が合っているかは見ない。それは人が見る段。issue 821）。
- 概念：terms.yaml にある id か
- 扱う章：目次（index.yaml）にある章か。節 id は、その章の sections か planned_sections（まだ原稿のない節。CH-01）にあるか
- 扱う章がない語（docs/production/11 の Z1。扱わない語は「扱わない（理由）」と書く）
"""
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
RANGE = ROOT / "content" / "range"
BOOK = ROOT / "content" / "textbook"
WHERE = re.compile(r"^(CH-\d+)(?:\s+(s-[a-z0-9-]+))?")


def _sections(ch_file: Path) -> set[str]:
    y = yaml.safe_load(ch_file.read_text(encoding="utf-8")) or {}
    return {s.get("id") for k in ("sections", "planned_sections") for s in (y.get(k) or [])}


def errors(term_ids: set[str], index: dict | None = None) -> list[str]:
    index = index or yaml.safe_load((BOOK / "index.yaml").read_text(encoding="utf-8"))
    chapters = {c["id"]: c for c in index.get("chapters") or []}
    secs: dict[str, set[str]] = {}
    err = []
    for f in sorted(RANGE.glob("*.yaml")):
        for e in yaml.safe_load(f.read_text(encoding="utf-8")) or []:
            where = f"{f.name} no.{e.get('no')}（{e.get('語')}）"
            for t in e.get("概念") or []:
                if t not in term_ids:
                    err.append(f"{where}：概念 {t} が terms.yaml にない")
            w = e.get("扱う章")
            if not w:   # 全部の語に扱う章を書く（docs/production/11 の Z1。扱わない語は「扱わない（理由）」と書く）
                err.append(f"{where}：扱う章がない（「CH-xx …」か、扱わないなら「扱わない（理由）」と書く）")
                continue
            if str(w).startswith("扱わない（"):
                continue
            m = WHERE.match(str(w))
            if not m:
                err.append(f"{where}：扱う章「{w}」は「CH-xx s-節id …」の形で書く")
                continue
            ch, sec = m.group(1), m.group(2)
            if ch not in chapters:
                err.append(f"{where}：扱う章 {ch} が目次（index.yaml）にない")
                continue
            if sec:
                if ch not in secs:
                    file = chapters[ch].get("file")
                    secs[ch] = _sections(BOOK / file) if file else set()
                if sec not in secs[ch]:
                    err.append(f"{where}：節 {ch} {sec} が {ch} の sections にも planned_sections にもない")
    return err


if __name__ == "__main__":
    t = yaml.safe_load((ROOT / "content" / "terms.yaml").read_text(encoding="utf-8"))
    ids = {x["id"] for x in (t["terms"] if isinstance(t, dict) else t) if isinstance(x, dict) and "id" in x}
    e = errors(ids)
    print("\n".join(e) or "範囲表の写しの指す先：なし（全部ある）")
