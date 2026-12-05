"""例題のデータを1か所に置き、本文・図・ラボ・作業台から参照する（#717 の第8章の見本。#714。渡辺さん 2026-12-05：
「条件の数は設定から、結果の数は計算から」）。

原本の書き方
- データ：content/datasets.yaml に `id: {name, unit, values}`。id は名前（英字・数字・_）
- 本文・yaml の文：`{{data:buy10}}` → 「1, 1, 2, …」（値を「, 」で並べる）。`{{data:buy10|json}}` → [1,1,2,…]（ラボの JS）
- 計算した数：`{{val:式}}`。式は検算の式と同じ関数（mean・median・mode・sum・len など）とデータの id（buy10 はその値の並び）。
  `{{val:式|.1f}}` のように書式も付けられる。書式がなければ、整数はそのまま、小数は余分な 0 を付けずに書く
- yaml の値：`{dataset: buy10}` → その値の並び（図の spec の data・作業台の values など）。`distinct: true` で重なりを除いて小さい順。
  値が `{{val:式}}` だけの文字列は数になる（ラボの expect など）
- 1つの数の条件は `id: {name, value}`（例：最大の値を替える先）

読み込みのとき（model.load_yaml と単元の本文を読むとき）に展開するので、ほかの build（Notion・知識ネットワーク・ラボ・
検算・lint）は展開した文だけを見る。データを1か所直すと、本文・図・ラボの数がいっしょに変わる。
"""
from __future__ import annotations

import json
import re
import statistics
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PATH = ROOT / "content" / "datasets.yaml"
TOKEN = re.compile(r"\{\{(data|val):([^{}|]+?)(?:\|([^{}]+))?\}\}")


@lru_cache(maxsize=1)
def datasets() -> dict[str, dict]:
    if not PATH.exists():
        return {}
    with open(PATH, encoding="utf-8") as f:
        d = yaml.safe_load(f) or {}
    for k, v in d.items():
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", k):
            raise ValueError(f"datasets.yaml：id {k} は英字・数字・_ だけ（式の中で名前として使う）")
        if "value" in v:   # 1つの数の条件（例：最大の値を替える先）
            if not isinstance(v["value"], (int, float)) or isinstance(v["value"], bool):
                raise ValueError(f"datasets.yaml：{k} の value は数")
            continue
        if not isinstance(v.get("values"), list) or not v["values"]:
            raise ValueError(f"datasets.yaml：{k} に values（数の並び）か value（1つの数）がない")
    return d


def _fmt(v, spec: str | None) -> str:
    if spec:
        return format(float(v), spec)
    if isinstance(v, bool):
        raise ValueError(f"{{{{val:…}}}} の値が真偽 {v}（数を返す式にする）")
    f = float(v)
    if f.is_integer():
        return str(int(f))
    return f"{f:.6g}"


def data_env() -> dict:
    """データの id → 値（検算の式からも使う）"""
    return {k: v["value"] if "value" in v else list(v["values"]) for k, v in datasets().items()}


def _env() -> dict:
    from model import CHECK_ENV   # 検算の式と同じ関数で計算する（別の計算の道具を増やさない）
    env = {"__builtins__": {}, **CHECK_ENV, "mean": statistics.mean, "median": statistics.median,
           "mode": statistics.mode, "fmean": statistics.fmean}
    env.update(data_env())
    return env


def expand_text(s: str, where: str = "") -> str:
    if "{{data:" not in s and "{{val:" not in s:
        return s
    ds = datasets()

    def one(m):
        kind, arg, spec = m.group(1), m.group(2).strip(), (m.group(3) or "").strip() or None
        if kind == "data":
            if arg not in ds:
                raise ValueError(f"{where}：データ {arg} が content/datasets.yaml にない")
            if "value" in ds[arg]:
                return _fmt(ds[arg]["value"], spec)
            vals = ds[arg]["values"]
            if spec == "json":
                return json.dumps(vals, separators=(",", ":"))
            if spec:
                raise ValueError(f"{where}：{{{{data:{arg}|{spec}}}}} の書式は json だけ")
            return ", ".join(_fmt(x, None) for x in vals)
        from model import _guard
        return _fmt(eval(_guard(arg), _env()), spec)  # noqa: S307（原本は自分たちで管理。_guard が _ で始まる名前を止める）

    return TOKEN.sub(one, s)


def resolve(obj, where: str = ""):
    """yaml を読んだあとの値の中の {dataset: id} と {{data:}}・{{val:}} を展開する"""
    if isinstance(obj, dict):
        if "dataset" in obj and set(obj) <= {"dataset", "distinct"}:
            ds = datasets()
            if obj["dataset"] not in ds:
                raise ValueError(f"{where}：データ {obj['dataset']} が content/datasets.yaml にない")
            d = ds[obj["dataset"]]
            if "value" in d:
                return d["value"]
            return sorted(set(d["values"])) if obj.get("distinct") else list(d["values"])
        return {k: resolve(v, where) for k, v in obj.items()}
    if isinstance(obj, list):
        return [resolve(v, where) for v in obj]
    if isinstance(obj, str):
        m = TOKEN.fullmatch(obj.strip())
        if m and m.group(1) == "val" and not m.group(3):   # 値そのものが {{val:式}} なら数のまま（ラボの expect など）
            v = float(expand_text(obj.strip(), where))
            return int(v) if v.is_integer() else v
        return expand_text(obj, where)
    return obj
