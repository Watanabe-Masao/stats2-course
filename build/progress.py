"""進み具合を原本から測る（最終ゴール #55 のうち、原本で確かめられるもの）。

使い方: python3 build/progress.py [--md 出力先]
人の記憶ではなく原本を数えるので、やり残し・やりこぼしがそのまま見える。
  概念      単元の用語のうち、説明（definition）のある数
  問題→概念 問題のうち、concepts: のある数
  概念図    初学（S1）に図があるか
  手本      復習「図を再現する」の近くに図かラボがあるか
  発展      新しい定義の形か（complex_pattern を使い、発展の問題に予想→照合がない）
  創造      探究の形か（「解釈」を扱い、評価の観点に「解釈」がある）
  用語      単元の用語のうち、まだ旧版の用語ページを指している数（0 が完了）
  製本への移行  関係のうち v2 の種類で書いた行と、名前だけ写せる行・写せない行（未移行）の数（#259・#264）
  公開      Notion のページが今の生成物と同じと照らし済みか（publish/published.yaml の指紋と今の生成物の指紋。#58）
  検証      案 A（渡辺さん 2026-11-19。#58）：単元の問題が指す概念の式のレビューが今の版にそろい（formula-reviews の指紋）、
            指す主張（CLM-）の確かめが済んでいる（数学の確かめがあり、外部の結果が未照合でない。④ §9）。
            build・CI の止めは main に入った時点で通っている。単元の本文・問題文の中身が正しいことは保証しない（#373 で単元ごとに読み直す）
状態は3つに分ける（#58）：実装済み（上の項目。原本にある）・検証済み（検証）・公開確認済み（公開）。
"""
from __future__ import annotations

import re
import sys

from legacy import legacy_status
from model import CONTENT, ROOT, load_course, load_yaml, term_state, term_written
from network import load_network, migration_counts
from published import confirmed, load as load_published
import formulas


def _text(uid: str, s: int) -> str:
    p = CONTENT / "units" / uid / f"S{s}.md"
    return p.read_text(encoding="utf-8") if p.exists() else ""


def unit_row(c, uid: str, target: dict) -> dict:
    u = c.units[uid]
    terms = u.get("terms", [])
    probs = u["problems"]
    s1, s2, s5, s6 = (_text(uid, s) for s in (1, 2, 5, 6))
    rep = re.search(r"図を再現", s2)
    if rep:
        seg = s2[rep.start():]
        m = re.search(r"\n#{2,3} ", seg[3:])
        seg = seg[: m.start() + 3] if m else seg
        model = bool(re.search(r"\{\{(fig|lab):", seg))
    else:
        model = None
    pred56 = [q for q, p in probs.items() if p.get("stage") in ("S5", "S6") and ((p.get("lab") or {}).get("predict") or (p.get("lab") or {}).get("steps"))]
    legacy_terms = target.get("terms") or {}
    return {
        "unit": uid,
        "concepts": (sum(1 for t in terms if term_written(c.terms.get(t, {}))), len(terms)),   # 文脈の見出しは定義を持たないが、それで書き終えた形（model.term_state）
        # 骨格（#105）：定義1文か説明があり、分類がある語
        "skeleton": (sum(1 for t in terms if term_state(c.terms.get(t, {})) != "stub" and c.terms.get(t, {}).get("category")), len(terms)),
        "problems": (sum(1 for p in probs.values() if p.get("concepts")), len(probs)),
        "figure": "{{fig:" in s1,
        "model": model,
        "hatten": "complex_pattern" in s5 and not pred56,
        "sozo": "解釈" in s6 and bool(re.search(r"\|\s*解釈\s*\|", s6)),
        "legacy_terms": sum(1 for t in terms if t in legacy_terms and not term_written(c.terms.get(t, {}))),
    }


def own_terms(c) -> list:
    """数える語：文脈の見出し（heading_of。① の 2・#302・#475）は自分の定義・定義1文を持たないので、骨格・説明の分母に入れない"""
    return [t for t in c.terms.values() if term_state(t) != "heading"]


def legacy_term_count(c, target) -> int:
    """旧版の用語ページを指している用語の数（説明のある概念はネットワークを指すので数えない）。"""
    return sum(1 for t in (target.get("terms") or {}) if not term_written(c.terms.get(t, {})))


def mark(v) -> str:
    if v is None:
        return "—"
    if isinstance(v, tuple):
        done, total = v
        return "✓" if total and done == total else f"{done}/{total}"
    if isinstance(v, bool):
        return "✓" if v else "・"
    return "✓" if v == 0 else str(v)


WAVES = [("W0", ["U13", "U14", "U15", "U16"]), ("W1", ["U09", "U10", "U11", "U12"]),
         ("W2", ["U01", "U02", "U03", "U04", "U05", "U05T", "U06", "U07", "U08"]),
         ("W3", ["U17", "U18", "U19", "U20", "U21", "U22", "U23"]), ("W4", ["U24", "U25", "U26", "U27"]),
         ("W5", ["U28", "U29", "U30", "U31", "U32"])]


def _legacy_short(line: str) -> str:
    s = line.strip()
    state, rest = s.split("　", 1)
    m = re.search(r"6条件 (\d+/\d+)", rest)
    return f"{rest.strip().split('：')[0].split('（')[0]}：{state}" + (f"（6条件 {m.group(1)}）" if m else "")


def migration_line() -> str:
    """製本への移行（#259）の残り。名前だけ写せる行も、意味を振り分け直すまでは移したと数えない（M5）"""
    m = migration_counts(load_network()[0])
    part = lambda d: "・".join(f"{k} {v}" for k, v in d.items())  # noqa: E731
    return (f"製本への移行（#259）：v2 の種類で書いた関係 {m['v2']}/{m['total']} 行。"
            f"名前だけ写せる {sum(m['named'].values())}（{part(m['named'])}）、未移行 {sum(m['left'].values())}（{part(m['left'])}）")


def verify_rows(c) -> dict:
    """単元 → 検証が済んでいない理由の一覧（空なら検証済み。案 A。#58）"""
    contracts = load_yaml(formulas.CONTRACTS)
    reviews = ((load_yaml(formulas.REVIEWS) or {}).get("reviews") or []) if formulas.REVIEWS.exists() else []
    pend = formulas.pending(contracts, reviews, formulas.current_fingerprints(c.terms, contracts))
    claims = {x["id"]: x for x in (load_yaml(CONTENT / "claims.yaml") or {}).get("claims") or []}

    def claim_gap(cid: str):
        v = (claims.get(cid) or {}).get("verification") or {}
        if not v.get("math"):
            return f"{cid} の数学の確かめがない"
        if v.get("external") in (None, "未照合"):
            return f"{cid} の外部の結果が未照合"
        return None

    out = {}
    for uid in c.index:
        refs = {r for p in c.units[uid]["problems"].values() if not p.get("retired") for r in (p.get("concepts") or [])}
        gaps = set()
        for r in refs:
            if r.startswith("CLM-"):
                g = claim_gap(r)
                if g:
                    gaps.add(g)
            for f in (c.terms.get(r) or {}).get("formulas") or []:
                fid = f.get("id") if isinstance(f, dict) else None
                if fid and fid in pend:
                    gaps.add(f"{fid}：{pend[fid]}")
        out[uid] = sorted(gaps)
    return out


def published_marks(pages: dict | None) -> dict:
    """ページごとの公開確認済み（今の生成物と照らし済み）。生成物がないときは空"""
    if not pages:
        return {}
    rec = load_published()
    return {n: confirmed(n, md, rec) for n, md in pages.items()}


def generated_pages() -> dict:
    """手で走らせるとき：out/notion の生成物を読む（build のあと）"""
    d = ROOT / "out" / "notion"
    return {p.stem: p.read_text(encoding="utf-8") for p in d.glob("*.md")} if d.exists() else {}


def notion_page(c=None, target: dict | None = None, pages: dict | None = None) -> str:
    """Notion 用（スマホ前提：表を使わず、単元ごとに1行）。pages を渡すと、単元のページが公開確認済みかも出す（#58）"""
    c = c or load_course()
    pub = published_marks(pages)
    ver = verify_rows(c)
    target = target if target is not None else (load_yaml(ROOT / "publish" / "notion.yaml") or {})
    rows = {uid: unit_row(c, uid, target) for uid in c.index}
    probs = [p for u in c.units.values() for p in u["problems"].values()]
    lines = ['<callout icon="📊" color="gray_bg">\n原本から自動で数えた進み具合（公開のたびに入れ直す）。'
             "作業の一覧は GitHub の issue（最終ゴール #55）。\n</callout>", "",
             "## 最終ゴールごと", "",
             f"- 骨格（定義1文と分類）：{sum(1 for t in own_terms(c) if (t.get('short') or t.get('definition')) and t.get('category'))}/{len(own_terms(c))} 語",
             f"- 概念の説明：{sum(1 for t in own_terms(c) if t.get('definition'))}/{len(own_terms(c))} 語（ほかに文脈の見出し {len(c.terms) - len(own_terms(c))} 語。自分の定義を持たないので数えない）",
             f"- 問題→概念：{sum(1 for p in probs if p.get('concepts'))}/{len(probs)} 問",
             f"- 旧版を指す用語リンク：{legacy_term_count(c, target)}（0 で完了）",
             f"- 概念図 {sum(r['figure'] for r in rows.values())}/{len(rows)}・発展 {sum(r['hatten'] for r in rows.values())}/{len(rows)}"
             f"・創造 {sum(r['sozo'] for r in rows.values())}/{len(rows)} 単元",
             f"- {migration_line()}",
             "- 旧版：", *[f"  - {_legacy_short(x)}" for x in legacy_status({})[1]],
             f"- 検証済み（問題が指す式のレビューと主張の確かめが今の版。本文・問題文の中身の読み直しは含まない）：{sum(not v for v in ver.values())}/{len(c.index)} 単元",
             *([f"- 公開確認済み（Notion を読み戻して今の生成物と照らし済み）：{sum(pub.get(u, False) for u in c.index)}/{len(c.index)} 単元"] if pub else []), ""]
    for w, units in WAVES:
        lines += [f"## {w}", ""]
        for uid in units:
            r = rows[uid]
            m = lambda v: mark(v).replace("・", "未")  # noqa: E731（区切りの「・」と見分けるため）
            lines.append(f"- {uid}：骨格 {m(r['skeleton'])}／概念 {m(r['concepts'])}／問題 {m(r['problems'])}／概念図 {m(r['figure'])}"
                         f"／手本 {m(r['model'])}／発展 {m(r['hatten'])}／創造 {m(r['sozo'])}／用語 {m(r['legacy_terms'])}"
                         + f"／検証 {m(not ver[uid])}" + (f"／公開 {m(pub.get(uid, False))}" if pub else ""))
        lines.append("")
    lines.append('<span color="gray">✓＝済み　未＝まだ　数字＝済み/全体（用語は旧版を指している残りの数。検証は、問題が指す式のレビューと主張の確かめが今の版。公開は、Notion のページを読み戻して今の生成物と照らし済み）</span>')
    return "\n".join(lines) + "\n"


# 横展開（完了計画の段6。2026-11-26）：二項分布のページにある体験が、その体験の要る概念にあるかを数える。
# 「手順にはあったのに作らずに段を閉じた」取りこぼし（2026-11-23 の概要の図、2026-11-26 の作業台・実験室）を繰り返さないため。
# 数えて知らせるだけで止めない（まだが多い）。全部が「ある」か「付けない（理由の記録）」になったら build の止めに替える。
# 作業台が要らない分布の語（式が一般の p(x) で、数で決まらない）。理由をここに書く
NO_WORKSPACE = {"TERM-rv": "一般の p(x)（数で決まる分布ではない）", "TERM-dist": "一般の p(x) の和（同上）",
                "TERM-pdf": "一般の f(x) の積分（同上）"}


def rollout_lines(c) -> list:
    ts = [t for t in own_terms(c) if t.get("definition")]
    # 作業台が要る語：確率分布の分類で、確率関数・密度関数（pmf・pdf）の式を持つ語
    need_ws = [t for t in ts if t.get("category") == "確率分布" and t["id"] not in NO_WORKSPACE
               and any(isinstance(f, dict) and str(f.get("id", "")).endswith(("-pmf", "-pdf")) for f in t.get("formulas") or [])]
    has_ws = [t for t in need_ws if t.get("workspace") or t.get("table_workspace") or t.get("curve_workspace") or t.get("data_workspace")]
    other_ws = [t for t in ts if (t.get("workspace") or t.get("table_workspace") or t.get("curve_workspace") or t.get("data_workspace")) and t not in need_ws]
    exps = (load_yaml(ROOT / "content" / "experiments.yaml") or {}).get("experiments") or []
    mains = {it.get("concept") for e in exps if not e.get("retired") for g in e.get("catalog") or []
             for it in g.get("items") or [] if not it.get("retired")}
    charts = [t for t in ts if t.get("chart")]
    rest_ws = [t["name"] if "name" in t else t["id"] for t in need_ws if t not in has_ws]
    return ["", "## 横展開（二項分布のページにある体験。完了計画の段6）", "",
            f"- 問い・つまり：{sum(1 for t in ts if t.get('question') and t.get('gist'))}/{len(ts)} 語",
            f"- 概要の図：{len(charts)}/{len(ts)} 語（付ける語と付けない語の基準は 11/30 の E1。#577）",
            f"- 式の作業台：要る分布 {len(has_ws)}/{len(need_ws)} 語（ほかに表で決まる分布など {len(other_ws)} 語。#608）"
            + (f"。まだ：{'・'.join(rest_ws)}" if rest_ws else ""),
            f"- 新しい形の実験室の問いの主概念：{len(mains & {t['id'] for t in ts})} 語（実験室 {sum(1 for e in exps if not e.get('retired'))}。#609）"]


def report() -> str:
    c = load_course()
    target = load_yaml(ROOT / "publish" / "notion.yaml") or {}
    rows = [unit_row(c, uid, target) for uid in c.index]
    pub = published_marks(generated_pages())
    ver = verify_rows(c)
    lines = ["# 進み具合（原本から自動で数えた値）", "",
             "✓＝済み　・＝まだ　数字＝済み/全体（用語は旧版を指している残りの数）", "",
             "| 単元 | 骨格 | 概念 | 問題→概念 | 概念図 | 手本 | 発展 | 創造 | 用語 | 検証 | 公開 |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        lines.append(f"| {r['unit']} | {mark(r['skeleton'])} | {mark(r['concepts'])} | {mark(r['problems'])} | {mark(r['figure'])} | "
                     f"{mark(r['model'])} | {mark(r['hatten'])} | {mark(r['sozo'])} | {mark(r['legacy_terms'])} | "
                     f"{mark(not ver[r['unit']])} | {mark(pub.get(r['unit'])) if pub else '—'} |")
    n = len(rows)
    filled = sum(1 for t in own_terms(c) if t.get("definition"))
    probs = [p for u in c.units.values() for p in u["problems"].values()]
    lines += ["", "## 最終ゴールごと（#55）", "",
              f"- 0 骨格（P1）：定義1文と分類 {sum(1 for t in own_terms(c) if (t.get('short') or t.get('definition')) and t.get('category'))}/{len(own_terms(c))} 語",
              f"- 1 概念の説明：{filled}/{len(own_terms(c))} 語（ほかに文脈の見出し {len(c.terms) - len(own_terms(c))} 語）",
              f"- 3 問題→概念：{sum(1 for p in probs if p.get('concepts'))}/{len(probs)} 問",
              f"- 4 用語リンクの切り替え：旧版を指す用語 {legacy_term_count(c, target)}（0 で完了）",
              f"- 5 概念図 {sum(r['figure'] for r in rows)}/{n}・手本 {sum(1 for r in rows if r['model'])}/{sum(1 for r in rows if r['model'] is not None)}"
              f"・発展 {sum(r['hatten'] for r in rows)}/{n}・創造 {sum(r['sozo'] for r in rows)}/{n} 単元",
              f"- {migration_line()}",
              "- 6 旧版：", *[f"  {x.strip()}" for x in legacy_status({})[1]],
              f"- 公開確認済み（Notion を読み戻して今の生成物と照らし済み。#58）：{sum(1 for v in pub.values() if v)}/{len(pub)} ページ"
              if pub else "- 公開確認済み：生成物がない（build のあとに走らせる）",
              f"- 検証済み（案 A。#58）：{sum(not v for v in ver.values())}/{len(ver)} 単元。済んでいない理由：",
              *[f"  - {u}：{'・'.join(g)}" for u, g in ver.items() if g],
              "- 2 孤立した概念がないこと・7 個人の記録は、build と #54 で確かめる"]
    lines += rollout_lines(c)
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    md = report()
    if "--md" in sys.argv:
        out = sys.argv[sys.argv.index("--md") + 1]
        (ROOT / out).parent.mkdir(parents=True, exist_ok=True)
        (ROOT / out).write_text(md, encoding="utf-8")
    print(md)
