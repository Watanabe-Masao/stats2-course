#!/usr/bin/env python3
"""実験室の原本（content/experiments.yaml）の文に手で書いた数を増やさない（#714。渡辺さん 2026-12-05）。

確かめる対象：問いの文（題・課題・選び肢・返事・発見・予測・操作・理解判定など）に出る小数と % の数のうち、
  同じ実験室のデータ（条件の値。p: 0.3 なら 0.3 と 30%）にないもの。
想定する故障：画面（math-lab の実験室）が理論から出す数を原本の文にも書き写し、条件を変えたとき原本の文だけ古くなる
  （#698 の B-02 で 28% と 29% が並んだのと同じ形。画面の側は knowledge-net の check-lab-numbers.mjs が止める）。
見つけ方：実験室ごと・欄の種類（画面に出ない／出る）ごとの数を、記録した上限（docs/exp-numbers.json）と比べる。
  増えたら止める。減ったら上限を下げるよう止める（上限を古いままにしない）。
  数の役割の4種類（#698）：① 数学的な定数（100%）は数えない。② 設定値（95%・5% など）と ③ 文にだけ出る条件
  （別の場面の例・つまみの範囲など）は上限に入れてよい。④ 計算・起こした結果は、画面に出ない欄（finds・predict・
  operate・judge）では書かない（2026-12-05 に外した）。画面に出る欄の ④ は、まだ上限に入っている（#714 の残り）。
既存との違い：build の checks は書いた式が合うかを見る。ここは、検算のない数が文に増えないかを見る。

上限を書き直す：python3 build/exp_numbers.py --update
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIMITS = ROOT / "docs" / "exp-numbers.json"
HIDDEN = {"finds", "predict", "operate", "judge"}   # 実験室の画面に出ない欄（型に持つだけ。Notion にも出さない）
NUM = re.compile(r"(?<![\w.])\d+\.\d+(?![\w.])|(?<![\w.])\d+(?:\.\d+)?%")
MATH_CONSTANTS = {"100%"}


def _data_numbers(o, acc: set[float]) -> None:
    if isinstance(o, dict):
        for v in o.values():
            _data_numbers(v, acc)
    elif isinstance(o, list):
        for v in o:
            _data_numbers(v, acc)
    elif isinstance(o, (int, float)) and not isinstance(o, bool):
        acc.add(round(float(o), 6))
        acc.add(round(float(o) * 100, 6))


def text_numbers(exp: dict) -> dict[str, list[str]]:
    """実験室1つの文の数のうち、データにないもの（欄の種類ごと）"""
    data: set[float] = set()
    _data_numbers(exp, data)
    out: dict[str, list[str]] = {"hidden": [], "shown": []}

    def walk(o, key):
        if isinstance(o, dict):
            for k, v in o.items():
                walk(v, k)
        elif isinstance(o, list):
            for v in o:
                walk(v, key)
        elif isinstance(o, str):
            for m in NUM.findall(o):
                if m in MATH_CONSTANTS or round(float(m.rstrip("%")), 6) in data:
                    continue
                out["hidden" if key in HIDDEN else "shown"].append(f"{key}: {m}（{o[:40]}…）")

    walk(exp, None)
    return out


def counts(exps: list[dict]) -> dict[str, int]:
    now: dict[str, int] = {}
    for x in exps:
        for kind, hits in text_numbers(x).items():
            if hits:
                now[f"{x['id']}:{kind}"] = len(hits)
    return dict(sorted(now.items()))


def errors(exps: list[dict]) -> list[str]:
    now = counts(exps)
    limits = json.loads(LIMITS.read_text(encoding="utf-8")) if LIMITS.exists() else {}
    out = []
    by_id = {x["id"]: x for x in exps}
    for key in sorted(set(now) | set(limits)):
        n, lim = now.get(key, 0), limits.get(key, 0)
        if n > lim:
            eid, kind = key.split(":")
            hits = text_numbers(by_id[eid])[kind]
            where = "画面に出ない欄。計算・起こした結果の数は書かず、言葉で書く" if kind == "hidden" else "画面に出る欄。条件のデータに入れるか、画面が出す"
            out.append(f"実験室の文の数 {key}：{n}（上限 {lim}）。{where}（#714）\n    " + "\n    ".join(hits))
        elif n < lim:
            out.append(f"実験室の文の数 {key}：{n} に減った（上限 {lim}）。python3 build/exp_numbers.py --update で上限を下げる")
    return out


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from network import load_experiments

    exps = load_experiments()
    if "--update" in sys.argv:
        LIMITS.write_text(json.dumps(counts(exps), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"上限を書き直した：{LIMITS.relative_to(ROOT)}")
        sys.exit(0)
    errs = errors(exps)
    print("\n".join(errs) if errs else f"✅ 実験室の文の数（{sum(counts(exps).values())} 個。上限のまま）")
    sys.exit(1 if errs else 0)
