"""塊ごとの外部の独立レビューに渡す束を作る（docs/production/11 の Z5。渡辺さん 2026-12-16「区切りの外部の独立レビューは
ブロックごとにできるように準備を」）。

使い方：python3 build/build.py のあとで
    python3 build/review_pack.py BLK-A [--out 出力のフォルダ] [--issues 901,902] [--prev 前回の記録.md,…]
出力（既定は out/review/<塊>-<コミット>/ と同じ名前の zip）：
- 00_依頼文.md：塊・版・章・役の順（docs/production/06 の決まり：役ごとに別の会話、答えは数学役から）・決まっていること・当てること
- 01_本文_CH-xx.md：書いた章の本文（公開の書き出しから。〈語〉はカードの出る語。問いの答えは抜く）。予定の章は 01_目標_CH-xx.md（目標・中心の問い・教える概念・手前の表の行）
- 02_答え.md：問いの答え（数学役から開く）
- 03_語のカード.md：本文で〈語〉にした概念のカード（名前・定義1文・別名）
- 04_塊の確かめ.md：塊の目標、通して確かめること（index.yaml の blocks の checks）、手前の表の食い違い、語と記号の台帳の行
- 05_issue_<番号>.md：--issues で渡した issue の本文とコメント（gh が使えるときだけ。塊の票・T01 を入れる）
- 06_見つけ方.md：06 の「効いた見つけ方」の表（当たった回の多い順。前の指摘の ID は省く）
- figs/：本文の図の SVG（明るい表示と暗い表示）。図の代わりのテキスト（読み上げ）は 01_ の図の行に添える（外部レビュー BLK-B1-10：束に公開の書き出しがなく、代わりのテキストがあるかを確かめられなかった）
- figs_答え/：答えだけが指す図（読者役は自分の答えを固めるまで開かない。外部レビュー BLK-B1-09：初読役が問1の答えの表を解く前に見た）
- 08_端の表/：塊の章の端の表の今の版（docs/production/edges/）。issue のコメントに残る古い版の表は 05_ から外す（渡辺さん 2026-12-25：
  第11章の外部レビューの束に、決まりが変わる前の表が全文あり、今の版がなかった。読者役は開かない）
- 07_前回のレビュー/：--prev で渡した前回のレビューの記録の原文（再審査のとき必須。読者役は開かない。整合役が前回の指摘の全件の状態の表を作る。外部レビュー B1R2：前回の42件の原文がなく、8件を閉じられなかった）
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


# 本文の下付き（x_j）は、画面では下付きに描かれる。束は素の文字で読むので、数式（$…$）の外の1字の下付きを、Unicode の下付きに
# 替えて同じ見え方にする（読者役が「添字に見えない」と書いた。外部レビュー BLK-A5-37 (c)・A6-35・A7-25）
_SUB = dict(zip("0123456789aehijklmnoprstuvx", "₀₁₂₃₄₅₆₇₈₉ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓ"))
_MATH = re.compile(r"(\$\$[\s\S]*?\$\$|\$[^$\n]*\$)")


def _sub(t: str) -> str:
    parts = _MATH.split(t)
    for k in range(0, len(parts), 2):   # 偶数番目が数式の外
        x = re.sub(r"_([A-Za-z0-9])([A-Za-z])_", "_\\1\0\\2_", parts[k])   # f_jx_j は f_j と x_j（画面の subText と同じ分け方）
        x = re.sub(r"(?<=[A-Za-z])_([0-9a-z])(?![0-9A-Za-z])", lambda m: _SUB.get(m.group(1), m.group(0)), x)
        parts[k] = x.replace("\0", "")
    return "".join(parts)


def _md(t: str, used: set[str]) -> str:
    t = _sub(t)

    def rep(m):
        i, w = m.group(1), m.group(2)
        if i.startswith("book:"):
            return f"{w}〔章へのリンク〕"
        used.add(i)
        return f"〈{w}〉"
    return re.sub(r"\[\[([^|\]]+)\|([^\]]+)\]\]", rep, t)


def _svg_label(fid: str) -> str:
    """書き出しに alt がない図は、SVG の中の読み上げの文（aria-label）を代わりのテキストとして添える"""
    p = ROOT / "out" / "site" / "fig" / f"{fid}.svg"
    m = re.search(r'aria-label="([^"]*)"', p.read_text(encoding="utf-8")) if p.exists() else None
    return m.group(1) if m else ""


def chapter_text(ch: dict, used: set[str], figs: list[str], ans_figs: list[str]) -> tuple[str, str]:
    """書いた章の本文と答え（答えの toggle は本文から抜いて、答えの側へ）。答えの中の図は ans_figs に分ける"""
    body = [f"# {ch['id']} {ch['title']}\n", f"読み終えたら言えること：{ch.get('goal', '')}\n"]
    ans = [f"# {ch['id']} の答え\n"]

    def blocks(bs, out, last_q, sink=figs, where="figs"):
        for b in bs:
            t = b["t"]
            if t in ("md", "note"):
                out.append(_md(b["md"], used) + "\n")
            elif t == "box":
                title = b.get("title", "")
                if b.get("kind") == "toggle" and ANSWER.match(title):
                    ans.append(f"\n## {last_q[0]}：{title}\n")
                    blocks(b.get("blocks") or [], ans, last_q, ans_figs, "figs_答え")
                    out.append(f"［{title}は 02_答え.md の「{last_q[0]}」］\n")
                    continue
                if b.get("kind") == "check":
                    last_q[0] = f"{ch['id']} {title}"
                out.append(f"\n【{b.get('kind')}：{title}】\n")
                blocks(b.get("blocks") or [], out, last_q, sink, where)
                out.append("【ここまで】\n")
            elif t == "fig":
                sink.append(b["id"])
                alt = b.get("alt") or _svg_label(b["id"])
                alt = f"\n（代わりのテキスト：{alt}）" if alt else "\n（代わりのテキスト：なし）"
                out.append(f"\n［図 {b['id']}（{where}/{b['id']}.svg）］{_md(b.get('caption', ''), used)}{alt}\n")
            elif t == "code":
                out.append(f"\n```{b.get('lang', '')}\n{b.get('code', '')}\n```\n")
            elif t == "hands":
                out.append(f"\n［体験ノート（任意）：{b['title']}。{b['task']}{'予想「' + b['ask'] + '」' if b.get('ask') else ''}手順「{'」「'.join(s['do'] for s in b['steps'])}」つまり「{b.get('answer', '')}{b['gist']}」］\n")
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


EDGES = ROOT / "docs" / "production" / "edges"
_EDGE_TABLE = re.compile(r"^\| *# *\| *端 *\|", re.M)


def edge_files(chapters: list[str]) -> list[Path]:
    """塊の章の端の表の今の版（正本。同じ章の表が2つあれば、どちらが今の版か決まらないので止める）"""
    out = []
    for c in chapters:
        hit = sorted(EDGES.glob(f"*/{c}.md"))
        if len(hit) > 1:
            raise ValueError(f"{c} の端の表が2つある：{'・'.join(str(p.relative_to(ROOT)) for p in hit)}")
        out += hit
    return out


def without_old_edges(comments: list[str], chapters: list[str]) -> list[str]:
    """issue のコメントから、端の表の古い版（表そのもの）を外し、外したことを1行で残す。chapters は、今の版を束に入れる章"""
    if not chapters:   # 今の版がない塊では外さない（表が束から消えてしまう）
        return comments
    where = "・".join(f"`08_端の表/{c}.md`" for c in chapters)
    return [f"（ここにあった端の表は古い版なので外した：{b.splitlines()[0].lstrip('# ')}。今の版は {where}）" if _EDGE_TABLE.search(b) else b
            for b in comments]


def finding_ways() -> str:
    """06 の「これまでのレビューで効いた見つけ方」の表を、当たった回の多い順に写す。記録の列（前の指摘の ID）は渡さない
    （読者役に過去の指摘の一覧を渡さない。06 の 2）。正本は 06 の表で、ここは写すだけ"""
    doc = (ROOT / "docs" / "production" / "06_独立レビュー手順書.md").read_text(encoding="utf-8")
    sec = doc.split("### これまでのレビューで効いた見つけ方", 1)[1]
    rows = []
    for ln in sec.split("\n"):
        cells = [x.strip() for x in ln.strip().strip("|").split("|")] if ln.startswith("| ") else []
        if len(cells) == 5 and cells[4].isdigit():
            rows.append((int(cells[4]), cells[0], cells[1]))
    rows.sort(key=lambda r: -r[0])
    out = ["# これまでのレビューで効いた見つけ方（docs/production/06 の表の写し。当たった回の多い順。前の指摘の ID は省いた）\n",
           "| 回 | 探し方 | 種類 |", "| --- | --- | --- |"]
    out += [f"| {n} | {w} | {k} |" for n, w, k in rows]
    return "\n".join(out) + "\n"


def request(blk: dict, chs: list[dict], sha: str, files: list[str], prev: list[str] | None = None) -> str:
    written = [c for c in chs if c.get("status") != "planned"]
    roles = (
        "役ごとに、**別々の新しい会話**に分ける。前の役の結果は、次の役に渡さない（最後の整合役だけが全部を読む）。"
        "読者役（初読・適用）には、答え・作者の意図・過去の指摘の一覧を渡さない（`02_` と `05_` は開かない。`08_` も同じ）。\n\n"
        "役ごとに開いてよい物（ここにない物は開かない。外部レビュー BLK-A5-37）：\n\n"
        "| 役 | 開いてよい物 | 開かない物 |\n| --- | --- | --- |\n"
        "| 初読役 | `01_`・`03_`・`figs/`。自分の答えを固めたあと、`02_` の該当の問いと、そこが指す `figs_答え/` の図だけ | `04_`・`05_`・`06_`・`08_` |\n"
        "| 封印役 | `01_`・`03_`。照らすときに適用役の答え | `02_`・`04_`・`05_`・`06_`・`08_` |\n"
        "| 適用役 | `01_`・`03_`・`figs/`・封印役の問題だけ | `02_`・`figs_答え/`・`04_`・`05_`・`06_`・`08_` |\n"
        "| 数学役 | `01_`〜`03_`・`figs/`・`figs_答え/`・原本。第1段を固めたあと `06_`・`08_` | `04_`・`05_` |\n"
        "| 整合役 | 全部（1〜4 の記録を固めてから `04_`・`05_`・`06_`・`08_`） | — |\n\n"
        "1. **初読役（R2）**：`01_` と `03_` と `figs/` だけを読む。前から順に読み、止まった所・読み返した所・自分の知識で補った所を、節と本文の引用で書く。"
        "章末の問いに自分で答えを書いて**ファイルに固めてから**、`02_答え.md` の該当の問いだけを開いて照らす\n"
        "2. **封印役（R5 の準備）**：`01_` と `03_` だけを読み、転移の課題を5つ作り、答えを先に書いて封印する（適用役には問題だけを渡す）。"
        "数だけを替える課題に加えて、構造・条件、文脈・目的、言い方・報告、反例のどれかを変える課題を入れる（06 の 6）\n"
        "3. **適用役（R3・R5）**：`01_` と `03_` と `figs/` と、封印役の問題だけを読む。どの方法を・なぜ・どの条件で・いくら・結果をどう報告するかを答え、"
        "条件が足りなければ足りないと言う。封印役が、封印した答えと照らす\n"
        "4. **数学役（R1）**：ここで初めて `02_答え.md` と原本（下の版）を開く。本文・図・答え・カードの数を、原稿の式を写さずに自分で計算し直し、"
        "主張を「対象｜前提｜結論｜根拠｜限界」に分けて、向き・条件・反例（0・同じ値・最小の個数・端）を当てる。"
        "例の数が正しくても、そこから言う一般の文（性質・対象の範囲）と、**太字・見出し・図の説明**を、それぞれ単独の主張として当てる\n"
        "5. **整合役（R4）**：1〜4 の記録を**ファイルに固めてから**、`04_塊の確かめ.md` と `05_` を開く。本文・答え・カード・図の4つの面と、"
        "塊の中の章どうし・公開済みの章とで、同じ主張・語・記号がそろっているかを見る。前回の指摘が直っているかは、ここで照らす\n"
    ) if written else (
        "本文はまだない（予定の章の目標・中心の問い・教える概念と、制作票）。**設計の審査**として、次を見る。\n\n"
        "1. 目標と中心の問いが、判定できる動詞で書かれ、塊の目標につながるか\n"
        "2. 手前の表（`04_` と各 `01_目標`）：教える概念の前提が、前の章か章の中の補いにあるか\n"
        "3. 公開済みの章の言い方（制作票の語の台帳）と食い違わないか\n"
        "4. 範囲表の語の受け持ちに、抜けと重なりがないか\n"
    )
    if prev and written:
        # 再審査：前回の指摘の原文は過去の指摘の一覧なので、読者役は開かない（06 の 2）。数学役は第1段のあと、整合役は 05_ と同じとき
        for r, cell in (("初読役", "`04_`・`05_`・`06_`・`08_`"), ("封印役", "`02_`・`04_`・`05_`・`06_`・`08_`"), ("適用役", "`02_`・`figs_答え/`・`04_`・`05_`・`06_`・`08_`")):
            head, sep, tail = roles.partition(f"| {r} |")
            line, nl, rest = tail.partition("\n")
            roles = head + sep + line.replace(f"{cell} |", f"{cell}・`07_` |") + nl + rest
        roles = roles.replace("第1段を固めたあと `06_`・`08_` | `04_`・`05_` |", "第1段を固めたあと `06_`・`07_`・`08_` | `04_`・`05_` |")
        roles = roles.replace("全部（1〜4 の記録を固めてから `04_`・`05_`・`06_`・`08_`）", "全部（1〜4 の記録を固めてから `04_`・`05_`・`06_`・`07_`・`08_`）")
        roles += ("\n**再審査**：`07_前回のレビュー/` に前回の記録の原文がある（" + "・".join(prev) + "）。"
                  "整合役は、前回の指摘の**全件**について状態の表（対応済み〔根拠つき〕・一部・未対応・取り下げ〔理由〕）を作る。"
                  "原文で要求を確かめてから閉じ、推測で閉じない。新しい指摘は、出どころ（今回の直しで生じた／前回の見落とし／範囲外）を分ける\n")
    return f"""# {blk['id']}「{blk['title']}」外部の独立レビューの依頼

あなたは **AI のレビュー役** で、実在の読者・専門家の観察ではない。記録にもそう書く。**教材は直さない**（指摘の記録だけ。直すかは渡辺さんが決める）。

- 教材：stats2-course **{sha}**（https://github.com/Watanabe-Masao/stats2-course/tree/{sha}）。章の原本は content/textbook/、例のデータと成り立つ条件は content/datasets.yaml
- 塊の目標：{blk.get('goal', '')}
- 章：{'・'.join(f"{c['id']}「{c['title']}」（{c.get('status')}）" for c in chs)}
- 同梱：{'・'.join(files)}

## 進め方（役の順を守る。docs/production/06）

{roles}
## 全部の役で当てること（`04_`・`06_` を使う2つは、数学役と整合役だけ）

- 予告と指し先：「第N章」「（9.4）」などの指す先に、受ける文があるか
- 語の結び先：〈語〉のカードの定義が、その場の意味と合うか
- 言い過ぎ：データ・条件・根拠で言える範囲を超えて言い切っていないか
- 語と記号：`04_塊の確かめ.md` の台帳の言い方とそろっているか
- これまでのレビューで効いた見つけ方：`06_見つけ方.md`（当たった回の多い順）。とくに上の行（言い切りの強さを、同じ主張を言う所を並べてそろえる。予告の行き先）

## 断っておくこと

- 原本（下の版）のコメントや、例のデータの条件（content/datasets.yaml の assumptions の why）には、前のレビューの指摘の ID と要旨が書いてある（原本からは消さない）。数学役・整合役が原本を開くときは、そう承知して、自分の確かめを先に固める
- 外部の AI ではできない確かめ（Excel・R の実機、範囲表の PDF の全文、iPhone の画面の操作）は、できなかったら「未」と書き、合格に数えない

## 返すもの

- 指摘の一覧：ID（塊の id と通し番号）・重さ（P0 公開できない／P1 主な到達・重要な操作にかかわる／P2 理解を良くする／P3 任意）・**種類**（下の表から1つ以上）・場所（章・節・文の引用）・中身・根拠（計算・反例・引用）・求める対応・状態（すべて open で出す）
- した役としていない役、確かめた範囲と確かめていない範囲（「未」を含む）
- 判定：公開してよいか（条件があれば）。P0・P1 は点で相殺しない

| 種類 | 中身 |
| --- | --- |
| A 数の計算 | 計算・検算の誤り |
| B1 数のずれ | 同じ数を 2 か所に書いて食い違う |
| B2 文のずれ | 同じ定義・条件・言い切りが 2 か所で違う |
| C たまたま成り立つ | このデータでだけ成り立つ文に、止まる条件がない |
| D 言い過ぎ | 成り立つ範囲・向き・標本と母集団 |
| E 結び先 | 語・定義の取り違え、開くカードの違い |
| F 決め方 | 流儀（四分位数・境界・n と n−1・丸め）の食い違い |
| G 読みやすさ | 説明の順・図の作り・問の曖昧さ・例の使い回し |
| H 式と記号 | 記号の範囲・所属・単位 |
| I 仕組み | 同梱物・依頼文・制作の仕組み |

## 終える条件（docs/production/06 の 9）

R1〜R5 の目的（数学・初読・適用・整合・転移）を満たし、P0・P1 が閉じ、確かめていない範囲が書いてあること。実在の読者の観察（R6）はしていなければ「未検証」と書く。追加のレビューは、残った具体的な問いだけに出す。
"""


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 1
    bid = argv[0]
    out_dir = None
    issues: list[str] = []
    prev: list[Path] = []
    if "--prev" in argv:   # 再審査：前回のレビューの記録（指摘の一覧の原文）。外部レビュー B1R2：束に前回の42件の原文がなく、8件を閉じられなかった
        prev = [Path(x) for x in argv[argv.index("--prev") + 1].split(",") if x]
        missing = [str(x) for x in prev if not x.is_file()]
        if missing:
            print(f"--prev のファイルがない：{', '.join(missing)}")
            return 1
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
    out_dir.mkdir(parents=True)
    data = json.loads((ROOT / "out" / "site" / "book" / "stats2.json").read_text(encoding="utf-8"))
    net = json.loads((ROOT / "out" / "site" / "net" / "stats2.json").read_text(encoding="utf-8"))
    pub = {c["id"]: c for c in data["chapters"]}
    src = {c["id"]: c for c in idx["chapters"]}
    rows = book.temae(idx, net["learning_order"])
    used: set[str] = set()
    figs: list[str] = []
    ans_figs: list[str] = []
    answers = []
    files = []
    chs = [src[c] for c in blk["chapters"]]
    for c in chs:
        if c.get("status") == "planned":
            used.update(book._teaches(c))   # 予定の章は、教える概念のカードを渡す（定義の案を審査できるように）
            name = f"01_目標_{c['id']}.md"
            (out_dir / name).write_text(planned_text(c, rows), encoding="utf-8")
        else:
            body, ans = chapter_text(pub[c["id"]], used, figs, ans_figs)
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
    edges = edge_files(blk["chapters"])
    for n in issues:
        r = subprocess.run(["gh", "api", f"repos/Watanabe-Masao/stats2-course/issues/{n}", "--jq", ".title + \"\\n\\n\" + .body"],
                           capture_output=True, text=True)
        cm = subprocess.run(["gh", "api", f"repos/Watanabe-Masao/stats2-course/issues/{n}/comments", "--paginate", "--jq", ".[].body | @json"],
                            capture_output=True, text=True)
        if r.returncode == 0:
            bodies = without_old_edges([json.loads(x) for x in cm.stdout.splitlines() if x], [p.stem for p in edges])
            (out_dir / f"05_issue_{n}.md").write_text(f"# issue {n}：{r.stdout}\n\n---\n\n" + "\n".join(bodies), encoding="utf-8")
            files.append(f"05_issue_{n}.md")
    only_ans = [f for f in dict.fromkeys(ans_figs) if f not in figs]   # 本文にも出る図は figs/ に置く（読者役が見てよい）
    for d, ids in (("figs", dict.fromkeys(figs)), ("figs_答え", only_ans)):
        if ids:
            (out_dir / d).mkdir(exist_ok=True)
        for f in ids:
            for suf in (".svg", ".dark.svg"):
                p = ROOT / "out" / "site" / "fig" / f"{f}{suf}"
                if p.exists():
                    shutil.copy(p, out_dir / d / p.name)
    if figs:
        files.append("figs/")
    if only_ans:
        files.append("figs_答え/")
    (out_dir / "06_見つけ方.md").write_text(finding_ways(), encoding="utf-8")
    files.append("06_見つけ方.md")
    if prev:
        (out_dir / "07_前回のレビュー").mkdir()
        for x in prev:
            shutil.copy(x, out_dir / "07_前回のレビュー" / x.name)
        files.append("07_前回のレビュー/")
    if edges:
        (out_dir / "08_端の表").mkdir()
        for x in edges:
            shutil.copy(x, out_dir / "08_端の表" / x.name)
        files.append("08_端の表/")
    (out_dir / "00_依頼文.md").write_text(request(blk, chs, sha, files, [x.name for x in prev]), encoding="utf-8")
    z = out_dir.with_suffix(".zip")
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(out_dir.rglob("*")):
            if p.is_file():
                zf.write(p, p.relative_to(out_dir.parent))
    print(f"外部レビューの束：{z}（{len(files)} 個。図 {len(set(figs))}・答えだけの図 {len(only_ans)}）")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
