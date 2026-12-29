"""外部レビュー R6Z〜R9Z（2026-12-12）が手で作った「条件を全部満たす別のデータ」13組：今は止まらずに文が崩れる（issue 819・821）。

確かめる対象：本文の言葉（増えた・どちらも・約・N個の など）を、データを替えたときに文に近い条件が止めるか。
想定する故障：データを替えても build が通り、本文だけが誤った文になる（種類 C。たまたま成り立つ）。
見つけ方：替えたデータで、(1) その章の文に頼ると書いた datasets の条件（used_in にその章）、(2) その章の checks、
(3) build/data_claims.py の3つの形 のどれかが止めるかを見る。ほかの所で止まる理由（単元 U06 の検算が値そのものを固定している、など。
R8Z-04・第9章の V6・V7）は数えない。止めたのが文の条件でなければ、文は守られていないため（渡辺さん 2026-12-12「止まった理由も確かめる」）。
既存のテストとの違い：test_data_claims は、直したあとの誤りを直す前に戻して止まるかを見る。ここは、まだ直していない誤りを、
レビューが見つけたときの別のデータのまま持つ。

初めは全部「今は通ってしまう」（expectedFailure）。渡辺さん 2026-12-12：黙って通る試験にしないため、印を付けて残す。
条件や文を直して止まるようになると「予期しない成功」で落ちるので、そのときにその組の印を外す（印を外す＝直った記録。FIXED）。
文の側を直して、別のデータでも誤った文にならなくなった組は、止まるかではなく、替えたデータで書き出した文を確かめる（BY_TEXT）。

直った記録（2026-12-13。第9章の R9Z を直した。issue 740）：
- R9Z-02a・02b：datasets に個数が同じという条件（len(shopA) == len(shopB) == 7・len(cv_h) == len(cv_w) == 5）を足して止まる
- R9Z-12a：店A・店B のデータの分散が割り切れないという条件で止まる。R9Z-12b：第9章の checks の statistics.mean(twin) == 50 で止まる
- R9Z-03：9.6 の式に丸める前の数（√(偏差平方和÷(n−1))÷平均）を見せる形に直した。替えたデータでも、見せた数から計算した値と答えの表示が同じ
- R9A-03a・03b・14a・14c・18（2026-12-13。R9Z の直しの再審査 R9A の破る例）：datasets の条件（値が正で変動係数の大小が表示の桁でもそろう・
  問7 の s が整数で大小が答えのとおり・問9 で上の柵を超えるのは最大の1人だけ・q5 が0以上の整数）で止まる。問7・問9 の数は本文に手で書かず
  datasets から出すので、R9A-14 の「本文の数だけ変える」形の誤りは起こらない（答えの式が別のデータを指す誤りは止まらないので、
  tests/test_answers.py で、書き出した問いから答えを独立に計算し直して照らす。R9B-02・issue 855）
"""
import copy
import re
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "build"))

import data_claims  # noqa: E402
import section_refs  # noqa: E402
from datasets import data_env, datasets  # noqa: E402
from model import CHECK_ENV, _guard  # noqa: E402

# （章, 替えるデータ, 崩れた文〔レビューの記録〕, 指摘）。値はレビューの記録のまま（14124bb で作られた）
CASES = {
    "R6Z-02 向き（増えた）": ("CH-06", {"storeA": [600, 300, 450, 300], "storeB": [1200, 600, 900, 900]}, "増えた売上は、A店もB店も−300万円"),
    "R6Z-12 向き（見出しと例）": ("CH-06", {"pt46": [50, 60]}, "見出しと例の向きが逆になる"),
    "R7Z-05a 約・≒（得点）": ("CH-07", {"quiz30": "89->99"}, "9÷30≒0.30・約78.30点"),
    "R7Z-05b 約（購入額）": ("CH-07", {"buy40": "7.7->7.5"}, "平均（約3.75千円）"),
    "R7Z-06 手書きの数（別の段落）": ("CH-07", {"mode_a": [6, 10, 4]}, "表は A店20人、注意は A店で40人"),
    "R8Z-03a 比べ（四分位）": ("CH-08", {"shopB": [10, 49, 50, 50, 50, 51, 90]}, "Q₁＝49・Q₃＝51で、間の幅がまるで違う"),
    "R8Z-03b 個数（3つの値）": ("CH-08", {"three": [1, 5, 5, 5, 14]}, "3つの値1, 5, 5, 5, 14"),
    "R8Z-03c 近い（最頻値）": ("CH-08", {"wait10": [1, 1, 1, 6, 6, 7, 8, 9, 9, 62]}, "中央値6.5分（最頻値1分も近い）"),
    "R9Z-02a 個数（店B を9日）": ("CH-09", {"shopB": [10, 90, 20, 80, 50, 30, 70, 50, 50]}, "合計も同じ350個・どちらも7日で割る"),
    "R9Z-02b 個数（体重を9人）": ("CH-09", {"cv_w": [45, 45, 50, 50, 55, 60, 60, 65, 65]}, "5人の…体重・偏差平方和はどちらも250"),
    "R9Z-03 丸めた数の使い回し": ("CH-09", {"cv_h": [154, 158, 159, 172, 177], "cv_w": [60, 64, 65, 78, 83]}, "9.92÷164≒0.061（計算すると 0.060）"),
    "R9Z-12a 約・≒（店A）": ("CH-09", {"shopA": [47, 53, 49, 51, 48, 52, 50]}, "約4・√4≒2個"),
    "R9Z-12b 平均（twin）": ("CH-09", {"twin": [20, 20, 20, 100, 100, 100]}, "…は平均60…一方…も平均50で"),
    # R9A（2026-12-13。R9Z の直しの再審査）の破る例。直したので最初から FIXED
    "R9A-03a 平均が0（体重）": ("CH-09", {"cv_w": [-10, -5, 0, 5, 10]}, "9.6 の展開が0で割る（ZeroDivisionError）"),
    "R9A-03b 表示が同じ（体重）": ("CH-09", {"cv_w": [149.9, 154.9, 159.9, 164.9, 169.9]}, "変動係数がどちらも0.049なのに「体重の方が大きい」"),
    "R9A-14a 問7 の値（22→32）": ("CH-09", {"q7a": "22->32"}, "s＝2・CV＝0.1 のまま（本当は s≒7.572・CV≒0.3245）"),
    "R9A-14c 問9 の最長（40→10）": ("CH-09", {"q9": "40->10"}, "上の柵を超えないのに「1人を外れ値として書き添える」"),
    "R9A-18 販売数が負（q5）": ("CH-09", {"q5": [-1, 5, 5, 7, 9]}, "「1日ごとの販売数」に −1 個"),
    # 独立審査 2026-12-14 の破る例（R9B-07 の条件が浮動小数の比べで、割り切れる √7.84 を通した）。割り切れるかを exact に1つにして直した
    "R9B-07 割り切れる（q5 を 0,3,5,5,11）": ("CH-09", {"q5": [0, 3, 5, 5, 11]}, "√12.96＝3.6 なのに「≒3.6」"),
    "R9C-03 割り切れる（q5 を 1,2,5,5,9）": ("CH-09", {"q5": [1, 2, 5, 5, 9]}, "√7.84＝2.8 なのに「≒2.8」"),
}


def _changed(changes: dict) -> dict:
    ds = copy.deepcopy(datasets())
    for name, new in changes.items():
        vals = list(ds[name]["values"])
        if isinstance(new, str):   # "89->99"：1つの値だけ替える
            a, b = (float(x) for x in new.split("->"))
            i = vals.index(int(a) if a.is_integer() else a)
            vals[i] = int(b) if b.is_integer() else b
            new = vals
        ds[name]["values"] = new
    return ds


def _env(ds: dict) -> dict:
    import statistics
    data = {**data_env(), **{k: (v["value"] if "value" in v else list(v["values"])) for k, v in ds.items()}}
    return {"__builtins__": {}, **CHECK_ENV, "mean": statistics.mean, "median": statistics.median,
            "mode": statistics.mode, "fmean": statistics.fmean, "set": set, **data}


def _holds(expr: str, env: dict) -> bool:
    try:
        return bool(eval(_guard(expr), env))  # noqa: S307
    except Exception:  # noqa: BLE001（求められない＝成り立たない）
        return False


def stops(ch: str, changes: dict) -> list[str]:
    """替えたデータで、その章の文に近い所が止めた理由（空なら止まらない）"""
    ds = _changed(changes)
    env = _env(ds)
    why = []
    for k, v in ds.items():   # (1) その章に頼ると書いた条件
        for a in v.get("assumptions") or []:
            if any(ch in str(u) for u in a.get("used_in") or []) and not _holds(a["expr"], env):
                why.append(f"条件 {k}：{a['expr']}")
    from unittest import mock

    import datasets as D
    with mock.patch.object(D, "datasets", lambda: ds):   # (2) 本文の {{say:式|文}}（章の checks を移した。issue 846 の A2）
        from datasets import resolve
        parts = [(p.name, section_refs.read_text(p)) for p in sorted((ROOT / "content" / "textbook" / ch).glob("*.md"))]
        parts.append((f"{ch}.yaml", yaml.safe_load(section_refs.read_text(ROOT / "content" / "textbook" / f"{ch}.yaml"))))
        for name, body in parts:
            try:
                D.expand_text(body, name) if isinstance(body, str) else resolve(body, name)
            except Exception as ex:  # noqa: BLE001（書き出せない＝build が止まる）
                why.append(f"{ch} の文：{type(ex).__name__} {str(ex)[:80]}")
    texts = [(f"{ch} {p.stem}", "本文", section_refs.read_text(p)) for p in sorted((ROOT / "content" / "textbook" / ch).glob("*.md"))]
    why += data_claims.errors(texts=texts, ds=ds)   # (3) data_claims の3つの形
    return why


FIXED = {"R9Z-02a 個数（店B を9日）", "R9Z-02b 個数（体重を9人）", "R9Z-12a 約・≒（店A）", "R9Z-12b 平均（twin）",
         "R9A-03a 平均が0（体重）", "R9A-03b 表示が同じ（体重）", "R9A-14a 問7 の値（22→32）", "R9A-14c 問9 の最長（40→10）", "R9A-18 販売数が負（q5）",
         "R9B-07 割り切れる（q5 を 0,3,5,5,11）", "R9C-03 割り切れる（q5 を 1,2,5,5,9）"}
BY_TEXT = {"R9Z-03 丸めた数の使い回し"}


def rendered(ch: str, section: str, changes: dict) -> str:
    """替えたデータで、その節の本文を書き出す（build/datasets.py の expand_text をそのまま使う）"""
    from unittest import mock

    import datasets as D

    ds = _changed(changes)
    with mock.patch.object(D, "datasets", lambda: ds):
        return D.expand_text(section_refs.read_text(ROOT / "content" / "textbook" / ch / f"{section}.md"))


# 直った組を止めるはずの条件（止まった理由にこの文が入っていること）。外の試験の点検（2026-12-13）：前は「理由が空でない」だけを見たので、
# 狙った条件を外しても、別の条件で止まれば合格した（R9Z-02a の日数の条件を外しても、分散の条件で止まって通った）。
# 検出の確かめ（2026-12-14）：datasets.yaml の len(shopA) == len(shopB) == 7 を外すと、R9Z-02a が「狙った条件で止まらない」で落ちることを見た
WANT = {
    "R9Z-02a 個数（店B を9日）": "len(shopA) == len(shopB) == 7",
    "R9Z-02b 個数（体重を9人）": "len(cv_h) == len(cv_w) == 5",
    "R9Z-12a 約・≒（店A）": "条件 shopA：not exact(sum((x - mean(shopA)) ** 2 for x in shopA) / len(shopA), 2)",
    "R9Z-12b 平均（twin）": "データの標準偏差は40と同じになる",   # この say の式が mean(twin) == 50 を持つ
    "R9A-03a 平均が0（体重）": "条件 cv_h：min(cv_h) > 0 and min(cv_w) > 0",
    "R9A-03b 表示が同じ（体重）": "round(statistics.stdev(cv_h) / mean(cv_h), 3) < round(statistics.stdev(cv_w) / mean(cv_w), 3)",
    "R9A-14a 問7 の値（22→32）": "条件 q7a：exact(statistics.stdev(q7a))",
    "R9A-14c 問9 の最長（40→10）": "条件 q9：sum(1 for x in q9 if x > ",
    "R9A-18 販売数が負（q5）": "条件 q5：all(exact(x) and x >= 0 for x in q5)",
    "R9B-07 割り切れる（q5 を 0,3,5,5,11）": "条件 q5：not exact((sum((x - mean(q5)) ** 2 for x in q5) / len(q5)) ** 0.5, 2)",
    "R9C-03 割り切れる（q5 を 1,2,5,5,9）": "条件 q5：not exact((sum((x - mean(q5)) ** 2 for x in q5) / len(q5)) ** 0.5, 2)",
}


def _make(name):
    ch, changes, broken = CASES[name]

    def test(self):
        why = stops(ch, changes)
        self.assertTrue(why, f"{name}：文の条件が止めない（崩れた文：{broken}）")
        if name in WANT:
            self.assertTrue(any(WANT[name] in w for w in why), f"{name}：狙った条件で止まらない（止めた理由：{why}）")
    if name in FIXED:
        return test
    return unittest.expectedFailure(test)   # 今は通ってしまう（issue 821 の段0）。止まるようになったら FIXED へ


class TestReviewVariants(unittest.TestCase):
    def test_every_fixed_case_names_its_condition(self):
        """直った組は、どれも止めるはずの条件を WANT に書く（書き忘れると、別の理由の停止を検出に数える形に戻る）"""
        self.assertEqual(sorted(FIXED - set(WANT)), [])

    def test_cases_still_apply(self):
        """組が今の原本に当てはまること（データの名前が残り、1つだけ替える値が今のデータにある）。これが落ちたら、その組は作り直す"""
        for name, (ch, changes, _) in CASES.items():
            for k, new in changes.items():
                self.assertIn(k, datasets(), name)
                if isinstance(new, str):
                    a = float(new.split("->")[0])
                    self.assertIn(int(a) if a.is_integer() else a, datasets()[k]["values"], name)

    def test_detector_can_stop(self):
        """見つけ方が効くこと（対照）：条件を崩すデータ（店A と店B の平均が違う）では止まる。止まらなければ stops() が壊れている"""
        self.assertTrue(stops("CH-08", {"shopA": [10, 10, 10, 10, 10, 10, 10]}))


    def test_r9z_03_by_text(self):
        """R9Z-03（文を直した組）：替えたデータで 9.6 を書き出し、見せた式 √(A÷B)÷C から計算した値が、答えの表示 D と同じ。
        想定する故障：式に丸めた s を見せ、答えは丸める前から計算する形に戻ると、別のデータで食い違う（レビューでは 9.92÷164≒0.061、計算すると 0.060）。
        検出の確かめ（2026-12-13）：9.6 を前の形（round(s, 2)÷平均≒…）に戻すと、式の形が見つからずに落ちることを見た"""
        name = next(iter(BY_TEXT))
        ch, changes, _ = CASES[name]
        txt = rendered(ch, "s-cv", changes)
        found = re.findall(r"√\(([\d.]+)÷([\d.]+)\)÷([\d.]+)≒\*\*([\d.]+)\*\*", txt)
        self.assertEqual(len(found), 2, f"{name}：9.6 の変動係数の式が2つ見つからない")
        for a, b, c, d in found:
            self.assertEqual(round((float(a) / float(b)) ** 0.5 / float(c), 3), float(d), f"{name}：√({a}÷{b})÷{c}≒{d}")



for _i, _n in enumerate(CASES):
    if _n in BY_TEXT:
        continue
    setattr(TestReviewVariants, f"test_{_i:02d}_{re.sub(r'[^A-Za-z0-9]', '_', _n.split()[0])}", _make(_n))


if __name__ == "__main__":
    unittest.main()
