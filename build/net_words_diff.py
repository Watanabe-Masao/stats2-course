"""語の札の旧新の比べ（#941 の 0。審査の対象を固定する）。

旧＝画面の字の一致（knowledge-net の termsIn：概念の名前〔2字以上〕を長い順に、文の頭から重ならずに当てる。自分は除く）。
新＝公開データの words（build が教科書と同じ辞書・決まりで決めた札）。

数える単位は2つ：
- 札（画面の1つの札の並び＝「札の行」ごとの、概念 id の集合の差）。画面は「つまり＋定義（なければ定義1文）」を1つの行に並べる
  （knowledge-net の Detail.tsx）。原理・例・反例・誤解の組ごと・単元のゴールは1行ずつ。PR 937 の説明の 365／85 はこの単位で、単元のゴールを除いた数。
  ただし PR の途中の版で数えた値で、マージした版（複合語の確率点・確率関数と、長い語を先にする直しのあと）は 363／84（#941）
- 出現（文の中で語が当たった回数）。同じ id が1行に2回出ても札は1つ

使い方：python3 build/net_words_diff.py [公開データ（既定 out/site/net/stats2.json）] [--csv 出力（既定 out/net-words-diff.csv）]
CSV は審査票：番号・追加か削除・持ち主（id と名前）・札の行・当たった語・札の概念（id・名前・定義1文）・語のまわり・文全体。判定と根拠は空で出す。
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


ROW_FIELDS = {"gist+definition": ("gist", "definition", "short"), "goal": ("goal",)}


def new_surfaces(net: dict) -> dict:
    """新の札が当たった語：{(owner, row): {id: {語}}}（build の net_parse。build と同じ辞書・決まり）"""
    sys.path.insert(0, str(ROOT / "build"))
    from model import load_course
    import book_terms
    parsed, errs = book_terms.net_parse(load_course(), net)
    if errs:
        raise SystemExit("\n".join(errs))
    out: dict = {}
    for p in parsed:
        f = p["field"]
        row = "gist+definition" if f in ROW_FIELDS["gist+definition"] else f
        for s, g, _ in p["hits"]:
            out.setdefault((p["owner"], row), {}).setdefault(g, set()).add(s)
    return out


def context(text: str, surfaces: set[str], width: int = 18) -> str:
    """当たった語のまわり（最初の1か所。語を【】で囲む）"""
    for s in sorted(surfaces, key=len, reverse=True):
        i = text.find(s)
        if i >= 0:
            return f"{text[max(0, i - width):i]}【{s}】{text[i + len(s):i + len(s) + width]}"
    return ""


def lead(c: dict) -> str:
    return c.get("short") or c.get("definition") or (c.get("heading_of") or {}).get("correspondence") or ""


def compare(net: dict, with_units: bool = True, surfaces: dict | None = None) -> dict:
    names = sorted([(c["name"], c["id"]) for c in net["concepts"] if len(c["name"]) >= 2], key=lambda x: -len(x[0]))
    name = {c["id"]: c["name"] for c in net["concepts"]}
    name.update({u["id"]: f"単元 {u.get('number', '')} {u.get('title', '')}".strip() for u in net["course"].get("units") or []})
    defs = {c["id"]: lead(c) for c in net["concepts"]}
    out = {"added": [], "removed": [], "kept": 0, "old_occ": 0}
    for owner, row, text, new in rows(net, with_units):
        self_id = owner if owner in defs else None
        hits = old_hits(names, text, self_id)
        out["old_occ"] += len(hits)
        old = list(dict.fromkeys(g for _, g in hits))
        new = [g for g in dict.fromkeys(new) if g != self_id]
        base = {"owner": owner, "owner_name": name.get(owner, owner), "row": row, "text": text}
        for g in new:
            if g in old:
                out["kept"] += 1
            else:
                sf = ((surfaces or {}).get((owner, row)) or {}).get(g, set())
                out["added"].append({**base, "change": "追加", "id": g, "name": name.get(g, g), "def": defs.get(g, ""),
                                     "surface": "・".join(sorted(sf)), "context": context(text, sf)})
        for g in old:
            if g not in new:
                sf = {s for s, x in hits if x == g}
                out["removed"].append({**base, "change": "削除", "id": g, "name": name.get(g, g), "def": defs.get(g, ""),
                                       "surface": "・".join(sorted(sf)), "context": context(text, sf)})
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
    sf = new_surfaces(net)
    r = compare(net, with_units=False, surfaces=sf)
    ru = compare(net, with_units=True, surfaces=sf)
    print(f"札の単位（概念の行だけ。PR 937 と同じ数え方）：追加 {len(r['added'])}・削除 {len(r['removed'])}・同じ {r['kept']}")
    print(f"札の単位（単元のゴールも）：追加 {len(ru['added'])}・削除 {len(ru['removed'])}・同じ {ru['kept']}")
    print(f"旧の出現（字の一致で当たった回数。単元のゴールも）：{ru['old_occ']}")
    for k, lab in (("added", "追加"), ("removed", "削除")):
        top = Counter(x["name"] for x in ru[k]).most_common(8)
        print(f"  {lab}の多い語：" + "・".join(f"{n} {v}" for n, v in top))
    cols = ["no", "change", "owner", "owner_name", "row", "surface", "id", "name", "def", "context", "text", "decision", "reason"]
    dst.parent.mkdir(parents=True, exist_ok=True)
    with dst.open("w", encoding="utf-8-sig", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(cols)
        for n, x in enumerate(ru["added"] + ru["removed"], 1):
            wr.writerow([n] + [x.get(k, "") for k in cols[1:]])
    print(f"審査票：{dst.relative_to(ROOT) if dst.is_relative_to(ROOT) else dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
