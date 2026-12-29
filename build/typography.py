"""教科書の組版の決まり（stats2-course の issue 762。正本は docs/production/03_原稿制作技術契約.md の 4.1「組版の表」）。

渡辺さん 2026-12-09：「大きく変えない。読み物としての質を少し上げ、管理されていない状態をなくす」。
印1つに意味1つ。ここは、その表から外れた書き方を見つける（止める・知らせる）。

止める（確実に判定できる。CLAUDE.md「止めるか知らせるか」）
- T1 引用の「> 」：画面が読めず「>」がそのまま出る
- T2 和字と半角の数字・欧字の間、和字どうしの間に打った空白：和欧間の空きは画面（text-autospace）が入れる（JLReq）。式（$…$）の前後と「」の中の札（「B店 徒歩 50%」）は除く
- T3 全角の小問の番号（（1））：小問の番号は (1)
知らせる（置き場所で判定するので、誤って掛かることがある）
- T4 強調の太字：太字は「定義の囲みで定義される語・行頭の要点の1文・初めて出る語（文中の短い語）・計算した結果の値（答え・例題・本文の計算）」だけ
- T5 文の途中の小問の番号（「…、(2) …」）：画面は行頭か「。」のあとの番号だけを1問ずつの行に分けるので、文の途中の番号は1つの段落に流れる。1問ずつ「。」で切る

python3 build/typography.py --fix [章の id …]：T2・T3 を原稿で直す（機械で直せるものだけ）
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import section_refs  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BOOK = ROOT / "content" / "textbook"

WA = r"぀-ヿ㐀-鿿豈-﫿々〆ー"          # ひらがな・カタカナ・漢字
AN = r"0-9A-Za-z"
# 守る所：式・部品・語のリンク・コード
PROTECT = re.compile(r"\$\$.*?\$\$|\$[^$\n]+\$|\{\{[^{}]*\}\}|\[\[[^\]]*\]\]|`[^`]*`", re.S)
SUBQ_FULL = re.compile(r"(?:(?<=^)|(?<=。))（([0-9]{1,2})）")   # 行頭か「。」のあとの（1）だけ（「とても不満（1）」のような値の書き添えは除く）
SUBQ_MID = re.compile(r"、\((\d+|[a-h])\) (?![はのともが])")   # 「(1) の平均」「(1) と同じ」は前の問いを指すので除く


def _segments(line: str):
    """(守る所か, 文字列) の並び"""
    pos = 0
    for m in PROTECT.finditer(line):
        if m.start() > pos:
            yield False, line[pos:m.start()]
        yield True, m.group(0)
        pos = m.end()
    if pos < len(line):
        yield False, line[pos:]


def _token_kind(seg: str) -> str:
    """部品の展開後の頭と尻の字の種類（数を出す部品は半角の数字として扱う）"""
    if seg.startswith(("{{val:", "{{list:", "{{data:")):
        return "an"
    return "other"   # 式（$…$）・語のリンク・図などは、前後の空白を問わない


def _space_issues(line: str) -> list[int]:
    """打ってはいけない空白の、行の中の文字の位置（T2）。検査（lint）と直し（--fix）は、この1つの判定だけを使う
    （前は直しが別の正規表現で、「」の中の札の空白を消し、和字どうしの空白を残した。#768 の再構築で 2026-12-09 に見つかった）。
    - 和字と半角の数字・欧字の間、和字どうしの間の空白（太字の ** をはさんでもよい）
    - 守る所（式・語のリンク・コード）は1字の目印にする。数を出す部品（{{val:…}} など）は半角の数字として扱う
    - 「」の中の札（「B店 徒歩 50%」）の空白は札の一部として残す"""
    flat, where = "", []   # where：flat の各字の、元の行の位置（守る所の目印は None）
    pos = 0
    for prot, s in _segments(line):
        if prot:
            flat += "9" if _token_kind(s) == "an" else "\x00"
            where.append(None)
        else:
            flat += s
            where.extend(range(pos, pos + len(s)))
        pos += len(s)
    flat = re.sub(r"「[^「」]*」", lambda m: "「" + "\x01" * (len(m.group(0)) - 2) + "」", flat)
    hits = []
    for m in re.finditer(rf"(?<=[{WA}])(?:\*\*)?( )(?:\*\*)?(?=[{AN}{WA}])|(?<=[{AN}])(?:\*\*)?( )(?:\*\*)?(?=[{WA}])", flat):
        k = m.start(1) if m.start(1) >= 0 else m.start(2)
        if where[k] is not None:
            hits.append(where[k])
    return hits


def fix_line(line: str) -> str:
    """T2（検査と同じ判定で、打ってはいけない空白を消す）と T3（全角の小問の番号）を直した行"""
    drop = set(_space_issues(line))
    line = "".join(ch for k, ch in enumerate(line) if k not in drop)
    return "".join(s if prot else SUBQ_FULL.sub(r"(\1)", s) for prot, s in _segments(line))


def _verbatim(line: str) -> bool:
    """そのまま写す塊の境目：別行の式（$$）とコードの塊（```。issue 760）。中は検査も直しもしない"""
    return line.strip() == "$$" or line.lstrip().startswith("```")


def _blocks(md: str):
    """(行の番号, 行, 囲みの種類 or None, 折りたたみの題)"""
    kind, title, in_math = None, "", False
    for n, line in enumerate(md.splitlines(), 1):
        if _verbatim(line):
            in_math = not in_math
            continue
        if in_math:
            continue
        m = re.match(r"::: (\w+)\s*(.*)", line)
        if m:
            kind, title = m.group(1), m.group(2)
            yield n, title, "title", ""     # 題の文も和欧間の空白を見る
            continue
        if line.strip() == ":::":
            kind, title = None, ""
            continue
        yield n, line, kind, title


def lint(md: str, where: str) -> tuple[list[str], list[str]]:
    """(止める, 知らせる)"""
    err, warn = [], []
    for n, line, kind, title in _blocks(md):
        w = f"{where}:{n}"
        if line.startswith(">"):
            err.append(f"{w}：引用「> 」は画面が読めない（T1）。問いや結論なら要点・目的の囲みにする")
        if _space_issues(line):
            err.append(f"{w}：和字と半角の数字・欧字の間に空白を打っている（T2。空きは画面が入れる）→ python3 build/typography.py --fix")
        if SUBQ_FULL.search("".join(s for p, s in _segments(line) if not p)):
            err.append(f"{w}：小問の番号は (1) の形（T3）→ python3 build/typography.py --fix")
        try:   # 太字の判定は、数を展開した文で見る（部品の式の長さで誤らない）
            from datasets import expand_text
            shown = expand_text(line, w)
        except Exception:  # noqa: BLE001
            shown = line
        m5 = SUBQ_MID.search(shown)
        # 「(2) …、(b) …」のように、小問の中の小分けは見ない
        if m5 and not (m5.group(1).isalpha() and re.match(r"\(\d+\) ", shown)):
            warn.append(f"{w}：文の途中の小問の番号「{m5.group(0)[1:]}」（T5。画面で1問ずつの行に分かれない。前の問いを「。」で切る）")
        for b in re.finditer(r"\*\*([^*]+)\*\*", shown):
            s = b.group(1)
            head = shown[:b.start()].strip() in ("", "-", "・") or re.fullmatch(r"\d+\.", shown[:b.start()].strip() or "x")
            if kind == "def":
                continue                                    # 定義される語
            if head:
                continue                                    # 行頭の要点の1文
            if (kind == "toggle" and title.startswith("答え")) or kind == "example":
                continue                                    # 答えの中の値・結論（例題は本文の中で解く）
            plain = re.sub(r"\[\[[^|\]]+\|([^\]]+)\]\]", r"\1", s)
            if re.fullmatch(r"[\s\d.,，−\-＋+×÷＝=%％]*[\d][^\s]{0,4}", plain) or re.search(r"[\d.]+(千円|万円|円|日|人|個|点|g|倍|%)$", plain):
                if line.lstrip().startswith("|"):   # 表の中の値の太字は、比べて目立たせる印（強調）。本文の値の太字は計算した結果
                    warn.append(f"{w}：表の中の値の太字「{plain[:24]}」（T4。値の太字は計算した結果だけ。比べた結果は文で言う）")
                continue
            if len(plain) <= 15 and not re.search(r"[、。，．]", plain):
                continue                                    # 初めて出る語（文中の短い語）
            warn.append(f"{w}：強調の太字かもしれない「{plain[:24]}」（T4。太字は定義の語・行頭の要点・初めて出る語・答えだけ。強調は文で言う）")
    return err, warn


def fix_text(src: str) -> str:
    """原稿全体の T2・T3 を直す。別行の式（$$…$$）とコードの塊（```…```）は触らない。囲みの行は種類の語を触らず、題の文だけ直す
    （2026-12-09 に「::: def 算術平均」を「::: def算術平均」にして囲みを壊した）"""
    lines, in_math = [], False
    for line in src.split("\n"):
        if _verbatim(line):
            in_math = not in_math
            lines.append(line)
            continue
        if in_math:
            lines.append(line)
            continue
        m = re.match(r"(::: \w+)( ?)(.*)", line)
        if m:
            lines.append(m.group(1) + m.group(2) + fix_line(m.group(3)))
            continue
        lines.append(fix_line(line))
    return "\n".join(lines)


YAML_SKIP = {"checks", "link_as", "id", "teaches", "concept", "by", "supplement", "practice", "file", "status", "dataset", "data", "rows", "bars"}


def yaml_strings(o, where: str = ""):
    """章の YAML の、画面に出る文（題・lead・goal・why・図の説明など）を (場所, 文) で返す（issue 851。外部の表の J5：
    組版の検査が章の YAML の文に届かなかった）。検算の式・結びの指定・id は文ではないので見ない"""
    if isinstance(o, dict):
        for k, v in o.items():
            if k not in YAML_SKIP:
                yield from yaml_strings(v, f"{where}/{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from yaml_strings(v, f"{where}/{i}")
    elif isinstance(o, str):
        yield where, o


def chapter_yaml_lint(chs: list[str] | None = None) -> tuple[list[str], list[str]]:
    import yaml
    err, warn = [], []
    for f in sorted(ROOT.glob("content/textbook/CH-*.yaml")):
        if chs and f.stem not in chs:
            continue
        for w, text in yaml_strings(yaml.safe_load(section_refs.read_text(f)), str(f.relative_to(ROOT))):
            e, _ = lint(text, w)   # T4（太字）は文の書き方の知らせなので、YAML では見ない
            err += e
    return err, warn


def chapter_files(chs: list[str] | None = None) -> list[Path]:
    fs = sorted(BOOK.glob("CH-*/*.md"))
    return [f for f in fs if not chs or f.parent.name in chs]


def main(argv: list[str]) -> int:
    if argv and argv[0] == "--fix":
        n = 0
        for f in chapter_files(argv[1:] or None):
            src = f.read_text(encoding="utf-8")
            out = fix_text(src)
            if out != src:
                n += 1
                f.write_text(out, encoding="utf-8")
        print(f"直したファイル：{n}")
        return 0
    E = W = 0
    for f in chapter_files(argv or None):
        e, w = lint(section_refs.read_text(f), str(f.relative_to(ROOT)))
        for x in e:
            print("❌", x)
        for x in w:
            print("⚠️", x)
        E, W = E + len(e), W + len(w)
    print(f"止める {E}・知らせる {W}")
    return 1 if E else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
