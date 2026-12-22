"""条件の行の棚卸しの台帳（#978）の確かめ。台帳は docs/audits/conditions-978/ledger.yaml。

確かめる対象と想定する故障：
    - 原本・製本・引き継ぎ先が変わったのに、古い振り分けが残る（指紋）
    - 同じカードの中で問いが入れ替わり、役目が言い分けしだいになる（主の問い・主語と役目の組）
    - 行を移す・引き継ぐとしたのに、行き先がない（条件が落ちる）
見つけられないもの：振り分けの意味の正しさ（レビューで見る）。

使い方：
    python3 build/condition_ledger.py            確かめる（summary.md が台帳と合うかも見る）
    python3 build/condition_ledger.py --summary  台帳から数と表を作り直す
    python3 build/condition_ledger.py --stamp ID…  振り分け直した単位だけ、指紋を取り直す（--stamp all は最初の1回だけ）
固めるまでは build・check_all につながない（原本を直すたびに止まるのを避ける）。
"""
from __future__ import annotations

import collections
import hashlib
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "docs" / "audits" / "conditions-978"
BOOKS = ("concepts", "conditions", "application")   # ①③⑧

SCOPE, DEFN = "範囲の要件", "定義の要件"
ASSUME = "仮定"
MOVES = {"移す:主張の仮定", "移す:手続きの設定", "移す:判定の方法"}
CLAIM_ROLES = {ASSUME, "引き継ぐ定義域", "手続きの設定", "表の外（目安）"}
NEEDS = {"数学", "教材の範囲", "十分条件"}
MATERIALS = set("abcd")
ACTIONS = {"そのまま", "分ける", "外れの文を直す", "文を直す", "引き継ぎで足りる", "移す", "主張の行を正本にする", "行を正本にする"}
# 条件の主語 → 役目（製本 ③ の「主の問いを、行を見る前に決める」）
ABOUT = {"量": SCOPE, "材料": SCOPE, "作り方": DEFN, "手続き": DEFN, "母数": SCOPE, "候補": DEFN, "対象の範囲": SCOPE, "対象を分ける": DEFN}
# 主の問いの型 → 使える主語
QTYPES = {"量": {"量"}, "作れるか": {"材料", "作り方"}, "手続きか": {"手続き"}, "母数から": {"母数"}, "候補が": {"候補"}, "当たるか": {"対象の範囲", "対象を分ける"}}
# 種類の名を指す確率変数（その値を問わず、当たるかを問う）。広げるときに足す
KIND_NAMES = {"TERM-rv"}
CHARTS = {"TERM-freqtable", "TERM-cumgraph", "TERM-stem", "TERM-bar", "TERM-pie", "TERM-band", "TERM-line", "TERM-hist", "TERM-boxplot", "TERM-crosstab", "TERM-scatter"}


# 判定の例（cases）：その単位が外れたときの答え（製本 ③ の「決まった言い方」）
ANSWERS = {SCOPE: {"対象外", "求められない"}, "引き継ぐ定義域": {"求められない"}, DEFN: {"〜ではない"}, "移す:主張の仮定": {"この根拠では保証されない"}, ASSUME: {"この根拠では保証されない"}}


def _load(p):
    return yaml.load(p.read_text(encoding="utf-8"), Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))


def load_source(root: Path = ROOT) -> dict:
    src = {}
    for name, key in (("terms", None), ("claims", "claims"), ("relations", "relations")):
        x = _load(root / "content" / f"{name}.yaml")
        if isinstance(x, dict):
            x = x[key]
        src.update({o["id"]: o for o in x})
    src["_books"] = {b: (root / "docs" / "rules" / f"{b}.md").read_text(encoding="utf-8") for b in BOOKS}
    return src


def rows(o: dict) -> list:
    c = o.get("conditions") or []
    return c if isinstance(c, list) else (c.get("math") or [])


def _h(x) -> str:
    return hashlib.sha256(json.dumps(x, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12]


def card_part(o: dict) -> dict:
    """役目を決めた材料。基準の定義（① の basis の文か、basis_formula の式）を必ず含む"""
    keys = ("short", "definition", "basis", "forms", "category", "basis_formula", "statement", "kind", "premises", "conclusion", "type", "from", "to", "gist", "claim")
    d = {k: o[k] for k in keys if k in o}
    if o.get("basis_formula"):
        d["_formula"] = [f for f in o.get("formulas") or [] if f.get("id") == o["basis_formula"]]
    return d


def row_part(r: dict) -> dict:
    return {k: r.get(k) for k in ("text", "kind", "outside", "claim", "terms", "target")}


def source_part(o: dict) -> dict:
    """引き継ぎ先：基準の定義と、条件の行の全部"""
    return {"card": card_part(o), "rows": [row_part(r) for r in rows(o)]}


def prints(u: dict, src: dict) -> dict:
    o = src[u["card"]]
    return {"row": _h(row_part(rows(o)[u["row"] - 1])), "card": _h(card_part(o)),
            "from": {i: _h(source_part(src[i])) for i in u.get("inherits", [])}}


def books(src: dict) -> dict:
    return {b: _h(t) for b, t in src["_books"].items()}


def qtype(card: str, o: dict, second: bool = False) -> str | None:
    """カードの主の問いの型。行を見ずに、姿から決まる"""
    forms = o.get("forms") or []
    if card in CHARTS:
        return "作れるか"
    if "distribution" in forms:
        return None                       # A 母数から／B 候補が の2つを持つ
    if "procedure" in forms:
        return "手続きか"
    if {"number", "operation"} & set(forms) or "rv" in forms and card not in KIND_NAMES:
        return "量"
    return "当たるか"


def errors(led: dict, src: dict) -> list[str]:
    e = []
    if led["books"] != books(src):
        e.append("製本が変わった（確かめ直し）：" + "・".join(b for b, h in books(src).items() if led["books"].get(b) != h))
    seen, by_row = set(), collections.defaultdict(list)
    for u in led["units"]:
        i = u["id"]
        if i in seen:
            e.append(f"{i}：単位の id が重なる")
        seen.add(i)
        o = src.get(u["card"])
        if not o:
            e.append(f"{i}：カードがない")
            continue
        if not 1 <= u["row"] <= len(rows(o)):
            e.append(f"{i}：原本に {u['row']} 行目がない")
            continue
        by_row[(u["card"], u["row"])].append(i)
        term = u["card"].startswith("TERM-")
        role = u["role"]
        if role not in ({SCOPE, DEFN} | MOVES if term else CLAIM_ROLES):
            e.append(f"{i}：役目の語 {role}")
        if u["need"] not in NEEDS:
            e.append(f"{i}：必要性の語 {u['need']}")
        if role.endswith("仮定") != (u["need"] == "十分条件"):
            e.append(f"{i}：仮定の必要性は「十分条件」（ほかの役目には使わない）")
        if not u["materials"] or set(u["materials"]) - MATERIALS:
            e.append(f"{i}：材料")
        elif u["materials"] == ["c"]:
            e.append(f"{i}：材料が見立て c だけ（③ では行の状態が決まらない）")
        if u["action"] not in ACTIONS:
            e.append(f"{i}：処置の語 {u['action']}")
        # 主の問い
        if term and role in (SCOPE, DEFN):
            q = u.get("about")
            want = qtype(u["card"], o)
            t = u.get("qtype")
            if want and t != want or not want and t not in ("母数から", "候補が"):
                e.append(f"{i}：主の問いの型 {t}（姿からは {want or '母数から／候補が'}）")
            if q not in QTYPES.get(t, ()):
                e.append(f"{i}：主語 {q} は、この問いの型では使わない")
            elif ABOUT[q] != role:
                e.append(f"{i}：主語 {q} なら {ABOUT[q]}（台帳は {role}）")
        # 行き先
        if (role in MOVES) != (u["action"] == "移す"):
            e.append(f"{i}：移す役目と処置が合わない")
        if role in MOVES and not u.get("dest"):
            e.append(f"{i}：移し先がない")
        for d in [u.get("dest")] if u.get("dest") else []:
            if not d.startswith("新設：") and d not in src:
                e.append(f"{i}：移し先 {d} がない")
        for d in u.get("inherits", []):
            if d not in src:
                e.append(f"{i}：引き継ぐ先 {d} がない")
        if u["action"] == "引き継ぎで足りる" and not any(rows(src[d]) for d in u.get("inherits", []) if d in src):
            e.append(f"{i}：引き継ぎで足りるのに、条件の行のある引き継ぎ先がない")
        if u["action"] == "主張の行を正本にする" and not str(rows(o)[u["row"] - 1].get("claim", "")).startswith("CLM-"):
            e.append(f"{i}：原本の行が主張を指していない")
        # 指紋
        if any(d not in src for d in u.get("inherits", [])):
            continue
        now, old = prints(u, src), u.get("prints") or {}
        if now["row"] != old.get("row"):
            same = [n for n, r in enumerate(rows(o), 1) if _h(row_part(r)) == old.get("row")]
            e.append(f"{i}：位置が変わった（今は #{same[0]}。自動で引き継がない）" if same else f"{i}：条件の文・外れの文が変わった（振り分け直し）")
        if now["card"] != old.get("card"):
            e.append(f"{i}：カードの定義・基準の定義・姿・主張の文が変わった（振り分け直し）")
        for d, h in now["from"].items():
            if (old.get("from") or {}).get(d) != h:
                e.append(f"{i}：引き継ぎ先 {d} が変わった（引き継ぎを確かめ直す）")
    for card, n in led["scope"].items():
        for k in ([n] if isinstance(n, int) else n):
            if (card, k) not in by_row:
                e.append(f"{card}#{k}：台帳に単位がない")
    role = {u["id"]: u["role"] for u in led["units"]}
    for c in led["cases"]:
        for i in c["fails"]:
            if i not in role:
                e.append(f"例「{c['case']}」：単位 {i} がない")
            elif c["answer"] not in ANSWERS.get(role[i], ()):
                e.append(f"例「{c['case']}」：{i} は {role[i]} なので、答え「{c['answer']}」と合わない")
    for m in led["missing"]:
        if m["card"] not in src:
            e.append(f"行にない条件：{m['card']} がない")
    return e


def summary(led: dict) -> str:
    U = led["units"]
    T = [u for u in U if u["card"].startswith("TERM-")]
    O = [u for u in U if u not in T]
    r = lambda S: len({(u["card"], u["row"]) for u in S})
    cnt = lambda S, k: "・".join(f"{a} {n}" for a, n in collections.Counter(u[k] for u in S).most_common())
    out = ["# 台帳の数と表（ledger.yaml から作る。手で直さない）", "",
           "作り直し：`python3 build/condition_ledger.py --summary`", "",
           "| | 原本の行 | 単位 |", "| --- | ---: | ---: |",
           f"| 概念 | {r(T)} | {len(T)} |",
           *[f"| {n} | {r(S)} | {len(S)} |" for n, S in (("主張", [u for u in O if u["card"].startswith("CLM-")]), ("関係", [u for u in O if u["card"].startswith("REL-")]))], "",
           f"- 概念の役目：{cnt(T, 'role')}", f"- 概念の処置：{cnt(T, 'action')}", f"- 概念の必要性：{cnt(T, 'need')}",
           f"- 主張・関係の役目：{cnt(O, 'role')}", f"- 主張・関係の処置：{cnt(O, 'action')}",
           f"- 引き継ぐ先を書いた単位：概念 {sum(bool(u.get('inherits')) for u in T)}・主張と関係 {sum(bool(u.get('inherits')) for u in O)}",
           f"- 行にない条件：{len(led['missing'])}",
           f"- v2 から変えた単位（分けたものを含む）：{sum(bool(u.get('changed')) for u in U)}", ""]
    out += ["## 単位", "", "| 単位 | 問い | 役目 | 必要性 | 材料 | 引き継ぐ | 処置 | 理由・迷い | v2 から |", "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for u in U:
        act = u["action"] + (f"（{u['dest']}）" if u.get("dest") else "")
        why = u.get("why", "") + (f" 【迷い】{u['doubt']}" if u.get("doubt") else "")
        cells = [u["id"], u["q"], u["role"], u["need"], ",".join(u["materials"]), "・".join(u.get("inherits", [])), act, why.strip(), u.get("changed", "")]
        out.append("| " + " | ".join(c.replace("|", "｜") for c in cells) + " |")
    out += ["", "## 行にない条件", "", "| カード | 条件 | 役目 | 必要性 | 出どころ |", "| --- | --- | --- | --- | --- |"]
    out += [f"| {m['card']} | {m['text']} | {m['role']} | {m['need']} | {m['from']} |" for m in led["missing"]]
    out += ["", "## 判定の例（外れる単位と、主の問いへの答え）", "", "| 例 | 外れる単位 | 答え |", "| --- | --- | --- |"]
    out += [f"| {c['case']} | {'・'.join(c['fails']) or 'なし'} | {c['answer']} |" for c in led["cases"]]
    return "\n".join(out) + "\n"


def dump(led: dict) -> str:
    return yaml.safe_dump(led, allow_unicode=True, sort_keys=False, width=10**6)


def main(argv: list[str]) -> int:
    path, src = DIR / "ledger.yaml", load_source()
    led = _load(path)
    if argv[:1] == ["--stamp"]:
        ids = set(argv[1:])
        unknown = ids - {"all"} - {u["id"] for u in led["units"]}
        if not ids or unknown:
            print("❌ 単位の id を書く", *sorted(unknown))
            return 1
        for u in led["units"]:
            if "all" in ids or u["id"] in ids:
                u["prints"] = prints(u, src)
        if "all" in ids:
            led["books"] = books(src)
        path.write_text(dump(led), encoding="utf-8")
    if argv[:1] == ["--summary"]:
        (DIR / "summary.md").write_text(summary(led), encoding="utf-8")
    e = errors(led, src)
    p = DIR / "summary.md"
    if not p.exists() or p.read_text(encoding="utf-8") != summary(led):
        e.append("summary.md が台帳と違う（--summary で作り直す）")
    print(*("❌ " + x for x in e), sep="\n") if e else print(f"✅ 台帳 {len(led['units'])} 単位")
    return 1 if e else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
