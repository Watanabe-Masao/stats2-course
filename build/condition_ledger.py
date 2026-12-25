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
PROC, AIM = "手続きの要件", "表の外（目安）"
MOVES = {"移す:主張の仮定", "移す:主張の引き継ぐ定義域", "移す:手続きの設定", "移す:判定の方法"}
CLAIM_ROLES = {ASSUME, "引き継ぐ定義域", "手続きの設定", "表の外（目安）"}
NEEDS = {"数学", "教材の範囲", "十分条件"}
MATERIALS = set("abcd")
ACTIONS = {"そのまま", "分ける", "外れの文を直す", "文を直す", "引き継ぎで足りる", "移す", "主張の行を正本にする", "未決"}
# 条件の主語 → 役目（製本 ③ の「主の問いを、行を見る前に決める」）
ABOUT = {"量": SCOPE, "材料": SCOPE, "作り方": DEFN, "手続き": DEFN, "母数": SCOPE, "候補": DEFN, "対象の範囲": SCOPE, "対象を分ける": DEFN,
         "手続きの要件": PROC, "保証の仮定": ASSUME, "適用の目安": AIM}
# 主の問いの型 → 使える主語
QTYPES = {"量": {"量"}, "作れるか": {"材料", "作り方"}, "手続きか": {"手続き"}, "母数から": {"母数"}, "候補が": {"候補"}, "当たるか": {"対象の範囲", "対象を分ける"},
          "定まるか": {"手続きの要件"}, "保証が使えるか": {"保証の仮定", "適用の目安"}}
# 問いは「型」か「型：問いの文」で書く（同じ型の問いを2つ持つカードは、文で区別する）
# 姿だけで主の問いが決まる組。ほかの姿と図表は、台帳の questions にカードごとに書く（ないと止まる）
AUTO = {("number",): ["量"], ("operation",): ["量"], ("number", "operation"): ["量"], ("distribution",): ["母数から", "候補が"]}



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


def qtypes(card: str, src: dict, led: dict) -> list[str] | None:
    """カードの主の問いの型。書いてあればそれ、なければ姿だけで決まるもの。どちらでもなければ None"""
    return led["questions"].get(card) or AUTO.get(tuple(sorted(src[card].get("forms") or [])))


def role_errors(i: str, u: dict, src: dict, led: dict) -> list[str]:
    """役目・必要性・問い・行き先・引き継ぎ。単位と「行にない条件」の両方に当てる"""
    e, term, role = [], u["card"].startswith("TERM-"), u["role"]
    if role not in ({SCOPE, DEFN, PROC, ASSUME, AIM} | MOVES if term else CLAIM_ROLES):
        e.append(f"{i}：役目の語 {role}")
    if u["need"] not in NEEDS:
        e.append(f"{i}：必要性の語 {u['need']}")
    if u["need"] == "十分条件" and not role.endswith("仮定"):
        e.append(f"{i}：「十分条件」は仮定だけに使う")
    if role.endswith("仮定") and u["need"] != "十分条件":
        e.append(f"{i}：仮定の必要性は十分条件（外れると主張が意味を持たないなら、引き継ぐ定義域）")
    if term and role not in MOVES:
        want, t, q = qtypes(u["card"], src, led), u.get("qtype"), u.get("about")
        if not want:
            e.append(f"{i}：主の問いが決まっていない（questions に書く）")
        elif t not in want:
            e.append(f"{i}：主の問いの型 {t}（このカードは {'・'.join(want)}）")
        elif q not in QTYPES[t.split("：")[0]]:
            e.append(f"{i}：主語 {q} は、この問いの型では使わない")
        elif ABOUT[q] != role:
            e.append(f"{i}：主語 {q} なら {ABOUT[q]}（台帳は {role}）")
    for d in u.get("inherits", []):
        if d not in src:
            e.append(f"{i}：引き継ぐ先 {d} がない")
    return e


def answer_errors(c: dict, u: dict) -> list[str]:
    """例の答えが、製本 ③ の決まった言い方と合うか。対象・主語が付いているかは「は、」で見る"""
    a, role, e, t = c["answer"], u["role"], [], (u.get("qtype") or "").split("：")[0]
    if c.get("second"):                    # 2つ目の問い（出来上がった物が、この定義のものか）：材料の条件も、当たるかを分ける
        role, t = DEFN, "当たるか"
    if role == DEFN:
        ok = a.endswith("ではない") and "は、" in a
    elif role in (SCOPE, "引き継ぐ定義域"):
        if u["need"] == "教材の範囲":
            ok = "この定義の" in a and "としては対象外" in a and "求められない" not in a and "作れない" not in a
        elif t == "量" or role != SCOPE:
            ok = "求められない" in a
        elif t in ("作れるか", "母数から"):
            ok = "作れない" in a
        else:
            ok = "対象外" in a
    elif role == "移す:主張の引き継ぐ定義域":
        ok = "とは読めない" in a
    elif role == PROC:
        ok = "この手続きとして定まらない" in a
    elif role.endswith("仮定"):
        ok = "この根拠では保証されない" in a
    else:
        ok = False
    if not ok:
        e.append(f"例「{c['case']}」：{u['id']} は {role}・{u['need']} なので、答え「{a}」と合わない")
    return e


# 外れる単位のない例の答え（製本 ③ の「決まった言い方」）
OPEN_ANSWERS = ("この情報からは判断できない", "この表示からは判断できない", "材料を確かめに戻る")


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
        role = u["role"]
        e += role_errors(i, u, src, led)
        if not u["materials"] or set(u["materials"]) - MATERIALS:
            e.append(f"{i}：材料")
        elif u["materials"] == ["c"]:
            e.append(f"{i}：材料が見立て c だけ（③ では行の状態が決まらない）")
        if u["action"] not in ACTIONS:
            e.append(f"{i}：処置の語 {u['action']}")
        # 行き先
        if (role in MOVES) != (u["action"] == "移す"):
            e.append(f"{i}：移す役目と処置が合わない")
        if role in MOVES and not u.get("dest"):
            e.append(f"{i}：移し先がない")
        for d in [u.get("dest")] if u.get("dest") else []:
            if not d.startswith("新設：") and d not in src:
                e.append(f"{i}：移し先 {d} がない")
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
    known = {u["id"]: u for u in led["units"]}
    for m in led["missing"]:
        if m["card"] not in src:
            e.append(f"行にない条件 {m['id']}：カードがない")
            continue
        if m["id"] in known:
            e.append(f"行にない条件 {m['id']}：id が重なる")
        known[m["id"]] = m
        e += role_errors(m["id"], m, src, led)
        if m["role"] in MOVES and not (str(m.get("dest", "")).startswith("新設：") or m.get("dest") in src):
            e.append(f"行にない条件 {m['id']}：移し先がない")
        if m.get("card_print") != _h(card_part(src[m["card"]])):
            e.append(f"{m['id']}：カードの基準の定義が変わった（行にない条件を拾い直す）")
    # 基準の定義が指す概念の要件を落としていないか（③ の「引き継ぐ」）
    held = collections.defaultdict(set)
    for u in known.values():
        held[u["card"]].update(u.get("inherits", []))
    for card in {u["card"] for u in known.values()}:
        b = src.get(card, {}).get("basis")
        for t in (b.get("terms") or []) if isinstance(b, dict) else []:
            if rows(src.get(t, {})) and t not in held[card] and t not in led["no_inherit"].get(card, {}):
                e.append(f"{card}：基準の定義が指す {t} の要件を、引き継ぐ先にも no_inherit（わけ）にも書いていない")
    for c in led["cases"]:
        if not c["fails"] and not c["answer"].startswith(OPEN_ANSWERS) and not c.get("holds"):
            e.append(f"例「{c['case']}」：外れる単位がないのに、答えが「判断できない」「材料を確かめに戻る」でも、成り立つ例（holds）でもない")
        for i in c["fails"]:
            if i not in known:
                e.append(f"例「{c['case']}」：単位 {i} がない")
            else:
                if c.get("second") and not any(c["second"] == q for q in led["questions"].get(known[i]["card"], [])):
                    e.append(f"例「{c['case']}」：2つ目の問い「{c['second']}」が questions にない")
                e += answer_errors(c, known[i])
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
           f"- 行にない条件：{len(led['missing'])}・定義の変更の候補：{len(led['candidates'])}",
           f"- 前の版（v4）から変えた単位：{sum('E-' in u.get('changed', '') for u in U)}", ""]
    out += ["## 単位", "", "| 単位 | 問い | 役目 | 必要性 | 材料 | 引き継ぐ | 処置 | 理由・迷い | 変えたわけ |", "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for u in U:
        act = u["action"] + (f"（{u['dest']}）" if u.get("dest") else "")
        why = u.get("why", "") + (f" 【迷い】{u['doubt']}" if u.get("doubt") else "")
        cells = [u["id"], u["q"], u["role"], u["need"], ",".join(u["materials"]), "・".join(u.get("inherits", [])), act, why.strip(), u.get("changed", "")]
        out.append("| " + " | ".join(c.replace("|", "｜") for c in cells) + " |")
    out += ["", "## 行にない条件（基準の定義・主張の文にあって、条件の行に無い）", "", "| id | 条件 | 役目 | 必要性 | 引き継ぐ | 出どころ |", "| --- | --- | --- | --- | --- | --- |"]
    out += [f"| {m['id']} | {m['text']} | {m['role']} | {m['need']} | {'・'.join(m.get('inherits', []))} | {m['from']}{'。移し先は' + m['dest'] if m.get('dest') else ''} |" for m in led["missing"]]
    out += ["", "## 定義の変更の候補（決まるまで、答えの確定に使わない）", "", "| カード | 条件 | わけ | 案 |", "| --- | --- | --- | --- |"]
    out += [f"| {m['card']} | {m['text']} | {m['why']} | {m['plan']} |" for m in led["candidates"]]
    out += ["", "## 引き継がないと決めた、基準の定義が指す概念", "", "| カード | 概念 | わけ |", "| --- | --- | --- |"]
    out += [f"| {c} | {t} | {w} |" for c, d in led["no_inherit"].items() for t, w in d.items()]
    out += ["", "## 主の問いの型を、カードごとに書いたもの", "", "| 型 | カード |", "| --- | --- |"]
    by = collections.defaultdict(list)
    for c, q in led["questions"].items():
        by["・".join(q)].append(c)
    out += [f"| {q} | {'・'.join(v)} |" for q, v in by.items()]
    out += ["", "## 判定の例（外れる単位と、主の問いへの答え）", "", "| 例 | 外れる単位 | 答え |", "| --- | --- | --- |"]
    out += [f"| {c['case']} | {'・'.join(c['fails']) or 'なし'} | {'（2つ目の問い）' if c.get('second') else ''}{c['answer']} |" for c in led["cases"]]
    return "\n".join(out) + "\n"


def dump(led: dict) -> str:
    return yaml.safe_dump(led, allow_unicode=True, sort_keys=False, width=10**6)


def main(argv: list[str]) -> int:
    path, src = DIR / "ledger.yaml", load_source()
    led = _load(path)
    if argv[:1] == ["--stamp"]:
        ids = set(argv[1:])
        unknown = ids - {"all"} - {u["id"] for u in led["units"] + led["missing"]}
        if not ids or unknown:
            print("❌ 単位の id を書く", *sorted(unknown))
            return 1
        for u in led["units"]:
            if "all" in ids or u["id"] in ids:
                u["prints"] = prints(u, src)
        for m in led["missing"]:
            if "all" in ids or m["id"] in ids:
                m["card_print"] = _h(card_part(src[m["card"]]))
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
