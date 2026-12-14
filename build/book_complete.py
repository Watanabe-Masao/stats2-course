"""教科書の生成物が、原本の章（予定でない章）と節をすべて持つか（外の試験の点検 2026-12-13 の A12。issue 868）。

確かめる対象：画面の候補の試験（knowledge-net の book-candidate.spec.ts）に渡す生成物に、原本の章・節が欠けていない。
想定する故障：生成物がない・書き出しで章や節が落ちる。候補の試験は生成物の章から期待を作るので、欠けても通る。
見つけ方：原本（content/textbook/book.yaml と章の YAML）の予定でない章と、その節の id の集まりを、生成物と比べる。
使い方：python3 build/book_complete.py out/site/book/stats2.json（欠けがあれば理由を出して終了コード 1）
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def missing(book_json: Path) -> list[str]:
    from book import load_book
    if not book_json.exists():
        return [f"教科書の生成物 {book_json} がない（python3 build/build.py で作る）"]
    got = {c["id"]: {s["id"] for s in c.get("sections") or []} for c in json.loads(book_json.read_text(encoding="utf-8"))["chapters"]}
    err = []
    for ch in load_book()["chapters"]:
        if ch.get("status") == "planned":
            continue
        if ch["id"] not in got:
            err.append(f"生成物に章 {ch['id']} がない")
            continue
        lack = sorted({s["id"] for s in ch.get("sections") or [] if s.get("status") != "planned"} - got[ch["id"]])
        if lack:
            err.append(f"生成物の {ch['id']} に節 {'・'.join(lack)} がない")
    return err


if __name__ == "__main__":
    e = missing(Path(sys.argv[1]))
    for x in e:
        print(f"❌ {x}", file=sys.stderr)
    if not e:
        print("✅ 教科書の生成物は、原本の章と節をすべて持つ")
    sys.exit(1 if e else 0)
