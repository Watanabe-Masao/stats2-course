"""本文の数の印（#799 の S2・S3。渡辺さん 2026-12-11：定義の本は教材の原本、本文は {{def}}、照合は教材の CI で公開の前に）。

原本の書き方（教科書の本文だけ）
- 計算した数：`{{def:定義の id|書式}}`。書式は Assure の num:d・pct:d・pctabs:d。同じ定義を別のデータに当てるときは
  `{{def:定義の id|書式|定義の中の名前=データの名前; …}}`。定義は content/definitions.yaml（Tally の ID を組み合わせた式。形は Assure の
  docs/using.md の「定義の本」のまま）、データは content/datasets.yaml
- 元のデータの1つ：`{{data:データの名前@番号}}`（0 から数える）。1つの数（value）のデータは `{{data:名前@}}`

build は Assure の結び付けの束（docs/assure/assure-bind.mjs の show）を node で呼んで文字にし、教科書の JSON には
`[[def:id@書式@読み替え|文字]]`・`[[data:名前@番号|文字]]` の印を残す（画面は照合が読む属性の span で出す。kn-book 改訂7）。
照合のために out/site/assure/ に定義の本・データ・本文（印は span）を書き、`node docs/assure/assure-check.mjs` で計算し直して比べ、
印の無い数を節ごとに数える（上限は content/assure-limits.json。移すたびに下げる。表に無い節は 0）。
"""
from __future__ import annotations

import json
import re
import subprocess
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DEFS = ROOT / "content" / "definitions.yaml"
LIMITS = ROOT / "content" / "assure-limits.json"
OUT = ROOT / "out" / "site" / "assure"
DEF = re.compile(r"\{\{def:([^{}|]+)\|([^{}|]+)(?:\|([^{}]+))?\}\}")
DATA_AT = re.compile(r"\{\{data:([A-Za-z_][A-Za-z0-9_]*)@(\d*)\}\}")


@lru_cache(maxsize=1)
def book() -> dict:
    if not DEFS.exists():
        return {"definitions": []}
    with open(DEFS, encoding="utf-8") as f:
        d = yaml.safe_load(f) or {}
    return {"definitions": d.get("definitions") or []}


def _num(x) -> str:
    """データの数を、Assure に渡す数の文字にする（浮動小数の誤差を持ち込まない。整数はそのまま、小数は YAML に書いた形）"""
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        raise ValueError(f"datasets.yaml の値 {x!r} は数でない")
    if isinstance(x, int):
        return str(x)
    s = repr(x)
    if "e" in s or "E" in s:
        raise ValueError(f"datasets.yaml の値 {x!r} を数の文字にできない（指数の形）")
    return s


@lru_cache(maxsize=1)
def data() -> dict:
    from datasets import datasets
    return {k: (_num(v["value"]) if "value" in v else [_num(x) for x in v["values"]]) for k, v in datasets().items()}


def _args(spec: str | None) -> dict[str, str]:
    out = {}
    for part in (spec or "").split(";"):
        if part.strip():
            k, _, v = part.partition("=")
            out[k.strip()] = v.strip()
    return out


def _show(reqs: list[tuple[str, str, str | None]], where: str) -> list[str]:
    """定義の id・書式・読み替えの並びを、束の show で文字にする（1つの原稿につき node を1回呼ぶ）"""
    d = data()
    jobs = []
    for i, f, a in reqs:
        dd = dict(d)
        for k, v in _args(a).items():
            if v not in d:
                raise ValueError(f"{where}：{{{{def:{i}|{f}|{a}}}}} の読み替えのデータ {v} が content/datasets.yaml にない")
            dd[k] = d[v]
        jobs.append({"id": i, "fmt": f, "data": dd})
    js = ("import { show } from './docs/assure/assure-bind.mjs';"
          "let s='';process.stdin.on('data',c=>s+=c).on('end',()=>{const {book,jobs}=JSON.parse(s);"
          "process.stdout.write(JSON.stringify(jobs.map(j=>show(book,j.id,j.data,j.fmt))));});")
    r = subprocess.run(["node", "--input-type=module", "-e", js], input=json.dumps({"book": book(), "jobs": jobs}),
                       capture_output=True, text=True, cwd=ROOT, check=False)
    if r.returncode:
        raise RuntimeError(f"{where}：Assure の束を呼べなかった：{r.stderr.strip()[:300]}")
    out = []
    for (i, f, a), res in zip(reqs, json.loads(r.stdout)):
        if not res.get("ok"):
            raise ValueError(f"{where}：{{{{def:{i}|{f}}}}} を求められない：{res.get('reason')}")
        out.append(res["text"])
    return out


def expand(s: str, where: str) -> str:
    """原稿の {{def}}・{{data:名前@番号}} を、印つきの文字にする（教科書の本文だけ。ほかの所では datasets.expand_text が止める）"""
    if "{{def:" not in s and not DATA_AT.search(s):
        return s
    reqs = [(m.group(1).strip(), m.group(2).strip(), (m.group(3) or "").strip() or None) for m in DEF.finditer(s)]
    texts = iter(_show(reqs, where)) if reqs else iter(())

    def one_def(m):
        i, f, a = m.group(1).strip(), m.group(2).strip(), (m.group(3) or "").strip()
        return f"[[def:{i}@{f}{'@' + a if a else ''}|{next(texts)}]]"

    def one_data(m):
        from datasets import _fmt, datasets
        name, at = m.group(1), m.group(2)
        ds = datasets().get(name)
        if ds is None:
            raise ValueError(f"{where}：データ {name} が content/datasets.yaml にない")
        if at == "":
            if "value" not in ds:
                raise ValueError(f"{where}：{{{{data:{name}@}}}} は1つの数のデータだけ（並びは @番号）")
            return f"[[data:{name}|{_fmt(ds['value'], None)}]]"
        vals = ds.get("values") or []
        if int(at) >= len(vals):
            raise ValueError(f"{where}：{{{{data:{name}@{at}}}}} の番号が並びの外（{len(vals)} 個）")
        return f"[[data:{name}@{at}|{_fmt(vals[int(at)], None)}]]"

    s = DEF.sub(one_def, s)
    s = DATA_AT.sub(one_data, s)
    if "{{def:" in s:
        raise ValueError(f"{where}：{{{{def:…}}}} の書き方が違う（{{{{def:定義の id|書式}}}} か {{{{def:定義の id|書式|名前=データ; …}}}}）")
    return s


# ---- 照合（Assure の assure-check.mjs）に渡すもの

_ATTR = {"def": ("data-def", "data-fmt", "data-args"), "data": ("data-data", "data-at")}


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")


def to_check_text(md: str) -> str:
    """教科書の JSON の文を、照合が読む本文にする：数の印は span、概念の語・章への参照は語だけ、コードは <code>"""
    def mark(m):
        key, text = m.group(1), m.group(2)
        if key.startswith("def:"):
            i, f, *a = key[4:].split("@")
            attrs = f'data-def="{_esc(i)}" data-fmt="{_esc(f)}"' + (f' data-args="{_esc(a[0])}"' if a else "")
            return f"<span {attrs}>{text}</span>"
        if key.startswith("data:"):
            n, *at = key[5:].split("@")
            return f'<span data-data="{_esc(n)}"' + (f' data-at="{_esc(at[0])}"' if at else "") + f">{text}</span>"
        return text
    return re.sub(r"\[\[([^|\]]+)\|([^\]]+)\]\]", mark, md)


def _texts_of(blocks: list) -> list[str]:
    out = []
    for b in blocks or []:
        t = b.get("t")
        if t == "md":
            out.append(to_check_text(b["md"]))
        elif t == "box":
            if b.get("title"):
                out.append(to_check_text(b["title"]))
            out += _texts_of(b.get("blocks"))
        elif t == "fig" and b.get("caption"):
            out.append(to_check_text(b["caption"]))
        elif t == "lab" and b.get("task"):
            out.append(to_check_text(b["task"]))
        elif t == "code":
            out.append(f"<code>{_esc(b.get('code', ''))}</code>")
    return out


def write_check_inputs(book_json: dict) -> list[dict]:
    """out/site/assure/ に定義の本・データ・本文を書く（節ごと。page は「章の id/節の id」）"""
    OUT.mkdir(parents=True, exist_ok=True)
    texts = []
    for ch in book_json.get("chapters", []):
        for sec in ch.get("sections", []):
            texts.append({"page": f"{ch['id']}/{sec['id']}", "text": "\n\n".join(_texts_of(sec.get("blocks")))})
    (OUT / "definitions.json").write_text(json.dumps(book(), ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "data.json").write_text(json.dumps(data(), ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "texts.json").write_text(json.dumps(texts, ensure_ascii=False, indent=1), encoding="utf-8")
    return texts


def run_check(report: Path | None = None) -> tuple[int, dict]:
    """照合を走らせる。戻り値は終了コード（0 一致・1 食い違い・2 入力の誤り）と報告"""
    report = report or (ROOT / "out" / "assure-report.json")
    cmd = ["node", str(ROOT / "docs" / "assure" / "assure-check.mjs"), "--dir", str(OUT), "--json", str(report)]
    if LIMITS.exists():
        cmd += ["--limits", str(LIMITS)]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT, check=False)
    rep = json.loads(report.read_text(encoding="utf-8")) if report.exists() else {}
    if r.returncode and not rep:
        rep = {"stderr": (r.stderr or r.stdout)[-2000:]}
    return r.returncode, rep


def main() -> int:
    """`python3 build/assure_marks.py`：build が書いた out/site/assure を照合する（CI と公開の前）。
    `--limits-now`：今の印の無い数を上限の表に書く（移したあと、下がった数で表を下げるとき。上げる向きには書かない）"""
    import sys
    code, rep = run_check()
    s = rep.get("summary") or {}
    if "--limits-now" in sys.argv:
        now = {u["page"]: u["count"] for u in rep.get("unmarked") or [] if u.get("count")}
        old = json.loads(LIMITS.read_text(encoding="utf-8")) if LIMITS.exists() else None
        if old is not None:
            up = {p: (old.get(p, 0), n) for p, n in now.items() if n > old.get(p, 0)}
            if up:
                print("❌ 印の無い数が上限より増えた節がある（上限は下げる向きにだけ書く）：" + "・".join(f"{p} {a}→{b}" for p, (a, b) in up.items()))
                return 1
        LIMITS.write_text(json.dumps(dict(sorted(now.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"上限の表を書いた：{len(now)} 節・合計 {sum(now.values())}")
        return 0
    if code:
        print(f"❌ 本文の数の照合（Assure）：終了コード {code}")
        for k in ("inputErrors", "mismatches", "book", "limitErrors"):
            for x in (rep.get(k) or [])[:10]:
                print(f"  - {k}：{json.dumps(x, ensure_ascii=False)[:300]}")
        for u in [u for u in rep.get("unmarked") or [] if u.get("count", 0) > u.get("limit", 0)][:10]:
            print(f"  - 印の無い数：{u['page']} {u['count']}（上限 {u.get('limit', 0)}）")
        if rep.get("stderr"):
            print(rep["stderr"])
        return 1
    print(f"✅ 本文の数の照合（Assure）：{json.dumps(s, ensure_ascii=False)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
