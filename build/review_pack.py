"""塊ごとの外部の独立レビューに渡す束を作る（docs/production/11 の Z5。渡辺さん 2026-12-16「区切りの外部の独立レビューは
ブロックごとにできるように準備を」）。

使い方：python3 build/build.py のあとで
    python3 build/review_pack.py BLK-A [--out 出力のフォルダ] [--issues 901,902]
出力（既定は out/review/<塊>-<コミット>/ と同じ名前の zip）：
- 00_依頼文.md：塊・版・章・役の順（docs/production/06 の決まり：役ごとに別の会話、答えは数学役から）・決まっていること・当てること
- 01_本文_CH-xx.md：書いた章の本文（公開の書き出しから。〈語〉はカードの出る語。問いの答えは抜く）。予定の章は 01_目標_CH-xx.md（目標・中心の問い・教える概念・手前の表の行）
- 02_答え.md：問いの答え（数学役から開く）
- 03_語のカード.md：本文で〈語〉にした概念のカード（名前・定義1文・別名）
- 04_塊の確かめ.md：塊の目標、通して確かめること（index.yaml の blocks の checks）、手前の表の食い違い、語と記号の台帳の行
- 05_issue_<番号>.md：--issues で渡した issue の本文とコメント（gh が使えるときだけ。塊の票・T01 を入れる）
- figs/：本文の図の SVG（明るい表示と暗い表示）
確かめられないこと：画面の見た目（実機は別に見る）、本文の外の単元・問題（必要なら依頼文で原本のブランチを指す）
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "build"))

import book  # noqa: E402

ANSWER = re.compile(r"^答え")


def _md(t: str, used: set[str]) -> str:
    def rep(m):
        i, w = m.group(1), m.group(2)
        if i.startswith("book:"):
            return f"{w}〔章へのリンク〕"
        used.add(i)
        return f"〈{w}〉"
    return re.sub(r"\[\[([^|\]]+)\|([^\]]+)\]\]", rep, t)


def chapter_text(ch: dict, used: set[str], figs: list[str]) -> tuple[str, str]:
    """書いた章の本文と答え（答えの toggle は本文から抜いて、答えの側へ）"""
    body = [f"# {ch['id']} {ch['title']}\n", f"読み終えたら言えること：{ch.get('goal', '')}\n"]
    ans = [f"# {ch['id']} の答え\n"]

    def blocks(bs, out, last_q):
        for b in bs:
            t = b["t"]
            if t in ("md", "note"):
                out.append(_md(b["md"], used) + "\n")
            elif t == "box":
                title = b.get("title", "")
                if b.get("kind") == "toggle" and ANSWER.match(title):
                    ans.append(f"\n## {last_q[0]}：{title}\n")
                    blocks(b.get("blocks") or [], ans, last_q)
                    out.append(f"［{title}は 02_答え.md の「{last_q[0]}」］\n")
                    continue
                if b.get("kind") == "check":
                    last_q[0] = f"{ch['id']} {title}"
                out.append(f"\n【{b.get('kind')}：{title}】\n")
                blocks(b.get("blocks") or [], out, last_q)
                out.append("【ここまで】\n")
            elif t == "fig":
                figs.append(b["id"])
                out.append(f"\n［図 {b['id']}（figs/{b['id']}.svg）］{_md(b.get('caption', ''), used)}\n")
            elif t == "code":
                out.append(f"\n```{b.get('lang', '')}\n{b.get('code', '')}\n```\n")
            elif t == "lab":
                out.append(f"\n［動く図（任意）：{b.get('name', '')}］\n")
    for s in ch.get("sections") or []:
        body.append(f"\n## {s.get('no', s.get('number', ''))} {s['title']}\n" + (f"（{s['lead']}）\n" if s.get("lead") else ""))
        blocks(s.get("blocks") or [], body, [""])
    return "\n".join(body), "\n".join(ans)


def planned_text(ch: dict, rows: list[dict]) -> str:
    out = [f"# {ch['id']} {ch['title']}（予定の章。本文はまだない）\n",
           f"- 目標：{ch.get('goal', '')}", f"- 中心の問い：{ch.get('question', '')}",
           f"- 教える概念：{'・'.join(book._teaches(ch)) or 'なし'}"]
    if ch.get("cases"):
        out += ["- 解く問題の一覧："] + [f"  - {c}" for c in ch["cases"]]
    mine = [r for r in rows if r["章"] == ch["id"]]
    if mine:
        out += ["", "| 教える概念 | 前提 | 状態 | 教える章 |", "|---|---|---|---|"]
        out += [f"| {r['概念']} | {r['前提']} | {r['状態']} | {r['教える章']} |" for r in mine]
    return "\n".join(out) + "\n"


def request(blk: dict, chs: list[dict], sha: str, files: list[str]) -> str:
    written = [c for c in chs if c.get("status") != "planned"]
    roles = (
        "役ごとに、**別々の新しい会話**に分ける。前の役の結果は、次の役に渡さない（最後の整合役だけが全部を読む）。\n\n"
        "1. **初読役**：`01_` と `03_` と `figs/` だけを読む。前から順に読み、止まった所・読み返した所・自分の知識で補った所を、節と本文の引用で書く。"
        "章末の問いに自分で答えてから `02_答え.md` を開いて照らす\n"
        "2. **適用役**：`01_` と `03_` と `figs/` だけを読む。章の言い方を、自分で作った別の場面（売上・得点・待ち時間・アンケートなど）に当て、"
        "転移の課題を3つ以上、答えを先に固めてから解く\n"
        "3. **数学役**：ここで初めて `02_答え.md` と原本（下の版）を開く。本文・図・答え・カードの数を、原稿の式を写さずに自分で計算し直し、主張ごとに向き・条件・反例を当てる\n"
        "4. **整合役**：1〜3 の記録と `04_塊の確かめ.md` を読み、本文・答え・カード・図の4つの面と、塊の中の章どうしで、同じ主張・語・記号がそろっているかを見る\n"
    ) if written else (
        "本文はまだない（予定の章の目標・中心の問い・教える概念と、制作票）。**設計の審査**として、次を見る。\n\n"
        "1. 目標と中心の問いが、判定できる動詞で書かれ、塊の目標につながるか\n"
        "2. 手前の表（`04_` と各 `01_目標`）：教える概念の前提が、前の章か章の中の補いにあるか\n"
        "3. 公開済みの章の言い方（制作票の語の台帳）と食い違わないか\n"
        "4. 範囲表の語の受け持ちに、抜けと重なりがないか\n"
    )
    return f"""# {blk['id']}「{blk['title']}」外部の独立レビューの依頼

あなたは **AI のレビュー役** で、実在の読者・専門家の観察ではない。記録にもそう書く。**教材は直さない**（指摘の記録だけ。直すかは渡辺さんが決める）。

- 教材：stats2-course **{sha}**（https://github.com/Watanabe-Masao/stats2-course/tree/{sha}）。章の原本は content/textbook/、例のデータと成り立つ条件は content/datasets.yaml
- 塊の目標：{blk.get('goal', '')}
- 章：{'・'.join(f"{c['id']}「{c['title']}」（{c.get('status')}）" for c in chs)}
- 同梱：{'・'.join(files)}

## 進め方（役の順を守る。docs/production/06）

{roles}
## 全部の役で当てること

- 予告と指し先：「第N章」「（9.4）」などの指す先に、受ける文があるか
- 語の結び先：〈語〉のカードの定義が、その場の意味と合うか
- 言い過ぎ：データ・条件・根拠で言える範囲を超えて言い切っていないか
- 語と記号：`04_塊の確かめ.md` の台帳の言い方とそろっているか

## 返すもの

指摘の一覧（ID は塊の id と通し番号。重さ P0〜P3、場所、中身、求める対応）。した役としていない役、確かめた範囲と確かめていない範囲。
"""


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 1
    bid = argv[0]
    out_dir = None
    issues: list[str] = []
    if "--out" in argv:
        out_dir = Path(argv[argv.index("--out") + 1])
    if "--issues" in argv:
        issues = [x for x in argv[argv.index("--issues") + 1].split(",") if x]
    idx = book.load_book()
    blk = next((b for b in idx.get("blocks") or [] if b["id"] == bid), None)
    if not blk:
        print(f"塊 {bid} が content/textbook/index.yaml の blocks にない")
        return 1
    sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip() or "unknown"
    out_dir = out_dir or ROOT / "out" / "review" / f"{bid}-{sha}"
    if out_dir.exists():
        shutil.rmtree(out_dir)
    (out_dir / "figs").mkdir(parents=True)
    data = json.loads((ROOT / "out" / "site" / "book" / "stats2.json").read_text(encoding="utf-8"))
    net = json.loads((ROOT / "out" / "site" / "net" / "stats2.json").read_text(encoding="utf-8"))
    pub = {c["id"]: c for c in data["chapters"]}
    src = {c["id"]: c for c in idx["chapters"]}
    rows = book.temae(idx, net["learning_order"])
    used: set[str] = set()
    figs: list[str] = []
    answers = []
    files = []
    chs = [src[c] for c in blk["chapters"]]
    for c in chs:
        if c.get("status") == "planned":
            used.update(book._teaches(c))   # 予定の章は、教える概念のカードを渡す（定義の案を審査できるように）
            name = f"01_目標_{c['id']}.md"
            (out_dir / name).write_text(planned_text(c, rows), encoding="utf-8")
        else:
            body, ans = chapter_text(pub[c["id"]], used, figs)
            name = f"01_本文_{c['id']}.md"
            (out_dir / name).write_text(body, encoding="utf-8")
            answers.append(ans)
        files.append(name)
    if answers:
        (out_dir / "02_答え.md").write_text("\n\n".join(answers), encoding="utf-8")
        files.append("02_答え.md")
    concepts = {c["id"].split(":")[-1]: c for c in net["concepts"]}
    cards = ["# 〈語〉のカード（画面で長押しすると出る）\n"]
    for i in sorted(used):
        c = concepts.get(i.split(":")[-1])
        if c:
            al = f"（別名：{'・'.join(c['aliases'])}）" if c.get("aliases") else ""
            cards.append(f"## {c['name']}{al}\n- 定義：{c.get('short') or c.get('definition') or '（まだない）'}\n")
    (out_dir / "03_語のカード.md").write_text("\n".join(cards), encoding="utf-8")
    files.append("03_語のカード.md")
    ledger = book.load_yaml(book.WORDS) if book.WORDS.exists() else {}
    bad = [r for r in rows if r["章"] in blk["chapters"] and r["状態"] in ("後ろの章", "どこにも無い")]
    chk = [f"# {blk['id']} 塊の確かめ\n", f"塊の目標：{blk.get('goal', '')}\n", "## 通して確かめること（index.yaml の blocks の checks）\n"]
    chk += [f"- {x}" for x in blk.get("checks") or []]
    chk += ["", f"## 手前の表の食い違い（{len(bad)}）\n"] + [f"- {r['章']} {r['概念']} ← {r['前提']}（{r['状態']}：{r['教える章']}）" for r in bad]
    chk += ["", "## 語と記号の台帳（content/book-words.yaml）\n"]
    for w in ledger.get("words") or []:
        chk.append(f"- **{w['word']}**：" + "／".join(f"{s['say']}（{'・'.join(s.get('chapters') or [])}）" for s in w.get("senses") or []))
    for s in ledger.get("symbols") or []:
        chk.append(f"- 記号 {s['sym']}：{s['means']}")
    (out_dir / "04_塊の確かめ.md").write_text("\n".join(chk) + "\n", encoding="utf-8")
    files.append("04_塊の確かめ.md")
    for n in issues:
        r = subprocess.run(["gh", "api", f"repos/Watanabe-Masao/stats2-course/issues/{n}", "--jq", ".title + \"\\n\\n\" + .body"],
                           capture_output=True, text=True)
        cm = subprocess.run(["gh", "api", f"repos/Watanabe-Masao/stats2-course/issues/{n}/comments", "--paginate", "--jq", ".[].body"],
                            capture_output=True, text=True)
        if r.returncode == 0:
            (out_dir / f"05_issue_{n}.md").write_text(f"# issue {n}：{r.stdout}\n\n---\n\n{cm.stdout}", encoding="utf-8")
            files.append(f"05_issue_{n}.md")
    for f in dict.fromkeys(figs):
        for suf in (".svg", ".dark.svg"):
            p = ROOT / "out" / "site" / "fig" / f"{f}{suf}"
            if p.exists():
                shutil.copy(p, out_dir / "figs" / p.name)
    if figs:
        files.append("figs/")
    (out_dir / "00_依頼文.md").write_text(request(blk, chs, sha, files), encoding="utf-8")
    z = out_dir.with_suffix(".zip")
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(out_dir.rglob("*")):
            if p.is_file():
                zf.write(p, p.relative_to(out_dir.parent))
    print(f"外部レビューの束：{z}（{len(files)} 個。図 {len(set(figs))}）")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
