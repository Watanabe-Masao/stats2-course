"""語の札の旧新の比べ（#941 の 0。審査の対象を固定する）。

旧＝画面の字の一致（knowledge-net の termsIn：概念の名前〔2字以上〕を長い順に、文の頭から重ならずに当てる。自分は除く）。
新＝公開データの words（build が教科書と同じ辞書・決まりで決めた札）。

数える単位は2つ：
- 札（画面の1つの札の並び＝「札の行」ごとの、概念 id の集合の差）。画面は「つまり＋定義（なければ定義1文）」を1つの行に並べる
  （knowledge-net の Detail.tsx）。原理・例・反例・誤解の組ごと・単元のゴールは1行ずつ。PR 937 の説明の 365／85 はこの単位で、単元のゴールを除いた数。
  ただし PR の途中の版で数えた値で、マージした版（複合語の確率点・確率関数と、長い語を先にする直しのあと）は 363／84（#941）
- 出現（文の中で語が当たった回数）。同じ id が1行に2回出ても札は1つ

使い方：python3 build/net_words_diff.py [公開データ（既定 out/site/net/stats2.json）] [--csv 出力（既定 out/net-words-diff.csv）]
CSV は審査票の形（#941 の 03 の欄）：owner・row・change・id・name・旧の当たった語・新の当たった語・文。判定と根拠は空で出す。
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def old_hits(names: list[tuple[str, str]], text: str, self_id: str | None) -> list[tuple[str, str]]:
    """termsIn と同じ当て方。(語, id) を出た順に（重なりも残す）"""
    out, i = [], 0
    while i < len(text):
        h = next((n for n in names if text.startswith(n[0], i)), None)
        if not h:
            i += 1
            continue
        if h[1] != self_id:
            out.append(h)
        i += len(h[0])
    return out


def rows(net: dict, with_units: bool = True):
    """札の行：(owner, row, 文, 新の id の並び)"""
    for c in net["concepts"]:
        w = c.get("words") or {}
        lead = c.get("definition") or c.get("short")
        yield (c["id"], "gist+definition", f"{c.get('gist') or ''} {lead or ''}",
               (w.get("gist") or []) + (w.get("definition" if c.get("definition") else "short") or []))
        for k in ("principle", "example", "counterexample"):
            if c.get(k):
                yield c["id"], k, c[k], w.get(k) or []
        for i, m in enumerate(c.get("misconceptions") or []):
            yield c["id"], f"misconceptions.{i}", f"{m['misconception']} {m['correction']}", ((w.get("misconceptions") or [])[i:i + 1] or [[]])[0]
    if with_units:
        for u in net["course"].get("units") or []:
            if u.get("goal"):
                yield u["id"], "goal", u["goal"], (u.get("words") or {}).get("goal") or []


def compare(net: dict, with_units: bool = True) -> dict:
    names = sorted([(c["name"], c["id"]) for c in net["concepts"] if len(c["name"]) >= 2], key=lambda x: -len(x[0]))
    name = {c["id"]: c["name"] for c in net["concepts"]}
    out = {"added": [], "removed": [], "kept": 0, "old_occ": 0}
    for owner, row, text, new in rows(net, with_units):
        self_id = owner if owner in name else None
        hits = old_hits(names, text, self_id)
        out["old_occ"] += len(hits)
        old = list(dict.fromkeys(g for _, g in hits))
        new = [g for g in dict.fromkeys(new) if g != self_id]
        for g in new:
            if g in old:
                out["kept"] += 1
            else:
                out["added"].append((owner, row, g, name.get(g, g), "", text))
        for g in old:
            if g not in new:
                out["removed"].append((owner, row, g, name.get(g, g), "・".join(sorted({s for s, x in hits if x == g})), text))
    return out


def main(argv: list[str]) -> int:
    args = list(argv[1:])
    dst = ROOT / "out" / "net-words-diff.csv"
    if "--csv" in args:
        i = args.index("--csv")
        dst = Path(args[i + 1])
        del args[i:i + 2]
    src = Path(args[0]) if args else ROOT / "out" / "site" / "net" / "stats2.json"
    net = json.loads(src.read_text(encoding="utf-8"))
    r = compare(net, with_units=False)
    ru = compare(net, with_units=True)
    print(f"札の単位（概念の行だけ。PR 937 と同じ数え方）：追加 {len(r['added'])}・削除 {len(r['removed'])}・同じ {r['kept']}")
    print(f"札の単位（単元のゴールも）：追加 {len(ru['added'])}・削除 {len(ru['removed'])}・同じ {ru['kept']}")
    print(f"旧の出現（字の一致で当たった回数。単元のゴールも）：{ru['old_occ']}")
    for k, lab in (("added", "追加"), ("removed", "削除")):
        top = Counter(x[3] for x in ru[k]).most_common(8)
        print(f"  {lab}の多い語：" + "・".join(f"{n} {v}" for n, v in top))
    dst.parent.mkdir(parents=True, exist_ok=True)
    with dst.open("w", encoding="utf-8", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["owner", "row", "change", "id", "name", "old_surface", "text", "decision", "reason"])
        for k, lab in (("added", "追加"), ("removed", "削除")):
            for owner, row, g, n, s, text in ru[k]:
                wr.writerow([owner, row, lab, g, n, s, text, "", ""])
    print(f"審査票：{dst.relative_to(ROOT) if dst.is_relative_to(ROOT) else dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
