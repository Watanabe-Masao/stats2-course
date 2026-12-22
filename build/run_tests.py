#!/usr/bin/env python3
"""単体テストを、生成の前と後の2つの段に分けて走らせる（issue 976）。

使い方:
    python3 build/run_tests.py pre     # 生成物（out/）に頼らない試験。build.py の前に走らせる
    python3 build/run_tests.py post    # 生成物を材料にする試験（@after_build の印）。build.py のあとに走らせる
    python3 build/run_tests.py pre -k 名前   # 名前で絞る（原因を調べるとき。-v で1つずつ出す）
check_all.sh・check_changed.py・CI はここを通る。飛ばした試験が1つでもあれば止まる（終了コード 1）。

確かめる対象：生成物や道具がないために走らなかった試験を「通った」に数えないこと。
想定する故障：試験が「生成物がなければ飛ばす」作りで、試験の段が生成より前にあるため、CI では毎回飛ばされる
  （PR 971 で build/review_pack.py の引数を足したとき、試験の呼び出しの直し忘れが CI を通った）。
見つけ方：試験を印で2つの段に分け、段ごとに「走った・後の段へ回した・飛ばした」を数えて出す。飛ばしが 0 でなければ止める。
既存との違い：python3 -m unittest discover -s tests は、飛ばした数を最後の1行に出すだけで、終了コードは 0 のまま。

試験の側の決まり（この4つだけ。tests/ の中で out/ の道や skipTest を直に書かない。TestStageRules が見張る）:
    @after_build              生成物を材料にする試験（関数にもクラスにも付く）
    generated("site/…")       out/ の下のファイル。なければ落とす（手で unittest を直に走らせたときだけ飛ばす）
    need_tool(あるか, "名前")   外の道具（node・webR など）。なければ落とす（手で直に走らせたときだけ飛ばす）
    out_scratch()             out/ の下に一時のファイルを置く試験の置き場（生成物は読まない）
飛ばしてよい試験を作るとき：下の ALLOWED_SKIPS に、試験の id と理由を1行足す（「試しにくい」は理由にならない）。今は空。
確かめられないこと：out/ が今の原本から作られたか（古い out/ を読んでいないか）。check_all.sh と check_changed.py は
  生成のすぐあとに post を走らせるので順で守る。post だけを手で走らせたときは守られない。
"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STAGES = ("pre", "post")
ALLOWED_SKIPS: dict[str, str] = {}   # 試験の id → 飛ばしてよい理由


def _stage() -> str:
    return os.environ.get("TEST_STAGE", "")   # このファイルから走らせたときだけ pre・post が入る


def after_build(obj):
    """生成物を材料にする試験の印。post の段で走る。"""
    obj.__test_stage__ = "post"
    return obj


def generated(rel: str) -> Path:
    path = ROOT / "out" / rel
    if _stage() == "pre":
        raise AssertionError(f"生成の前の段の試験が生成物 out/{rel} を読もうとした（@after_build の印を付ける）")
    if path.exists():
        return path
    if _stage() == "post":
        raise AssertionError(f"生成物 out/{rel} がない（python3 build/build.py のあとで走らせる。飛ばさない）")
    raise unittest.SkipTest(f"生成物 out/{rel} がない（生成の後の段で走る：python3 build/run_tests.py post）")


def out_scratch() -> Path:
    """out/ の下に一時のファイルを置く試験の置き場（生成物は読まない。生成の前は out/ がまだないので作る）。"""
    path = ROOT / "out"
    path.mkdir(exist_ok=True)
    return path


def need_tool(ok: bool, what: str) -> None:
    if ok:
        return
    if _stage():
        raise AssertionError(f"道具がない：{what}（全部の確認では飛ばさない）")
    raise unittest.SkipTest(f"道具がない：{what}")


def _flatten(suite):
    for t in suite:
        if isinstance(t, unittest.TestSuite):
            yield from _flatten(t)
        else:
            yield t


def stage_of(test) -> str:
    method = getattr(type(test), getattr(test, "_testMethodName", ""), None)
    return getattr(method, "__test_stage__", None) or getattr(type(test), "__test_stage__", None) or "pre"


def split(tests: list) -> dict[str, list]:
    parts: dict[str, list] = {s: [] for s in STAGES}
    for t in tests:
        parts[stage_of(t)].append(t)
    return parts


def verdict(stage: str, ran: int, skipped: list[tuple[str, str]], ok: bool) -> list[str]:
    """止める理由（空なら通す）。skipped は (試験の id, 理由)。"""
    errors = []
    if ran == 0:
        errors.append(f"段 {stage} で走った試験が 0 件（@after_build の印の読み取りか、-k の名前を見る）")
    bad = [(i, why) for i, why in skipped if i not in ALLOWED_SKIPS]
    if bad:
        errors.append(f"飛ばした試験が {len(bad)} 件（走らなかった試験を通ったに数えない）：" + "／".join(f"{i}（{why}）" for i, why in bad))
    if not ok:
        errors.append("落ちた試験がある")
    return errors


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[1] not in STAGES:
        print("使い方: python3 build/run_tests.py pre|post [-v] [-k 名前]", file=sys.stderr)
        return 2
    stage = argv[1]
    os.environ["TEST_STAGE"] = stage
    os.chdir(ROOT)
    loader = unittest.TestLoader()
    names = [argv[i + 1] for i, a in enumerate(argv[:-1]) if a == "-k"]
    if names:
        loader.testNamePatterns = [n if "*" in n else f"*{n}*" for n in names]
    parts = split(list(_flatten(loader.discover("tests"))))
    other = "post" if stage == "pre" else "pre"
    result = unittest.TextTestRunner(verbosity=2 if "-v" in argv else 0).run(unittest.TestSuite(parts[stage]))
    skipped = [(t.id(), why) for t, why in result.skipped]
    line = (f"段 {stage}：走った {result.testsRun - len(skipped)}・{'生成の後の段へ回した' if stage == 'pre' else '生成の前の段で走る'} {len(parts[other])}・"
            f"飛ばした {len(skipped)}・今は通ってしまう印（expectedFailure） {len(result.expectedFailures)}")
    print(line)
    errors = verdict(stage, result.testsRun - len(skipped), skipped, result.wasSuccessful())
    for e in errors:
        print(f"❌ {e}")
    if os.environ.get("GITHUB_ACTIONS"):   # GitHub では実行の概要に注釈で出す（段の時間の表には書き足さない。表が切れる）
        print(f"::notice title=単体テスト（{stage}）::{line}")
        for e in errors:
            print(f"::error title=単体テスト（{stage}）::{e}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
