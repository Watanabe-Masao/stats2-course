"""build/ の単体テスト。使い方: python3 build/run_tests.py pre（生成の前）・post（生成のあと。@after_build の試験）
手で1つだけ走らせるときは python3 -m unittest discover -s tests -k 名前（生成物や道具がなければ飛ばす。全部の確認では飛ばさない）

原本の検証・本文の構文・表示・生成物の検査・ラボの版が、誤りを見逃さないことを確かめる。
「正しいものが通る」だけでなく「間違いを入れたら止まる」ことを1つずつ確かめる。
"""
from __future__ import annotations

import copy
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "build"))

from labs import squeeze, validate_labs, variants  # noqa: E402
from lint import lint_page  # noqa: E402
from model import ROOT, load_course, load_yaml, numbers, parse_blocks, run_check, run_checks, validate  # noqa: E402
from render_notion import COMP, NotionRenderer, for_phone, subscripts  # noqa: E402
from run_tests import after_build, generated, need_tool, out_scratch  # noqa: E402

COURSE = load_course()
TARGET = load_yaml(Path(__file__).resolve().parent.parent / "publish" / "notion.yaml")


def v2(d: dict, c=None) -> dict:
    """書き出しはそのまま型 v2（M7 から export_network が v2 を直接書き出す。#267）"""
    return d


def course():
    return copy.deepcopy(COURSE)


def as_skeleton(c, tid):
    """テストの中だけ、その語を骨格（short だけ）に戻す。原本で説明を書いても、骨格の扱いを確かめるテストが崩れない
    （2026-11-15：W1 で TERM-perm に説明を書いて3つのテストが落ちた。#45。docs/authoring.md「直したら一緒に直すもの」）"""
    t = c.terms[tid]
    for k in ("definition", "principle", "conditions", "example", "counterexample", "misconceptions", "formulas", "checks", "sources", "version"):
        t.pop(k, None)
    return c


class TestCourseIsClean(unittest.TestCase):
    def test_validate_and_checks_pass(self):
        c = course()
        self.assertEqual(validate(c) + validate_labs(c), [])
        n, err = run_checks(c)
        self.assertEqual(err, [])
        self.assertGreater(n, 0)

    def test_reference_inside_code_block_stops(self):
        # 確かめる対象：コードブロックの中の参照（{{unit:}} など）を build が止めること（#483 の D で U31 に見つけた）。
        # 想定する故障：Notion のコードブロックではメンションが描かれず、空のメンションの文字がそのまま出る。
        # 見つけ方：写しの本文のコードブロックに {{unit:U01}} を入れると止まり、ブロックの外なら止まらない
        c = course()
        uid = "U31"
        c.units[uid]["bodies"]["S1"] = "```txt\n式（{{unit:U01}}）\n```\n"
        self.assertTrue(any("コードブロックの中に参照" in e for e in validate(c)))
        c.units[uid]["bodies"]["S1"] = "{{unit:U01}}\n```txt\n式\n```\n"
        self.assertFalse(any("コードブロックの中に参照" in e for e in validate(c)))

    def test_every_container_has_a_look(self):
        from model import CONTAINERS
        self.assertEqual(CONTAINERS - {"toggle"}, set(COMP["callouts"]))


class TestParseBlocks(unittest.TestCase):
    def test_ok(self):
        b, err = parse_blocks("前\n::: key 題\n中\n:::\n{{problem:Q-U04-001}}\n^ 灰色")
        self.assertEqual(err, [])
        self.assertEqual([x.kind for x in b], ["line", "container", "problem", "gray"])
        self.assertEqual((b[1].name, b[1].title, b[1].inner[0].text), ("key", "題", "中"))

    def test_errors(self):
        cases = {
            "::: key\n中": "閉じていない",
            "::: toggle a\n::: key\nx\n:::\n:::": "枠の中に枠",
            "::: nope\nx\n:::": "未知の枠",
            "x\n:::": "開始のない",
        }
        for src, word in cases.items():
            _, err = parse_blocks(src, "t")
            self.assertTrue(any(word in e for e in err), (src, err))


class TestValidateCatchesMistakes(unittest.TestCase):
    def errs(self, mutate):
        c = course()
        mutate(c)
        return " / ".join(validate(c) + validate_labs(c))

    def q(self, c, qid):
        return c.units[qid.split("-")[1]]["problems"][qid]

    def test_unknown_reference(self):
        def m(c):
            c.units["U04"]["bodies"]["S1"] += "\n{{unit:U99}} {{term:TERM-xx}} {{lab:LAB-scale@nope}}"
        e = self.errs(m)
        for word in ("U99", "TERM-xx", "nope"):
            self.assertIn(word, e)

    def test_token_in_goal_is_checked(self):
        e = self.errs(lambda c: c.units["U04"].__setitem__("goal", "{{unit:U77}}"))
        self.assertIn("U77", e)

    def test_choice_rules(self):
        def m(c):
            q = self.q(c, "Q-U04-022")
            q["misconceptions"] = {2: "正解に誤解", 1: "x"}
        self.assertIn("正解や範囲外", self.errs(m))
        self.assertIn("全ての誤答", self.errs(lambda c: self.q(c, "Q-U04-022").__setitem__("misconceptions", {1: "x"})))
        self.assertIn("correct", self.errs(lambda c: self.q(c, "Q-U04-022").__setitem__("correct", 9)))

    def test_problem_use_count_and_retired(self):
        def twice(c):
            c.units["U04"]["bodies"]["S1"] += "\n{{problem:Q-U04-003}}"
        self.assertIn("2 回", self.errs(twice))
        self.assertIn("retired", self.errs(lambda c: self.q(c, "Q-U04-003").__setitem__("retired", True)))

    def test_difficulty_order(self):
        self.assertIn("易→難", self.errs(lambda c: self.q(c, "Q-U04-005").__setitem__("difficulty", 1)))

    def test_new_numbers_need_checks(self):
        def m(c):
            q = self.q(c, "Q-U04-011")
            q.pop("checks")
        self.assertIn("checks がない", self.errs(m))

    def test_lab_contract(self):
        def bad_key(c):
            self.q(c, "Q-U04-010")["lab"]["predict"]["key"] = "nope"
        self.assertIn("values にない", self.errs(bad_key))
        self.assertIn("使えない", self.errs(lambda c: self.q(c, "Q-U04-010")["lab"]["set"].__setitem__("zzz", 1)))
        self.assertIn("ラボにない", self.errs(lambda c: self.q(c, "Q-U04-010")["lab"].__setitem__("mode", "nope")))

    def test_lab_predict_needs_expect(self):
        self.assertIn("expect", self.errs(lambda c: self.q(c, "Q-U04-010")["lab"].pop("expect")))

    def test_numbers_ignore_tokens_and_commas(self):
        self.assertEqual(numbers("{{unit:U26}} 8,200円 と 1.5倍"), {"8200", "1.5"})


class TestChecks(unittest.TestCase):
    def test_sandbox(self):
        self.assertTrue(run_check("comb(5,2) == 10"))
        with self.assertRaises(Exception):
            run_check("__import__('os')")
        # builtins を空にしても、属性をたどると外の型に届いた（().__class__.__base__.__subclasses__()）。_ で始まる名前で止める
        with self.assertRaises(ValueError):
            run_check("().__class__.__base__.__subclasses__() != []")
        self.assertTrue(run_check("sum(1 for _ in range(3)) == 3"))  # 捨てる変数の _ は使える


class TestYaml(unittest.TestCase):
    def test_duplicate_key_stops(self):
        with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, encoding="utf-8") as f:
            f.write("a: 1\na: 2\n")
        with self.assertRaises(Exception):
            load_yaml(Path(f.name))


class TestRender(unittest.TestCase):
    def setUp(self):
        self.r = NotionRenderer(course(), TARGET)
        self.probs = COURSE.units["U04"]["problems"]

    def test_long_choice_lists_one_per_line(self):
        out = self.r.problem(self.probs["Q-U04-022"], [0])
        self.assertIn("\n② 満足度", out)
        self.assertIn("<b>正解は②</b>", out)
        self.assertIn("- ①：", out)

    def test_lab_check_inside_answer(self):
        out = self.r.problem(self.probs["Q-U04-010"], [0])
        toggle = out[out.index("<toggle>"):]
        self.assertIn(f'<embed source="{self.r.lab_src("LAB-scale@Q-U04-010")}" />', toggle)

    def test_numbering_and_difficulty(self):
        counter = [0]
        self.r.problem(self.probs["Q-U04-003"], counter)
        out = self.r.problem(self.probs["Q-U04-004"], counter)
        self.assertTrue(out.startswith("<b>問2（中）</b>"))

    def test_all_pages_pass_lint(self):
        assets = set(COURSE.figures) | set(variants(COURSE)) | set(COURSE.labs)
        pages = {"guide": self.r.guide_page(), "root": self.r.root_page()}
        pages.update({u: self.r.unit_page(u) for u in COURSE.units})
        for name, md in pages.items():
            self.assertEqual(lint_page(name, md, assets), [], name)


class TestForPhone(unittest.TestCase):
    """確かめる対象：Notion に書き出すときの、スマホで読める形（#489）。
    想定する故障：①コードの欄が残り、iPhone で長い行が切れる ②「_」の下付きが文字のまま出る
    ③下付きにしてはいけない所（タグ・リンクの URL・表示の数式・ふつうの語の「_」）まで変える ④b_kx_k・z_a・z_b を1つの下付きに読む。
    見つけ方：実際に出た形（U31・U28・U16・U30 の行）を入れ、出力の文字列を見る。全ページで「_」が平文に残らないことは test_no_underscore_left で見る。
    既存との違い：既存の描画のテストは問題・ラボの埋め込みだけで、ページ全体の書き換えを通らない"""

    def test_unicode_when_every_char_has_one(self):
        self.assertEqual(subscripts("x̄_st＝Σ(N_h/N)×x̄_h"), "x̄ₛₜ＝Σ(Nₕ/N)×x̄ₕ")
        self.assertEqual(subscripts("t＝b_k÷SE(b_k)"), "t＝bₖ÷SE(bₖ)")
        # j は ⱼ にしない（iPhone の字体にない。issue 932）。j のある行は数式
        self.assertEqual(subscripts("t＝b_j÷SE(b_j)"), "t＝$b_{j}$÷SE($b_{j}$)")
        self.assertEqual(subscripts("b₁x₁＋…＋b_kx_k"), "b₁x₁＋…＋bₖxₖ")

    def test_math_for_the_whole_line_when_one_char_has_none(self):
        self.assertEqual(subscripts("Φ(z_b)−Φ(z_a)"), "Φ($z_{b}$)−Φ($z_{a}$)")
        self.assertEqual(subscripts("| z_a・z_b |"), "| $z_{a}$・$z_{b}$ |")
        self.assertEqual(subscripts("r_xy・z＝(r_xy−r_xz r_yz)"), r"$r_{xy\cdot z}$＝($r_{xy}$−$r_{xz}$ $r_{yz}$)")
        self.assertEqual(subscripts("p̂_A−p̂_B と σ_A²"), r"$\hat{p}_{A}$−$\hat{p}_{B}$ と $\sigma_{A}^{2}$")
        self.assertEqual(subscripts("σ_旧²＞σ_新²"), r"$\sigma_\text{旧}^{2}$＞$\sigma_\text{新}^{2}$")

    def test_leaves_tags_links_display_math_and_words(self):
        line = '<embed source="https://x.io/a_b?p=s_x" /> [z](https://y.io/c_d) $s_{xy}$ recall_group'
        self.assertEqual(subscripts(line), line)
        md = "$$\nx_i\n$$\nN_h"
        self.assertEqual(for_phone(md), "$$\nx_i\n$$\nNₕ")

    def test_display_math_split_at_outer_qquad(self):
        """表示の数式を外側の \\qquad で別々の $$ に分ける（iPhone の Notion は1つの数式を幅で折り返し、式の途中で割れる。2026-11-30 の U15 の実画面）。
        想定する故障：{ } の中（\\text{…}）の \\qquad まで分ける・\\quad（式の中の間）で分ける・区切りの前の「,」が残る・\\qquad が続くと空の $$ を作る・
        改行で区切った \\qquad を分けない。見つけ方：出力の文字列を見る。
        検出の確かめ（2026-11-30）：{ } の深さを見ないと \\text の中まで分けて落ちることを見た"""
        md = "$$\nP(X=k)=\\frac{1}{k!},\\qquad E(X)=\\lambda\n$$\n\n$$\n\\mu=1\\qquad\\qquad x=2\n$$\n\n$$\na\n\\qquad\nb\n$$"
        self.assertEqual(for_phone(md), "$$\nP(X=k)=\\frac{1}{k!}\n$$\n\n$$\nE(X)=\\lambda\n$$\n\n$$\n\\mu=1\n$$\n\n$$\nx=2\n$$\n\n$$\na\n$$\n\n$$\nb\n$$")
        keep = "$$\n\\text{a\\qquad b},\\quad E(X)=np\n$$"
        self.assertEqual(for_phone(keep), keep)

    def test_code_block_becomes_callout(self):
        out = for_phone("前\n\n```txt\n層化：x̄_st＝Σ(N_h/N)\nZ ~ N(0, 1)、P(棄却 | H₀)\n```\n\n後")
        spec = COMP["code_block"]
        self.assertNotIn("```", out)
        self.assertIn(f'<callout icon="{spec["icon"]}" color="{spec["color"]}">\n層化：x̄ₛₜ＝Σ(Nₕ/N)\n'
                      "Z \\~ N(0, 1)、P(棄却 \\| H₀)\n</callout>", out)

    def test_wide_table_becomes_two_columns(self):
        """#492：3列以上の表だけを2列にまとめる（iPhone の Notion は表を画面の幅に縮めず、3列目が切れる。2026-11-17 の実画面）。
        想定する故障：2列の表まで変える・3列目の中身や列の見出しを落とす・セルの中の | で列が増える・表のあとの空行を食う。
        見つけ方：2列と3列の表を並べ、出力の文字列を見る。"""
        md = "| a | b |\n| --- | --- |\n| 1 | 2 |\n\n| 記号 | 意味 | 値 |\n| --- | --- | --- |\n| N_h | 店数 | P(A \\| B) |\n| x | y | z |\n\n後"
        out = for_phone(md)
        self.assertIn("| a | b |\n| --- | --- |\n| 1 | 2 |", out)
        self.assertIn("| 記号 | 意味／値 |\n| --- | --- |\n"
                      '| Nₕ | 店数<br /><span color="gray">値：</span>P(A \\| B) |\n'
                      '| x | y<br /><span color="gray">値：</span>z |\n\n後', out)

    def test_no_underscore_left(self):
        r = NotionRenderer(course(), TARGET)
        for uid in COURSE.units:
            md = r.unit_page(uid)
            self.assertNotIn("```", md, uid)
            plain, in_math = [], False
            for line in md.split("\n"):
                if line.strip() == "$$":
                    in_math = not in_math
                elif not in_math:
                    plain.append(re.sub(r"<[^>]*>|\]\([^)]*\)|https?://\S+|\$[^$\n]+\$", "", line))
            left = [x for x in plain if "_" in x]
            self.assertEqual(left, [], uid)


class TestLint(unittest.TestCase):
    def test_catches(self):
        md = "{{unit:U01}}\n**太字**\n| a | b | c | d |\n<toggle>\nx\n@@ASSET:FIG-none@@\n<sup>2</sup>"
        e = " / ".join(lint_page("p", md, set()))
        for word in ("部品", "太字", "4 列", "<toggle>", "FIG-none", "sup"):
            self.assertIn(word, e)

    def test_math_and_code_are_exempt(self):
        md = "$$\n\\frac{a}{b}\n$$\n```txt\n**x** {{y}}\n```"
        self.assertEqual(lint_page("p", md, set()), [])


class TestLabs(unittest.TestCase):
    def test_variants_cover_presets_and_problems(self):
        v = variants(COURSE)
        self.assertIn("LAB-scale", v)
        self.assertIn("LAB-scale@s1-temp", v)
        self.assertIn("LAB-scale@Q-U04-010", v)

    def test_hosted_lab_urls(self):
        from labs import lab_url
        self.assertEqual(lab_url("https://x.github.io/labs/", COURSE, "LAB-scale@s1-temp"),
                         "https://x.github.io/labs/scale/?p=s1-temp")
        target = dict(TARGET, site_base_url="https://x.github.io/labs")
        r = NotionRenderer(course(), target)
        out = r.problem(COURSE.units["U04"]["problems"]["Q-U04-010"], [0])
        self.assertIn('<embed source="https://x.github.io/labs/scale/?p=Q-U04-010" />', out)
        page = r.unit_page("U04")
        self.assertNotIn("@@ASSET", page)   # 公開サイトがあれば、ラボも図もアップロード不要
        self.assertRegex(page, r'<image source="https://x\.github\.io/labs/fig/FIG-U04-scale\.svg(\?v=[0-9a-f]{10})?">')   # 印は図を作ったあとだけ（CI の単体テストは build の前。印は test_fig_url_has_content_version で見る）

    def test_tour_states_and_expect(self):
        import tour
        p = COURSE.labs["LAB-pois"]["presets"]["rel-approx-tour"]
        st = tour.states(p["tour"])
        self.assertEqual(st[1]["start"]["n"], 10)          # 段2の始め＝段1の終わり
        self.assertEqual([f["n"] for f in st[2]["frames"]], [300, 1000])
        self.assertEqual(st[1]["start"], st[0]["end"])    # 段の始め＝前の段の終わり
        ex = tour.expect("LAB-pois", p)
        self.assertTrue(all(abs(x["lambda"] - 3) < 1e-12 for step in ex for x in step))   # 途中も np＝λ
        self.assertGreater(ex[0][0]["maxdiff"], ex[2][-1]["maxdiff"])   # n を大きくすると差が縮む
        self.assertAlmostEqual(ex[0][0]["bvar"], 2.1)                     # 平均は同じ3でも、分散は 2.1 と 3
        self.assertAlmostEqual(ex[2][-1]["bvar"], 2.991)                  # n＝1000 で分散も λ に近づく
        figs = tour.figure_specs(COURSE)
        self.assertEqual(sorted(f for f in figs if "approx-tour" in f), [f"FIG-LAB-pois-rel-approx-tour-{i}" for i in (1, 2, 3)])
        self.assertEqual(figs["FIG-LAB-pois-rel-contrast-tour-2"]["spec"]["lines"], ["分散　二項 1.2　／　ポアソン 3"])   # 対比：上限5回なら分散1.2
        self.assertTrue(figs["FIG-LAB-binom-def-tour-2"]["caption"].startswith("n 回くり返すと"))   # 題を重ねない

    def test_tour_definition_binom(self):
        import tour
        p = COURSE.labs["LAB-binom"]["presets"]["def-tour"]
        ex = tour.expect("LAB-binom", p)
        self.assertEqual([x["ncr"] for x in ex[1]], [1, 2, 3, 4])      # 成功1回の並びは n 通り
        self.assertAlmostEqual(ex[2][0]["pk"], 6 * 0.3 ** 2 * 0.7 ** 2)
        figs = tour.figure_specs(COURSE)
        self.assertEqual(figs["FIG-LAB-binom-def-tour-3"]["spec"], {"type": "paths", "n": 4, "k": 2, "p": 0.3, "decimals": 4})
        from render_notion import NotionRenderer
        page = NotionRenderer(course(), TARGET).unit_page("U14")
        self.assertIn("<b>▶ ラボで解説</b>\n\n<embed source=", page)   # 解説の版には見出しが付く

    def test_play_for_network(self):
        # 対象：ネットワークの画面が JS の部品で描くための play（#188 04b・#192）。
        # 想定する故障：予想の答え（expect・why）や予想の形（predict）が公開の JSON に出る・段の状態が静止図と違う重ね方になる・つまりの段が抜ける。
        # 見つけ方：公開先のある設定で書き出し、全部の play に答えの項目がないこと、解説の段の状態が tour.states の start と frames と同じこと、
        # 関係から開く解説の最後が gist の「つまり」であること。既存の test_tour_gist_step（ラボの版）とは別に、ネットワークへの書き出しを見る。
        import network
        from tour import states
        d = network.export_network(COURSE, {**TARGET, "site_base_url": "https://example.com/labs"})
        refs = [(x["id"], lab) for kind in ("concepts", "relations") for x in d[kind] for lab in x.get("labs", [])]
        self.assertGreater(len(refs), 30)
        for xid, lab in refs:
            play = lab["play"]
            self.assertFalse({"expect", "why", "predict", "unlock"} & set(play), f"{xid} {lab['preset']}")
            pre0 = COURSE.labs[lab["id"]]["presets"][lab["preset"]]
            if pre0.get("predict"):   # 予想させる版は問いの文を出さない（触るは答えをすぐ出す。#188 07d）
                self.assertNotIn("task", play, f"{xid} {lab['preset']}")
            pre = COURSE.labs[lab["id"]]["presets"][lab["preset"]]
            if pre.get("tour"):
                sx = states(pre["tour"])
                self.assertEqual([st["states"] for st in play["steps"][:len(sx)]], [[s0["start"], *s0["frames"]] for s0 in sx])
        rel = next(lab for xid, lab in refs if xid.endswith("REL-binom-hyper-contrast") and lab.get("kind") == "tour")
        self.assertTrue(rel["play"]["steps"][-1].get("gist"))
        self.assertIn("戻さずに取り出すと", rel["play"]["steps"][-1]["text"])

    def test_tour_gist_step(self):
        from labs import variants
        v = variants(COURSE)
        last = v["LAB-pois@rel-contrast-tour"]["tour"]["steps"][-1]
        self.assertEqual(last["title"], "つまり")   # 関係の gist から build が足す（原本の tour には書かない）
        self.assertIn("ばらつきが小さく", last["text"])
        self.assertEqual(len(v["LAB-pois@rel-contrast-tour"]["tour"]["steps"]),
                         len(COURSE.labs["LAB-pois"]["presets"]["rel-contrast-tour"]["tour"]["steps"]) + 1)
        self.assertNotIn("つまり", [s.get("title") for s in v["LAB-binom@def-tour"]["tour"]["steps"]])   # 概念の解説には足さない

    def test_tour_relation_visuals_batch1(self):
        import tour
        figs = tour.figure_specs(COURSE)
        # 二項→正規：n＝100 は平均±4標準偏差の範囲だけ（ラボと同じ決まり）、p＝0.02 は曲線とずれる
        sp2, sp3 = figs["FIG-LAB-binom-rel-norm-tour-2"]["spec"], figs["FIG-LAB-binom-rel-norm-tour-3"]["spec"]
        self.assertEqual((sp2["kmin"], sp2["kmax"]), tour.binom_window(100, 30, (100 * 0.3 * 0.7) ** 0.5))
        self.assertGreater(sp3["maxdiff"], sp2["maxdiff"])
        # 二項↔幾何：段でモードを変える。幾何の段は値を持ち越さない
        st = tour.states(COURSE.labs["LAB-pois"]["presets"]["rel-geom-contrast-tour"]["tour"])
        self.assertEqual(st[1]["start"], {"mode": "geom", "p": 0.3, "r": 1, "k": 3})
        self.assertEqual(figs["FIG-LAB-pois-rel-geom-contrast-tour-2"]["spec"]["family"], "geom")
        # 二項↔超幾何：全部取ると分散0
        ex = tour.expect("LAB-pois", COURSE.labs["LAB-pois"]["presets"]["rel-hyper-contrast-tour"])
        self.assertAlmostEqual(ex[0][0]["mean"], 1.5)
        self.assertAlmostEqual(ex[2][-1]["var"], 0)

    def test_tour_relation_visuals_batch2(self):
        import tour
        from network import relations_without_figures
        # 変換・対比・導出・一般化のうち、完成見本の単元（U13〜U16）の関係には全部図がある（#95）。
        # 骨格（P1）で足した関係の図は、その単元の肉付け（P7 以降）で付ける（build が警告で数える）
        import yaml
        rels = {r["id"]: r for r in yaml.safe_load((Path(__file__).resolve().parent.parent / "content" / "relations.yaml").read_text(encoding="utf-8"))["relations"]}
        done = {"U13", "U14", "U15", "U16"}
        self.assertEqual([i for i in relations_without_figures() if set(rels[i].get("basis", {}).get("units", [])) <= done], [])
        figs = tour.figure_specs(COURSE)
        ex = tour.expect("LAB-expect", COURSE.labs["LAB-expect"]["presets"]["rel-indep-tour"])
        self.assertEqual([round(e[0]["cov"], 9) for e in ex], [0, 0.1, -0.1])   # 独立→正→負（周辺は同じ）
        ex = tour.expect("LAB-expect", COURSE.labs["LAB-expect"]["presets"]["rel-varcov-tour"])
        self.assertAlmostEqual(ex[1][0]["cov"], ex[1][0]["vx"])                 # Cov(X, X)＝V(X)
        ex = tour.expect("LAB-pois", COURSE.labs["LAB-pois"]["presets"]["rel-hyper-tour"])
        self.assertAlmostEqual(ex[1][-1]["fpc"], 195 / 199)                     # 箱を大きくすると補正は1に近い（N＝200 で 0.98）
        self.assertTrue(figs["FIG-LAB-pois-rel-negbinom-tour-2"]["spec"]["label"].startswith("負の二項"))
        self.assertEqual(figs["FIG-LAB-expect-rel-indep-tour-1"]["spec"]["type"], "joint")

    def test_tour_validation(self):
        from labs import _check_spec
        tool = COURSE.labs["LAB-pois"]
        bad = {"mode": "approx", "task": "x", "tour": {"kmax": 10, "steps": [
            {"text": "**閉じない", "set": {"n": 10, "lam": 3, "zz": 1}},
            {"text": "ok", "frames": [{"n": 12.5}], "color": "red"}]}}
        err = _check_spec("T", bad, tool)
        for want in ("predict・steps・task を書かない", "** が閉じていない", "['zz'] はモード approx の set にない",
                     "n は整数で書く", "使えない項目 ['color']"):
            self.assertTrue(any(want in e for e in err), want)
        self.assertTrue(any("2段以上" in e for e in _check_spec("T", {"mode": "approx", "tour": {"steps": [{"text": "a"}]}}, tool)))

    def test_squeeze_keeps_urls_and_code(self):
        src = "  <a href='https://x'>\n  // コメント\n  const a=1; // 行末\n\n"
        self.assertEqual(squeeze(src), "<a href='https://x'>\nconst a=1; // 行末\n")


if __name__ == "__main__":
    unittest.main()


class TestVisuals(unittest.TestCase):
    """例題・問題にはラボか図。教材にチェック欄を残さない。"""

    def test_problem_needs_visual(self):
        from model import _validate_problem
        q = {"stage": "S1", "format": "written", "prompt": "問", "answer": "答"}
        c = course()
        err = _validate_problem(c, "U03", "Q-U03-901", q, 1)
        self.assertTrue(any("ラボか図がない" in e for e in err))
        q["no_visual"] = "理由"
        self.assertFalse(any("ラボか図がない" in e for e in _validate_problem(c, "U03", "Q-U03-901", q, 1)))

    def test_example_needs_visual(self):
        from model import _check_examples
        self.assertTrue(_check_examples("x", "**例題A** 文\n\n説明\n\n### 次"))
        self.assertFalse(_check_examples("x", "**例題A** 文\n\n{{fig:FIG-U03-exA}}\n\n### 次"))

    def test_figure_numbers_must_come_from_problem(self):
        import figures
        c = course()
        q = c.units["U03"]["problems"]["Q-U03-030"]
        q["figure"] = dict(q["figure"], stat=["標本の不良率 1/20＝7.3%"])
        self.assertTrue(any("ない数" in e for e in figures.validate_figures(c)))

    def test_zscale_from_data(self):
        # z の目盛りの図（第10章 10.1。R10A-25）：data から平均とデータの標準偏差を丸めずに計算し、点の位置に使う。表示だけ丸める。
        # 想定する故障：丸めた標準偏差で点の位置を計算する（本文の z と図の z が別の計算になる）・表示の桁が本文と違う。
        # 見つけ方：店A の7日（平均50・データの標準偏差 √(10/7)≒1.195）で 52 の z は 2÷√(10/7)≒1.673。丸めた 1.20 で割ると 1.667 で、
        #   点の x 座標が 0.3 ほどずれる。点の x 座標を、丸めない z から求めた値と照らす（丸めてから渡す形に戻すと落ちることを確かめた）
        import re as _re
        import figures
        sp = {"type": "zscale", "rows": [{"label": "A", "data": [48, 50, 52, 49, 51, 50, 50], "x": 52}], "marks": [0, 1], "row_marks": [0], "sd_decimals": 2}
        svg = figures.zscale(sp)
        self.assertIn("標準偏差約1.20", svg)
        W = figures.W
        want = 24 + (2 / (10 / 7) ** 0.5 + 3) / 6 * (W - 48)
        cx = [float(m) for m in _re.findall(r'<circle cx="([\d.]+)"', svg)]
        self.assertTrue(any(abs(c - float(want)) < 0.06 for c in cx), (cx, float(want)))

    def test_dist_figure(self):
        import figures
        svg = figures.dist({"type": "dist", "family": "poisson", "lam": 2, "kmax": 6, "unit": "件"})
        self.assertIn("期待値 2件", svg)          # 棒を6件で切っても、平均は λ のまま
        svg = figures.dist({"type": "dist", "family": "table", "values": [0, 1, 2], "probs": [0.2, 0.5, 0.3], "band": 1})
        self.assertIn("期待値 1.1", svg)
        self.assertIn("0.4〜1.8", svg)
        self.assertIn("<path", figures.dist({"type": "dist", "family": "normal", "mu": 100, "sigma": 10, "ticks": [70, 130, 10]}))
        c = course()
        f = next(f for f in c.units["U16"]["figures"] if f["id"] == "FIG-U16-concept")
        f["spec"]["mu"] = 105                     # 本文にない数
        self.assertTrue(any("FIG-U16-concept" in e and "ない数" in e for e in figures.validate_figures(c)))

    # 確かめる対象：二項分布の棒（重ねる分布・帯・境目なし）の静止図を、画面と同じ math-lab の描く関数で作ること（#582 の D0）。
    # 想定する故障：写しの束が読めずに黙って Python の図に戻る・棒の高さが確率の比にならない・重ねる分布のある図まで math-lab に渡して崩れる。
    # 見つけ方：束が付ける aria-label（Python の図にはない）で出どころを見て、棒の高さの比を Fraction で求めた二項確率と比べる。
    # 既存との違い：上の test_dist_figure は Python の描き方の数の文字だけを見る。束の中の関数の単体テストは math-lab の draw.test.ts。
    # 検出の確かめ（2026-11-27）：束の写しを読めなくすると1つ目で落ちることを見た（Python に戻ると aria-label がない）
    def test_binom_dist_drawn_by_math_lab(self):
        import re
        from fractions import Fraction
        from math import comb
        import figures
        svg = figures.dist({"type": "dist", "family": "binom", "n": 4, "p": 0.25, "highlight": [1], "unit": "人"})
        self.assertIn('aria-label="二項分布 B(4, 0.25)', svg)
        hs = [float(h) for h in re.findall(r'<rect x="[\d.]+" y="[\d.]+" width="[\d.]+" height="([\d.]+)" rx="3"', svg)]
        pr = [comb(4, k) * Fraction(1, 4) ** k * Fraction(3, 4) ** (4 - k) for k in range(5)]
        self.assertEqual(len(hs), 5)
        for h, q in zip(hs, pr):
            self.assertAlmostEqual(h / max(hs), float(q / max(pr)), delta=0.002)
        over = figures.dist({"type": "dist", "family": "binom", "n": 10, "p": 0.3, "kmax": 10,
                             "overlay": {"family": "poisson", "lam": 3, "label": "ポアソン"}})
        self.assertNotIn("aria-label", over)   # 重ねる分布はまだ Python で描く（D1 で移す）

    # 確かめる対象：図の URL に中身の印（?v=）を付けること（Notion が同じ URL の画像を読み直さないため。2026-11-27）。
    # 想定する故障：印を付け忘れる・中身が変わっても印が変わらない（Notion に古い図が残る）・中身が同じなのに印が変わる（入れ直しの差分が毎回出る）。
    # 見つけ方：同じ中身で2回、違う中身で1回、印を比べる。
    # 検出の確かめ（2026-11-27）：印を外す形で落ちることを見た
    def test_fig_url_has_content_version(self):
        import tempfile
        from labs import fig_url
        c = course()
        with tempfile.NamedTemporaryFile("w", suffix=".svg", dir=out_scratch(), delete=False, encoding="utf-8") as f:
            f.write("<svg>a</svg>")
        try:
            c.figures["FIG-T"] = {"id": "FIG-T", "file": str(Path(f.name).relative_to(ROOT))}
            a1, a2 = fig_url("https://x/", "FIG-T", c), fig_url("https://x/", "FIG-T", c)
            self.assertRegex(a1, r"^https://x/fig/FIG-T\.svg\?v=[0-9a-f]{10}$")
            self.assertEqual(a1, a2)
            Path(f.name).write_text("<svg>b</svg>", encoding="utf-8")
            self.assertNotEqual(fig_url("https://x/", "FIG-T", c), a1)
        finally:
            Path(f.name).unlink()

    # 確かめる対象：公開する図をダークの画面で読める形にする svgkit.themed（#582。2026-11-27、暗い画面に白い板が出た）。
    # 想定する故障：(1) 明るい地や文字の色が置き換わらない（白い板・暗い地に暗い字）、(2) 置き換えのない新しい色が黙って残る。
    # 見つけ方：小さな SVG に通して、地・文字の置き換えの規則があること、知らない色で止まることを見る。
    # 期待値は tokens.json の写しから直接読む（themed の中の対応表を使わない）。既存のテストは図の URL だけを見ていた
    def test_figures_follow_dark_mode(self):
        import json
        sys.path.insert(0, str(ROOT / "tools" / "figure-src"))
        import svgkit
        t = json.loads((ROOT / "docs" / "math-lab" / "tokens.json").read_text(encoding="utf-8"))["color"]
        bg, ink = t["figure-bg"]["$value"], t["ink"]["$value"]
        out = svgkit.themed(f'<svg viewBox="0 0 1 1"><rect fill="{bg}"/><text fill="{ink}">a</text></svg>')
        self.assertIn("@media (prefers-color-scheme: dark)", out)
        self.assertIn(f'[fill="{bg.lower()}" i]{{fill:{t["surface"]["$extensions"]["dark"].lower()}}}', out)
        self.assertIn(f'[fill="{ink.lower()}" i]{{fill:{t["ink"]["$extensions"]["dark"].lower()}}}', out)
        self.assertEqual(svgkit.themed(out), out)   # 2回通しても重ねない
        with self.assertRaisesRegex(ValueError, "#123456"):
            svgkit.themed('<svg><rect fill="#123456"/></svg>')
        # 暗い版（画面が <picture> で選ぶ。iPhone の Safari で SVG の中の規則が2枚目以降に効かなかった）：規則を外し、色そのものを暗い値にする
        d = svgkit.dark(out)
        self.assertNotIn("prefers-color-scheme", d)
        self.assertIn(f'<rect fill="{t["surface"]["$extensions"]["dark"].lower()}"/>', d)
        self.assertIn(f'<text fill="{t["ink"]["$extensions"]["dark"].lower()}">', d)
        with self.assertRaisesRegex(ValueError, "#123456"):
            svgkit.dark('<svg><rect fill="#123456"/></svg>')

    def test_term_links_to_network(self):
        r = NotionRenderer(course(), TARGET)
        self.assertEqual(r.term_ref("TERM-expect"), f"[期待値 🕸]({TARGET['network_url']}?c=stats2:TERM-expect)")
        # 全部の語に説明があるので、1語の説明をこのテストの中で外して「まだ説明のない用語」を作る
        as_skeleton(r.c, "TERM-var")
        self.assertEqual(r.term_ref("TERM-var"), r.c.terms["TERM-var"]["name"])   # 説明のない用語は名前だけ（旧版の用語ページは削除する。#53）
        t2 = dict(TARGET, network_url="")
        self.assertNotIn("🕸", NotionRenderer(course(), t2).term_ref("TERM-expect"))   # 配布先（画面がない）

    def test_no_checkbox_in_pages(self):
        r = NotionRenderer(course(), TARGET)
        md = r.unit_page("U03")
        self.assertNotIn("- [ ]", md)
        self.assertIn("- □ ", md)
        self.assertEqual(lint_page("x", "- [ ] 自分で", set()) != [], True)

    def test_problem_figure_inside_answer(self):
        r = NotionRenderer(course(), TARGET)
        out = r.problem(COURSE.units["U04"]["problems"]["Q-U04-011"], [0])
        self.assertIn("図で確かめる", out[out.index("<toggle>"):])


class TestCheckChanged(unittest.TestCase):
    """変えたファイルから確かめる範囲を選ぶ。範囲が狭すぎる間違いを見逃さない。"""

    def test_classify(self):
        from check_changed import classify
        docs, units, labs, common = classify([
            "CLAUDE.md", "docs/a.md", "content/units/U10/S5.md", "content/problems/U05T.yaml",
            "migration/waivers/U24.yaml", "tools/prob_lab/prob_lab.src.html"])
        self.assertEqual((len(docs), units, labs, common), (2, {"U10", "U05T", "U24"}, {"prob_lab"}, []))

    def test_shared_parts_are_common(self):
        from check_changed import classify
        for f in ["build/model.py", "tests/test_build.py", "tools/labkit/labkit.js", "tools/test_labs.js",
                  "templates/notion/components.yaml", "content/stages.yaml", "content/shared.yaml",
                  "content/units/index.yaml", "publish/notion.yaml", "content/relations.yaml",
                  "docs/knowledge-net/schema/kn-schema-v2.json"]:
            self.assertEqual(classify([f])[3], [f], f)

    def test_docs_read_by_code_are_common(self):
        """docs/ の下でも、build と試験が読むものは共通部分（issue 982）。
        確かめる対象：台帳（docs/book-links.json など）・型・束と、コードが読む .md だけを変えたときに「説明文だけ」にならないこと。
        想定する故障：台帳だけを直した途中のコミットで check_changed が「確かめるものはない」と出し、build が止まる変更に気づかない。
        見つけ方：(1) build/・tests/ の .py に書いた docs の道（"docs" / … の形）を拾い、今あるファイルが全部 共通部分 に入るかを見る。
          (2) docs/ の下の .md でないファイルは全部 共通部分。(3) ふつうの説明文（docs/authoring.md）は説明文のまま。
        既存との違い：test_shared_parts_are_common は名前を挙げた分だけを見る。ここはコードと置き場から導く。
        確かめられないこと：道を1つの文字（"docs/…"）や変数で作る読み方（拾うのは "docs" / … の形だけ。今の build と試験はこの形で読む）"""
        from check_changed import classify
        root = Path(__file__).resolve().parent.parent
        read = set()
        for f in [*sorted((root / "build").glob("*.py")), *sorted((root / "tests").glob("*.py"))]:
            for m in re.finditer(r'"docs"((?:\s*/\s*"[^"]+")+)', f.read_text(encoding="utf-8")):
                read.add("docs/" + "/".join(re.findall(r'"([^"]+)"', m.group(1))))
        read = {p for p in read if (root / p).is_file()}
        self.assertGreater(len(read), 5)   # 拾い方が壊れて 0 件のまま通るのを防ぐ
        self.assertEqual(sorted(p for p in read if classify([p])[0]), [])
        other = [str(p.relative_to(root)) for p in sorted((root / "docs").rglob("*")) if p.is_file() and p.suffix != ".md"]
        self.assertEqual([p for p in other if classify([p])[0]], [])
        self.assertEqual(classify(["docs/authoring.md", "CLAUDE.md", "README.md"])[0], ["docs/authoring.md", "CLAUDE.md", "README.md"])

    def test_ci_shards_cover_all(self):
        """CI のラボの組（.github/workflows/check.yml の labs）が、版を漏れなく分ける（issue 982）。
        確かめる対象：shard の並びが 1〜n で、SHARD の分母が同じ n であること。
        想定する故障：組の数を変えるときに分母か並びの片方だけを直し、どの組も受け持たない版が出る（全部の組が緑のまま）。
        見つけ方：check.yml を読んで、並びと分母を照らす。
        確かめられないこと：GitHub の側で、全部の組の成功をマージの条件にしているか（リポジトリの設定）"""
        wf = yaml.safe_load((Path(__file__).resolve().parent.parent / ".github" / "workflows" / "check.yml").read_text(encoding="utf-8"))
        labs = wf["jobs"]["labs"]
        shards = labs["strategy"]["matrix"]["shard"]
        env = next(s["env"] for s in labs["steps"] if "SHARD" in (s.get("env") or {}))
        m = re.fullmatch(r"\$\{\{ matrix\.shard \}\}/(\d+)", env["SHARD"])
        self.assertIsNotNone(m, env["SHARD"])
        self.assertEqual(shards, list(range(1, int(m.group(1)) + 1)))

    @after_build
    def test_unit_assets_exist(self):
        import json
        from check_changed import unit_assets
        man = generated("site_manifest.json")
        have = {v["asset"] for v in json.loads(man.read_text(encoding="utf-8"))}
        for u in ["U05", "U10", "U24", "U31"]:
            a = unit_assets(u)
            self.assertTrue(a, u)
            self.assertEqual([x for x in a if x not in have], [], u)


class TestUnitLinks(unittest.TestCase):
    def test_prereq_needs_used_by(self):
        c = course()
        c.units["U01"]["used_by"] = [x for x in c.units["U01"]["used_by"] if x != "U03"]
        self.assertTrue(any("U03: 前提の U01 の used_by に U03 がない" in e for e in validate(c)))


class TestLegacy(unittest.TestCase):
    """旧版の削除の管理表：消し忘れと、削除済みの参照の戻りを見逃さない。"""

    def _run(self, items, pages):
        from legacy import legacy_status
        with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, encoding="utf-8") as fh:
            import yaml
            yaml.safe_dump({"items": items}, fh, allow_unicode=True)
        return legacy_status(pages, Path(fh.name))

    def test_deleted_but_still_referenced_stops(self):
        err, _ = self._run([{"id": "LEG-x", "name": "x", "notion": ["aaaa-bbbb"], "deleted": "2026-10-29"}],
                           {"U01": "リンク aaaabbbb"})
        self.assertTrue(err and "LEG-x" in err[0])

    def test_status_lines(self):
        err, lines = self._run([
            {"id": "LEG-a", "name": "まだのもの", "absent": ["REF-PQ-DB"]},
            {"id": "LEG-b", "name": "消せるもの", "absent": ["ZZZ-NOT-USED"]},
        ], {})
        self.assertEqual(err, [])
        self.assertIn("まだ", lines[0])
        self.assertIn("削除の候補", lines[1])   # build が通っても「削除してよい」とは出さない（6条件と承認のあと。2026-11-17）

    def test_delete_needs_six_conditions_approval_and_archive(self):
        # 確かめる対象：削除の判定（渡辺さん 2026-11-17）を build が止めること。想定する故障：6条件・承認・アーカイブのどれかが欠けたまま
        #   deleted を書いても通る（「削除の候補」を削除してよいと読み違えて消す）。確認済みに根拠がなくても通る。
        # 見つけ方：1つずつ欠けた項目で誤りが出て、全部そろうと出ないこと。2026-11-17 より前の削除（LEG-confirm-q）は除くこと
        six = {k: {"state": "確認済み", "evidence": "読み戻して照合（2026-11-17）"} for k in ("content", "refs", "readback", "function", "backup", "deps")}
        base = {"id": "LEG-y", "name": "y", "absent": ["ZZZ-NOT-USED"], "checks": six, "approved": "2026-11-18 渡辺さん", "archived": "2026-11-18", "deleted": "2026-11-20"}
        self.assertEqual(self._run([base], {})[0], [])
        for drop in ("approved", "archived"):
            self.assertTrue(self._run([{k: v for k, v in base.items() if k != drop}], {})[0], drop)
        part = {**base, "checks": {**six, "backup": {"state": "未確認"}}}
        self.assertTrue(any("5/6" in e for e in self._run([part], {})[0]))
        noev = {**base, "checks": {**six, "deps": {"state": "確認済み"}}}
        self.assertTrue(any("evidence" in e for e in self._run([noev], {})[0]))
        old = {"id": "LEG-z", "name": "z", "absent": ["ZZZ-NOT-USED"], "deleted": "2026-10-29"}
        self.assertEqual(self._run([old], {})[0], [])

    def test_real_table_is_clean(self):
        from legacy import legacy_status
        err, lines = legacy_status({})
        self.assertEqual(err, [])
        self.assertTrue(lines)


class TestHomeAndLegacyPages(unittest.TestCase):
    def test_home_keeps_children_as_page_blocks(self):
        r = NotionRenderer(course(), TARGET)
        md = r.home_page()
        self.assertIn(f'<page url="https://app.notion.com/p/{TARGET["root_page"]}">', md)
        self.assertNotIn("<mention", md)

    def test_legacy_page_skips_deleted(self):
        r = NotionRenderer(course(), TARGET)
        rep = [{"item": {"id": "LEG-a", "name": "残すもの", "notion": [{"id": "aaaa", "type": "database", "title": "A"}]}, "state": "still", "reasons": ["x"]},
               {"item": {"id": "LEG-b", "name": "消したもの", "deleted": "2026-10-29"}, "state": "deleted", "reasons": []}]
        md = r.legacy_page(rep)
        self.assertIn('<database url="https://app.notion.com/p/aaaa">', md)
        self.assertNotIn("消したもの", md)


class TestNetwork(unittest.TestCase):
    """概念・関係・導出：参照の誤り・種類・成立条件・孤立・型を見逃さない。"""

    def setUp(self):
        import network
        self.n = network
        self.rels, self.ders = network.load_network()

    def _validate(self, c=None, rels=None, ders=None):
        orig = self.n.load_network
        self.n.load_network = lambda: (rels if rels is not None else self.rels, ders if ders is not None else self.ders)
        try:
            return self.n.validate_network(c or course())
        finally:
            self.n.load_network = orig

    def test_clean(self):
        self.assertEqual(self._validate(), [])

    @staticmethod
    def _row(rels, rid, type_, **extra):
        """写しに関係の行を1つ作る（原本の中身に頼らない。M5・M6 で原本の行が変わるたびにテストが壊れたため。#336）。
        端は、原本で関係のない組（総和記号 → 尤度）にする。"""
        r = {"id": rid, "from": "TERM-sigma", "to": "TERM-likelihood", "type": type_, "version": 1,
             "description": "テストの行", "basis": {"units": ["U09"]}, **extra}
        rels.append(r)
        return r

    def test_gist_required_for_visual_types(self):
        # つまり（gist）は移る・比べる・導ける・特別な場合に要る（#95）。定めるには要らない。写しの中で行を作って確かめる
        bad = copy.deepcopy(self.rels)
        r = self._row(bad, "REL-test-contrast", "比べる", axis="x", same="x", differ="x")
        p = self._row(bad, "REL-test-define", "定める", **{"to": "TERM-fact"})
        self.assertNotIn("gist", p)   # 定めるには要らない
        err = self._validate(rels=bad)
        self.assertTrue(any(f"{r['id']}: 比べるの関係には gist" in e for e in err))
        self.assertEqual(len([e for e in err if "gist" in e]), 1)

    def test_unknown_term_and_type(self):
        bad = copy.deepcopy(self.rels)
        bad[0]["to"] = "TERM-nothing"
        bad[1]["type"] = "似ている"
        err = self._validate(rels=bad)
        self.assertTrue(any("TERM-nothing" in e for e in err))
        self.assertTrue(any("似ている" in e for e in err))

    def test_problem_concepts(self):
        c = as_skeleton(course(), "TERM-perm")
        qid = next(iter(c.units["U13"]["problems"]))
        q = c.units["U13"]["problems"][qid]
        q["concepts"] = ["TERM-nothing", "TERM-perm", "REL-expect-var", "TERM-expect"]
        err = self._validate(c)
        self.assertTrue(any(f"{qid}: concepts の TERM-nothing が用語・関係・主張にない" in e for e in err))
        self.assertTrue(any(f"{qid}: concepts の TERM-perm はまだ説明のない用語" in e for e in err))
        self.assertFalse(any("REL-expect-var" in e or "TERM-expect" in e for e in err))
        # 主張（#289）：claims.yaml にある主張は指せる。ない主張は止める。主張のラボの参照も関係と同じに確かめる。
        # 検出の確かめ：主張の id を受け付ける所を外すと1つ目が、主張のラボを確かめる所を外すと3つ目が落ちる
        q["concepts"] = ["CLM-25", "CLM-999"]
        err = self._validate(c)
        self.assertFalse(any("CLM-25" in e for e in err))
        self.assertTrue(any(f"{qid}: concepts の CLM-999 が用語・関係・主張にない" in e for e in err))
        orig = self.n.load_claims
        self.n.load_claims = lambda: orig() + [{"id": "CLM-98", "labs": [{"id": "LAB-nothing"}]}]
        try:
            self.assertTrue(any("CLM-98: labs の LAB-nothing がない" in e for e in self._validate(c)))
        finally:
            self.n.load_claims = orig
        q.pop("concepts")
        c.units["U13"]["concepts_linked"] = True
        self.assertTrue(any(f"{qid}: U13 は concepts_linked" in e for e in self._validate(c)))

    def test_formula_tree(self):
        c = course()
        f = c.terms["TERM-std"]["formulas"][0]
        self.assertEqual(f["tree"]["op"], "eq")
        f["tree"]["args"][1]["args"][1] = {"sym": "s"}                    # symbols にない記号
        f["tree"]["args"][0] = {"op": "fn", "name": "Q", "args": [{"num": 1}]}   # 知らない関数
        f["symbols"][2]["concept"] = "TERM-nothing"
        err = self._validate(c)
        self.assertTrue(any("記号 s が symbols の key にない" in e for e in err))
        self.assertTrue(any("関数 Q が symbols の key にない" in e for e in err))
        self.assertTrue(any("concept TERM-nothing が用語にない" in e for e in err))
        self.assertEqual(self.n.tree_errors({"op": "fn", "name": "exp", "args": [{"num": 1}]}, set()), [])
        # 比べるは op（#72 案 A）。前の fn の between は止め、引数1つの比べるも止める
        x = {"sym": "X"}
        self.assertEqual(self.n.tree_errors({"op": "le", "args": [{"num": 0}, x, {"num": 1}]}, {"X"}), [])
        self.assertTrue(any("op に書く" in e for e in self.n.tree_errors({"op": "fn", "name": "between", "args": [x, x, x]}, {"X"})))
        self.assertTrue(any("引数は2個以上" in e for e in self.n.tree_errors({"op": "lt", "args": [x]}, {"X"})))

    def test_symbol_of_and_domain(self):
        # 記号と確率変数の対応（of）・定義域（domain）（#109）
        c = course()
        f = c.terms["TERM-std"]["formulas"][0]
        mu = next(s for s in f["symbols"] if s.get("key") == "mu")
        self.assertEqual(mu.get("of"), "X")
        self.assertFalse(self._validate(c))
        mu["of"] = "Y"                                   # 同じ式に確率変数 Y はない
        sig = next(s for s in f["symbols"] if s.get("key") == "sigma")
        sig["domain"] = {"min": 1, "max": 0}             # min > max
        X = next(s for s in f["symbols"] if s.get("key") == "X")
        X["domain"] = {"min": 0}                         # 確率変数に定義域は書かない
        err = self._validate(c)
        self.assertTrue(any("of Y が、同じ式の確率変数" in e for e in err))
        self.assertTrue(any("domain は min ≦ max" in e for e in err))
        self.assertTrue(any("domain を書けるのは value・param・const・index だけ" in e for e in err))
        sig["domain"] = {"max": "nothing"}               # 記号どうしの範囲は同じ式の記号
        self.assertTrue(any("domain の nothing は、同じ式のほかの値・母数の記号" in e for e in self._validate(c)))
        mu["domain"] = {"lo": 0}
        self.assertTrue(any("domain は min・max・minOpen・maxOpen・integer・nonzero だけ" in e for e in self._validate(c)))

    def test_formula_source_and_contracts(self):
        # 確かめる対象：式の原本の決まり（#118 単位 A：D1・D2・D6、M1 を起きない形に）。
        # 想定する故障：原本に tex が戻り木と食い違う（M1）・式 ID の重複や欠け・ref の元がない・契約のない（未分類の）式・語彙にない性質・
        # 組の条件が式にない記号を使う。見つけ方：原本を読み込んだ形にわざと誤りを入れて prepare の誤りを見る。
        # 既存のテストとの違い：test_formula_tree は木の形だけ、ここは式の ID・写し・TeX の出どころ・契約
        import copy as _copy
        from formulas import prepare
        from model import load_yaml as _ly
        from formulas import CONTRACTS
        c = course()
        self.assertFalse([e for e in c.errors if "式" in e or "契約" in e])
        rv = c.terms["TERM-rv"]["formulas"][1]                       # ref は元の式の写しになる（D2）
        self.assertEqual((rv["id"], rv["defined_in"], rv["tex"]), ("F-dist-sum", "TERM-dist", c.terms["TERM-dist"]["formulas"][0]["tex"]))
        self.assertEqual(c.terms["TERM-std"]["formulas"][0]["tex"], r"Z=\dfrac{X-\mu}{\sigma}")   # TeX は木から作る
        raw = {t["id"]: t for t in _ly(Path(__file__).resolve().parent.parent / "content" / "terms.yaml")}
        k = _ly(CONTRACTS)
        bad = _copy.deepcopy(raw)
        bad["TERM-std"]["formulas"][0]["tex"] = "Z=X"                 # M1：原本に tex を書く
        bad["TERM-binom"]["formulas"][1]["id"] = "F-binom-pmf"        # ID の重複
        bad["TERM-rv"]["formulas"][1] = {"ref": "F-nothing"}          # 元がない
        kk = _copy.deepcopy(k)
        kk["contracts"] = [x for x in kk["contracts"] if x["formula"] != "F-geom-var"]   # 未分類
        next(x for x in kk["contracts"] if x["formula"] == "F-std-def")["properties"].append("美しい")
        next(x for x in kk["contracts"] if x["formula"] == "F-hyper-pmf")["conditions"][0]["tree"]["args"][1] = {"sym": "Q"}
        err = prepare(bad, kk)
        for want in ("式 F-std-def に tex を書かない", "式 ID F-binom-pmf が2か所", "{ref: F-nothing} の元の式がない",
                     "契約がない式（未分類）：F-geom-var", "vocab にない語 美しい", "F-hyper-pmf：組の条件：記号 Q が symbols にない"):
            self.assertTrue(any(want in e for e in err), want)

    def test_formula_marks(self):
        # 確かめる対象：公開の JSON に出す式の印と条件（#118 単位 C・D4）。想定する故障：見本で確かめた式に「未検証」が付く／
        # レビューの記録があるのに「レビュー前」が残る／記号どうしの条件が書き出されない。見つけ方：見本にある式・ない式、記録の有無で marks を見る
        from formulas import CONTRACTS, marks
        from model import load_yaml as _ly
        k = _ly(CONTRACTS)
        m = marks(k, [])
        self.assertNotIn("unverified", m["F-binom-pmf"])                       # 独立な見本で確かめた
        self.assertTrue(m["F-geom-var"].get("unverified"))                       # 見本にない
        self.assertTrue(m["F-binom-pmf"].get("review_pending"))                  # 契約に review があり、記録がない
        self.assertEqual([c["text"][:5] for c in m["F-hyper-pmf"]["conditions"]], ["k ≦ M", "n−(N−"])
        rec = [{"formula": "F-binom-pmf", "points": next(x for x in k["contracts"] if x["formula"] == "F-binom-pmf")["review"], "judgement": "j", "date": "2026-11-01"}]
        self.assertNotIn("review_pending", marks(k, rec)["F-binom-pmf"])

    def test_walk_texts_match_engine(self):
        # 確かめる対象：解き方の公式の文（content/walk-texts.yaml）が engine の表（contracts.json の walk_rows）とちょうど合う（#211）。
        # 想定する故障：engine が行・穴・別の言い方を足したのに文を書き忘れる（画面に文が出ない・{x} のまま出る）・名前の書き違い・
        # 使われない文が残る・記号の意味の書き漏らし。見つけ方：原本は通り、1つずつ崩すとそれぞれの理由で止まる。
        # 既存との違い：walk_errors は課題ごとの walk（文の区切り・段・bind）で、公式の文は見ていなかった
        import copy
        from network import load_walk_texts, walk_texts_errors
        t = load_walk_texts()
        self.assertEqual(walk_texts_errors(t), [])
        for broke, want in [
            (lambda x: x["formulas"]["binom.pmf"]["rows"]["succ"].update(why="{zz}"), "穴 {zz}"),
            (lambda x: x["formulas"]["binom.mode"]["rows"]["floor"].pop("variants"), "別の言い方 tie がない"),
            (lambda x: x["formulas"]["ratio"]["rows"].update(extra={"title": "a", "why": "b"}), "engine が返さない"),
            (lambda x: x["formulas"]["binom.var"]["rows"].pop("q"), "行 q の文がない"),
            (lambda x: x["symbols"].pop("V"), "記号 V の意味がない"),
        ]:
            x = copy.deepcopy(t)
            broke(x)
            self.assertTrue(any(want in e for e in walk_texts_errors(x)), want)

    def test_apply_texts_match_engine(self):
        # 確かめる対象：応用の段の文（content/apply-texts.yaml）が engine の表（contracts.json の apply_steps・apply_words）とちょうど合う（#211）。
        # 想定する故障：engine が段・穴・別の言い方を足したのに文を書き忘れる・名前の書き違い・使われない文が残る・語の言葉の書き漏らし。
        # 見つけ方：原本は通り、1つずつ崩すとそれぞれの理由で止まる。既存との違い：test_walk_texts_match_engine は解き方の公式の文
        import copy
        from network import load_apply_texts, apply_texts_errors
        t = load_apply_texts()
        self.assertEqual(apply_texts_errors(t), [])
        for broke, want in [
            (lambda x: x["steps"]["mode.goal"].update(text="{zz}"), "穴 {zz}"),
            (lambda x: x["steps"]["mode.answer"]["variants"].pop("upper"), "別の言い方 upper がない"),
            (lambda x: x["steps"].update(extra={"title": "a"}), "engine が返さない"),
            (lambda x: x["steps"].pop("boundary.diff"), "段 boundary.diff の文がない"),
            (lambda x: x["words"]["op"].pop("gt"), "語 op の gt の言葉がない"),
        ]:
            x = copy.deepcopy(t)
            broke(x)
            self.assertTrue(any(want in e for e in apply_texts_errors(x)), want)

    def test_solve_value_matches_engine(self):
        # 確かめる対象：network.py の solve_value（情報の of を solve から求める小さな式）が、engine の solveValue と同じ値を出す（#212）。
        # 想定する故障：engine の式の読み方を変えたのに Python の写しを直し忘れる（教材の build は通るのに、画面では情報の値が違う・出ない）。
        # 見つけ方：engine が書き出した見本（contracts.json の solve_value_cases：たどる・足し引き・掛け算・数・空白・数でない値・ない所）と1件ずつ照らす。
        # 既存との違い：walk_errors は課題の文と solve を照らすだけで、engine と同じ読み方かは見ていなかった
        import json
        from network import solve_value, ROOT as NROOT
        c = json.loads((NROOT / "docs" / "math-lab" / "contracts.json").read_text(encoding="utf-8"))["solve_value_cases"]
        self.assertGreater(len(c["cases"]), 10)
        for x in c["cases"]:
            got = solve_value(c["solve"], x["path"])
            if x["value"] is None:
                self.assertIsNone(got, x["path"])
            else:
                self.assertIsNotNone(got, x["path"])
                self.assertAlmostEqual(got, x["value"], places=12, msg=x["path"])

    def test_term_icons_and_pillars(self):
        # 確かめる対象：語の印（build/term_icons.py）が全部の語にあり、動く物・外を指す物がないこと。柱にどの分類もちょうど1回入ること（#220）。
        # 想定する故障：語を足したのに印を描き忘れる（ライブラリに印が出ない）・印に <script>・on…=・href を入れる（教科書や Notion で開くと動く・外を読む）・
        # 分類を足したのに柱に入れ忘れる・2つの柱に入れる（ライブラリで消える・二重に出る）。
        # 見つけ方：原本は通り、印を1つ消す・危ない物を入れる・柱から分類を外す・重ねると止まる。既存との違い：印と柱の確かめはなかった
        import copy
        import term_icons as ti
        from model import load_course
        from network import validate_network
        c = load_course()
        self.assertEqual(ti.icon_errors(list(c.terms)), [])
        saved = dict(ti.I)
        try:
            del ti.I["TERM-binom"]
            self.assertTrue(any("TERM-binom" in e for e in ti.icon_errors(list(c.terms))))
            ti.I.update(saved)
            for bad in ['<script>x</script>', '<path onload="x"/>', '<use href="https://e.example/a.svg#x"/>', '<foreignObject/>']:
                ti.I["TERM-binom"] = {"svg": bad, "form": "形"}
                self.assertTrue(any("使えない物" in e for e in ti.icon_errors(list(c.terms))), bad)
        finally:
            ti.I.clear()
            ti.I.update(saved)
        self.assertFalse([e for e in validate_network(c) if "柱" in e])
        sh = copy.deepcopy(c.shared)
        c.shared["concept_pillars"][0]["categories"].remove("時系列")
        self.assertTrue(any("時系列" in e and "0 回" in e for e in validate_network(c)))
        c.shared["concept_pillars"][0]["categories"].append("確率")
        self.assertTrue(any("確率" in e and "2 回" in e for e in validate_network(c)))
        c.shared.clear()
        c.shared.update(sh)

    def test_screen_revision_gate(self):
        # 確かめる対象：公開の前に、公開中の画面の型の改訂がデータの改訂以上かを確かめる（#207）。
        # 想定する故障：画面の公開が遅れた日に、新しい改訂のデータだけを公開する（新しい項目が画面に出ないまま気づかない）・同じ改訂でも止めて公開できない。
        # 見つけ方：画面がデータより古いと止まる理由を返し、同じか新しければ止めない。既存との違い：公開の前の検査は式のレビューだけだった
        from screen_check import check
        self.assertIsNotNone(check({"schema_revision": 31}, {"schema_revision": 30, "experiment_revision": 1}))
        self.assertIsNone(check({"schema_revision": 30}, {"schema_revision": 30, "experiment_revision": 0}))
        self.assertIsNone(check({"schema_revision": 29}, {"schema_revision": 30}))
        # 型を芯と拡張に分けた（#211）：拡張だけ新しいデータも止める。拡張の型がまだない画面（0）は、拡張を使うデータを読めない
        self.assertIsNotNone(check({"schema_revision": 31, "experiment_revision": 2}, {"schema_revision": 31, "experiment_revision": 1}))
        self.assertIsNotNone(check({"schema_revision": 31, "experiment_revision": 1}, {"schema_revision": 30, "experiment_revision": 0}))
        self.assertIsNone(check({"schema_revision": 31, "experiment_revision": 1}, {"schema_revision": 31, "experiment_revision": 1}))
        # 芯の v2（#264）：v2 のデータの改訂（1から）を、画面の v1 の型の改訂と比べない（v1 の改訂は大きいので、v2 の型のない画面でも通ってしまう）。
        # 検出の確かめ：schemas_for が版を見ずに v1 の型を返すと落ちる
        from screen_check import schemas_for
        self.assertEqual(schemas_for(2)["schema_revision"][1], "schema/kn-schema-v2.json")
        # 意味の確かめ（#293）：型の改訂が同じでも、画面が ⑤ の種類を描けなければ止める（2026-11-09、確率分布の公開ですり抜けた）。
        # 想定する故障：⑤ の種類を描けない画面のまま公開する。移していない行（legacy_type）まで描けないと数えて止める。
        # 検出の確かめ：kinds_check が type を見ないと1つ目が、legacy_type も数えると3つ目が落ちる
        from screen_check import kinds_check
        data = {"relations": [{"type": "定める"}, {"type": "移る"}, {"legacy_type": "前提"}]}
        self.assertIn("移る", kinds_check(data, {"定める"}) or "")
        self.assertIsNone(kinds_check(data, {"定める", "移る"}))
        self.assertIsNone(kinds_check({"relations": [{"legacy_type": "前提"}]}, set()))

    def test_generation_claim_in_basis_review_refs(self):
        # 確かめる対象：分布の生まれ方の主張（種類「従う」・結論の主語なし・述語がその分布）が、その分布の基準の式の契約の review_refs に入っていること（#291）。
        # 想定する故障：生まれ方の仮定を主張の条件へ移したあと、新しい主張を足しても・既にある主張を契約に書き忘れても、基準の式の版に入らず、
        # 主張を直しても古いレビューで公開される（2026-11-20 の外部のレビュー「参照する主張の追加・削除・変更でも無効化されるか」）。
        # 見つけ方：F-geom-pmf の契約から CLM-46 を外すと、prepare がその名前で止める。極限・重なりの主張（CLM-3・4・27）は求めない。
        # 既存との違い：test_review_version_and_publish_gate は、契約に書いた主張の文が版に入ること。ここは、書くべき主張が契約から漏れないこと。
        # 検出の確かめ（2026-11-20）：formulas.prepare のこの検査を外すと落ちることを見た
        import formulas as fm
        c = course()
        from model import load_yaml
        k = load_yaml(fm.CONTRACTS)
        self.assertEqual([e for e in fm.prepare(copy.deepcopy(c.terms), k) if "生まれ方の主張" in e], [])
        next(x for x in k["contracts"] if x["formula"] == "F-geom-pmf")["review_refs"] = []
        err = [e for e in fm.prepare(copy.deepcopy(c.terms), k) if "生まれ方の主張" in e]
        self.assertEqual(len(err), 1, err)
        self.assertIn("CLM-46", err[0])
        # 主張を外す（retired）と、契約が指したままなら止まる。想定する故障：retired にしても版が変わらず、古いレビューで公開される
        k2 = load_yaml(fm.CONTRACTS)
        real = fm.evidence
        def retired():
            ev = copy.deepcopy(real())
            ev["CLM-46"]["retired"] = True
            return ev
        fm.evidence = retired
        try:
            err2 = [e for e in fm.prepare(copy.deepcopy(c.terms), k2) if "retired" in e]
        finally:
            fm.evidence = real
        self.assertEqual(len(err2), 1, err2)
        self.assertIn("F-geom-pmf", err2[0])

    def test_review_version_and_publish_gate(self):
        # 確かめる対象：レビューを式の版（fingerprint）に結び付け、公開の前に止める（#118 M9）。
        # 想定する故障：レビューのあとに記号の of・domain や概念の条件を変えても、古い記録で「レビュー済み」のまま公開される／
        # 同じ内容の作り直しで要らないやり直しを求める／記録のない代表の式が公開される。
        # 見つけ方：今の版の記録は通り、記号の domain・概念の条件を変えると止まり、同じ原本から作り直した版は同じ値になる。
        # 既存との違い：test_formula_marks は記録の有無だけで、版を見ていなかった
        import copy
        from formulas import CONTRACTS, current_fingerprints, publish_errors
        from model import load_yaml as _ly
        k, c = _ly(CONTRACTS), course()
        prints = current_fingerprints(c.terms, k)
        self.assertEqual(prints, current_fingerprints(course().terms, k))   # 同じ原本からは同じ版
        reps = [x for x in k["contracts"] if x.get("representative") and x.get("review")]
        rec = [{"formula": x["formula"], "points": x["review"], "fingerprint": prints[x["formula"]], "by": "b", "judgement": "j", "date": "d"} for x in reps]
        self.assertEqual(publish_errors(k, rec, prints), [])
        self.assertTrue(publish_errors(k, [], prints))                       # 記録がなければ止まる
        terms = copy.deepcopy(c.terms)
        sym = next(s for s in next(f for f in terms["TERM-std"]["formulas"] if f.get("id") == "F-std-def")["symbols"] if s["key"] == "sigma")
        sym["domain"] = {"min": 0}                                            # σ＝0 を許す（M4 と同じ形の変更）
        terms["TERM-binom"]["conditions"]["math"] = terms["TERM-binom"]["conditions"]["math"][:-1]   # 条件を1つ落とす
        err = publish_errors(k, rec, current_fingerprints(terms, k))
        self.assertTrue(any("F-std-def" in e and "変わった" in e for e in err), err)
        self.assertTrue(any("F-binom-pmf" in e and "変わった" in e for e in err), err)
        # 観点の根拠（契約の review_refs：導出・実験室の反例）を変えても止まる（独立なレビューの指摘 2026-11-01）
        import formulas
        orig = formulas.evidence
        try:
            formulas.evidence = lambda: {**orig(), "DER-var-linear": {**orig()["DER-var-linear"], "steps": ["書き換えた"]}}
            err = publish_errors(k, rec, current_fingerprints(c.terms, k))
        finally:
            formulas.evidence = orig
        self.assertEqual([e.split("：")[0] for e in err], ["代表の式 F-var-linear"], err)   # 根拠を指す式だけがやり直し
        # 「なぜ」の段・部品の意味も版に入る（#204）。想定する故障：why の言い切りを直してもレビューが古くならない（2026-11-04 の独立なレビューで見つかった種類）・
        # 部品も段もない式の版まで変わり、要らないやり直しを求める・契約で外したのに止まる。見つけ方：F-binom-pmf の why の文と部品の意味を変えると止まり、
        # ほかの式は止まらない。契約で why を外すと、why を変えても止まらない
        terms = copy.deepcopy(c.terms)
        f = next(f for f in terms["TERM-binom"]["formulas"] if f.get("id") == "F-binom-pmf")
        f["why"]["steps"][2]["text"] += "（書き換えた）"
        err = publish_errors(k, rec, current_fingerprints(terms, k))
        self.assertEqual([e.split("：")[0] for e in err], ["代表の式 F-binom-pmf"], err)
        terms2 = copy.deepcopy(c.terms)
        next(f for f in terms2["TERM-binom"]["formulas"] if f.get("id") == "F-binom-pmf")["parts"][1]["meaning"] = "書き換えた"
        self.assertEqual([e.split("：")[0] for e in publish_errors(k, rec, current_fingerprints(terms2, k))], ["代表の式 F-binom-pmf"])
        k2 = copy.deepcopy(k)
        next(x for x in k2["contracts"] if x["formula"] == "F-binom-pmf")["review_excludes"] = ["why"]
        prints2 = current_fingerprints(c.terms, k2)
        rec2 = [{**r, "fingerprint": prints2[r["formula"]]} for r in rec]
        self.assertEqual(publish_errors(k2, rec2, current_fingerprints(terms, k2)), [])   # why を外した契約では、why を変えても止まらない
        # 成立条件の区分と基準の定義の式も版に入る（#249）。想定する故障：行の文は同じまま、仮定を要件に変える・保証すること・外れたときを
        # 書き換える・basis_formula を変えても、古いレビューで公開される（2026-11-08 の独立なレビューで見つかった）。区分を持たない概念の式の版まで変わる。
        # 見つけ方：二項分布の仮定の行の kind と outside、basis_formula をそれぞれ変えると F-binom-pmf だけが止まる。
        # 検出の確かめ（2026-11-08）：fingerprint に区分を入れる行を外すと、この3つの assert が落ちることを見た
        # 二項分布の仮定の行は主張 ④-1 へ移した（#291）ので、残った要件の行で確かめる
        for change in ("kind", "outside", "basis"):
            terms3 = copy.deepcopy(c.terms)
            row = next(d for d in terms3["TERM-binom"]["_conditions_detail"] if d.get("kind") == "要件")
            if change == "kind":
                row["kind"] = "仮定"
            elif change == "outside":
                row["outside"] += "（書き換えた）"
            else:
                terms3["TERM-binom"]["basis_formula"] = "F-binom-mean"
            self.assertEqual([e.split("：")[0] for e in publish_errors(k, rec, current_fingerprints(terms3, k))], ["代表の式 F-binom-pmf"], change)
        # 契約の review_refs が指す主張の条件の行も版に入る（#291）。想定する故障：二項分布の生まれ方の仮定を主張 ④-1 へ移したあと、
        # ④-1 の条件の行を書き換えても F-binom-pmf の古いレビューで公開される（2026-11-20 の独立なレビューで見つかった穴）。
        # 見つけ方：evidence() が返す CLM-1 の条件の行の文を変えると、F-binom-pmf だけが止まる。
        # 検出の確かめ（2026-11-20）：evidence() から主張を外す（claims.yaml を読まない）と、この assert が落ちることを見た
        import formulas as fm
        real = fm.evidence
        def changed():
            ev = copy.deepcopy(real())
            ev["CLM-1"]["conditions"][0]["text"] += "（書き換えた）"
            return ev
        fm.evidence = changed
        try:
            self.assertEqual([e.split("：")[0] for e in publish_errors(k, rec, fm.current_fingerprints(c.terms, k))], ["代表の式 F-binom-pmf"])
        finally:
            fm.evidence = real

    def test_lab_random_rule(self):
        # 確かめる対象：ラボの中に乱数を書かない決まり（issue 144 P6）。想定する故障：Math.random（種なし）や自前の rng が新しく入る・
        # 移したラボに自前の rng が戻る。見つけ方：移したラボ（count）の原本に Math.random と function rng を足すと validate_labs が止める
        import tempfile, shutil
        c = course()
        t = c.labs["LAB-count"]
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / t["src"]
            shutil.copy(t["dir"] / t["src"], src)
            src.write_text(src.read_text(encoding="utf-8") + "\n<script>const x=Math.random();let sd=1;const rnd=()=>{sd=(sd*16807)%2147483647;return sd;};</script>", encoding="utf-8")
            t["dir"] = Path(d)
            err = " / ".join(validate_labs(c))
        self.assertIn("LAB-count: Math.random は使わない", err)
        self.assertIn("LAB-count: 自前の乱数（function rng）は使わない", err)

    def test_mu_definition(self):
        # μ＝E(X)：μ を押して期待値の定義で開けるように（#109）
        c = course()
        f = next(f for f in c.terms["TERM-expect"]["formulas"] if f["tree"]["args"][0] == {"sym": "mu"})
        self.assertEqual(f["tree"]["args"][1], {"op": "fn", "name": "E", "args": [{"sym": "X"}]})
        self.assertEqual(next(s for s in f["symbols"] if s["key"] == "mu")["of"], "X")

    def test_table_workspace(self):
        # 対象：作業台の表と実験室のテーマのつながり（#119：同じ表を2か所に書かない）。
        # 故障：作業台と実験室で同じテーマの値・重み・期待値がずれる／ないテーマ・ない式番号・値を直書きした表で公開する。
        # 見つけ方：公開の JSON の表を、実験室のテーマの値・重み（start・compare）と、分数で求めた期待値で照らす。壊した参照で止まる。
        # 既存との違い：前は作業台が表を直書きしていて、実験室のテーマとの一致を確かめていなかった
        from fractions import Fraction as F
        import network
        c = course()
        self.assertFalse(self._validate(c))
        d = network.export_network(c, {"site_base_url": ""})
        tw = next(x for x in d["concepts"] if x["id"] == "stats2:TERM-expect")["table_workspace"]
        exp = next(x for x in network.load_experiments() if x["id"] == "EXP-expect-table")
        themes = {t["id"]: t for t in exp["themes"]}
        mean = lambda vs, ws: sum(F(v) * w for v, w in zip(vs, ws)) / sum(ws)
        for tb in tw["tables"]:
            tid, use = (tb["id"][:-8], "compare") if tb["id"].endswith("-compare") else (tb["id"], "start")
            th = themes[tid]
            self.assertEqual((tb["values"], tb["weights"], tb.get("labels")), (th["values"], th[use], th.get("labels")), tb["id"])
            self.assertEqual(mean(tb["values"], tb["weights"]), mean(th["values"], th[use]))
        self.assertIn("dice-compare", [tb["id"] for tb in tw["tables"]])
        w = c.terms["TERM-expect"]["table_workspace"]
        w["formula"] = -1
        w["linear"] = 999
        w["tables"] = [{"experiment": "EXP-expect-table", "theme": "nothing"}, {"experiment": "EXP-expect-table", "theme": "dice", "use": "later"},
                       {"experiment": "EXP-expect-table", "theme": "dice", "values": [1]}]
        err = "\n".join(self._validate(c))
        for part in ["table_workspace の formula", "table_workspace の linear", "値の表の実験室のテーマにない", "use は start か compare", "experiment・theme・use だけで書く"]:
            self.assertIn(part, err)

    def test_workspace_and_parts(self):
        # 式の作業台と意味のかたまり（#110）
        c = course()
        t = c.terms["TERM-binom"]
        self.assertEqual(t["workspace"]["over"], "k")
        self.assertEqual([p["path"] for p in t["formulas"][0]["parts"]], [[1, 0], [1, 1], [1, 2]])
        self.assertFalse(self._validate(c))
        t["formulas"][0]["parts"][0]["path"] = [1, 9]           # 木にない節
        t["workspace"]["vary"] = ["n", "X"]                      # 定義域のない記号
        t["workspace"]["over"] = "p"                             # 整数でない
        t["workspace"]["mean"] = 9
        t["workspace"]["linear"] = 9                             # 変換の欄の式がない（#156）
        t["workspace"]["initial"] = {"q": 1, "n": "10"}          # 動かさない記号・数でない（#608）
        err = self._validate(c)
        self.assertTrue(any("workspace の linear 9" in e for e in err))
        self.assertTrue(any("parts の path [1, 9] が木の中の節を指していない" in e for e in err))
        self.assertTrue(any("vary X は主役の式の、定義域（domain）のある記号" in e for e in err))
        self.assertTrue(any("over p は主役の式の、下限のある整数の記号" in e for e in err))
        self.assertTrue(any("initial q は vary か over の記号" in e for e in err))
        self.assertTrue(any("initial n は数" in e for e in err))
        self.assertTrue(any("mean 9 が木のある式を指していない" in e for e in err))

    def test_curve_workspace(self):
        # 連続の作業台（パターン3。#608）：原本の書き違いで画面が別の記号を動かす・つまみの範囲が決まらない・両端が逆になる、を build で止める。
        # 見つけ方：正規分布の作業台を1か所ずつ壊し、止める文が出るか。既存の test_workspace_and_parts はパターン1（棒の分布）だけ
        c = course()
        self.assertEqual(c.terms["TERM-normal"]["curve_workspace"]["family"], "normal")
        self.assertFalse(self._validate(c))
        w = c.terms["TERM-normal"]["curve_workspace"]
        w["vary"] = ["mu", "lambda"]                    # 正規分布の母数でない
        w["lo"] = "mu"                                  # 区間の端でない（母数）
        w["dir"] = "below"
        w["initial"] = {"mu": 500, "a": 510, "b": 504, "q": 1}   # lambda の値がない・lo＞hi・使わない記号
        err = "\n".join(self._validate(c))
        for part in ["vary は分布の母数の記号（mu・sigma）", "lo mu は主役の式の値の記号", "dir は le・ge・between・out",
                     "vary lambda は initial に", "initial q は vary か lo・hi の記号"]:
            self.assertIn(part, err)
        w.update({"lo": "a", "initial": {"mu": 500, "sigma": 4, "a": 510, "b": 504}, "vary": ["mu", "sigma"], "dir": "between"})
        self.assertIn("initial は lo ≦ hi", "\n".join(self._validate(c)))

    def test_experiments(self):
        # 実験室の定義（#102）：つなぐ概念と線・条件の範囲・反例（崩す条件）・予想の答えを書かない
        import network
        c = course()
        self.assertFalse([e for e in self._validate(c) if "EXP-" in e])
        rel_ids = {r["id"] for r in network.load_network()[0]}
        der_ids = {d["id"] for d in network.load_network()[1]}
        orig = network.load_experiments
        x = dict(orig()[0])
        x.update({"links": {"concepts": ["TERM-binom", "TERM-nothing"], "relations": ["REL-nothing"]}, "compare": {"p": 2},
                  "counterexamples": [{"id": "urn", "name": "箱", "breaks": "空が青い", "mechanism": {"kind": "urn", "total": 5}, "text": "t"}], "answer": "右"})
        try:
            network.load_experiments = lambda: [x]
            err = network.experiment_errors(c, rel_ids, der_ids)
        finally:
            network.load_experiments = orig
        self.assertTrue(any("links.concepts の TERM-nothing" in e for e in err))
        self.assertTrue(any("links.relations の REL-nothing" in e for e in err))
        self.assertTrue(any("compare.p＝2 が vary の範囲にない" in e for e in err))
        self.assertTrue(any("箱（total）は取る数（n の最大）以上" in e for e in err))
        self.assertTrue(any("予想の答え（answer）は書かない" in e for e in err))
        self.assertTrue(any("breaks「空が青い」が、つなぐ概念・主張の成り立つ条件にない" in e for e in err))
        d = network.export_network(c, {"site_base_url": ""})
        e = d["experiments"][0]
        self.assertEqual(e["id"], "stats2:EXP-binom-p")
        self.assertIn("stats2:LRN-indep-binom", e["links"]["relations"])
        self.assertEqual(e["reason"]["concept"], "stats2:TERM-binom")
        self.assertFalse(network.schema_errors(v2(d)))

    def test_counterexample_effect(self):
        # 確かめる対象：反例の言い分（effect）が、起き方の定義から求めた分布と合うか（#118 層3、M7）。
        # 想定する故障：文と effect の向きの取り違え・端で言い分が外れる起き方（混ざるの切り詰め・戻さずに取るの割合の丸め）・effect の書き忘れ。
        # 見つけ方：本物の定義は通り、向きを逆にした effect・比べる条件をそろえない比較（戻さずに取るを p の二項分布と比べる）・
        # effect のない反例で、それぞれ止まるか。effect は公開の JSON に出ない。
        # 既存との違い：今までは文の言い分を確かめる仕組みがなかった
        import effects
        import network
        x = network.load_experiments()[0]
        self.assertEqual(effects.effect_errors("E", x), [])
        flip = {**x, "counterexamples": [{**b, "effect": {**b["effect"], "spread": "smaller" if b["effect"]["spread"] == "larger" else "larger"}} for b in x["counterexamples"]]}
        err = effects.effect_errors("E", flip)
        self.assertEqual(len(err), len(x["counterexamples"]), err)   # 3つとも止まる
        # 比べる条件をそろえない（戻さずに取るを p の二項分布と比べる）と、丸めた割合で外れる所が見つかる
        orig = effects.base_ratio
        try:
            effects.base_ratio = lambda m, n, p: p
            self.assertTrue(any("反例 urn の effect が計算と合わない" in e for e in effects.effect_errors("E", x)))
        finally:
            effects.base_ratio = orig
        none = {**x, "counterexamples": [{k: v for k, v in b.items() if k != "effect"} for b in x["counterexamples"]]}
        self.assertTrue(any("effect（平均・散らばりの向き）がない" in e for e in effects.effect_errors("E", none)))
        d = network.export_network(course(), {"site_base_url": ""})
        self.assertFalse(any("effect" in b for e in d["experiments"] for b in e.get("counterexamples") or []))

    def test_question_prob_scale(self):
        # 確かめる対象：入口の確率の値の問い（#161）。想定する故障：答えが目盛りの境目のすぐそば（10 回中 9 回以上・p＝0.5 は 1.07%、境目 1%）で、
        # ほぼ当たった予想が「違った」になる（#158 A4 と同じ種類）・k が n の外・目盛りの順が逆。見つけ方：本物の定義は通り、
        # それぞれを崩した定義が止まる。期待値は手で求めた値（10 回中 9 回以上・p＝0.5：(10＋1)÷1024）。既存との違い：問いの答えの位置を確かめるのは初めて
        import effects
        import network
        from fractions import Fraction as F
        x = network.load_experiments()[0]
        self.assertEqual(effects.question_errors("E", x), [])
        self.assertEqual(effects.event_prob(10, F(1, 2), "ge", 9), F(11, 1024))
        pq = next(q for q in x["questions"] if q["form"] == "prob" and not q.get("free"))
        near = {**x, "questions": [{**pq, "set": {"n": 10, "p": 0.5}, "events": [{"op": "ge", "k": 9}]}]}
        self.assertTrue(any("境目 0.01 に近い" in e for e in effects.question_errors("E", near)))
        out = {**x, "questions": [{**pq, "events": [{"op": "ge", "k": 11}]}]}
        # 広がりの問い：変えたあとの n が前より大きくない
        sq = next(q for q in x["questions"] if q["form"] == "spread")
        self.assertTrue(any("to.n" in e for e in effects.question_errors("E", {**x, "questions": [{**sq, "to": {"n": 10}}]})))
        self.assertTrue(any("0〜n＝10 の外" in e for e in effects.question_errors("E", out)))
        self.assertTrue(any("大きい順" in e for e in effects.question_errors("E", {**x, "prob_scale": [0.01, 0.5]})))
        # 並び・ばらつき（#171）：予想の答えが割れる定義。想定する故障：ばらつきの ps が 0.3 と 0.7 だけ（理論の分散が同じで最大が2つ）だと、
        # どちらを選んでも「予想と違った」になりうる。並びの2つの回数が同じ・n の外だと比べられない。見つけ方：崩した定義が止まる
        vq = next(q for q in x["questions"] if q["form"] == "var")
        self.assertTrue(any("1つに決まらない" in e for e in effects.question_errors("E", {**x, "questions": [{**vq, "ps": [0.3, 0.7]}]})))
        pa = next(q for q in x["questions"] if q["form"] == "paths")
        for ks in ([3, 3], [3, 7]):
            self.assertTrue(any("別々の2つ" in e for e in effects.question_errors("E", {**x, "questions": [{**pa, "ks": ks}]})))

    def test_experiment_table(self):
        # 値の表の実験（#119）：値と重み・呼び名の数がそろい、重みが正。前と変えた重みが同じなら問いにならない。書き出しは型（改訂10）に合う
        import network
        c = course()
        rel_ids = {r["id"] for r in network.load_network()[0]}
        der_ids = {d["id"] for d in network.load_network()[1]}
        orig = network.load_experiments
        x = dict(next(e for e in orig() if e.get("model") == "table"))
        x["themes"] = [{"id": "a", "name": "a", "icon": "a", "values": [3, 1], "labels": ["x"], "start": [1, 1], "compare": [1, 1], "change": "c"},
                       {"id": "b", "name": "b", "icon": "b", "values": [1, 2], "start": [0, 0], "compare": [1], "change": "c"}]
        x["counterexamples"] = [{"id": "w", "name": "w", "breaks": "和（連続なら積分）が有限の値になる", "values": [1, 2], "weights": [1, -1], "text": "t"}]
        try:
            network.load_experiments = lambda: [x]
            err = network.experiment_errors(c, rel_ids, der_ids)
        finally:
            network.load_experiments = orig
        for want in ("テーマ a の values は小さい順", "テーマ a の labels は values と同じ数", "テーマ a の start と compare が同じ",
                     "テーマ b の start は0以上で、合計が0より大きい", "テーマ b の compare は values と同じ数", "反例 w の weights は0以上"):
            self.assertTrue(any(want in e for e in err), want)
        d = network.export_network(c, {"site_base_url": ""})
        e = next(e for e in d["experiments"] if e["model"] == "table")
        self.assertEqual(e["id"], "stats2:EXP-expect-table")
        self.assertEqual(e["reason"]["concept"], "stats2:TERM-expect")
        self.assertNotIn("expect", json.dumps(e["themes"]))   # 予想の答えは書かない
        self.assertFalse(network.schema_errors(v2(d)))

    def test_catalog(self):
        # 確かめる対象：テーマ体系（#163）。想定する故障：開く問い（open）が問い・反例にない（入口で押すと何も開かない）、
        # 主概念の書き誤り（概念のページ・実験室のタブで問いが出ない）、まだ説明のない概念を主にした問いを開ける、同じ id が2つ、id の形（概念-まとまり-番号）の崩れ、同じ画面を開くだけの2つの問い、予測・操作・理解判定のない開ける問い。
        # 見つけ方：本物の定義は通り、1つずつ崩した定義がそれぞれの理由で止まる。書き出しは id に教材名が付き、型に合う。既存との違い：テーマ体系は初めて
        import network
        c = as_skeleton(course(), "TERM-perm")
        rel_ids = {r["id"] for r in network.load_network()[0]}
        der_ids = {d["id"] for d in network.load_network()[1]}
        orig = network.load_experiments
        x = dict(next(e for e in orig() if e.get("catalog")))
        self.assertEqual(sum(len(g["items"]) for g in x["catalog"]), 24)
        def errs(cat):
            try:
                network.load_experiments = lambda: [{**x, "catalog": cat}]
                return network.experiment_errors(c, rel_ids, der_ids)
            finally:
                network.load_experiments = orig
        self.assertFalse([e for e in errs(x["catalog"]) if "テーマ体系" in e or " の open " in e or " の概念 " in e])
        one = lambda **kw: [{"id": "A", "title": "t", "items": [{"id": "binom-A-01", "title": "t", "concept": "TERM-binom", **kw}]}]
        ok = dict(predict="p", operate="o", judge="j")
        self.assertTrue(any("open break:nothing が問い・反例にない" in e for e in errs(one(open="break:nothing", **ok))))
        self.assertTrue(any("open nothing が問い・反例にない" in e for e in errs(one(open="nothing", **ok))))
        # support（表を変えない問い）は値の表の実験室だけ（#119）。二項分布の実験室では開く画面がない。値の表の側で通ることは、本物の EXP-expect-table の A-02 が build を通ることで見る
        self.assertTrue(any("open support が問い・反例にない" in e for e in errs(one(open="support", **ok))))
        self.assertTrue(any("主 TERM-binon が用語にも関係にもない" in e for e in errs(one(concept="TERM-binon"))))
        self.assertFalse(any("binom-A-01" in e for e in errs(one(concept="REL-binom-hyper-contrast"))))   # 関係を主にできる（#169）
        self.assertTrue(any("関連 REL-binom-hyper-contrast が用語にない" in e for e in errs(one(related=["REL-binom-hyper-contrast"]))))
        self.assertTrue(any("retired）なので open を書かない" in e for e in errs(one(retired=True, open="shift", **ok))))
        self.assertTrue(any("主概念 TERM-perm を先に説明のある概念に" in e for e in errs(one(concept="TERM-perm", open="shift", **ok))))
        self.assertFalse(errs(one(concept="TERM-perm")) and any("TERM-perm" in e for e in errs(one(concept="TERM-perm"))))   # 作成中なら骨格の概念でよい
        # id の形：概念-まとまり-番号（企画書の番号 B01 のままや、まとまりの取り違えを止める）
        bad = lambda iid: [{"id": "A", "title": "t", "items": [{"id": iid, "title": "t", "concept": "TERM-binom"}]}]
        for iid in ("B01", "binom-B-01", "binom-A-1"):
            self.assertTrue(any(f"テーマ体系の {iid} は 概念-まとまり-番号" in e for e in errs(bad(iid))), iid)
        self.assertFalse(any("テーマ体系の" in e for e in errs(bad("binom-A-01"))))
        # 同じ画面を開くだけの2つの問い・予測や理解判定のない開ける問い（渡辺さん 2026-11-02）
        two = [{"id": "A", "title": "t", "items": [{"id": f"binom-A-0{i}", "title": "t", "concept": "TERM-binom", "open": "shift", **ok} for i in (1, 2)]}]
        self.assertTrue(any("binom-A-02 の open shift は binom-A-01 と同じ" in e for e in errs(two)))
        self.assertTrue(any("binom-A-01 は開ける問いなので judge" in e for e in errs(one(open="shift", predict="p", operate="o"))))
        dup = [{"id": "A", "title": "t", "items": one()[0]["items"] * 2}]
        self.assertTrue(any("binom-A-01 が重なっている" in e for e in errs(dup)))
        d = network.export_network(c, {"site_base_url": ""})
        e = next(e for e in d["experiments"] if e.get("catalog"))
        it = {i["id"]: i for g in e["catalog"] for i in g["items"]}
        self.assertEqual((it["stats2:binom-D-01"]["concept"], it["stats2:binom-D-01"]["related"]), ("stats2:TERM-binom", ["stats2:TERM-expect"]))
        self.assertEqual(it["stats2:binom-E-01"]["open"], "break:fatigue")
        self.assertEqual(it["stats2:binom-E-03"]["concept"], "stats2:REL-binom-hyper-contrast")   # 関係が主
        self.assertTrue(it["stats2:binom-C-03"]["retired"])
        self.assertEqual((it["stats2:binom-D-03"]["concept"], it["stats2:binom-D-03"]["related"]), ("stats2:TERM-expect", ["stats2:TERM-var", "stats2:TERM-dist", "stats2:TERM-binom"]))   # 主概念は実験室の所属でなく、発見させたい性質で決める
        self.assertNotIn("open", it["stats2:binom-A-04"])   # 作成中の問いは open を出さない
        self.assertFalse(network.schema_errors(v2(d)))

    def test_apply(self):
        # 確かめる対象：応用の課題（apply。#171）。想定する故障：engine の知らない method（画面で課題が出ない）、条件の項目の書き漏れ・書き誤り（画面で理由を言って止まる）、
        # 選ぶ形の選び肢の数の違い（答えの番号が選び肢を指さない）、数の答えに幅（tol）がない（照らせない）、開けない問いに課題、公開中の14問のどれかから課題が落ちる。
        # 見つけ方：本物の定義は通り、1つずつ崩した課題がそれぞれの理由で止まる。答えの正しさは math-lab の apply.test.ts（手計算の値）と knowledge-net（公開の JSON の全部を解く）で見る。既存との違い：応用の課題は初めて
        import network
        c = course()
        rel_ids = {r["id"] for r in network.load_network()[0]}
        der_ids = {d["id"] for d in network.load_network()[1]}
        orig = network.load_experiments
        x = dict(next(e for e in orig() if e.get("catalog")))
        opened = [it for g in x["catalog"] for it in g["items"] if it.get("open")]
        self.assertTrue(opened and all(it.get("apply") for it in opened), "公開中の問いのどれかに応用の課題がない")
        def errs(**ap):
            item = {"id": "binom-A-01", "title": "t", "concept": "TERM-binom", "open": "shift", "predict": "p", "operate": "o", "judge": "j",
                    "apply": {"kind": "逆算", "task": "t", "why": "w", "solve": {"method": "mean-to-p", "n": 20, "mean": 6}, "answer": {"type": "number", "tol": {"abs": 1}}, **ap}}
            try:
                network.load_experiments = lambda: [{**x, "catalog": [{"id": "A", "title": "t", "items": [item]}]}]
                return [e for e in network.experiment_errors(c, rel_ids, der_ids) if "apply" in e or "応用" in e]
            finally:
                network.load_experiments = orig
        self.assertFalse(errs())
        self.assertTrue(any("method mean-to-q を engine が知らない" in e for e in errs(solve={"method": "mean-to-q", "n": 20, "mean": 6})))
        self.assertTrue(any("足りない ['mean']" in e for e in errs(solve={"method": "mean-to-p", "n": 20})))
        self.assertTrue(any("余分 ['p']" in e for e in errs(solve={"method": "mean-to-p", "n": 20, "mean": 6, "p": 0.3})))
        self.assertTrue(any("選び肢は 3 つ" in e for e in errs(solve={"method": "compare-eq", "a": {}, "b": {}}, answer={"type": "choice", "options": ["a", "b"]})))
        self.assertTrue(any("幅 tol を書く" in e for e in errs(answer={"type": "number"})))
        network.load_experiments = lambda: [{**x, "catalog": [{"id": "A", "title": "t", "items": [{"id": "binom-A-01", "title": "t", "concept": "TERM-binom", "apply": {"kind": "逆算", "task": "t", "why": "w", "solve": {"method": "mean-to-p", "n": 20, "mean": 6}, "answer": {"type": "number", "tol": {"abs": 1}}}}]}]}]
        try:
            self.assertTrue(any("開ける問い（open のある問い）にだけ" in e for e in network.experiment_errors(c, rel_ids, der_ids)))
        finally:
            network.load_experiments = orig
        d = network.export_network(c, {"site_base_url": ""})
        it = {i["id"]: i for g in next(e for e in d["experiments"] if e.get("catalog"))["catalog"] for i in g["items"]}
        self.assertEqual(it["stats2:binom-E-04"]["apply"]["solve"], {"method": "solve-spread", "n": 10, "p": 0.5, "variance": 3.4})
        self.assertFalse(network.schema_errors(v2(d)))

    def test_walk(self):
        # 確かめる対象：解き方を組み立てる（walk。#181・骨格設計）。想定する故障：課題の文の数と solve の値がずれる（式の枠に入る数が答えと合わない）・
        # 文の区切りをつなぐと課題と違う・正解の番号が選び肢の外・段の順の崩れ・公式の記号に当てはめる情報がない。見つけ方：本物の4問は通り、それぞれを崩すと止まる。
        # 既存との違い：apply の検査は solve の項目の有無だけ。公式の値と応用の答えの一致は knowledge-net のテスト（engine で解く）
        import copy
        import network
        x = network.load_experiments()[0]
        aps = {it["id"]: it["apply"] for g in x["catalog"] for it in g["items"] if (it.get("apply") or {}).get("walk")}
        self.assertEqual(sorted(aps), [f"binom-{x}" for x in ("A-01", "A-02", "A-03", "B-01", "B-02", "B-04", "C-01", "C-02", "D-01", "D-02", "E-01", "E-02", "E-03", "E-04")])
        for iid, ap in aps.items():
            self.assertEqual(network.walk_errors(iid, ap), [], iid)
        bad = copy.deepcopy(aps["binom-D-02"]); bad["solve"]["b"]["p"] = 0.4   # 文は 30% のまま
        self.assertTrue(any("情報 bp" in e and "違う" in e for e in network.walk_errors("D", bad)))
        bad = copy.deepcopy(aps["binom-A-01"]); bad["walk"]["segments"][1]["text"] = "の挑戦で、"
        self.assertTrue(any("task と違う" in e for e in network.walk_errors("A", bad)))
        bad = copy.deepcopy(aps["binom-B-02"]); bad["walk"]["steps"][4]["rowQuiz"]["one.comb"]["ok"] = 3
        self.assertTrue(any("正解の番号が選び肢の外" in e for e in network.walk_errors("B", bad)))
        bad = copy.deepcopy(aps["binom-B-04"]); bad["walk"]["steps"][1], bad["walk"]["steps"][2] = bad["walk"]["steps"][2], bad["walk"]["steps"][1]
        self.assertTrue(any("段の順" in e for e in network.walk_errors("B4", bad)))
        bad = copy.deepcopy(aps["binom-B-04"]); bad["walk"]["formulas"][1]["bind"]["p"] = "two"
        self.assertTrue(any("記号 p に当てはめる" in e for e in network.walk_errors("B4", bad)))
        # of を solve の式で書いた情報（E-01 の最初 80%＝p＋drop）。故障：式を読まず、文の数と solve がずれても通る
        bad = copy.deepcopy(aps["binom-E-01"]); bad["solve"]["mechanism"]["drop"] = 0.2   # 文は 80%・20% のまま
        self.assertTrue(any("情報 f" in e for e in network.walk_errors("E1", bad)) and any("情報 l" in e for e in network.walk_errors("E1", bad)))
    def test_skeleton(self):
        # 骨格（#105・P1）：定義1文と分類だけの語は skeleton として書き出し、型に合う。書き方の誤りを止め、skeleton_required で完了の条件も止める
        import network
        c = as_skeleton(course(), "TERM-perm")
        c.terms["TERM-perm"]["short"] = "区別できるものを並べる並べ方の数"
        c.terms["TERM-clt"]["short"] = "独立に同じ分布から取った平均は、n が大きいと正規分布に近づく"
        self.assertFalse([e for e in network.skeleton_errors(c)])
        d = network.export_network(c, {"site_base_url": ""})
        e = next(x for x in d["concepts"] if x["id"] == "stats2:TERM-perm")
        self.assertEqual((e["status"], e["category"]), ("skeleton", "数学の道具"))
        self.assertFalse(network.schema_errors(v2(d)))
        c.terms["TERM-perm"]["short"] = "並べ方の数。順番を区別する"
        c.terms["TERM-clt"]["category"] = "その他"
        c.terms["TERM-cc"].update({"short": "連続で近似するときに 0.5 ずらす", "category": None})
        err = network.skeleton_errors(c)
        for want in ("TERM-perm: short は1文で書く", "TERM-clt: category「その他」", "TERM-cc: 骨格（short）には category"):
            self.assertTrue(any(want in x for x in err), want)
        c2 = as_skeleton(course(), "TERM-perm")
        c2.shared["skeleton_required"] = True
        c2.terms["TERM-perm"].pop("short", None)   # 1語だけ定義1文を外す
        err2 = network.skeleton_errors(c2)
        self.assertTrue(any("定義1文（short）か説明（definition）がない" in x for x in err2))
        g = network.skeleton_gaps(course())
        self.assertEqual(len(g["no_short"]), sum(1 for t in course().terms.values() if not (t.get("definition") or t.get("short") or t.get("heading_of"))))

    def test_heading(self):
        # 確かめる対象：文脈の見出し（① の 2。#302）を status heading で書き出し、型 v2 の改訂6に合うこと。見出しの書き方の止め（heading_errors）と、問題が見出しを指す止め。
        # 想定する故障：①見出しを骨格・まだの語として書き出す（画面が点線と「定義だけ」で出す）②heading_of の共有する概念に教材名が付かず、画面が共有する概念を引けない
        #   ③見出しに定義を書いても通る（意味が2か所になる）④共有する概念が見出し・説明のない語でも通る ⑤対応の文がなくても通る ⑥問題が意味を持たない見出しを指しても通る。
        # 見つけ方：今の原本の母平均を書き出して状態と heading_of を見る。写しに1つずつ誤りを入れて、それぞれの止めの言葉が出ること。
        # 既存との違い：test_skeleton は骨格の short・category。見出しは short を持たない別の状態
        import network
        c = course()
        d = network.export_network(c, {"site_base_url": ""})
        e = next(x for x in d["concepts"] if x["id"] == "stats2:TERM-pop-mean")
        self.assertEqual((e["status"], e["heading_of"]["concept"]), ("heading", "stats2:TERM-expect"))
        self.assertNotIn("short", e)
        self.assertFalse(network.schema_errors(v2(d)))
        self.assertEqual(network.heading_errors(c), [])
        for mutate, want in (
            (lambda c: c.terms["TERM-pop-mean"].update({"definition": "母集団の平均"}), "自分の定義を持たない（definition"),
            (lambda c: c.terms["TERM-pop-mean"]["heading_of"].update({"concept": "TERM-pop-var"}), "説明のある概念（見出しでない）"),
            (lambda c: c.terms["TERM-pop-mean"]["heading_of"].pop("correspondence"), "correspondence（対応）"),
            (lambda c: c.terms["TERM-pop-mean"].pop("category"), "category（分類）"),
        ):
            c2 = copy.deepcopy(course())
            mutate(c2)
            self.assertTrue(any(want in x for x in network.heading_errors(c2)), want)
        # 文脈ごとの構造（型 v2 の改訂7。#475）：同質性の検定の H₀・取り方・条件の行を書き出し、取り方・H₀ がない・条件の主張がないことを止める
        h = next(x for x in d["concepts"] if x["id"] == "stats2:TERM-homog-ctx")["heading_of"]
        self.assertEqual((h["concept"], h["context"]["conditions"][0]["claim"]), ("stats2:TERM-indep-test", "CLM-28c"))
        for mutate, want in (
            (lambda c: c.terms["TERM-homog-ctx"]["heading_of"]["context"].pop("sampling"), "取り方（sampling）"),
            (lambda c: c.terms["TERM-homog-ctx"]["heading_of"]["context"]["null_hypothesis"].pop("text"), "帰無仮説（null_hypothesis.text）"),
            (lambda c: c.terms["TERM-homog-ctx"]["heading_of"]["context"]["conditions"][0].pop("claim"), "何を保証する仮定か（claim）"),
            (lambda c: c.terms["TERM-homog-ctx"]["heading_of"]["context"]["conditions"][0].update({"claim": "CLM-99z"}), "claim CLM-99z が claims.yaml にない"),
        ):
            c2 = copy.deepcopy(course())
            mutate(c2)
            self.assertTrue(any(want in x for x in network.heading_errors(c2)), want)
        c3 = copy.deepcopy(course())
        q = next(q for u in c3.units.values() for q in u["problems"].values() if q.get("concepts"))
        q["concepts"] = list(q["concepts"]) + ["TERM-pop-mean"]
        self.assertTrue(any("文脈の見出し。共有する概念（TERM-expect）" in x for x in network.validate_network(c3)))

    def test_term_state_is_shared(self):
        # 確かめる対象：概念の状態（説明あり・見出し・骨格・まだ）を、進み具合・旧版の判定・Notion の用語のリンク・公開の JSON が同じ1つの判定（model.term_state）で読むこと（#483 の A）。
        # 想定する故障：どこか1か所が「定義があるか」で別に数え、文脈の見出しを「まだ」と扱う（#479：進み具合が 137/141、#482：旧版の判定が「まだ」に戻った）。
        # 見つけ方：見出し・説明あり・骨格・まだの4語を単元の用語に入れた写しで、4か所の答えを状態ごとに並べて比べる。
        # 既存との違い：test_heading は見出しの書き方の止め。ここは数え方が1つにそろっていること
        import network, progress, legacy, render_notion
        from model import term_state
        c = copy.deepcopy(course())
        picks = {"heading": "TERM-pop-mean", "filled": "TERM-expect", "skeleton": None, "stub": None}
        for tid, t in c.terms.items():
            st = term_state(t)
            if picks.get(st) is None and st in ("skeleton", "stub"):
                picks[st] = tid
        if picks["skeleton"] is None:   # 今の原本に骨格がなければ写しで作る
            c.terms["TERM-pop-var"] = {"id": "TERM-pop-var", "name": "骨格のテスト", "short": "s", "category": "推定"}
            picks["skeleton"] = "TERM-pop-var"
        if picks["stub"] is None:
            c.terms["TERM-stub-test"] = {"id": "TERM-stub-test", "name": "まだのテスト", "category": "推定"}
            picks["stub"] = "TERM-stub-test"
        uid = next(iter(c.units))
        c.units[uid]["terms"] = list(picks.values())
        written = {st: st in ("filled", "heading") for st in picks}
        row = progress.unit_row(c, uid, {})
        self.assertEqual(row["concepts"], (sum(written.values()), 4))
        r = render_notion.NotionRenderer(c, {"network_url": "https://example/"})
        for st, tid in picks.items():
            self.assertEqual("🕸" in r.term_ref(tid), written[st], st)
        self.assertEqual(legacy._require("terms_defined", {}), None)   # 今の原本：見出しは定義がなくても「定義のない用語」に数えない
        from model import term_written
        for st, tid in picks.items():
            self.assertEqual(term_written(c.terms[tid]), written[st], st)
        d = network.export_network(course(), {"site_base_url": ""})
        self.assertEqual(next(x for x in d["concepts"] if x["id"] == "stats2:TERM-pop-mean")["status"], "heading")

    def test_network_ties(self):
        # 確かめる対象：孤立の数え方（#343）が、⑤ の上のつながり（関係の端・通す定理・主張の前提と結論）と ⑥ の置き場（学ぶ順の足す）を分けて数えること。
        # 想定する故障：通す定理（theorem）や主張の点だけでつながる命題の概念（ベイズの定理・加法定理）を孤立に数え、要らない線を足させる。
        #   逆に、学ぶ順の足すだけの語を ⑤ でつながったと数え、build の知らせから消す。説明のある概念の止めと骨格の数えで数え方がずれる。
        # 見つけ方：今の原本で、ベイズの定理（通す定理）と加法定理（主張 ④-32）が ⑤ の側に、総和記号が ⑥ の側だけにあること。
        #   写しで通す定理・主張を1つずつ外し、どの道でもベイズの定理が数えられ、両方を外すと消えること。写しの主張の前提に出る語が ⑤ の側に入ること。
        # 既存との違い：test_skeleton は short・category の書き方と数の数え方。ここはつながりの数え方。
        # 検出の確かめ（2026-11-11）：network_ties で theorem を数えない・主張の前提と結論を数えない・主張を持つ概念を数えない、のそれぞれで落ちることを見た
        n = self.n
        c = course()
        five, six = n.network_ties(c)
        self.assertIn("TERM-bayes", five)
        self.assertIn("TERM-addition", five)
        self.assertIn("TERM-sigma", six - five)
        self.assertIn("TERM-sigma", n.learning_only_terms(c))
        self.assertNotIn("TERM-bayes", n.learning_only_terms(c))
        rels, ders = n.load_network()
        bare = copy.deepcopy(rels)
        for r in bare:
            r.pop("theorem", None)
        orig, orig_cl = n.load_network, n.load_claims
        n.load_network = lambda: (bare, ders)
        try:
            # 通す定理を外しても、ベイズの定理は自分の主張 ④-23（前提・結論がほかの概念）でつながる
            self.assertIn("TERM-bayes", n.network_ties(c)[0])
            # 主張も持たせないと、⑤ の側から消える（主張を持つ命題の概念の数え方）
            c2 = course()
            c2.terms["TERM-bayes"].pop("claims", None)
            self.assertNotIn("TERM-bayes", n.network_ties(c2)[0])
            n.load_network = orig
            # 通す定理だけでつながる形（主張なし）
            self.assertIn("TERM-bayes", n.network_ties(c2)[0])
            # 主張の前提に出る語は ⑤ の側（写しの主張で、総和記号を前提にする）
            n.load_claims = lambda: orig_cl() + [{"id": "CLM-99", "premises": {"subjects": ["TERM-sigma"]}, "conclusion": {"subjects": ["TERM-mean"]}}]
            self.assertIn("TERM-sigma", n.network_ties(c)[0])
        finally:
            n.load_network, n.load_claims = orig, orig_cl

    def test_condition_kinds(self):
        # 確かめる対象：成立条件の区分（#249 ①）と基準にする定義の式（③）の build の止め、公開の JSON への書き出し。
        # 想定する故障：移した分類で区分のない数学の行・関係の行を見逃す（区分の付け忘れが公開に出る）。
        #   仮定に claim、区分に outside、目安に target・出典がなくても通る。出典・用語の id の誤りを見逃す。
        #   移していない分類まで止める。区分が公開の JSON に出ない・用語の id に教材名が付かない・型に合わない。
        #   区分を書いた行が文字の一覧に戻らず、実験室の反例の照合や式のレビューの指紋が形の違いで壊れる。
        # 見つけ方：今の教材の二項分布と REL-binom-normal に、区分の正しい行と誤った行を書いて止めの文を見る。
        #   正しい形に直すと止めが0になり、書き出した概念・関係に conditions_detail が出て型に合い、conditions は文字のまま。
        # 既存との違い：test_relation_map_ready はまとまり・前提・軸・種類の親。ここは成立条件の区分。
        # 検出の確かめ（2026-11-08）：detail_errors の「区分のない数学の行」の止めと、目安の出典の止めを外すと、それぞれ落ちることを見た
        import conditions as cd
        n = self.n
        c = course()
        c.shared["relation_map_ready"] = ["確率分布"]
        binom = c.terms["TERM-binom"]
        binom["conditions"] = {"math": [
            {"text": "n は1以上の整数・0≦p≦1", "kind": "要件", "outside": "この定義の二項分布として扱えない"},
            {"text": "各回が独立", "kind": "仮定", "outside": "保証できない", "terms": ["TERM-indep", "TERM-nowhere"]},   # claim がない・用語の id の誤り
            "各回の成功確率 p が同じ",                                                                                 # 区分がない
        ], "data": ["客ごとに確かめる"]}
        binom["basis_formula"] = "F-nowhere"
        cd.normalize_term(binom)
        self.assertEqual(binom["conditions"]["math"][1], "各回が独立")   # 区分を書いた行も文字に戻る
        rels = copy.deepcopy(self.rels)
        bn = next(r for r in rels if r["id"] == "REL-binom-normal")
        bn["conditions"] = [{"text": "np≧5 かつ n(1−p)≧5", "kind": "目安", "outside": "精度を別に確かめる",
                             "target": "二項分布の正規近似", "source": {"source": "どこかの本"}}]
        cd.normalize_relation(bn)
        err = n.condition_errors(c, rels)
        for w in ["TERM-binom: 成立条件の式の3行目「各回の成功確率 p が同じ」：関係図に移した分類なので",
                  "TERM-binom: 成立条件の式の2行目「各回が独立」：仮定には、何を保証する仮定か（claim）",
                  "terms の TERM-nowhere が用語にない",
                  "TERM-binom: basis_formula の F-nowhere",
                  "REL-binom-normal: 成立条件の1行目「np≧5 かつ n(1−p)≧5」：出典 どこかの本 が shared.yaml の sources にない"]:
            self.assertTrue(any(w in e for e in err), w)
        self.assertFalse(any("データの1行目" in e for e in err))   # データで確かめる手掛かりは区分なしでよい
        self.assertFalse(any(e.startswith("TERM-mean") for e in err))   # 移していない分類は止めない
        # 直すと、二項分布と REL-binom-normal の止めが消え、書き出しに区分が出て型に合う
        binom["conditions"] = {"math": [
            {"text": "n は1以上の整数・0≦p≦1", "kind": "要件", "outside": "この定義の二項分布として扱えない"},
            {"text": "各回が独立", "kind": "仮定", "claim": "成功回数が B(n, p) に従う", "outside": "保証できない", "terms": ["TERM-indep"]},
        ], "data": ["客ごとに確かめる"]}
        binom["basis_formula"] = "F-binom-pmf"
        binom.pop(cd.DETAIL, None)
        cd.normalize_term(binom)
        bn["conditions"] = [{"text": "np≧5 かつ n(1−p)≧5", "kind": "目安", "outside": "精度を別に確かめる",
                             "target": "二項分布の正規近似", "source": {"source": "NIST統計ハンドブック", "locator": "7.2.4"}}]
        bn.pop(cd.DETAIL, None)
        cd.normalize_relation(bn)
        err = n.condition_errors(c, rels)
        self.assertFalse([e for e in err if e.startswith(("TERM-binom", "REL-binom-normal"))])
        orig = n.load_network
        n.load_network = lambda: (rels, self.ders)
        try:
            d = n.export_network(c, {"site_base_url": ""})
        finally:
            n.load_network = orig
        b = next(x for x in d["concepts"] if x["id"] == "stats2:TERM-binom")
        self.assertEqual(b["conditions"]["math"], ["n は1以上の整数・0≦p≦1", "各回が独立"])
        self.assertEqual([x.get("kind") for x in b["conditions_detail"]], ["要件", "仮定", None])
        self.assertEqual(b["conditions_detail"][1]["terms"], ["stats2:TERM-indep"])
        self.assertEqual(b["basis_formula"], "F-binom-pmf")
        r = next(x for x in d["relations"] if x["id"] == "stats2:REL-binom-normal")
        self.assertEqual(r["conditions_detail"][0]["source"]["title"], "NIST統計ハンドブック")
        self.assertFalse(n.schema_errors(v2(d)))

    def test_dependency_one_step(self):
        # 確かめる対象：定義の依存は直接の1段だけ（#249 ③）の build の止め：定義の依存の輪（A の定義に B、B の定義に A）。
        # 想定する故障：材料の輪を見逃す。今の教材まで止める。
        # 見つけ方：今の教材では0。材料を1本逆向きに足して輪を起こし、止めの文を見る。
        # 既存との違い：前提知識の重ねと学ぶ順の輪は M6（#266）で学ぶ順（build/learning.py）へ移し、tests/test_learning.py で見る。
        # 検出の確かめ（2026-11-08）：輪の止めを外すと落ちることを見た
        n = self.n
        self.assertEqual(n.dependency_errors(self.rels), [])
        rels = copy.deepcopy(self.rels)
        rels.append({"id": "REL-x-loop", "from": "TERM-dist", "to": "TERM-rv", "type": "定める", "description": "x", "version": 1})   # 確率変数 → 確率分布 の逆
        err = n.dependency_errors(rels)
        self.assertTrue(any(e.startswith("定義の依存の輪") and "TERM-rv" in e and "TERM-dist" in e for e in err), err)

    def test_relation_map_ready(self):
        # 確かめる対象：関係図の決まり（docs/relation-map.md・#233）の build の止め。
        # 想定する故障：移した分類（relation_map_ready）で、まとまりのない語・分け終えていない前提（mathematical）・
        #   軸のない比べる・親が2つの一種を見逃す（前提（mathematical）の止めは M7 で前提ごと外した。#267）。移していない分類まで止めて、今の教材の build を落とす。
        #   まとまりと分類の食い違い・宣言にないまとまりを見逃す。書き出しにまとまり・軸・移した分類が出ない。
        # 見つけ方：確率分布を移した印にして、4つの止めをそれぞれ1つずつ起こし、どれも出ることを見る。
        #   印のない教材（今のまま）では関係図の誤りが0。直した教材を書き出して型に合うことを見る。
        # 既存との違い：test_clean は印のない教材だけ。ここは印を付けたときの止めと書き出し。
        # 検出の確かめ（2026-11-06）：4つの止めのそれぞれを関数から外すと、このテストが落ちることを見た
        n = self.n
        c = course()
        self.assertEqual(n.relation_map_errors(c, self.rels), [])   # 今の教材（印があれば、書き終えた形）は止めない
        for t in c.terms.values():   # 今の教材のまとまりを外して、テストの中で書く
            t.pop("group", None)
        c.shared["relation_map_ready"] = []
        c.shared["concept_groups"] = []
        c.shared["group_relations"] = []   # まとまりの間の関係は test_group_relations で確かめる
        self.assertEqual(n.relation_map_errors(c, self.rels), [])   # 印のない教材は止めない
        c.shared["concept_groups"] = [{"id": "GRP-dist-base", "category": "確率分布", "name": "分布のしくみ"},
                                      {"id": "GRP-dist-count", "category": "確率分布", "name": "くり返して数える"}]
        c.shared["relation_map_ready"] = ["確率分布"]
        c.terms["TERM-rv"]["group"] = "GRP-dist-base"
        c.terms["TERM-binom"]["group"] = "GRP-dist-count"
        c.terms["TERM-comb"]["group"] = "GRP-dist-count"   # 分類が違う（数学の道具）
        rels = copy.deepcopy(self.rels)
        next(r for r in rels if r["id"] == "REL-binom-geom-contrast").pop("axis", None)   # 軸のない対比
        # 二項分布は確率分布の一種（REL-binom-dist。#289）を持つので、種類の親を1つ足すと2つになる
        rels.append({"id": "REL-x2", "from": "TERM-binom", "to": "TERM-rv", "type": "一種", "description": "x", "version": 1})
        err = n.relation_map_errors(c, rels)
        want = ["TERM-dist: 分類「確率分布」は関係図に移したので、group",          # まとまりのない語
                "REL-binom-geom-contrast: 関係図に移した分類の比べるには axis",             # 軸のない比べる
                "TERM-binom: 一種の親が 2 つある",                                       # 親が2つ
                "TERM-comb: group GRP-dist-count の分類（確率分布）"]                    # まとまりと分類の食い違い
        for w in want:
            self.assertTrue(any(w in e for e in err), w)
        self.assertFalse(any("TERM-mean" in e for e in err))   # 移していない分類の語は止めない
        # 直すと止めが消え、書き出しにまとまり・軸・移した分類が出て、型に合う
        for tid, t in c.terms.items():
            if t.get("category") == "確率分布":
                t["group"] = "GRP-dist-base"
        c.terms["TERM-binom"]["group"] = "GRP-dist-count"
        c.terms["TERM-comb"].pop("group")
        rels = [r for r in copy.deepcopy(self.rels)]
        for r in rels:
            if r["type"] == "比べる" and "確率分布" in (c.terms.get(r["from"], {}).get("category"), c.terms.get(r["to"], {}).get("category")):
                r["axis"] = r.get("axis") or "比べる軸"
        self.assertEqual(n.relation_map_errors(c, rels), [])
        orig = n.load_network
        n.load_network = lambda: (rels, self.ders)
        try:
            d = n.export_network(c, {"site_base_url": ""})
        finally:
            n.load_network = orig
        self.assertEqual(d["course"]["relation_map_ready"], ["確率分布"])
        self.assertEqual([x["id"] for x in d["course"]["groups"]], ["stats2:GRP-dist-base", "stats2:GRP-dist-count"])
        self.assertEqual(next(x for x in d["concepts"] if x["id"] == "stats2:TERM-binom")["group"], "stats2:GRP-dist-count")
        self.assertTrue(any(x.get("axis") for x in d["relations"]))
        self.assertFalse(n.schema_errors(v2(d)))

    def test_group_relations(self):
        # 確かめる対象：まとまりの間の関係（group_relations。関係図の全体の見え方の矢印。#240）の止めと書き出し。
        # 想定する故障：矢印が指す関係の両端が from・to のまとまりにない（向きが逆・別のまとまり）のに通す。教材にない関係・まとまりを
        #   指しても通す。同じ組に矢印が2本ある。言葉がない。書き出しに出ない・型に合わない。
        # 見つけ方：今の教材（確率分布の3本）は止めが0で、書き出しが型に合う。そこから1つずつ壊し、それぞれの止めが出ることを見る。
        # 既存との違い：test_relation_map_ready は概念と関係の段。ここはまとまりの間の段
        # 検出の確かめ（2026-11-07）：両端の確かめ（まとまりにあるか）を関数から外すと、このテストが落ちることを見た
        n = self.n
        c = course()
        self.assertEqual(n.relation_map_errors(c, self.rels), [])
        d = n.export_network(c, {"site_base_url": ""})
        self.assertEqual([(x["from"], x["to"]) for x in d["course"]["group_relations"]][0], ("stats2:GRP-dist-count", "stats2:GRP-dist-cont"))
        self.assertEqual(d["course"]["group_relations"][1]["relations"], ["stats2:REL-binom-poisson"])
        self.assertFalse(n.schema_errors(v2(d)))
        cases = [
            (lambda gr: gr[0].update(relations=["REL-binom-poisson"]), "REL-binom-poisson の両端"),     # 別のまとまりへの関係
            (lambda gr: gr[1].update({"from": "GRP-dist-wait", "to": "GRP-dist-count"}), "REL-binom-poisson の両端"),   # 向きが逆
            (lambda gr: gr[2].update(claims=["CLM-1"]), "裏付けの主張 CLM-1 の主語・述語の概念が"),   # 主張の矢印（#289）：主張の概念が両方のまとまりにない
            (lambda gr: gr[2].update(claims=["CLM-999"]), "裏付けの主張 CLM-999 が claims.yaml にない"),
            (lambda gr: gr[0].update(relations=["REL-nothing"]), "REL-nothing が relations.yaml にない"),
            (lambda gr: gr[0].update({"to": "GRP-nothing"}), "concept_groups のまとまりにする"),
            (lambda gr: gr.append(dict(gr[0])), "同じ組の矢印が2本"),
            (lambda gr: gr[0].update(label=""), "label（矢印の言葉）がない"),
        ]
        for broke, want in cases:
            c2 = course()
            c2.shared = copy.deepcopy(c2.shared)
            broke(c2.shared["group_relations"])
            err = n.relation_map_errors(c2, self.rels)
            self.assertTrue(any(want in e for e in err), (want, err))

    def test_material_cycles(self):
        # 確かめる対象：材料の輪の警告。想定する故障：輪を見逃す・輪でない枝分かれを輪と数える。
        # 見つけ方：A→B→C→A の輪と、輪でない合流（D→B）を入れ、輪が1つだけ出ることを見る
        n = self.n
        rels = [{"id": f"REL-m{i}", "from": a, "to": b, "type": "定める"} for i, (a, b) in
                enumerate([("TERM-a", "TERM-b"), ("TERM-b", "TERM-c"), ("TERM-c", "TERM-a"), ("TERM-d", "TERM-b")])]
        orig = n.load_network
        n.load_network = lambda: (rels, [])
        try:
            cyc = n.material_cycles()
        finally:
            n.load_network = orig
        self.assertEqual(len(cyc), 1)
        self.assertEqual(set(cyc[0]), {"TERM-a", "TERM-b", "TERM-c"})

    def test_lab_refs(self):
        c = course()
        c.terms["TERM-expect"]["labs"] = [{"id": "LAB-nothing"}, {"id": "LAB-expect", "preset": "s9-none"},
                                         {"id": "LAB-expect", "url": "https://x"}]
        err = self._validate(c)
        self.assertTrue(any("TERM-expect: labs の LAB-nothing がない" in e for e in err))
        self.assertTrue(any("場面の版 s9-none がない" in e for e in err))
        self.assertTrue(any("URL は build が作る" in e for e in err))

    def test_figure_refs(self):
        c = course()
        c.terms["TERM-expect"]["figures"] = ["FIG-nothing", {"id": "FIG-U13-concept"}]
        err = self._validate(c)
        self.assertTrue(any("TERM-expect: figures の FIG-nothing がない" in e for e in err))
        self.assertTrue(any("図の id だけ" in e for e in err))

    def test_figure_refs_export(self):
        from network import export_network
        c = course()
        d = export_network(c, {"site_base_url": "https://example.com/labs"})
        binom = next(x for x in d["concepts"] if x["id"] == "stats2:TERM-binom")
        self.assertRegex(binom["figures"][0]["url"], r"^https://example\.com/labs/fig/FIG-U14-concept\.svg(\?v=[0-9a-f]{10})?$")   # 印は図を作ったあとだけ
        self.assertIn("B(4, 0.25)", binom["figures"][0]["caption"])
        rel = next(x for x in d["relations"] if x["id"] == "stats2:REL-binom-poisson")
        self.assertEqual([lab["kind"] for lab in rel["labs"]], ["tour", "check"])   # ラボで解説／ラボで確かめる
        d = export_network(course(), {"site_base_url": ""})   # 公開先のない配布先では出さない
        self.assertFalse(any(x.get("figures") for x in d["concepts"]))

    def test_transform_needs_conditions(self):
        # 移るには mode（厳密・近似・極限）を必ず書く（relation-types.yaml の types_v2 の required）
        bad = copy.deepcopy(self.rels)
        self._row(bad, "REL-test-transform", "移る", gist="x")
        err = self._validate(rels=bad)
        self.assertTrue(any("REL-test-transform: 移る には mode を必ず書く" in e for e in err))

    def test_premise_kind_and_mode_place(self):
        # 確かめる対象：M7（#267）で原本に書けなくした v1 の種類と premise を止めること、mode を移るだけに置くこと。
        # 想定する故障：v1 の種類（前提・特殊化など）の行が通り、画面が描けない種類を公開する・前提知識を関係に書き戻す。
        # 検出の確かめ（2026-11-10）：種類の止めを「TYPES_V2 か v1 の種類」に戻すと落ちる
        bad = copy.deepcopy(self.rels)
        self._row(bad, "REL-test-premise", "前提", premise="learning")
        self._row(bad, "REL-test-special", "特殊化", **{"to": "TERM-fact"})
        q = next(x for x in bad if x["type"] == "比べる")
        q["mode"] = "exact"
        err = self._validate(rels=bad)
        self.assertTrue(any("REL-test-premise: type「前提」は製本 ⑤ の種類" in e for e in err))
        self.assertTrue(any("REL-test-special: type「特殊化」は製本 ⑤ の種類" in e for e in err))
        self.assertTrue(any("REL-test-premise: premise は書かない" in e for e in err))
        self.assertTrue(any("mode は移るだけ" in e for e in err))

    def test_conditions_split_and_sources(self):
        c = course()
        c.terms["TERM-binom"]["conditions"] = ["回数が決まっている"]
        c.terms["TERM-std"]["sources"] = [{"source": "どこにもない本"}]
        err = self._validate(c=c)
        self.assertTrue(any("TERM-binom: conditions は math" in e for e in err))
        self.assertTrue(any("TERM-std: 出典" in e for e in err))

    # 確かめる対象：conditions.math が空の概念（要件の行がない。#532 の A）を、その概念について言える主張（結論の述語）に
    #   条件の行があるときだけ通すこと。
    # 想定する故障：仮定の行を消しただけ・主張を retired にしただけで、概念のページから条件が消えたまま公開される。
    #   逆に、移した概念（標準正規分布。主張 ④-2 の条件）を止めてしまう。
    # 見つけ方：教材の標準正規分布は通り、主張のない標準化の math を空にすると止まり、標準正規分布を結論にする主張を全部
    #   retired にすると標準正規分布が止まる。この止めは「主張の側に条件がある」ことだけを見て、移した行がどの主張に移ったかは見ない
    #   （それはレビューで見る）。
    # 既存との違い：上の test_conditions_split_and_sources は math・data に分けていない形だけを見る。
    # 検出の確かめ（2026-11-20）：network.py の「結論の述語にする主張」の止めを外すと、2つ目と3つ目の確かめで落ちることを見た
    # 確かめる対象：主張の条件の行の札（terms）に、主張の端（前提・結論の概念）を重ねると止まること。
    # 想定する故障：画面で同じ概念の札が主張の中に2つ並ぶ（2026-11-20 の iPhone の確認で ④-2 に「正規分布」が2つ出た。画面の原則 8）。
    # 見つけ方：教材の原本は通り、④-2 の行に結論の述語（標準正規分布）を足すと、その主張と概念の名前で止まる。
    # 既存との違い：画面のテスト（claims.spec.ts）は二項分布の主張だけを見る。ここは全部の主張を原本で見る。
    # 検出の確かめ（2026-11-20）：network.py の止めを外すと、2つ目の確かめで落ちることを見た
    def test_claim_row_terms_not_ends(self):
        need = "は主張の前提・結論にもある"
        self.assertFalse(any(need in e for e in self.n.v2_source_errors(course())))
        orig = self.n.load_claims

        def dup():
            out = orig()
            for x in out:
                if x["id"] == "CLM-2":
                    x["conditions"][0]["terms"] = ["TERM-std-normal"]
            return out

        self.n.load_claims = dup
        try:
            self.assertTrue(any(e.startswith("claims.yaml：CLM-2 の条件の行") and "TERM-std-normal" in e and need in e for e in self.n.v2_source_errors(course())))
        finally:
            self.n.load_claims = orig

    def test_empty_math_needs_claim_with_conditions(self):
        c = course()
        self.assertEqual(c.terms["TERM-std-normal"]["conditions"]["math"], [])
        need = "conditions.math が空なら"
        self.assertFalse(any(need in e for e in self._validate(c=c)))
        c.terms["TERM-std"]["conditions"]["math"] = []
        orig = self.n.load_claims
        # 標準化を結論の述語にする条件つきの主張（④-67。2026-12-04）があると通るので、それを retired にして、主張のない場合を作る
        st = lambda x: "TERM-std" in ((x.get("conclusion") or {}).get("predicates") or [])  # noqa: E731
        self.n.load_claims = lambda: [dict(x, retired=True) if st(x) else x for x in orig()]
        try:
            self.assertTrue(any(e.startswith(f"TERM-std: {need}") for e in self._validate(c=c)))
        finally:
            self.n.load_claims = orig
        # ④-67 があれば、標準化の math を空にしても通る（結論の述語にする主張の道）
        self.assertFalse(any(e.startswith(f"TERM-std: {need}") for e in self._validate(c=c)))
        # 標準正規分布を結論の述語にする主張は ④-2 のほかにも（極限の主張など）あるので、全部を retired にする
        sn = lambda x: "TERM-std-normal" in ((x.get("conclusion") or {}).get("predicates") or [])  # noqa: E731
        self.n.load_claims = lambda: [dict(x, retired=True) if sn(x) else x for x in orig()]
        try:
            self.assertTrue(any(e.startswith(f"TERM-std-normal: {need}") for e in self._validate(c=course())))
        finally:
            self.n.load_claims = orig

    # 確かめる対象：主張そのものが概念の語（大数の法則など。forms: proposition）は、概念の claims: にある自分の主張に条件があれば、
    #   conditions.math を空にできること（渡辺さん 2026-11-26 の決定 A2）。
    # 想定する故障：止めを広げすぎて、claims: に何か書いてあれば通る（自分を表さない語・条件のない主張でも通る）。広げ忘れて大数の法則を止める。
    # 見つけ方：大数の法則の math を空にすると通り、forms から proposition を外すと止まり、自分の主張の条件を空にすると止まる。
    # 既存との違い：上の test_empty_math_needs_claim_with_conditions は「結論の述語にする主張」の道だけを見る。
    # 検出の確かめ（2026-11-26）：network.py の claims: の道を外すと1つ目で、proposition の条件を外すと2つ目で落ちることを見た
    def test_empty_math_proposition_term_uses_own_claim(self):
        need = "conditions.math が空なら"
        c = course()
        c.terms["TERM-lln"]["conditions"]["math"] = []
        self.assertFalse(any(e.startswith(f"TERM-lln: {need}") for e in self._validate(c=c)))
        c2 = course()
        c2.terms["TERM-lln"]["conditions"]["math"] = []
        c2.terms["TERM-lln"]["forms"] = ["function"]
        self.assertTrue(any(e.startswith(f"TERM-lln: {need}") for e in self._validate(c=c2)))
        orig = self.n.load_claims
        self.n.load_claims = lambda: [dict(x, conditions=[]) if x["id"] == "CLM-20b" else x for x in orig()]
        try:
            self.assertTrue(any(e.startswith(f"TERM-lln: {need}") for e in self._validate(c=c)))
        finally:
            self.n.load_claims = orig

    def test_other_course_allowed_own_prefix_not(self):
        rels = copy.deepcopy(self.rels)
        rels[0]["from"] = "math:CON-ratio"
        rels[1]["from"] = "stats2:TERM-expect"
        err = self._validate(rels=rels)
        self.assertFalse(any("math:CON-ratio" in e for e in err))
        self.assertTrue(any("教材名を付けずに" in e for e in err))

    def test_isolated_concept_and_missing_fields(self):
        c = course()
        c.terms["TERM-zz-test"] = {"id": "TERM-zz-test", "name": "試し", "en": "test", "definition": "どの関係にもつながっていない語"}
        err = self._validate(c=c)
        self.assertTrue(any("TERM-zz-test: 説明のある概念なのに" in e for e in err))
        self.assertTrue(any("TERM-zz-test: 概念の説明に" in e for e in err))

    def test_numbers_need_checks(self):
        c = course()
        c.terms["TERM-binom"].pop("checks")
        self.assertTrue(any("TERM-binom: 説明に数がある" in e for e in self._validate(c=c)))

    def test_export_matches_schema_and_is_namespaced(self):
        data = self.n.export_network(course(), TARGET)
        self.assertEqual(self.n.schema_errors(v2(data)), [])
        self.assertTrue(all(x["id"].startswith("stats2:") for x in data["concepts"]))
        bad = copy.deepcopy(data)
        bad["relations"][0]["type"] = "似ている"
        bad["relations"].append({**data["relations"][0], "id": "stats2:REL-y", "type": "変換"})   # mode がない
        bad["concepts"][0].pop("definition", None)
        bad["concepts"][0]["status"] = "filled"
        self.assertGreaterEqual(len(self.n.schema_errors(v2(bad))), 3)

    def test_basis_candidates_and_excludes(self):
        # 確かめる対象：基準の定義の式に出る記号の概念（定めるの候補。#86）を、材料・種類の親・basis_excludes で扱ったかの数え方と、basis_excludes の書き方の止め。
        # 想定する故障：記号の表にあるだけで木に出ない記号まで候補にする・種類の親や除外を候補に残す（警告が消えない）・
        #   ⑤ の一覧にない理由や、候補でない概念・材料と重なる概念の除外を通す（判断がどこにあるか分からなくなる）。
        # 見つけ方：教材の原本の写しで、二項分布の候補（組合せ・確率分布）を見て、除外・種類で候補が消え、書き方の誤り4通りがそれぞれ止まる。
        # 既存との違い：test_v2_checks は書き出した v2 で、移した分類の止めを見る。ここは原本の書き方と、全部の分類の警告の数え方。
        # 検出の確かめ：除外を候補から引く所を外すと「除外で消える」が、種類の親を外す所を外すと「種類で消える」が落ちる
        c = course()
        rels = [r for r in self.n.load_network()[0] if r["id"] != "REL-binom-dist"]   # 一種（#289）を外した写しで、候補が残る形から始める
        self.assertEqual(self.n.basis_candidates(c.terms["TERM-binom"], "TERM-binom"), {"TERM-comb", "TERM-dist"})
        gaps = lambda cc, rr=rels: {a for a, b in self.n.basis_gaps(cc, rr) if b == "TERM-binom"}  # noqa: E731
        self.assertEqual(gaps(c), {"TERM-dist"})   # 組合せは材料で扱っている
        c.terms["TERM-binom"]["basis_excludes"] = [{"concept": "TERM-dist", "kind": "使われる場", "text": "確率関数の値の割り当て方は使われる場"}]
        self.assertEqual(gaps(c), set())
        self.assertEqual(self.n.basis_exclude_errors(c, rels), [])
        c2 = course()
        self.assertEqual(gaps(c2, rels + [{"id": "REL-x", "type": "一種", "from": "TERM-binom", "to": "TERM-dist"}]), set())
        # ⑤ の構成：直接の材料をさかのぼって着く概念は扱ったと数える（止めの側 v2_checks と同じ。#312）。
        # 標準化の基準の定義に出る期待値は、標準偏差 → 分散 → 期待値 とたどって着くので警告に出さない。
        # 検出の確かめ：さかのぼる所（reach）を外し、直接の組だけで数えると、この行が落ちる
        self.assertNotIn(("TERM-expect", "TERM-std"), self.n.basis_gaps(course(), self.n.load_network()[0]))
        bad = [
            ({"concept": "TERM-dist", "kind": "一種の親", "text": "x"}, "kind は ⑤"),
            ({"concept": "TERM-dist", "kind": "使われる場"}, "理由の1文"),
            ({"concept": "TERM-normal", "kind": "使われる場", "text": "x"}, "木に出る記号の概念でない"),
            ({"concept": "TERM-comb", "kind": "使われる場", "text": "x"}, "材料と basis_excludes の両方"),
        ]
        for row, msg in bad:
            with self.subTest(msg):
                cc = course()
                cc.terms["TERM-binom"]["basis_excludes"] = [row]
                self.assertTrue(any(msg in e for e in self.n.basis_exclude_errors(cc, rels)), msg)

    def test_v2_carries_basis_excludes(self):
        # 確かめる対象：原本の basis_excludes を、書き出しの概念の basis.excludes（型 v2 の改訂2）に置くこと。
        # 想定する故障：除外を書き出さない（公開データで判断が追えない）。
        # 見つけ方：二項分布に除外を書いた原本で、型に合い、二項分布の basis に formula と excludes がある。
        # 検出の確かめ：export_network で excludes を置かないと basis の比べで落ちる
        c = course()
        c.terms["TERM-binom"]["basis_excludes"] = [{"concept": "TERM-dist", "kind": "使われる場", "text": "確率関数の値の割り当て方は使われる場"}]
        v2 = self.n.export_network(c, TARGET)
        self.assertEqual(self.n.schema_errors(v2), [])
        b = next(x for x in v2["concepts"] if x["id"] == "stats2:TERM-binom")["basis"]
        self.assertEqual(b["formula"], c.terms["TERM-binom"]["basis_formula"])
        self.assertEqual(b["excludes"][0]["concept"], "stats2:TERM-dist")

    def test_v2_rows_in_source(self):
        # 確かめる対象：terms.yaml の姿・主張と claims.yaml の主張を、build が読み、検査し、型 v2 で書き出すこと（#287）。
        # 想定する故障：v2 の項目や主張を書き出さない・主張の id に教材名を付けない（画面が未接続にする）・姿のない概念を通す。
        # 見つけ方：教材の原本の写しで、順列に主張を1つ足し、原本の検査が通り、書き出しが型 v2 に合い、v2 の止めが通ること。
        #   姿を消すと v2 の止めが、知らない姿・主張を書くと原本の止めが止まること。
        # 既存との違い：test_v2_checks は手で書いた書き出しの形だけを見る。
        # 検出の確かめ：主張に教材名を付けないと型の claimId で落ちる（M7 の前に確かめた形のまま）
        from v2_checks import v2_errors
        c = course()
        c.terms["TERM-perm"]["claims"] = ["CLM-98"]
        claims = self.n.load_claims() + [{"id": "CLM-98", "label": "④-98", "kind": "等しい", "version": 1,
                                          "statement": {"text": "テストの主張"}, "premises": {"subjects": ["TERM-perm"]}}]
        orig = self.n.load_claims
        self.n.load_claims = lambda: claims
        try:
            self.assertEqual(self.n.validate_network(c), [])
            v2 = self.n.export_network(c, TARGET)
            self.assertEqual(self.n.schema_errors(v2), [])
            self.assertEqual(v2_errors(v2), [])
            self.assertIn("stats2:CLM-98", [x["id"] for x in v2["claims"]])
            c.terms["TERM-perm"].pop("forms")
            self.assertTrue(any("姿（forms）がない" in x for x in v2_errors(self.n.export_network(c, TARGET))))
            c.terms["TERM-perm"]["forms"] = ["箱"]
            c.terms["TERM-perm"]["claims"] = ["CLM-99"]
            errs = self.n.v2_source_errors(c)
            self.assertTrue(any("箱" in x for x in errs) and any("CLM-99" in x for x in errs))
        finally:
            self.n.load_claims = orig

    def test_concept_checks_pass(self):
        from model import run_check
        for tid, e in self.n.network_checks(course()):
            self.assertTrue(run_check(e), f"{tid}: {e}")


class TestSameMean(unittest.TestCase):
    # 確かめる対象：期待値が同じ別の表（テーマの same_mean。期待値の実験室 D-01。#119）の build の止め。
    # 想定する故障：期待値が少しずれた表（予測「同じ」が理論と合わない）・重み 0 の値（画面の棒の目盛りがずれる）・分散の差が小さすぎる表（実験で差が見えない）を公開する。
    # 見つけ方：原本の3テーマは通り、1つずつ崩した表がそれぞれの理由で止まること。期待値は分数でちょうど比べる（38 と 38.000001 を分ける）。
    # 既存との違い：table_errors の既存の止め（値の並び・重みの数）は same_mean を見ない。ここは same_mean だけ。
    # 検出の確かめ（2026-11-12）：same_mean_errors の期待値の比べを外す・重みの正の止めを外す・比の下限を 1 にすると、それぞれの assert で落ちることを見た
    def test_same_mean_errors(self):
        from network import load_experiments, same_mean_errors
        x = next(e for e in load_experiments() if e["id"] == "EXP-expect-table")
        self.assertEqual(same_mean_errors("X", x), [])
        self.assertTrue(all(t.get("same_mean") for t in x["themes"]))

        def bad(theme_id, weights):
            y = copy.deepcopy(x)
            next(t for t in y["themes"] if t["id"] == theme_id)["same_mean"]["weights"] = weights
            return " ".join(same_mean_errors("X", y))
        self.assertIn("期待値", bad("lottery", [71, 27, 1]))          # 期待値 37 円（ずれ）
        self.assertIn("0 より大きい", bad("basket", [10, 70, 20, 0, 0]))   # 期待値は同じだが重み 0
        self.assertIn("分散の比", bad("dice", [2, 1, 1, 1, 1, 2]))     # 期待値は同じ 3.5、分散の比は約1.29


class TestRare(unittest.TestCase):
    # 確かめる対象：1本だけ大きな値に替えた表（テーマの rare。期待値の実験室 A-03。#119）の build の止め。
    # 想定する故障：替える前の値の重みが 1（替えると元の値が表から消え、画面の棒の目盛りがずれる）・替えた値が表のいちばん大きい値より小さい
    #   （中央値が動かない、と言えなくなる）・替えた表の期待値の倍率が予測の境目のすぐそば（照らしが読み違えやすい）のまま公開する。
    # 見つけ方：原本の2テーマは通り、1つずつ崩した rare がそれぞれの理由で止まること。倍率は分数で比べる。
    # 既存との違い：same_mean_errors は期待値が同じ別の表。ここは1本を替えた表。
    # 検出の確かめ（2026-11-14）：重み 2 以上の止め・to の止め・境目の近さの止めを1つずつ外すと、それぞれの assert で落ちることを見た
    def test_rare_errors(self):
        from network import load_experiments, rare_errors
        x = next(e for e in load_experiments() if e["id"] == "EXP-expect-table")
        self.assertEqual(rare_errors("X", x), [])
        self.assertEqual(sorted(t["id"] for t in x["themes"] if t.get("rare")), ["basket", "lottery"])

        def bad(theme_id, start=None, **kw):
            y = copy.deepcopy(x)
            t = next(t for t in y["themes"] if t["id"] == theme_id)
            t["rare"].update(kw)
            if start:
                t["start"] = start
            return " ".join(rare_errors("X", y))
        self.assertIn("2 以上", bad("lottery", start=[80, 19, 1], **{"from": 2}))   # 1000 円が 1 本だけ：替えると表から消える
        self.assertIn("大きい", bad("lottery", to=500))
        # くじ：元 38 円、100 円の1本を y 円にすると (3800−100＋y)÷100。y＝2400 なら 61 円で 1.605 倍（境目 1.6 倍のすぐそば）
        self.assertIn("境目", bad("lottery", to=2400))


class TestLinear(unittest.TestCase):
    # 確かめる対象：全部の値を a 倍して b 足す変換（テーマの linear。期待値の実験室 C-01。#119）の build の止め。
    # 想定する故障：a＝0（変換にならない）・予測の選び肢に同じ数（b＝0 なら a×m＋b と a×m が同じ）・
    #   全部のテーマで正しい答えの位置が同じ（a＞1 ならいつも真ん中で、位置で当たる）のまま公開する。
    # 見つけ方：原本の3テーマは通り（位置は 1・3・2 番目）、1つずつ崩した linear がそれぞれの理由で止まること。数は分数で比べる。
    # 既存との違い：rare_errors は1つを替えた表。ここは全部の値の変換。
    # 検出の確かめ（2026-11-15）：a の止め・同じ数の止め・位置の止めを1つずつ外すと、それぞれの assert で落ちることを見た
    def test_linear_errors(self):
        from network import load_experiments, linear_errors
        x = next(e for e in load_experiments() if e["id"] == "EXP-expect-table")
        self.assertEqual(linear_errors("X", x), [])

        def bad(**by_theme):
            y = copy.deepcopy(x)
            for t in y["themes"]:
                if t["id"] in by_theme:
                    t["linear"].update(by_theme[t["id"]])
            return " ".join(linear_errors("X", y))
        self.assertIn("0 でない", bad(dice={"a": 0}))
        self.assertIn("同じ数", bad(dice={"b": 0}))
        # 3テーマとも a＞1・b＞0 にすると、正しい答えはどれも真ん中
        self.assertIn("位置", bad(dice={"a": 2, "b": 1}, lottery={"a": 2, "b": 50}))


class TestPrice(unittest.TestCase):
    # 確かめる対象：1回あたりの値段（テーマの price。期待値の実験室 E-01。#119）の build の止め。
    # 想定する故障：期待値と値段が同じ（答えが「損得なし」になる）・全部のテーマで得か損かが同じ（テーマを替えても答えが読める）・呼び名がない。
    # 見つけ方：原本の2テーマ（くじ +8・さいころ −0.5）は通り、1つずつ崩した price がそれぞれの理由で止まること。数は分数で比べる。
    # 既存との違い：linear_errors は値の変換。ここは値段。
    # 検出の確かめ（2026-11-15）：同じの止め・向きの止め・呼び名の止めを1つずつ外すと、それぞれの assert で落ちることを見た
    def test_price_errors(self):
        from network import load_experiments, price_errors
        x = next(e for e in load_experiments() if e["id"] == "EXP-expect-table")
        self.assertEqual(price_errors("X", x), [])

        def bad(**by_theme):
            y = copy.deepcopy(x)
            for t in y["themes"]:
                if t["id"] in by_theme:
                    t["price"].update(by_theme[t["id"]])
            return " ".join(price_errors("X", y))
        self.assertIn("同じ（ちょうど", bad(lottery={"c": 38}))
        self.assertIn("全部のテーマで同じ", bad(dice={"c": 3}))   # さいころも 3.5−3＝+0.5 で得になる
        self.assertIn("word", bad(dice={"word": ""}))


class TestCutoffs(unittest.TestCase):
    # 確かめる対象：打ち切り（反例の cutoffs。期待値の実験室 B-01。#119）の build の止め。
    # 想定する故障：倍々のくじでない表に打ち切りを書く（画面の切り直しの重みが表と合わず、期待値が K＋1 にならない）・
    #   打ち切りの数や順が画面の前提（3つ・小さい順・表の行数まで）と違う。
    # 見つけ方：原本は通り、重みを1つ崩した表・打ち切り2つ・行数を超える打ち切りがそれぞれ止まること。
    # 既存との違い：linear・price はテーマ。これは反例の表。
    # 検出の確かめ（2026-11-15）：形の止めと数・順の止めを1つずつ外すと、それぞれの assert で落ちることを見た
    def test_cutoff_errors(self):
        from network import load_experiments, cutoff_errors
        x = next(e for e in load_experiments() if e["id"] == "EXP-expect-table")
        self.assertEqual(cutoff_errors("X", x), [])

        def bad(**kw):
            y = copy.deepcopy(x)
            c = next(c for c in y["counterexamples"] if c["id"] == "doubling")
            c.update(kw)
            return " ".join(cutoff_errors("X", y))
        dbl = next(c for c in x["counterexamples"] if c["id"] == "doubling")
        self.assertIn("形", bad(weights=dbl["weights"][:-1] + [1]))
        self.assertIn("ちょうど3つ", bad(cutoffs=[10, 20]))
        self.assertIn("ちょうど3つ", bad(cutoffs=[10, 20, 41]))


class TestProgress(unittest.TestCase):
    def test_counts_from_source(self):
        from progress import notion_page, unit_row
        c = course()
        r = unit_row(c, "U14", TARGET)
        terms = c.units["U14"]["terms"]   # 原本の用語のうち、説明のある語の数と合う（#105 でベルヌーイ分布を足したので全部ではない）
        self.assertEqual(list(r["concepts"][:2]), [sum(1 for t in terms if c.terms[t].get("definition")), len(terms)])
        c.terms["TERM-binom"].pop("definition")
        self.assertLess(unit_row(c, "U14", TARGET)["concepts"][0], r["concepts"][1])
        md = notion_page(course(), TARGET)
        self.assertNotIn("| ", md)   # スマホ前提：表を使わない
        self.assertIn("U32：", md)

    def test_verified_follows_reviews_and_claims(self):
        """確かめる対象：進み具合の「検証」（案 A。#58）が、問題が指す式のレビューの版と主張の確かめから決まること。
        想定する故障：①レビューの記録が古くなった（式が変わった）単元を検証済みと数える ②未照合の主張を指す単元を検証済みと数える
          ③retired の問題が指す概念で未にする。
        見つけ方：今の原本で検証済みの単元を1つ取り、その問題に未照合の主張と、レビューのあとに記号を変えた式の概念を足すと未になり、理由に名前が出る。
        retired の問題に足しても検証済みのまま。既存との違い：上のテストは実装済みの数だけを見る。
        検出の確かめ（2026-11-19）：未照合を見ない・retired を除かない、の2つの誤りで落ちることを見た"""
        from progress import verify_rows
        c = course()
        ok = [u for u, g in verify_rows(c).items() if not g]
        self.assertTrue(ok)
        u = ok[0]
        probs = c.units[u]["problems"]
        q = next(iter(probs))
        # 未照合の主張を作る（原本の未照合は #527 で0になったので、読み込みを書き換える。今の原本の状態によらない）
        import progress
        unmatched = "CLM-36"
        orig_load = progress.load_yaml

        def load_unmatched(path):
            d = orig_load(path)
            if str(path).endswith("claims.yaml"):
                for x in d["claims"]:
                    if x["id"] == unmatched:
                        x["verification"] = dict(x.get("verification") or {}, external="未照合")
            return d

        progress.load_yaml = load_unmatched
        self.addCleanup(setattr, progress, "load_yaml", orig_load)
        retired = dict(probs[q], retired=True, concepts=[unmatched])
        probs["Q-TEST-R"] = retired
        self.assertEqual(verify_rows(c)[u], [])
        # 式のレビューのあとに式が変わった形を作る（記号の意味を変えると版がずれる。今の原本のレビューの有無によらない）
        f0 = c.terms["TERM-normal"]["formulas"][0]
        f0["symbols"] = [dict(x, meaning=str(x.get("meaning", "")) + "（変えた）") for x in f0.get("symbols") or []]
        probs[q] = dict(probs[q], concepts=list(probs[q].get("concepts") or []) + [unmatched, "TERM-normal"])
        gaps = verify_rows(c)[u]
        self.assertTrue(any(unmatched in g for g in gaps), gaps)
        self.assertTrue(any(g.startswith("F-normal-pdf") for g in gaps), gaps)


class TestVersions(unittest.TestCase):
    def test_rollout_counts(self):
        # 確かめる対象：進み具合の「横展開」（完了計画の段6）が、作業台の要る分布と、まだの語を数え違えない。
        # 想定する故障：作業台の要る語の選び方を誤って、まだの分布が数から落ちる（数が全部そろったように見えて、取りこぼしを知らせない）。
        # 見つけ方：作業台のある分布から1つ外すと、要る語の数は変わらず、ある語が1つ減り、その名前が「まだ」に出る。
        # 検出の確かめ（2026-11-26）：要る語を「作業台を持つ語」から選ぶ形にすると、要る語の数も一緒に減って落ちることを見た
        from progress import rollout_lines
        c = course()
        line = lambda: next(x for x in rollout_lines(c) if x.startswith("- 式の作業台"))
        before = line()
        c.terms["TERM-poisson"].pop("workspace")
        after = line()
        import re
        n0, d0 = map(int, re.search(r"要る分布 (\d+)/(\d+)", before).groups())
        n1, d1 = map(int, re.search(r"要る分布 (\d+)/(\d+)", after).groups())
        self.assertEqual((n1, d1), (n0 - 1, d0))
        self.assertIn(c.terms["TERM-poisson"]["name"], after.split("まだ：")[1])

    def test_version_required(self):
        import network
        c = course()
        c.terms["TERM-binom"].pop("version")
        self.assertTrue(any("TERM-binom: 説明のある概念には version" in e for e in network.validate_network(c)))


class TestSiteStamp(unittest.TestCase):
    # 確かめる対象：公開の止め（build/site_stamp.py の stamp_errors。deploy_site.sh が呼ぶ。#330）。
    # 想定する故障：作業中のブランチで build した out/site を公開する（2026-11-10 に起きた）・main と違う HEAD から公開する・
    #   書きかけの変更がある作業フォルダで build したものを公開する・build し直さずに古い out/site を公開する。
    # 見つけ方：正しい組（印も HEAD も main と同じで、どちらもきれい）は止めず、1つずつずらした組はどれも止める。
    # 既存との違い：今までの公開の検査（式のレビュー・画面の種類）は、out/site がどのコミットから作られたかを見ていなかった。
    # 検出の確かめ：stamp_errors の印のコミットと HEAD の照らし合わせを外すと、「古い out/site」の組が止まらずに落ちる
    def test_stops_unless_built_from_main(self):
        from site_stamp import stamp_errors
        good = {"commit": "a" * 40, "clean": True}
        self.assertEqual(stamp_errors(good, "a" * 40, "a" * 40, True), [])
        cases = {
            "ブランチの HEAD": (good, "a" * 40, "b" * 40, True),
            "書きかけの作業フォルダ": (good, "a" * 40, "a" * 40, False),
            "印がない": (None, "a" * 40, "a" * 40, True),
            "古い out/site": ({"commit": "c" * 40, "clean": True}, "a" * 40, "a" * 40, True),
            "書きかけで build した": ({"commit": "a" * 40, "clean": False}, "a" * 40, "a" * 40, True),
        }
        for name, args in cases.items():
            with self.subTest(name):
                self.assertTrue(stamp_errors(*args), name)


class TestQidInText(unittest.TestCase):
    """確かめる対象：学ぶ人が読む実験室の文に、作る側の問いの番号（「（D-01）」）が残らない（qid_in_text。#507）。
    想定する故障：ほかの問いを番号で指した文がそのまま画面に出る（渡辺さんの iPhone の画面 2026-11-18：A-01 の考察の「（D-01）」）。
    見つけ方：番号を含む文と含まない値（id・binom-D-01 のような問いの id）を渡して、文だけを止めることを見る。
    既存との違い：experiment_errors のほかの止めは型と数を見て、文の中身は見ない。
    検出の確かめ（2026-11-18）：原本に「（D-01）」を戻すと build が止まることを見た"""

    def test_stops_only_parenthesized_number_in_text(self):
        import network
        got = network.qid_in_text({"id": "binom-D-01", "open": "D-01", "reason": {"steps": ["平均は「題」（D-01）で確かめる", "ふつうの文"]}})
        self.assertEqual(len(got), 1)
        self.assertIn("reason.steps[0]", got[0])


class UnitPageExport(unittest.TestCase):
    """単元のページ（型の改訂9。#596）：書き出しが単元の原本の入口の問い・ゴール・段のゴールを落とさず、記法の印を残さない。
    想定する故障：入口の問いの箱の書き方が変わって正規表現が拾えず、黙って空になる・** や {{…}} が画面に出る・段の並びが崩れる。
    見つけ方：全部の単元で入口の問いとゴールがあり（原本はどの単元も書いている）、印が残らず、段は stages.yaml の順。
    U14 の入口の問いは原本の S1.md の文と照らす（期待値は原本のファイルから直接読む。書き出しの関数を通さない）。
    既存との違い：型の検査（check_all）は項目の形だけを見る。中身が空でも通る
    検出の確かめ（2026-11-24）：_entry の正規表現の「task」を「ask」にすると、1つ目の確かめで落ちることを見た"""

    def test_entry_goal_stages(self):
        from network import _entry, _plain
        c = COURSE
        order = [s["id"] for s in c.stages]
        for uid, u in c.units.items():
            self.assertTrue(_entry(uid), f"{uid} の入口の問いが空")
            self.assertTrue(_plain(u.get("goal", "")), f"{uid} のゴールが空")
            for t in (_entry(uid), _plain(u.get("goal", ""))):
                self.assertNotRegex(t, r"\*\*|\{\{|\n", f"{uid} に記法の印が残る")
            ids = [k for k in order if (u.get("stage_goals") or {}).get(k)]
            self.assertEqual(ids, sorted(ids, key=order.index))
        src = (Path(__file__).resolve().parent.parent / "content" / "units" / "U14" / "S1.md").read_text(encoding="utf-8")
        self.assertIn(_entry("U14")[:20], src)
        self.assertIn("1人も使わなかった", _entry("U14"))


class TestExpNumbers(unittest.TestCase):
    """実験室の原本の文に手で書いた数（#714）。
    確かめる対象：画面に出ない欄に計算の結果を書き足したら止まり、条件のデータにある数は数えないこと。
    想定する故障：理論から出る数を原本に書き写し、条件を変えたとき原本だけ古くなる。上限を下げ忘れる。
    既存との違い：checks は書いた式の正しさを見る。ここは検算のない数が文に増えないかを見る。"""

    def setUp(self):
        from exp_numbers import errors, text_numbers
        from network import load_experiments
        self.errors, self.text_numbers, self.exps = errors, text_numbers, load_experiments()

    def test_now_within_limits(self):
        self.assertEqual(self.errors(self.exps), [])

    def test_added_result_stops(self):
        exps = copy.deepcopy(self.exps)
        item = exps[0]["catalog"][0]["items"][0]
        item["finds"] = (item.get("finds") or "") + "（この場面では約 47.3%）"
        errs = self.errors(exps)
        self.assertTrue(any(exps[0]["id"] + ":hidden" in e and "47.3%" in e for e in errs), errs)

    def test_condition_in_data_not_counted(self):
        x = {"id": "EXP-t", "themes": [{"p": 0.3}], "catalog": [{"items": [{"finds": "成功確率 30%・p＝0.3 のとき"}]}]}
        self.assertEqual(self.text_numbers(x), {"hidden": [], "shown": []})

    def test_decrease_asks_to_lower(self):
        exps = copy.deepcopy(self.exps)
        x = next(e for e in exps if e["id"] == "EXP-test")
        for g in x["catalog"]:
            for it in g["items"]:
                it.pop("finds", None)
        self.assertTrue(any("EXP-test:hidden" in e and "減った" in e for e in self.errors(exps)))


class TestDatasets(unittest.TestCase):
    """例題のデータを1か所に置く（#717 の第8章の見本）。
    確かめる対象：content/datasets.yaml の値を1か所替えると、本文（U06 の初学）・静止図の設定・ラボの版・作業台が
      いっしょに替わり、データの性質を固定した検算は落ちること。
    想定する故障：どこかに値を書き写したまま残り、本文と図・ラボで数が食い違う（#698 の 28%／29% と同じ形）。
    見つけ方：データを替えた写しで読み直し、出どころの違う4か所の数を比べる。既存との違い：checks は式の正しさを見る。ここは参照がつながっているか"""

    def _with(self, values):
        import datasets
        tmp = Path(tempfile.mkdtemp()) / "datasets.yaml"
        src = load_yaml(datasets.PATH)
        src["buy10"]["values"] = values
        tmp.write_text(json.dumps(src, ensure_ascii=False), encoding="utf-8")
        old = datasets.PATH
        datasets.PATH = tmp
        datasets.datasets.cache_clear()
        self.addCleanup(lambda: (setattr(datasets, "PATH", old), datasets.datasets.cache_clear()))

    def test_number_and_text_paths(self):
        # 値そのものの {{val:式}} は数のまま（負の数・桁の多い数を文の形で丸めない）、文の中は小数第3位まで書く（レビュー v0.5 の V05-12）
        import datasets
        self.assertEqual(datasets.resolve("{{val:-3}}", "t"), -3)
        self.assertEqual(datasets.resolve("{{val:1234.567}}", "t"), 1234.567)
        self.assertEqual(datasets.expand_text("x={{val:1234.567}}"), "x=1234.567")
        self.assertEqual(datasets.expand_text("x={{val:-2.5}}"), "x=−2.5")

    def test_q5_count_is_part_of_text(self):
        # 問2 の文「5つの値」「3番目」は q5 が5個であることに頼る。7個にしたら止まる（V05-11）
        import datasets
        tmp = Path(tempfile.mkdtemp()) / "datasets.yaml"
        src = load_yaml(datasets.PATH)
        src["q5"]["values"] = [3, 5, 5, 7, 10, 11, 12]
        tmp.write_text(json.dumps(src, ensure_ascii=False), encoding="utf-8")
        old = datasets.PATH
        datasets.PATH = tmp
        datasets.datasets.cache_clear()
        self.addCleanup(lambda: (setattr(datasets, "PATH", old), datasets.datasets.cache_clear()))
        self.assertTrue(any("q5" in e for e in datasets.assumption_errors()))

    def test_one_change_moves_text_figure_lab_workspace(self):
        self._with([1, 1, 2, 2, 2, 3, 3, 4, 5, 27])   # いちばん大きい値だけ替える：平均 5、中央値は 2.5 のまま
        c = load_course()
        body = c.units["U06"]["bodies"]["S1"]
        self.assertIn("1, 1, 2, 2, 2, 3, 3, 4, 5, 27", body)
        self.assertIn("平均は5千円", body)
        self.assertIn("合計50÷10人＝**5千円**", body)
        self.assertNotIn("17", body.split("### 6")[0])   # 前の値が本文に残っていない
        fig = next(f for f in c.units["U06"]["figures"] if f["id"] == "FIG-U06-concept")
        self.assertEqual(fig["spec"]["data"][-1], 27)
        self.assertIn("平均5千円", fig["spec"]["note"])
        pre = c.labs["LAB-center"]["presets"]["s1-mm"]
        self.assertEqual(pre["expect"], 5)
        from labs import _assemble
        self.assertIn("v:[1,1,2,2,2,3,3,4,5,27]", _assemble(c.labs["LAB-center"], ""))
        found = []

        def walk(o):
            if isinstance(o, dict):
                if o.get("id") == "buy10" and "values" in o:
                    found.append(o["values"])
                for v in o.values():
                    walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
        walk(load_yaml(ROOT / "content" / "terms.yaml"))   # 作業台の値の表
        self.assertEqual(len(found), 5)
        self.assertTrue(all(v[-1] == 27 for v in found), found)

    def test_fixed_properties_check_fails(self):
        self._with([1, 1, 2, 2, 2, 3, 3, 4, 5, 27])
        c = load_course()
        _, errs = run_checks(c)
        self.assertTrue(any("U06" in e and "buy10" in e for e in errs), errs)


class TestGistOverlaps(unittest.TestCase):
    # 確かめる対象：つまりと、同じ概念の例・反例・誤解が同じ値を使う所の知らせ（issue 790。渡辺さん 2026-12-11）。
    # 想定する故障：つまりの数を例・反例と同じデータの式で出す・同じ小数を手で書く（issue 790 の2つの組で続けて出た）を見逃す。
    #   反対に、場面の数（20日の 20）のような整数を拾って、知らせが多すぎて読まれなくなる。
    # 見つけ方：小さな概念の組で、同じ式・同じ小数・違う式と整数だけ、の3つを当てる。
    def test_overlaps(self):
        from types import SimpleNamespace
        import network
        c = SimpleNamespace(terms={
            "A": {"gist": "割合は {{val:9 / 20|.2f}} になる", "example": "例では {{val: 9 / 20 |.2f}}。"},
            "B": {"gist": "手で書くと 0.45 で比べがち", "counterexample": "データでは {{val:sum(1 for x in sales20 if 20 <= x < 30) / len(sales20)|.2f}}"},
            "C": {"gist": "20日のうち9日", "example": "20日の売上で {{val:len(sales20)}} 日", "misconceptions": [{"misconception": "3.5", "correction": "x"}]},
        })
        got = network.gist_overlaps(c)
        self.assertTrue(any(x.startswith("A：つまりと例") for x in got), got)      # 同じ式（空白の違いは同じとみる）
        self.assertTrue(any(x.startswith("B：つまりと反例") and "0.45" in x for x in got), got)   # 手で書いた値とデータの値
        self.assertFalse(any(x.startswith("C") for x in got), got)               # 整数の場面の数は拾わない


class TestBookTerms(unittest.TestCase):
    """教科書の本文の語を概念につなぐ（#723）。
    確かめる対象：辞書の当て方（長い言い方が先・式とリンクの中は結ばない・定義の箱の中で定める語は結ばない・ふだんの言葉の語は結ばない）と、
    同じ言い方が2つの概念に当たると止まること。
    想定する故障：「幾何平均」の中の「平均」を平均に結ぶ・式の TeX が壊れる・定義の箱の中で自分自身に結ぶ・
    「〜の範囲に入る」を統計の範囲に結んで取り違えさせる・別名の重なりで、どちらの概念を見せるかが黙って決まる。
    既存との違い：教科書のほかのテストは章の前提と書き出しの形を見る。ここは本文の語と概念の対応を見る"""

    def setUp(self):
        import book_terms
        self.bt = book_terms
        self.words, errs = book_terms.dictionary(COURSE)
        self.assertEqual(errs, [])

    def link(self, md, skip=frozenset()):
        return self.bt.link_md(md, self.words, "s", set(skip))

    def test_case_names(self):
        # 場合の名前（case_names。#726）：名義尺度はその概念（尺度）へ結ぶ。後ろの「尺度」だけを結んだり、結ばずに残したりしない
        out = self.link("名義尺度の値と比例尺度の値")
        self.assertIn("[[s:TERM-scale|名義尺度]]", out)
        self.assertIn("[[s:TERM-scale|比例尺度]]", out)

    def test_longest_first_and_protect(self):
        out = self.link("幾何平均と平均。式 $\\bar{x}$ の平均。[平均](https://x) 標準偏差 標本平均")
        self.assertIn("[[s:TERM-geomean|幾何平均]]", out)
        self.assertIn("と[[s:TERM-mean|平均]]。", out)
        self.assertIn("$\\bar{x}$", out)                       # 式の中は変えない
        self.assertIn("[平均](https://x)", out)                  # リンクの中は結ばない
        self.assertIn("[[s:TERM-sd|標準偏差]]", out)
        self.assertNotIn("TERM-dev", out)                        # 「標準偏差」の中の「偏差」を結ばない
        self.assertIn("[[s:TERM-sample-mean|標本平均]]", out)   # 同じ所から始まる「標本」より長い言い方が先
        self.assertEqual(self.link("$$\na = 平均\n$$"), "$$\na = 平均\n$$")   # 行をまたぐ式

    def test_def_box_and_everyday_words(self):
        blocks = [{"t": "box", "kind": "def", "title": "中央値",
                   "blocks": [{"t": "md", "md": "真ん中の値を**中央値**という。2つの平均を中央値とする。"}]},
                  {"t": "md", "md": "この範囲に入る中央値"}]
        self.bt.link_blocks(blocks, self.words, "s")
        inner = blocks[0]["blocks"][0]["md"]
        self.assertNotIn("TERM-median", inner)                   # 定める箱の中で自分に結ばない
        self.assertIn("[[s:TERM-mean|平均]]", inner)              # ほかの語は結ぶ
        self.assertEqual(blocks[1]["md"], "この範囲に入る[[s:TERM-median|中央値]]")   # 範囲はふだんの言葉（shared.yaml の book_link_skip）

    def test_unlinked_groups(self):
        # 確かめる対象：太字なのに結ばれない語を直し方で分けること（包括レビュー ST-03）。
        # 想定する故障：説明のまだない概念や、意図して結ばない語が「どの概念にもない」に混ざり、#726 の判断の材料が濁る。
        #   同じ語が2つの組に出る・章の別が落ちる。
        pend = next(t["name"] for t in COURSE.terms.values() if not (t.get("short") or t.get("definition")))
        skip = COURSE.terms[(COURSE.shared.get("book_link_skip") or [])[0]]["name"]
        keep = (COURSE.shared.get("book_bold_keep") or {})["plain"][0]   # 太字のまま結ばないと決めた語（#726）は、どの組の知らせにも出さない
        md = f"これは**{pend}**と**{skip}**と**平均**と**架空の語**と**架空の語**と**{keep}**\n- **項目の頭**：説明\n2. **番号の頭**。説明"
        data = {"chapters": [{"id": "CH-X", "sections": [{"blocks": [{"t": "md", "md": md}]}]},
                             {"id": "CH-Y", "sections": [{"blocks": [{"t": "md", "md": "これも**架空の語**と**別の語**"},
                                                         {"t": "box", "kind": "toggle", "title": "答え", "blocks": [{"t": "md", "md": "よって**答えの結論**"}]}]}]}]}
        g = self.bt.unlinked_groups(COURSE, data)
        self.assertEqual(g["pending"], [pend])
        self.assertEqual(g["skip"], [skip])
        self.assertEqual(g["missing"], {"CH-X": ["架空の語"], "CH-Y": ["別の語"]})   # 平均は辞書にある・同じ語は最初の章だけ
        self.assertEqual(g["heads"], {"CH-X": ["項目の頭", "番号の頭"]})   # 項目の頭の太字は別の組（語か見出しかを人が見分ける）
        self.assertEqual(g["keep"], {"plain": [keep]})

    def test_unregistered_compounds(self):
        # 辞書にない複合語の一部を結ばない（レビュー v0.5 の V05-02：調和平均の「平均」から算術平均が開いた）
        self.bt._COMPOUNDS = ("重み付き平均",)
        self.addCleanup(setattr, self.bt, "_COMPOUNDS", ())
        out = self.link("調和平均・母平均・加重平均・重み付き平均・評定尺度。全体の平均と幾何平均と尺度")
        for w in ("調和平均", "母平均", "加重平均", "重み付き平均", "評定尺度"):   # 名義尺度は case_names で尺度に結ぶ（#726）
            self.assertIn(w, out)
            self.assertNotIn(f"|{w[-2:]}]]{w}", out)
        self.assertEqual(out.count("TERM-mean|"), 1)                 # 「全体の平均」だけ
        self.assertIn("[[s:TERM-geomean|幾何平均]]", out)          # 登録済みの複合語は結ぶ
        self.assertEqual(out.count("TERM-scale|"), 1)                # 単独の「尺度」だけ

    def test_joined_kanji_warns(self):
        # 結んだ語のすぐ後ろに漢字が続く所を知らせる（レビュー v0.6：「偏差平方和」の「偏差」が偏差のカードを開いた）。
        # 想定する故障：後ろに続く複合語の前の部分を結び、別の量の説明を開く。許した形（平均点）は知らせない
        c = copy.copy(COURSE)
        c.shared = dict(COURSE.shared, book_link_joined_ok=["平均点"])
        md = "[[s:TERM-dev|偏差]]平方和と[[s:TERM-mean|平均]]点と[[s:TERM-mean|平均]]の"
        data = {"chapters": [{"id": "CH-08", "sections": [{"blocks": [{"t": "md", "md": md}]}]}]}
        self.assertEqual(self.bt.joined(c, data), ["偏差平方和"])

    def test_chapter_link_as(self):
        # 章の link_as：その章では「分散」をデータの分散に結ぶ（#740 の G4）。想定する故障：文脈の違う概念（確率変数の分散）のカードを開く。
        # 長い語（不偏分散）は読み替えに食われず、そのまま長い方に結ぶ。用語にない id は誤りとして返す
        words = [("不偏分散", "TERM-unbvar"), ("分散", "TERM-var")]
        c = copy.copy(COURSE)
        w, e = self.bt.chapter_words(c, words, {"分散": "TERM-data-var", "量": "TERM-nope"}, "CH-09")
        self.assertEqual(e, ["教科書 CH-09：link_as の TERM-nope（「量」）が用語にない"])
        md = self.bt.link_md("分散と不偏分散", w, "s")
        self.assertEqual(md, "[[s:TERM-data-var|分散]]と[[s:TERM-unbvar|不偏分散]]")
        # null は結ばない（引用した名前の中の語）
        w, _ = self.bt.chapter_words(c, words, {"分散": "TERM-data-var", "分散（n-1で割る）": None}, "CH-09")
        self.assertEqual(self.bt.link_md("「分散（n-1で割る）」と分散", w, "s"), "「分散（n-1で割る）」と[[s:TERM-data-var|分散]]")

    def test_chapter_refs(self):
        # 目次にある章だけ・自分の章はつながない・式とリンクの中は触らない（#723）
        out = self.bt.link_chapters("第7章と第8章と第19章。$第7章$ [第7章](x)", {"CH-07", "CH-08"}, "CH-08")
        self.assertEqual(out, "[[book:CH-07|第7章]]と第8章と第19章。$第7章$ [第7章](x)")

    def test_own_section_numbers(self):
        # 確かめる対象：同じ章の中の節の番号だけの指し（「7.2」）に印を付け、数・式・部品・コードには付けない（issue 1042）。
        # 想定する故障：計算の途中の 7.5 や {{val}} で入る値が、節へのリンクになる。「第9章9.4」が2つのリンクに割れる。
        # 見つけ方：印が付く字と付かない字を1つの文に並べ、出来上がりを字のまま照らす。test_chapter_refs は「第N章」だけを見る
        from book import mark_own_sections as mark
        nums = {"7.1", "7.2", "7.5", "7.10"}
        self.assertEqual(mark("貼り方は7.2と同じ（7.10）。7.2〜7.5で見る。", "CH-07", nums),
                         "貼り方は[[book:CH-07|7.2]]と同じ（[[book:CH-07|7.10]]）。[[book:CH-07|7.2]]〜[[book:CH-07|7.5]]で見る。")
        for keep in ("第7章7.2", "7.3", "7.50", "17.5", "7.5点", "7.5 kg", "15÷2＝7.5", "7.5×2", "約7.5", "−7.5", "7.5%", "$x=7.5$",
                     "{{val:7.5}}", "[7.5](x)", "[[book:CH-08|7.5]]", "::: note 7.5の話", "```excel\n=A1*7.5 \n```"):
            self.assertEqual(mark(keep, "CH-07", nums), keep)

    def test_own_section_marks_only_in_export(self):
        # 確かめる対象：書き出した第7章の本文に印が入り、値を入れた後の数には付かない（値を入れる前に印を付ける順）。
        # 想定する故障：印を付ける所を値を入れた後へ移す（{{val}} の値が節の番号と同じだとリンクになる）。止めが読む文に印が混ざる
        import book
        from unittest import mock
        c = COURSE
        ch = {"id": "CH-07", "sections": [{"id": "s-x", "number": "7.5"}]}
        with mock.patch.object(book, "read_section", return_value="平均は{{val:15/2}}。くわしくは7.5。"):
            self.assertEqual(book._source(c, ch, ch["sections"][0], mark=True)[1], "平均は7.5。くわしくは[[book:CH-07|7.5]]。")
            self.assertEqual(book._source(c, ch, ch["sections"][0])[1], "平均は7.5。くわしくは7.5。")

    def test_conflict_stops(self):
        c = copy.copy(COURSE)
        terms = copy.deepcopy(COURSE.terms)
        terms["TERM-median"]["aliases"] = ["平均"]
        c.terms = terms
        _, errs = self.bt.dictionary(c)
        self.assertTrue(any("「平均」" in e for e in errs))


class TestBook(unittest.TestCase):
    """教科書の章の前提（製本 ⑥ の 4。#717）。
    確かめる対象：章が教える概念の ⑥ の前提知識を、前の章で教えず、この章でも補わないと止まる。後の章を by にすると止まる。
    想定する故障：章の並びを読む筋道で決めた結果、まだ学べない概念を本文が必須として使う。
    既存との違い：⑥ の輪の検査は学ぶ順の中だけを見る。ここは章の並びと ⑥ の食い違いを見る"""

    def test_lab_block_carries_play(self):
        """確かめる対象：教科書の動く図の欄が、知識ネットワークと同じ play を書き出す（kn-book 改訂6。#792）。
        想定する故障：欄に play を書き忘れる・別の版の play を書く（画面は play がないと HTML のラボを開くので、見た目では気づけない）。
        見つけ方：本文の欄の印1つから欄を作り、network.play_of が同じ版から作る形と比べる"""
        from network import play_of
        out = self.book._blocks(self.c, {}, "{{lab:LAB-scale@s5-likert}}")   # 章の版は全部ハンズオン（hands）で play を渡さないので、hands のない版で見る
        lab = [b for b in out if b["t"] == "lab"][0]
        pre = self.c.labs["LAB-scale"]["presets"]["s5-likert"]
        self.assertEqual(lab["play"], play_of("LAB-scale", "s5-likert", pre))

    def test_goal_lab_opens_html(self):
        """確かめる対象：目標（seek）・「つまり」（gist）・ハンズオン（hands）のある章の版は、play を渡さない（画面は HTML のラボを開く。issue 1036）。
        想定する故障：部品で描けるモードだと、画面が目標の線も「つまり」もない一般のラボを開く（第17章 17.4。ラボのファイルを直に開く確かめでは見つからなかった）。
        見つけ方：章のために作った版（ch…）のうち、目標・「つまり」・ハンズオンのある物の全部で欄を作り、play がないことと、url がその版を指すことを見る
        （章からのつなぎは 2026-12-31 に体験ノートへ替えて0になったので、本文からは集めない。版は残っていて、また印を書ける。issue 1085）"""
        n = 0
        for lid, lab_def in self.c.labs.items():
            for pre, p in (lab_def.get("presets") or {}).items():
                if pre.startswith("ch") and ({"seek", "gist"} & set(p.get("set") or {}) or p.get("hands")):
                    n += 1
                    lab, = [b for b in self.book._blocks(self.c, {}, "{{lab:%s@%s}}" % (lid, pre)) if b["t"] == "lab"]
                    self.assertNotIn("play", lab, f"{lid}：{pre}")
                    self.assertTrue(lab["url"].endswith("?p=" + pre), lab["url"])
        self.assertGreater(n, 0)

    def setUp(self):
        import book
        self.book = book
        self.c = COURSE
        from learning import learning_order, load_learning   # 生成物（out/）を読まずに原本から求める（単体テストは build の前に走る）
        from network import load_network
        rels, ders = load_network()
        edges, _ = learning_order(rels, ders, load_learning(), set(self.c.terms))
        self.lo = [{"from": a, "to": b} for a, b, *_ in edges]
        self.orig = book.load_book

    def _with(self, edit):
        data = copy.deepcopy(self.orig())
        edit(data)
        self.book.load_book = lambda: data
        self.addCleanup(lambda: setattr(self.book, "load_book", self.orig))
        return self.book.errors(self.c, self.lo)

    def _ch8(self, d):
        return next(x for x in d["chapters"] if x["id"] == "CH-08")

    def test_id_ledger_from_ledger_side(self):
        # 台帳の側からも見る（レビュー v0.5 の V05-10）：章ごと消す・今ある節の印を移行元にする・台帳がない
        e = self._with(lambda d: d["chapters"].remove(self._ch8(d)))
        self.assertTrue(any("台帳にある章 CH-08" in x for x in e), e)
        e = self._with(lambda d: self._ch8(d).setdefault("moved", {}).update({"s-mean": "s-median"}))
        self.assertTrue(any("移行元 s-mean は今ある節" in x for x in e), e)
        old = self.book.IDS
        self.book.IDS = old.with_name("no-such-book-ids.json")
        self.addCleanup(setattr, self.book, "IDS", old)
        e = self._with(lambda d: None)
        self.assertTrue(any("台帳" in x and "がない" in x for x in e), e)

    def test_now_ok(self):
        self.assertEqual(self.book.errors(self.c, self.lo), [])

    def test_missing_prerequisite_stops(self):
        def edit(d):   # 度数密度（最頻値の前提知識。#978）を教える前の章も、この章の補いもない
            d["chapters"] = [x for x in d["chapters"] if x["id"] != "CH-07"]
            self._ch8(d)["requires"].pop(1)
        errs = self._with(edit)
        self.assertTrue(any("TERM-freqdens" in e and "⑥" in e for e in errs), errs)

    def test_later_chapter_as_by_stops(self):
        def edit(d):
            d["chapters"].append({"id": "CH-09", "title": "後の章", "status": "planned", "teaches": ["TERM-sigma"]})
            self._ch8(d)["requires"][0] = {"concept": "TERM-sigma", "by": "CH-09"}
        self.assertTrue(any("前の章でない" in e for e in self._with(edit)))

    def test_supplement_needs_section(self):
        def edit(d):
            # 第8章の Σ は 2026-12-20 に by CH-04 にした（R11-N3）ので、補う形は試験の中で作る
            self._ch8(d)["requires"][0] = {"concept": "TERM-sigma", "supplement": "s-none", "why": "試験"}
        self.assertTrue(any("補う節" in e for e in self._with(edit)))

    # R-02（#719）：公開の審査では、まだ公開していない前の章に前提を頼れない
    def test_published_cannot_rely_on_planned(self):
        self.assertEqual(self.book.errors(self.c, self.lo), [])   # 今の原本は通る（第8章は 2026-12-12 に公開した）
        def edit(d):   # 第7章（度数分布表を教える前の章）を下書きに戻して、第8章だけを公開する（第7章は 2026-12-12 に公開した）
            next(x for x in d["chapters"] if x["id"] == "CH-07")["status"] = "draft"
            self._ch8(d).update(status="published")
        errs = self._with(edit)
        self.assertTrue(any("TERM-freqtable" in e and "R-02" in e for e in errs), errs)

    # R-02：同じ章で補う概念は、最初に使う節より前（か同じ節）で補う
    def test_supplement_after_first_use_stops(self):
        def edit(d):
            self._ch8(d)["requires"][0] = {"concept": "TERM-sigma", "supplement": "s-review", "why": "試験"}   # Σ を最初に使うのは s-mean
        self.assertTrue(any("使う前に補う" in e for e in self._with(edit)))

    # ⑥ の 4：章の中で、前提知識（中央値 → 分位点）をあとの節で教えると止まる
    def test_order_within_chapter(self):
        def edit(d):
            secs = self._ch8(d)["sections"]
            q = next(x for x in secs if x["id"] == "s-quantile")
            m = next(x for x in secs if x["id"] == "s-median")
            q["teaches"], m["teaches"] = m["teaches"], q["teaches"]
        self.assertTrue(any("あとの節" in e for e in self._with(edit)))

    def test_leftover_braces_stop(self):
        """書き出しに部品の記号が残ると止まり、数式の中の }} は止めない（2026-12-05 の「6}}人」）"""
        ok = {"chapters": [{"sections": [{"blocks": [{"t": "md", "md": "$$\\frac{1}{x_i}}$$ と $a_{b}}$"}]}]}]}
        self.assertEqual(self.book.leftover_errors(ok), [])
        bad = {"chapters": [{"sections": [{"blocks": [{"t": "md", "md": "10人中6}}人"}]}]}]}
        self.assertTrue(self.book.leftover_errors(bad))

    def _insert_ch7(self, d):
        """第7章の 7.2 のあとに節を1つ足し、あとの番号を1つずつ送る"""
        secs = next(x for x in d["chapters"] if x["id"] == "CH-07")["sections"]
        secs.insert(2, {"id": "s-newsec", "title": "x"})
        for k, s in enumerate(secs, 1):
            s["number"] = f"7.{k}"

    def test_renumber_stops_and_lists_places(self):
        """確かめる対象：台帳にある節の番号が変わったら止まり、番号を手で書いた残り（章の外の「第7章7.5」）が一覧に出る（issue 1066）。
        想定する故障：章の外（語・単元・ラボの設定・データの名前）は番号を手で書くので、節を足すと別の節を指すのに、番号の節はあるので通る。
        見つけ方：節を足した章で errors を呼び、番号の変化と、章の外の指しが一覧にあるかを、原本を直に読んだ行と照らす。
        既存との違い：test_section_id_permanence は印が消えたことだけを見る"""
        errs = [e for e in self._with(self._insert_ch7) if "番号が変わった" in e]
        self.assertEqual(len(errs), 1, errs)
        line = {sid: next(x for x in errs[0].splitlines() if f" {sid}：" in x) for sid in ("s-hist", "s-shape")}
        self.assertIn("7.3 → 7.4", line["s-hist"])
        self.assertNotIn("s-freq：", errs[0])   # 足した所より前の節は変わらない
        rel = "content/datasets.yaml"
        want = [f"{rel}:{i}" for i, x in enumerate((ROOT / rel).read_text(encoding="utf-8").splitlines(), 1) if "第7章7.5" in x.replace("第7章 ", "第7章")]
        self.assertTrue(want, "見本の指し（第7章 7.5）がない")
        for w in want:
            self.assertRegex(line["s-shape"], re.escape(w) + r"(?:・|$)")

    def test_number_places_reads_answer_form(self):
        """一覧は、部品にしていない同じ章の「答えは5.7で」も拾う（_OWN_NO。前が「は」の数は _SECNUM が値として読むので、広い読み方を外すと
        ここだけが漏れる）。{{sec:…}} で書いた指しは番号が自動で付くので拾わない（issue 1066）"""
        f = self.book.BOOK / "CH-05" / "s-data.md"
        got = self.book.number_places({f: "答えは5.7で見る。\n{{sec:s-review}}と{{sec:CH-07#s-qual}}で見る。\n"})
        self.assertEqual(got, {"5.7": ["content/textbook/CH-05/s-data.md:1"]})

    def _renumber_refs(self, change):
        """節の番号の表だけを替える（原稿は替えない）"""
        import section_refs
        nums = dict(section_refs.section_numbers())
        change(nums)
        from unittest import mock
        p = mock.patch.object(section_refs, "section_numbers", lambda: nums)
        p.start()
        self.addCleanup(p.stop)
        return nums

    def test_section_refs_follow_ids(self):
        """確かめる対象：第7章の途中に節を足して番号がずれても、教科書の指しが全部、前と同じ節を指す（issue 1066）。
        想定する故障：番号を手で書いた指しが残る・開く所が章を取り違える（2026-12-29 の試しでは、番号の手書きで51か所が別の節を指した）。
        見つけ方：書き出しの字から番号を読み、番号の表を逆に引いて節の印に戻す。足す前と後の印の並びを比べる（部品の書き方は読まない）。
        既存との違い：test_renumber_stops_and_lists_places は、手書きの残りを止めて知らせるだけ"""
        import section_refs

        def targets(nums):
            back = {(k[:5], v): k for k, v in nums.items()}
            out = []
            for f in sorted(self.book.BOOK.glob("CH-*/*.md")):
                cid = f.parent.name
                own = {v for k, v in nums.items() if k[:5] == cid}
                text = self.book.mark_own_sections(self.book.read_section(f), cid, own)
                for m in re.finditer(r"第(\d+)章(\d+\.\d+)|\[\[book:(CH-\d+)\|(\d+\.\d+)\]\]", text):
                    key = (f"CH-{int(m.group(1)):02d}", m.group(2)) if m.group(1) else (m.group(3), m.group(4))
                    out.append((str(f), back.get(key, f"行き先なし {key}")))
            return out
        before = targets(section_refs.section_numbers())
        self.assertGreater(sum(1 for _, t in before if t.startswith("CH-07#")), 60)   # 読めていることを確かめる

        def insert(nums):
            for k, v in list(nums.items()):
                if k.startswith("CH-07#") and int(v.split(".")[1]) > 2:
                    nums[k] = f"7.{int(v.split('.')[1]) + 1}"
            nums["CH-07#s-newsec"] = "7.3"
        self.assertEqual(targets(self._renumber_refs(insert)), before)

    def test_reference_stops_read_opened_text(self):
        """確かめる対象：番号の指しの止め（ref_errors）が、{{sec:…}} を開いた字を読んでいる。
        想定する故障：読む入口が部品のまま渡すと、番号が1つもないので、止めが何も読まずに通る（2026-12-29 の写しで起きた）。
        見つけ方：表の中の1つの節（8.2）をない番号に替えると、その節を指す所の全部で止まるかを、原稿の部品の行の数と比べる"""
        import section_refs
        want = {f.stem if f.suffix == ".md" else "YAML" for f in section_refs.sources() if f.suffix == ".md" and "{{sec:CH-08#s-mean}}" in f.read_text(encoding="utf-8")}
        self.assertGreater(len(want), 5)
        self._renumber_refs(lambda n: n.update({"CH-08#s-mean": "8.99"}))
        errs = [e for e in self.book.ref_errors(self.c, self.orig()) if "8.99" in e]
        self.assertLessEqual(want, {e.split("：")[0].split()[-1] for e in errs}, errs[:3])

    def test_section_ref_forms_stop(self):
        """指しの書き方の止め：手で書いた「第7章7.7」・ない節・読めない形・同じ章に章を付けた形。YAML の注記と、章だけの「第7章」は止めない"""
        from unittest import mock

        import section_refs
        section_refs.section_numbers()
        f, y = self.book.BOOK / "CH-08" / "s-mean.md", self.book.BOOK / "CH-08.yaml"
        for text, want in (("第7章7.7で見た。", "手で書いている"), ("第7章の 7.2・7.3", "手で書いている"), ("{{sec:CH-07#s-nai}}", "節がない"), ("{{sec:s-nai}}", "節がない"),
                           ("{{sec:CH-08#s-1}}", "節がない"), ("{{sec:CH-07}}", "形が読めない"), ("{{sec:CH-08#s-mode}}", "同じ章の節"),
                           ("{sec:s-mode}", "部品の形"), ("{{sec:s-mode}", "部品の形"), ("7章7.7", "手で書いている"), ("第7・8章7.7", "手で書いている"),
                           ("第7章（7.7）", "手で書いている"), ("第7章の第7節", "手で書いている")):
            got = section_refs.errors({f: "はじめ\n" + text})
            self.assertEqual(len(got), 1, (text, got))
            self.assertIn(want, got[0])
            self.assertIn("s-mean.md:2：", got[0])
        self.assertEqual(section_refs.errors({f: "{{sec:CH-07#s-qual}}・{{sec:CH-07#s-hist|no}}と{{sec:s-mode}}。第7章では7.5人。第8章（3.5点の例）。", y: "x: 1   # 第7章7.7"}), [])
        self.assertEqual(section_refs.errors(), [])
        with mock.patch.object(section_refs, "errors", lambda: ["指しの止め"]):   # build の道（book.errors）が、この止めを呼んでいる
            self.assertIn("指しの止め", self.book.errors(self.c, self.lo))
        with mock.patch.object(section_refs, "sources", lambda: [f]), mock.patch.object(Path, "read_text", lambda *a, **k: "くわしくは8.4。{{sec:s-mode}}。平均は8.45。"):
            self.assertEqual(section_refs.notices(), ["content/textbook/CH-08/s-mean.md:1：8.4"])
        self.assertEqual(section_refs.open_refs("{{sec:CH-07#s-qual}}・{{sec:CH-07#s-hist|no}}と{{sec:s-mode}}", "CH-08"), "第7章7.7・7.3と8.4")

    def test_removed_id_is_not_reused(self):
        """確かめる対象：前に消した節の印（台帳で null。第8章の s-1）を、新しい節に付け直すと止まる。--lock-ids でも通せない。
        想定する故障：昔の URL（bs=s-1）が別の話の節へ着く。前は --lock-ids が null を新しい番号で上書きし、そのまま通った（2026-12-30 の写し）"""
        def reuse(d):
            ch = self._ch8(d)
            ch["moved"].pop("s-1")
            ch["sections"].append({"id": "s-1", "title": "x", "number": f"8.{len(ch['sections']) + 1}"})
        self.assertTrue(any("s-1 は、前に消した節の印" in e for e in self._with(reuse)))
        before = self.book.IDS.read_text(encoding="utf-8")
        self.addCleanup(self.book.IDS.write_text, before, encoding="utf-8")
        for accept in (False, True):
            self.assertTrue(any("前に消した節の印" in e for e in self.book.lock_ids(accept=accept)))
            self.assertEqual(self.book.IDS.read_text(encoding="utf-8"), before)

    def test_lock_ids_does_not_swallow_renumber(self):
        """確かめる対象：--lock-ids は、すでにある節の番号が変わるときは台帳を書き直さない。--accept-renumber で書き直すと止めが消える（issue 1066）。
        想定する故障：節を足すと build が --lock-ids を促す。その命令で番号も書き直すと、番号が変わった知らせごと消え、古い番号が残ったまま通る。
        見つけ方：台帳の写しに対して2つの命令を順に走らせ、書かれたか・止めが残るかを見る"""
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        for name in ("IDS", "QIDS"):
            old = getattr(self.book, name)
            self.addCleanup(setattr, self.book, name, old)
            shutil.copy(old, tmp / old.name)
            setattr(self.book, name, tmp / old.name)
        before = self.book.IDS.read_text(encoding="utf-8")
        self._with(self._insert_ch7)
        self.assertTrue(self.book.lock_ids())
        self.assertEqual(self.book.IDS.read_text(encoding="utf-8"), before)
        self.assertFalse(self.book.lock_ids(accept=True))
        errs = self.book._id_errors(self.book.load_book())
        self.assertEqual(errs, [])

    def test_removed_section_number_stops(self):
        """消した節を moved で送っても、消した節の番号と、詰まったあとの番号が一覧に出る（印は通るので、番号の側で止まる。issue 1066）"""
        def drop(d):
            ch = next(x for x in d["chapters"] if x["id"] == "CH-07")
            ch["sections"] = [x for x in ch["sections"] if x["id"] != "s-stem"]
            ch["moved"] = {"s-stem": "s-hist"}
            for k, s in enumerate(ch["sections"], 1):
                s["number"] = f"7.{k}"
        e = "\n".join(x for x in self._with(drop) if "番号が変わった" in x)
        self.assertIn("s-stem：7.6 → なし（→ s-hist 7.3）", e)
        self.assertIn("s-qual：7.7 → 7.6", e)

    # R-01：公開した節の印が消えたら止まり、moved で送れば通る
    def test_section_id_permanence(self):
        def drop(d):
            ch = self._ch8(d)
            ch["sections"] = [x for x in ch["sections"] if x["id"] != "s-median"]
            ch["moved"] = {k: v for k, v in ch["moved"].items() if v != "s-median"}
        errs = self._with(drop)
        self.assertTrue(any("s-4" in e and "R-01" in e for e in errs), errs)
        self.assertTrue(any("印" in e for e in self._with(lambda d: self._ch8(d)["sections"][0].update(id="S1"))))


class TestBookCommonStops(unittest.TestCase):
    """教科書の章の道を、単元の共通の止めに通す（issue 851。試験の照らし表の順1）。
    確かめる対象：章の原本を1か所だけ壊すと、狙った止めの文で止まること（止めだけで試験のなかった所も含める。照らし表の L1）。
    想定する故障：章の道だけが止めを通らない（book.py が parse_blocks の誤りを捨てていた・本文の部品の行き先を見なかった）。
      止めを直したときに、狙いと違う理由で止まる・止まらなくなる。
    見つけ方：「壊し方 → 期待する止めの文」の表を1つずつ当て、今の原本は通ることも見る。止めを足したら表に1行足す。
    既存との違い：TestBook は前提（⑥）と節の印の固定、TestParseBlocks は単元の原稿の枠。ここは章の道の形の止めをまとめて見る。
    検出の確かめ（2026-12-13）：text_errors の parse_blocks の誤りを捨てる形に戻すと「閉じていない」「未知の枠」の2行で落ちる"""

    SEC = ("CH-09", "s-sd")

    def setUp(self):
        import book
        self.book = book
        self.c = COURSE
        from learning import learning_order, load_learning
        from network import load_network
        rels, ders = load_network()
        edges, _ = learning_order(rels, ders, load_learning(), set(self.c.terms))
        self.lo = [{"from": a, "to": b} for a, b, *_ in edges]
        self.orig_load, self.orig_read = book.load_book, book.read_section

    def _errs(self, edit_book=None, edit_md=None):
        edit_yaml = None
        if isinstance(edit_book, tuple):   # ("yaml", fn)：章の YAML の原本を替える（本文の止めは原本の文を読む。S1-06）
            edit_yaml, edit_book = edit_book[1], None
        data = copy.deepcopy(self.orig_load())
        if edit_book:
            edit_book(data)
        target = self.book.BOOK / self.SEC[0] / f"{self.SEC[1]}.md"
        ytarget = self.book.BOOK / f"{self.SEC[0]}.yaml"

        def read(f):
            t = self.orig_read(f)
            if edit_yaml and f == ytarget and t is not None:
                d = yaml.safe_load(t)
                edit_yaml(d)
                return yaml.safe_dump(d, allow_unicode=True, sort_keys=False)
            return edit_md(t) if edit_md and f == target and t is not None else t
        self.book.load_book, self.book.read_section = (lambda: data), read
        self.addCleanup(lambda: (setattr(self.book, "load_book", self.orig_load), setattr(self.book, "read_section", self.orig_read)))
        return self.book.errors(self.c, self.lo)

    def _ch(self, d, cid="CH-09"):
        return next(x for x in d["chapters"] if x["id"] == cid)

    def _fig(self, d, fid):
        return next(f for f in d["figures"] if f["id"] == fid)   # 章の YAML の原本（章1つ）

    def test_now_ok(self):
        self.assertEqual(self._errs(), [])

    def test_each_break_stops_for_its_reason(self):
        first_close = lambda t: t.replace("\n:::\n", "\n", 1)   # noqa: E731
        cases = [
            # 原稿（単元と同じ止め）
            ("枠の閉じ忘れ", None, first_close, "閉じていない"),
            ("未知の枠", None, lambda t: t.replace("::: example", "::: exampel", 1), "未知の枠"),
            ("用語の行き先", None, lambda t: t + "\n{{term:TERM-nope}}\n", "用語 TERM-nope がない"),
            ("節の行き先", None, lambda t: t + "\n{{book:CH-08#s-nope}}\n", "教科書の節 CH-08#s-nope がない"),
            ("動く図の版", None, lambda t: t + "\n{{lab:LAB-scale@s1-nope}}\n", "場面 s1-nope がない"),
            ("図の行き先", None, lambda t: t + "\n{{fig:FIG-nope}}\n", "図 FIG-nope"),
            ("問いの後ろに答え", None, lambda t: t + "\n::: check 問 {#q90}\nいくつか。\n:::\n", "すぐ後ろに答え"),
            # 問いの印（issue 868 の S2-01。画面は開いた答えをこれで覚える）
            ("問いの印がない", None, lambda t: t + "\n::: check 問\nいくつか。\n:::\n::: toggle 答え\na\n:::\n", "に印がない"),
            ("問いの印が重なる", None, lambda t: t + "\n::: check 問 {#q1}\nいくつか。\n:::\n::: toggle 答え\na\n:::\n" * 2, "と重なる"),
            ("問いの印の形", None, lambda t: t + "\n::: check 問 {#a1}\nいくつか。\n:::\n::: toggle 答え\na\n:::\n", "は q と数"),
            ("表の列", None, lambda t: t + "\n| a | b | c | d |\n| --- | --- | --- | --- |\n| 1 | 2 | 3 | 4 |\n", "列（3列まで"),
            ("行頭の「|」の段落（第4章 4.4 の G3）", None, lambda t: t + "\n|x−a| は、xとaの距離である。\n", "表の区切りの行（| --- |）が続かない"),
            ("太字の中の行内の式（第4章 4.3 の iPhone）", None, lambda t: t + "\n**行ごとの表で、$x_j$ だけを足しても合計にならない。**\n", "太字の中に行内の式"),
            # 章の YAML
            ("節の number", lambda d: self._ch(d)["sections"][1].update(number="9.99"), None, "9.1 から1つずつの並びでない"),
            # 番号は予定の節（planned_sections）も含めて振る（第4章の G1。見本の 4.2 だけを先に書くため）。
            # 想定する故障：予定の節と番号が重なる・飛ぶ、sections の並びと番号の順が食い違う（読む順が番号とずれる）
            ("予定の節と番号が重なる", lambda d: self._ch(d).setdefault("planned_sections", []).append({"id": "s-later", "number": "9.1", "title": "x"}), None, "9.1 から1つずつの並びでない"),
            ("sections の並びが番号の順でない", lambda d: self._ch(d)["sections"].reverse(), None, "sections が番号の順に並んでいない"),
            ("practice の単元", lambda d: self._ch(d).update(practice="U99"), None, "practice の単元 U99"),
            ("章の節が台帳にない", lambda d: self._ch(d, "CH-08")["sections"].append({"id": "s-new", "number": f"8.{len(self._ch(d, 'CH-08')['sections']) + 1}", "title": "x"}), None, "台帳 docs/book-ids.json にない"),
            # 見本（draft）の章も公開サイトで開ける（issue 1066）。前は公開した章だけを見て、第12〜15章の印を替えても通った
            ("見本の章の節が台帳にない", lambda d: (self._ch(d, "CH-08").update(status="draft"), self._ch(d, "CH-08")["sections"].append({"id": "s-new", "number": f"8.{len(self._ch(d, 'CH-08')['sections']) + 1}", "title": "x"})), None, "台帳 docs/book-ids.json にない"),
            # 止めだけだった所（照らし表の L1）
            ("章の id の重なり", lambda d: d["chapters"].append(copy.deepcopy(self._ch(d))), None, "章の id が重なる"),
            ("節の id の重なり", lambda d: self._ch(d)["sections"].append(copy.deepcopy(self._ch(d)["sections"][0])), None, "節の id が重なる"),
            ("teaches が用語にない", lambda d: self._ch(d)["sections"][1].update(teaches=["TERM-nope"]), None, "teaches の TERM-nope が用語にない"),
            ("by の章の teaches にない", lambda d: self._ch(d)["requires"].append({"concept": "TERM-cv", "by": "CH-08"}), None, "その章の teaches にない"),
            ("補いに why がない", lambda d: self._ch(d)["requires"].append({"concept": "TERM-cv", "supplement": "s-cv"}), None, "why（どう補うかの1文）がない"),
            ("by も補いもない", lambda d: self._ch(d)["requires"].append({"concept": "TERM-cv"}), None, "by（前の章）も supplement"),
            ("章の checks を書く（使わない。issue 846）", lambda d: self._ch(d).setdefault("checks", []).append("1 == 1"), None, "章の checks は使わない"),
            ("言い切る文の式が偽", None, lambda t: t + "\n{{say:1 > 2|大きい}}\n", "「大きい」を支える式が成り立たない"),
            # 文の数だけを替えても止まる（照らし表の M02：前は章の checks が本文と別の所にあり、「8割」を「9割」にしても通った）
            # 例のデータから決まる数を手で書かない（issue 846 の A3。前は第8章の箱ひげ図の説明が「17千円」と手で書いていた）
            ("データの最大を手で書く", None, lambda t: t + "\nいちばん多い人は17千円。\n", "buy10 の最大と同じ数を手で書いている"),
            ("データの個数を手で書く", None, lambda t: t + "\n10人の購入額を見る。\n", "buy10 の個数と同じ数を手で書いている"),
            ("「＝」の後ろにデータの最大を手で書く（S1-03）", None, lambda t: t + "\n最大値＝17千円。\n", "buy10 の最大と同じ数を手で書いている"),
            # 参照の行き先（照らし表の K12。外部の I2・I3）。中身が合うか（8.8 と 8.9 の取り違え・推定と回帰の取り違え）は見ない
            ("ない節を番号で指す", None, lambda t: t + "\n（9.20の例）\n", "の節が第9章にない"),
            ("ほかの章のない節を指す", None, lambda t: t + "\n第8章8.30で見た。\n", "の節が第8章にない"),
            # 節の番号の別の書き方（独立審査 2026-12-14 の S1-04 の C1〜C6。issue 868）
            ("ない節を「を見よ」で指す", None, lambda t: t + "\n9.20を見よ。\n", "「9.20」の節が第9章にない"),
            ("ない節を「第N章のM節」で指す", None, lambda t: t + "\n第9章の20節を見る。\n", "の節が第9章にない"),
            ("ほかの章のない節を番号だけで指す", None, lambda t: t + "\n8.30で見た。\n", "「8.30」の節が第8章にない"),
            ("予告の話題を受ける所がない", None, lambda t: t + "\nくわしくは魔法の章で扱う。\n", "「魔法」を受ける単元・語がない"),
            # 節の番号のない「第N章」も、目次（planned を含む）の章を指す（TK-01。issue 901）。前は知らせるだけで、目次にない章を書いても通った
            ("目次にない章を「第N章」で指す", None, lambda t: t + "\nくわしくは第90章で扱う。\n", "「第90章」が目次"),
            ("言い切る文の数だけを替える", None, lambda t: t.replace("|8割を超える}}", "|9割を超える}}"), "の数 9割 が式に出ない"),
            # 文の数の単位と向き（独立審査 2026-12-14 の S1-01 の A2・A3・A7・A8。issue 868）。前は単位を見ず、どの数も n・n/10・n/100 で合った
            ("割を%に替える", None, lambda t: t.replace("|8割を超える}}", "|8%を超える}}"), "の数 8% が式に出ない"),
            ("式の弱い数に合わせる", None, lambda t: t.replace(") > 0.8|8割を超える}}", ") > 0.08|8割を超える}}"), "の数 8割 が式に出ない"),
            ("向きを逆にする", None, lambda t: t.replace("|8割を超える}}", "|8割以下}}"), "の向き（<= 8割）の比べが式にない"),
            ("計算のない比べ", None, lambda t: t + "\n{{say:0.8 == 0.8|8割である}}\n", "計算のない数どうしの比べ"),
            # 否定・or・定数の側・数のない語の向き（独立審査その2の S1C-01・2026-12-14）。前は4つとも通った
            ("向きの語のすぐ後ろの否定", None, lambda t: t.replace("|8割を超える}}", "|8割を超えない}}"), "否定"),
            ("or で足した比べで数を合わせる", None, lambda t: t.replace(") > 0.8|8割を超える}}", ") > 0.5 or (max(buy10) - mean(buy10)) ** 2 / sum((x - mean(buy10)) ** 2 for x in buy10) > 0.8|8割を超える}}"), "の向き（> 8割）の比べが式にない"),
            ("定数どうしの比べで数を合わせる", None, lambda t: t + "\n{{say:(max(buy10) - mean(buy10)) ** 2 / sum((x - mean(buy10)) ** 2 for x in buy10) < 0.95 and 0.9 > 0 * 1|9割未満}}\n", "の向き（< 9割）の比べが式にない"),
            ("% を Fraction の整数で合わせる", None, lambda t: t + "\n{{say:(max(buy10) - mean(buy10)) ** 2 / sum((x - mean(buy10)) ** 2 for x in buy10) > Fraction(9, 1) / 1000|9%を超える}}\n", "の数 9% が式に出ない"),
            ("数のない語の向きが逆", None, lambda t: t + "\n{{say:mean(buy10) > min(buy10)|最小は平均より小さい}}\n", "の向きの比べ（文の言う量を左に"),
            # 章の YAML の文（図の説明・goal・lead）も本文と同じ止めに通す（独立審査 2026-12-14 の S1-06・B9・C7。issue 868）。
            # 図の説明が使うデータは、説明の {{val}} と図の spec の dataset から決める
            ("図の説明にデータの最大を手で書く", ("yaml", lambda d: self._fig(d, "FIG-CH09-buy-dev").update(caption="いちばん多い人は17千円。")), None,
             "FIG-CH09-buy-dev の caption「17千円」：buy10 の最大"),
            ("図の説明でない節を番号で指す", ("yaml", lambda d: self._fig(d, "FIG-CH09-buy-dev").update(caption="（9.20の例）")), None,
             "FIG-CH09-buy-dev の caption：「9.20」の節が第9章にない"),
            ("goal の統計量と式が違う", ("yaml", lambda d: d.update(goal="中央値は{{val:mean(buy10)}}千円。")), None, "「中央値は」の数 4"),
            ("節の lead で予告の話題を受ける所がない", ("yaml", lambda d: d["sections"][0].update(lead="くわしくは魔法の章で扱う。")), None,
             "lead：予告「魔法の章で」"),
        ]
        for name, eb, em, want in cases:
            with self.subTest(name):
                errs = self._errs(eb, em)
                self.assertTrue(any(want in e for e in errs), (name, errs[:5]))

    def test_orphan_chapter_files_stop(self):
        """目次（index.yaml）にない章の原本を止める（issue 901）。
        確かめる対象：content/textbook/ の CH-xx.yaml と CH-xx/ が目次にあること。
        想定する故障：章の YAML と原稿を置いて index.yaml に書き忘れると、load_book が読まないので生成されず、どの止めも通らない。
        見つけ方：今の原本は通り、目次にない名前（CH-90.yaml・CH-90/）を足すと止まり、目次にある章・ほかのファイルでは止まらない。
        既存との違い：ほかの止めは目次にある章だけを読むので、目次の外は見ない。
        検出の確かめ（2026-12-15）：orphan_errors を空のリストを返す形にすると、この試験の CH-90 の2行で落ちる"""
        import book
        data = book.load_book()
        self.assertEqual(book.orphan_errors(data), [])
        errs = book.orphan_errors(data, ["index.yaml", "CH-09.yaml", "CH-09", "CH-90.yaml", "CH-90", "README.md"])
        self.assertEqual(len(errs), 2, errs)
        self.assertTrue(all("CH-90" in e for e in errs), errs)

    def test_stale_supplement_notice(self):
        """前の公開済みの章がもう教える概念を補っている所を知らせる（止めない。issue 901）。
        確かめる対象：requires の supplement の概念が、前の公開済みの章の teaches にあるとき、その章を名指しで知らせること。
        想定する故障：第4章（Σ）を公開したあとも第8・9章が Σ を補ったままになり、同じ説明が2か所に残る。何も落ちない。
        見つけ方：第9章に、第8章が教える平均の補いを足すと知らせ、補う概念を後ろの章が教える形（第5章の平均）は知らせない。
        既存との違い：errors は前提が足りない所を止めるだけで、補いが要らなくなった所は見ない。
        検出の確かめ（2026-12-15）：_published の条件を外す・by の章を探さない形にすると、足した行か第5章の行で落ちる"""
        import book
        data = copy.deepcopy(book.load_book())
        base = book.stale_supplements(data)
        self.assertFalse(any(x.startswith("CH-05 TERM-mean") for x in base), base)   # 平均を教えるのは後ろの第8章
        ch9 = next(x for x in data["chapters"] if x["id"] == "CH-09")
        ch9["requires"].append({"concept": "TERM-mean", "supplement": "s-why-spread", "why": "x"})
        now = set(book.stale_supplements(data)) - set(base)
        self.assertEqual(now, {"CH-09 TERM-mean：CH-08 が教えている（by CH-08 に替えるか、補いを残す理由を why に書く）"})
        planned = copy.deepcopy(data)
        next(x for x in planned["chapters"] if x["id"] == "CH-08")["status"] = "planned"
        self.assertFalse(any(x.startswith("CH-09 TERM-mean") for x in book.stale_supplements(planned)))   # 前の章が公開前なら補いのまま

    def test_unlisted_requires_notice(self):
        """本文で結んだ語の概念を、前の章が教えているのに requires にない所を知らせる（止めない。issue 901）。
        確かめる対象：章の本文で結んだ概念が、前の章（planned を除く）の teaches にあり、その章の requires にも teaches にもないとき知らせること。
        想定する故障：第2章が母集団を教えたあとも、第7〜9章が前提欄なしで母集団を使い、学ぶ順の止めに載らない（今の第7〜9章と同じ形）。
        見つけ方：第9章で第8章の平均を結んでも requires に書いてあれば知らせず、requires から外すと知らせる。前の章を planned にすると知らせない。
        既存との違い：errors は教える概念の前提と requires の行き先を見るだけで、本文が使う概念は見ない。stale_supplements は補いの残りを見る。
        検出の確かめ（2026-12-15）：requires を見ない形・前の章を見ない形にすると、それぞれ「載っていれば知らせない」「後ろの章」の行で落ちる"""
        import book
        data = copy.deepcopy(book.load_book())
        links = {"CH-09": {"s-sd": {"平均→TERM-mean": 1, "変動係数→TERM-cv": 1}}, "CH-05": {"s-data": {"中央値→TERM-median": 1}}}
        self.assertEqual(book.unlisted_requires(data, links), [])   # 平均は by CH-08、変動係数は自分の章、中央値は後ろの第8章
        ch9 = next(x for x in data["chapters"] if x["id"] == "CH-09")
        ch9["requires"] = [r for r in ch9["requires"] if r["concept"] != "TERM-mean"]
        self.assertEqual(book.unlisted_requires(data, links), [("CH-09", "TERM-mean", "CH-08", "s-sd")])
        next(x for x in data["chapters"] if x["id"] == "CH-08")["status"] = "planned"
        self.assertEqual(book.unlisted_requires(data, links), [])

    def test_every_term_has_one_teaching_chapter(self):
        """全部の概念に、教える章（planned を含む）がちょうど1つある（docs/production/11 の Z1）。
        確かめる対象：terms.yaml の全部の概念が、目次のどれか1つの章の teaches にあること。
        想定する故障：概念を足したのに教える章を決めない（手前の表で「どこにも無い物」になる）。2つの章の teaches に同じ概念を書く（同じ説明が2か所）。
        見つけ方：今の原本は通る。予定の章の teaches から1つ外すと「教える章がない」、別の章にも足すと「2つ以上の章」で止まる。
        既存との違い：errors は章が教える概念の前提を見るだけで、教えない概念は見ない。
        検出の確かめ（2026-12-15）：止めを外すと、この試験の2つの壊し方の行で落ちる"""
        import book
        data = copy.deepcopy(book.load_book())
        self.assertEqual(book.term_chapter_errors(set(self.c.terms), data), [])
        # 予定の章（章の欄に teaches を持つ）で壊す。書いた章は節の teaches に移るので、章の名前は決めずに最後の予定の章を選ぶ（issue 946）
        plan = [x for x in data["chapters"] if x.get("status") == "planned" and x.get("teaches")][-1]
        gone = plan["teaches"].pop(0)
        self.assertTrue(any(f"{gone} を教える章がない" in e for e in book.term_chapter_errors(set(self.c.terms), data)))
        plan["teaches"].append("TERM-mean")
        self.assertTrue(any(f"TERM-mean を CH-08・{plan['id']}" in e for e in book.term_chapter_errors(set(self.c.terms), data)))

    def test_every_chapter_has_a_goal(self):
        """全部の章に目標があり、予定の章には中心の問いもある（docs/production/11 の Z2）。
        確かめる対象：goal のない章・question のない予定の章を止めること。
        想定する故障：予定の章を目次に足したが目標を書かない（手前の表で、その章が何を渡すかを決められない）。
        見つけ方：今の原本は通る。予定の章の goal・question を消すと、それぞれの理由で止まる。公開済みの章には question を求めない。
        既存との違い：term_chapter_errors は概念の割り当てを見る。ここは章の目標を見る。
        検出の確かめ（2026-12-16）：止めを外すと、この試験の2つの壊し方の行で落ちる"""
        import book
        data = copy.deepcopy(book.load_book())
        self.assertEqual(book.goal_errors(data), [])
        ch35 = next(x for x in data["chapters"] if x["id"] == "CH-35")
        ch35.pop("goal")
        ch35.pop("question")
        errs = book.goal_errors(data)
        self.assertTrue(any("CH-35：目標（goal）がない" in e for e in errs), errs)
        self.assertTrue(any("CH-35：予定の章の中心の問い" in e for e in errs), errs)
        self.assertFalse(any("CH-10" in e for e in errs), errs)   # 公開済みの章は question がなくてよい

    def test_every_chapter_in_one_block(self):
        """全部の章が、ちょうど1つの塊に入る（docs/production/11 の Z5）。
        確かめる対象：どの塊にも入らない章・2つの塊に入る章・目標のない塊を止めること。
        想定する故障：章を足したのに塊に入れない（外部レビューの束 build/review_pack.py に入らず、塊の通しの確かめから漏れる）。
        見つけ方：今の原本は通る。塊から1章外す・別の塊にも入れる・塊の目標を消す、で理由が1つずつ出る。
        検出の確かめ（2026-12-16）：止めを外すと、この試験の3つの壊し方の行で落ちる"""
        import book
        data = copy.deepcopy(book.load_book())
        self.assertEqual(book.block_errors(data), [])
        a = next(b for b in data["blocks"] if b["id"] == "BLK-A")
        a["chapters"].remove("CH-04")
        self.assertTrue(any("CH-04 がどの塊にも入っていない" in e for e in book.block_errors(data)))
        a["chapters"].append("CH-11")
        self.assertTrue(any("CH-11 が塊 BLK-B にも" in e or "CH-11 が塊 BLK-A にも" in e for e in book.block_errors(data)))
        a["goal"] = ""
        self.assertTrue(any("BLK-A：目標（goal）がない" in e for e in book.block_errors(data)))

    @after_build
    def test_review_pack_separates_answers(self):
        """外部レビューの束（build/review_pack.py）が、問いの答えを本文から抜いて答えの側へ移す（docs/production/11 の Z5）。
        確かめる対象：書き出しの章を本文と答えに分けたとき、答えの toggle の中身が本文に残らず、答えの側にあること。
        想定する故障：初読役・適用役に答えが渡る（役の独立が崩れる。第10章の R10A で起きた形）。
        見つけ方：第10章の書き出しで、章末の問2 の答えの1文が本文になく、答えの側にあることを見る。
        検出の確かめ（2026-12-16）：答えを抜く条件を外すと、本文に答えが残って落ちる
        2026-12-21 に足した：答えだけが指す図は ans_figs に入り、figs に入らない（外部レビュー BLK-B1-09。#971 で chapter_text に
        ans_figs を足したときに、この呼び出しを直していなかった。生成物がないと飛ばす作りのため CI では見つからなかった）。
        検出の確かめ（2026-12-21）：答えの中の図も figs に入れる形に戻すと、FIG-CH11-rv1 が figs に入って落ちる"""
        import json as _json
        import review_pack
        src = generated("site/book/stats2.json")
        ch = next(c for c in _json.loads(src.read_text(encoding="utf-8"))["chapters"] if c["id"] == "CH-10")
        body, ans = review_pack.chapter_text(ch, set(), [], [])
        self.assertIn("偏差平方和は", ans)   # 問2 の答えの1文
        self.assertNotIn("偏差平方和は", body.split("10.7")[-1])
        self.assertIn("02_答え.md", body)
        ch11 = next(c for c in _json.loads(src.read_text(encoding="utf-8"))["chapters"] if c["id"] == "CH-11")
        figs, ans_figs = [], []
        review_pack.chapter_text(ch11, set(), figs, ans_figs)
        self.assertIn("FIG-CH11-rv1", ans_figs)    # 問1 の答えだけが指す表
        self.assertNotIn("FIG-CH11-rv1", figs)

    def test_range_entries_need_a_chapter(self):
        """範囲表の写しの全部の語に、扱う章がある（docs/production/11 の Z1）。
        確かめる対象：扱う章がない語を止め、「扱わない（理由）」は通すこと。
        想定する故障：範囲表の語を章に割り当て忘れる（前は扱う章が空でも通り、161語のうち154語が空のままだった）。
        見つけ方：一時のフォルダに写しを1行ずつ置き、空・扱わない・目次にない章・ある章の4つで止まり方を見る。
        既存との違い：今の range_table は、書いた扱う章の行き先だけを見ていた。
        検出の確かめ（2026-12-15）：空のときの止めを外すと、空の行で落ちる"""
        import tempfile
        import range_table
        rows = [{"no": 1, "語": "a"}, {"no": 2, "語": "b", "扱う章": "扱わない（範囲外の語）"},
                {"no": 3, "語": "c", "扱う章": "CH-99（予定）"}, {"no": 4, "語": "d", "扱う章": "CH-02（予定）"}]
        with tempfile.TemporaryDirectory() as d:
            Path(d, "x.yaml").write_text(yaml.safe_dump(rows, allow_unicode=True), encoding="utf-8")
            orig = range_table.RANGE
            range_table.RANGE = Path(d)
            try:
                errs = range_table.errors(set(self.c.terms))
            finally:
                range_table.RANGE = orig
        self.assertEqual(len(errs), 2, errs)
        self.assertTrue(any("no.1" in e and "扱う章がない" in e for e in errs), errs)
        self.assertTrue(any("no.3" in e and "CH-99 が目次" in e for e in errs), errs)
        self.assertEqual(range_table.errors(set(self.c.terms)), [])

    def test_temae_finds_later_prerequisites(self):
        """手前の表（docs/production/11 の Z3。book.temae）が、予定の章も入れて前提の置き場所の食い違いを出す。
        確かめる対象：章が教える概念の前提が、後ろの章で教えられていれば「後ろの章」、どこでも教えなければ「どこにも無い」、
        補えば「章の中で補う」になること。
        想定する故障：予定の章が errors の外なので、本文を書く前に置き場所の食い違いを見落とす（擬相関 ← 交絡・標準誤差 ← 推定量が Z1 の割り当てに残っていた）。
        見つけ方：相関（擬相関の前提）を後ろの第35章へ移すと「後ろの章」に、teaches から消すと「どこにも無い」に、第12章で補うと「章の中で補う」になる。
        既存との違い：errors は書いた章だけを止める。unlisted_requires は本文の側から見る。
        検出の確かめ（2026-12-16）：状態を前後で分けない形（いつも「前の章」）にすると、この試験の「同じ章」「後ろの章」の行で落ちる"""
        import book
        data = copy.deepcopy(book.load_book())
        lo = [{"from": "stats2:TERM-corr", "to": "stats2:TERM-spurious"}]
        row = lambda d: next(r for r in book.temae(d, lo) if r["概念"] == "TERM-spurious")   # noqa: E731
        self.assertEqual(row(data)["状態"], "同じ章")   # 今は第12章が相関も擬相関も教える
        ch12 = next(x for x in data["chapters"] if x["id"] == "CH-12")
        ch35 = next(x for x in data["chapters"] if x["id"] == "CH-35")
        for sec in [ch12, *(ch12.get("sections") or [])]:   # 書いた章は節ごと、予定の章は章に teaches を持つ
            if "teaches" in sec:
                sec["teaches"] = [x for x in sec["teaches"] if x != "TERM-corr"]
        self.assertEqual(row(data)["状態"], "どこにも無い")
        ch35["teaches"] = list(ch35.get("teaches") or []) + ["TERM-corr"]
        self.assertEqual((row(data)["状態"], row(data)["教える章"]), ("後ろの章", "CH-35"))
        ch12["requires"] = [{"concept": "TERM-corr", "supplement": "（予定）", "why": "x"}]
        self.assertEqual(row(data)["状態"], "章の中で補う")

    def test_words_ledger_notices(self):
        """語と記号の台帳（content/book-words.yaml。docs/production/11 の Z4）の避ける言い方を、本文から知らせる。
        確かめる対象：avoid の正規表現が本文に当たれば知らせ、allow の節と scope の外は知らせないこと。今の原本では0件。
        想定する故障：「標本分散」「不偏標準偏差」のように、本や道具で意味の分かれる呼び名を、説明の所以外で使う（9.5 の注意だけが名前の違いを説明する）。
        見つけ方：台帳の写しで、allow を外す・scope を当たる章にする・当たらない章にする、の3つで知らせ方を見る。
        既存との違い：link_as と語の結びの台帳は、結ぶ先（カード）を見る。ここは結ばない言い方そのものを見る。
        検出の確かめ（2026-12-16）：allow を見ない形にすると、今の原本の0件の行で落ちる"""
        import book
        data = book.load_book()
        ledger = yaml.safe_load(book.WORDS.read_text(encoding="utf-8"))
        self.assertEqual(book.words_notices(data, ledger), [])
        w = copy.deepcopy(ledger)
        av = next(a for x in w["words"] for a in x.get("avoid") or [] if a["re"] == "標本分散")
        av["allow"] = []
        self.assertTrue(any("CH-09" in e and "標本分散" in e for e in book.words_notices(data, w)))
        av["scope"] = ["CH-08"]
        self.assertEqual(book.words_notices(data, w), [])
        av["scope"] = ["CH-09"]
        self.assertTrue(book.words_notices(data, w))

    def test_number_that_is_a_value_is_not_a_section(self):
        """節でない小数を節の番号と読まない（独立審査 2026-12-14 の C9：「残りの平均は9.9、」を節として止めた）。
        想定する故障：参照を広く読むと、値の小数で build が止まる。見つけ方：値の形（前が「は・＝・約」、後ろが単位・演算・上付き）を足しても止まらない"""
        for md in ["残りの平均は9.9、", "＝9.25で", "約9.9の", "9.9人の", "1.05⁴倍", "9.9÷2"]:
            with self.subTest(md):
                self.assertFalse([e for e in self._errs(None, lambda t, md=md: t + "\n" + md + "\n") if "節が第" in e])

    def test_silent_counts(self):
        """止めが黙って飛ばす所を数で出す（独立審査 2026-12-14・issue 868）。
        想定する故障：止めの外に落ちた文が増えても、build の出力が変わらない（数が固定の文字・数え方が別の物を数える）。
        見つけ方：本文に、照らさない形（途中の式の1段目）・答えの節でない小数を1つずつ足すと、その行の数が1つ増える。
        「四分位範囲は」は「範囲は」として数えない（前は範囲と照らす所に入っていた）。
        検出の確かめ（2026-12-14）：silent_counts の数え方の行を外すと、増えるはずの行で落ちることを見た"""
        import re as _re

        def counts(md=None):
            self._errs(None, (lambda t: t + md) if md else None)
            return self.book.silent_counts(self.c, self.book.load_book())

        def num(line, key):
            return int(_re.search(key + r" (\d+)", line).group(1))
        base = counts()
        # 今の数を固定する（増えたら落ちる。数を変える直しは、その数を見て、ここを同じ PR で書き直す。独立審査その2の S1C-07・10 §0 の型4）
        # {{val}} の総数は本文を書くたびに動くので固定しない（固定するのは、照らした・照らさなかった数）
        self.assertEqual([_re.sub(r"\{\{val\}\} \d+ のうち", "{{val}} N のうち", x) for x in base[:2]], [
            # 43・28：第10章の「平均は{{val}}」などの4か所を照らした（照らさなかった数は変わらない。issue 890）
            # 45・30：第2章 2.1 の「平均は{{val}}%」の2か所（入口の問いと、答え方の例）を照らした（issue 904。照らさなかった数は変わらない）
            # 47・17：第4章 4.3・4.5 の「合計は{{val}}×…」などの途中の式の1段目の2か所（照らした数は変わらない。issue 902）
            # 49・19：第11章 11.1 の問の答えの「行の合計は{{val}}＋…」「列の合計は{{val}}＋…」の2か所（足し算の1段目。和は答えの検算 o_ch11_tally が別に数える。issue 945）
            # 52・33：第12章の「平均は{{val}}」などの3か所を照らした（照らさなかった数は変わらない。issue 946）
            # 55・36：第14章の「平均は{{val}}」の2か所を照らした（issue 948）
            # 53・34：第13章の「平均は{{val}}」の1か所を照らした（照らさなかった数は変わらない。issue 947）
            # 56・37：第15章 15.4 の「5店の平均は{{val}}個」の1か所を照らした（照らさなかった数は変わらない。issue 1034）
            # 57・20：第17章 17.1 の「90%と5%の平均は{{val}}%」の1か所（2つの割合の平均で、データの列がない。47.5 と目で確かめた。issue 1036）
            # 66・29：第18章の9か所（期待値・標準偏差・分散の和の計算で、データの列がない。18.2 の合計1300円、18.4 の3倍・70円、答えの6か所は答えの照らし o_ch18_… が別の道で数える。issue 1037）
            # 67・30：第19章 19.6 の「B(20, 0.5)は…分散は{{val}}」1か所（分布の式の計算で、データの列がない。20×0.5×0.5＝5 と目で確かめた。issue 1108）
            "統計量の語と式（stat_words）：{{val}} N のうち、語のすぐ後ろの形 67、照らした 37。照らさなかった 30："
            "単位を替えた値（式の最後が定数の×・÷） 3・合計・最大・最小が1つのデータの関数でない（仮の場面の計算など） 4・"
            "式のデータが1つでない 11・途中の式の1段目（すぐ後ろが÷・＝など） 12",
            # 29：第10章の折りたたみ・答えの節の番号（10.1 の「（9.4）」、10.7 の答えの「（10.3）」「（10.4）」×2「（10.6）」。issue 890・R10A-05）
            # 30：第3章 3.1 の問の答えの「（3.2）」（issue 903）。32：第2章の答えの節の番号2か所（2.3・2.5。issue 904）
            # 34：外部レビュー BLK-A 第3版の直しで、答えの中の節の番号が2か所増えた（2.3 の問・3.4 問3。issue 901）
            # 35：外部レビュー BLK-A6-37 の直しで、3.1 の問の答えの指し先に「3.1の表の3行目」が増えた（issue 901）
            # 36：BLK-A8-02 の直しで、3.4 問1 の答えに「（3.1）」が増えた
            # 39：第12章の答えの節の番号3か所（12.8 問3 の「12.4の」「12.5の」など。issue 946）
        # 40：13.8 問1 の答えの「値下げの例（13.5）」（issue 947）
        # 47：7.8 の答え2つの「折れ線グラフ（第14章14.1）」（公開の前に「後の章」を章の番号にした。issue 944）
        # 49：4.6・4.7 の答えの「（第2章2.2）」2か所（公開中の章の指し先を節の番号まで書いた）
        # 48：3.1 の問の答えの「3.1の表の3行目」を「上の表の3行目」にした（自分の節を指すリンクは、押すと戻れない。issue 1042）
        # 49：16.7 の畳んだ例の「枝を掛け、道を足して（16.6）」1か所（節の番号で、数ではない。issue 1035）
            # 50：18.9 の答え(4)の「気温の例（18.6）」1か所（節の番号で、数ではない。issue 1037）
            "答えの中で節の番号として数から外した所（strip_refs）50、そのうち教科書にない節の番号 0"])
        now = counts("\n平均は{{val:sum(buy10)}}÷{{val:len(buy10)}}。\n")
        self.assertEqual(num(now[0], "途中の式の1段目（すぐ後ろが÷・＝など）"), num(base[0], "途中の式の1段目（すぐ後ろが÷・＝など）") + 1)
        now = counts("\n::: check 問\nいくつ。\n:::\n::: toggle 答え\n9.30の例。\n:::\n")
        self.assertEqual(num(now[1], "そのうち教科書にない節の番号"), num(base[1], "そのうち教科書にない節の番号") + 1)
        now = counts("\n四分位範囲は{{val:max(buy10)}}。\n")
        self.assertEqual(num(now[0], "語のすぐ後ろの形"), num(base[0], "語のすぐ後ろの形"))

    def test_term_used_before_its_section_is_noticed(self):
        """語の順（照らし表の順5）：節の teaches の語を、教える節より前の節で使うと知らせる。止めない。
        教える節を番号で指す行・「次の節」と言う行は予告として数えない（今の原本は章の頭の案内の節だけが当たる）。
        想定する故障：9.4 で、9.6 で教える「変動係数」を説明なしに使う。検出の確かめ（2026-12-13）：order_notices が前の節を見ない
        （range(i) を空にする）と、知らせる1つで落ちることを見た"""
        self._errs()
        base = set(self.book.order_notices(self.c, self.book.load_book()))
        for md, hit in (("変動係数で比べる。", True), ("（9.6の変動係数で比べる）", False), ("次の節の変動係数で比べる。", False)):
            with self.subTest(md):
                self._errs(None, lambda t, md=md: t + "\n" + md + "\n")
                now = set(self.book.order_notices(self.c, self.book.load_book())) - base
                self.assertEqual(any("TERM-cv" in x and "s-sd" in x for x in now), hit, now)

    def test_stat_word_matches_its_expression(self):
        """文の言う統計量と式を別の計算で照らす（issue 855。外部の X9）。
        想定する故障：「中央値は」の式が平均を指す・範囲の式が最大値だけを指す。止めない側：途中の式の1段目（平均は 合計÷個数）、
        n−1 の標準偏差、round で丸めた不偏分散、替えた値と組む式。
        検出の確かめ（2026-12-13）：stat_words.errors を呼ばないと、止まる2行で落ちることを見た"""
        stops = [("中央値は{{val:mean(buy10)}}千円。", "「中央値は」の数 4"), ("範囲は{{val:max(q5)}}。", "「範囲は」の数 10"),
                 ("データの標準偏差は{{val:round(statistics.stdev(q5), 2)}}。", "「データの標準偏差は」の数"),   # n−1 で割った値（S1-07）
                 # 合計・最大・最小（外の試験の点検 2026-12-13 の N03：合計を max にしても通った）
                 ("合計は{{val:max(buy10)}}千円。", "「合計は」の数 17"), ("いちばん多い人は{{val:min(buy10)}}千円。", "「いちばん多い人は」の数")]
        for md, want in stops:
            with self.subTest(md):
                errs = self._errs(None, lambda t, md=md: t + "\n" + md + "\n")
                self.assertTrue(any(want in e for e in errs), errs[:3])
        passes = ["平均は{{val:sum(q5)}}÷{{val:len(q5)}}＝{{val:mean(q5)}}。", "標準偏差は{{val:statistics.stdev(q7a)}}。",
                  "不偏分散は{{val:round(sum((x - mean(buy10)) ** 2 for x in buy10) / (len(buy10) - 1), 2)}}。",
                  "平均は{{val:(sum(buy10) - max(buy10) + buy10_small) / len(buy10)}}。", "中央値は{{val:median(buy10)}}。",
                  "合計は{{val:sum(buy10)}}千円、いちばん多い人は{{val:max(buy10)}}千円。", "四分位範囲は{{val:max(buy10)}}。",
                  "全員が最小なら、合計は{{val:min(buy10) * len(buy10)}}千円。"]   # 仮の場面の計算は照らさない
        errs = self._errs(None, lambda t: t + "\n" + "\n".join(passes) + "\n")
        self.assertEqual(errs, [])

    def test_table_cells_with_tokens_and_math_are_not_columns(self):
        # 部品の書式（{{val:…|.1f}}）・式・結んだ語の中の | を列に数えない（今の第7章の表で誤って当たった）
        self.assertEqual(self.book._cols("| a | {{val:x|.1f}} | $|x|$ |"), 3)

    def test_answer_new_numbers(self):
        # 答えに問いにない手書きの数を拾う（tests/test_answers.py が、この数のある問いを計算し直しの一覧に求める。issue 846）。
        # 章・節の番号（第8章8.2・（9.6））と 0・1 は数えない。止めはしない（章の道は通る）
        md = "\n::: check 問X {#q90}\n2つの値。\n:::\n\n::: toggle 答え\n7になる（9.6）。第8章8.2も見る。1つ。\n:::\n"
        # 足した問いの印 q90 は台帳にない（第9章は公開した章なので、台帳の止めが当たる）。ここで見るのは答えの数の止めがないことだけ
        self.assertEqual([e for e in self._errs(None, lambda t: t + md) if "book-qids.json" not in e], [])
        self.assertEqual(self.book.answer_new_numbers("問X\n2つの値。", "7になる（9.6）。第8章8.2も見る。1つ。"), {"7"})

class TestLinkLock(unittest.TestCase):
    """結んだ語の台帳（docs/book-links.json。06 §8・独立審査 2026-12-14 の R9C-01・02・issue 868）。
    確かめる対象：節の「語→概念」の数が台帳と違えば build が止まる（増えた＝見ていない新しい結び。減った＝台帳が古く、あとで結び直しても
    通る穴になる。減った方も止めるのは独立審査その2の S1C-06・2026-12-14）。
    想定する故障：直した文に新しく入った語（「平均」「倍率」）が、字の一致で別の量のカードを開いても通る（3回続いた）。
    見つけ方：台帳と書き出しの結びの数を節ごとに比べる。検出の確かめ（2026-12-14）：第9章の R9C-01・02 の直しを戻すと
    「倍率→TERM-growth（0→1）」「平均→TERM-mean（2→3）」で止まることを見た
    既存との違い：TestBookTerms は辞書の重なりと結び方。ここは「見ていない新しい結び」を残さないこと"""

    def test_ledger_must_equal_output(self):
        import json as _json

        import book_terms
        data = {"chapters": [{"id": "CH-09", "status": "draft", "sections": [{"id": "s-x", "blocks": [
            {"t": "md", "md": "[[stats2:TERM-mean|平均]]と[[stats2:TERM-growth|倍率]]"}]}]}]}
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "book-links.json"
            f.write_text(_json.dumps({"CH-09": {"s-x": {"平均→TERM-mean": 1}}}), encoding="utf-8")
            book_terms.LINKS = f
            self.addCleanup(setattr, book_terms, "LINKS", None)
            self.assertEqual(book_terms.link_lock_errors(data), ["CH-09 s-x：新しく結んだ「倍率→TERM-growth」（0→1）"])
            f.write_text(_json.dumps(book_terms.link_counts(data) | {"CH-08": {"s-y": {"範囲→TERM-range": 2}}}), encoding="utf-8")
            self.assertEqual(book_terms.link_lock_errors(data), ["CH-08 s-y：台帳より減った「範囲→TERM-range」（2→0）"])
            f.write_text(_json.dumps(book_terms.link_counts(data)), encoding="utf-8")
            self.assertEqual(book_terms.link_lock_errors(data), [])


class TestCalcErrorIsPlaced(unittest.TestCase):
    """部品の式の計算の誤り（0で割るなど）は、場所と式を言う ValueError になる（独立審査 2026-12-14 の R9C-07：体重の平均を0にすると、
    データの条件の文より先に ZeroDivisionError の跡で落ちた）。build.main は load_course の ValueError を受け、データの条件を先に出す。
    想定する故障：跡で落ち、どのデータの条件が崩れたかが出ない。検出の確かめ（2026-12-14）：_calc の except を外すと落ちる"""

    def test_zero_division(self):
        import datasets
        for t in ["{{val:1 / (2 - 2)}}", "a{{val:1 / 0}}b"]:
            with self.assertRaises(ValueError, msg=t) as cm:
                datasets.expand_text(t, "場所")
            self.assertIn("場所", str(cm.exception))
        with self.assertRaises(ValueError):
            datasets.resolve({"x": "{{val:1 / 0}}"}, "場所")


@after_build
class TestBookComplete(unittest.TestCase):
    """画面の候補の試験に渡す教科書の生成物が、原本の章と節をすべて持つ（build/book_complete.py。外の試験の点検 2026-12-13 の A12）。
    想定する故障：生成物がない・章や節が落ちても、screen_tests.sh が段を飛ばす／候補の試験が生成物から期待を作って通る。
    見つけ方：今の生成物では空。章を1つ消す・節を1つ消す・ファイルがない、で理由が1つずつ出る"""

    def test_missing(self):
        import json as _json

        import book_complete
        src = generated("site/book/stats2.json")
        data = _json.loads(src.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "b.json"
            f.write_text(_json.dumps(data), encoding="utf-8")
            self.assertEqual(book_complete.missing(f), [])
            gone = data["chapters"].pop(0)["id"]
            cut = next(ch for ch in data["chapters"] if ch.get("sections"))   # 予定の章（planned）は節を持たないので、節のある章で見る
            cut["sections"].pop()
            f.write_text(_json.dumps(data), encoding="utf-8")
            e = book_complete.missing(f)
            self.assertIn(f"生成物に章 {gone} がない", e)
            self.assertTrue(any(x.startswith(f"生成物の {cut['id']} に節") for x in e), e)
            self.assertIn("がない", book_complete.missing(Path(d) / "none.json")[0])


class TestNoPersonalInSite(unittest.TestCase):
    """公開サイト（out/site）に個人の記録の置き場が出ない（CLAUDE.md 守ること 4。外の試験の点検 2026-12-13 の A13。issue 976）。
    止めは build/site_private.py（build.py の最後と deploy_site.sh が、実物の out/site に当てる）。ここは、その検査器が見逃さないことを一時のフォルダで確かめる。
    想定する故障：公開サイトの生成に Notion の設定を読む所ができ、個人の記録の場所（personal_root）が公開物に出る。
    見つけ方：一時のフォルダに、id のない公開物（対照）と、id を置いた公開物（設定の形・ハイフンあり・大文字・走査の種類を限らない .md）を作る。
      設定の鍵がないとき・公開物のフォルダがないときは、通さずに理由を出す。id が空（配布先）は通す。
    既存との違い：前はこの試験が実物の out/site を読み、生成物がないと飛ばした（CI では毎回）。鍵の名前が変わっても飛ばした。
    検出の確かめ（2026-12-22）：forms からハイフンありの形を外す・errors の鍵の確かめを外す、でそれぞれの行が落ちる
    確かめられないこと：符号化した id、個人の記録そのものの形（原本にないので）"""

    PID = "0123456789abcdef0123456789abcdef"

    def _errs(self, files: dict, cfg: dict | None = None):
        import site_private
        with tempfile.TemporaryDirectory() as d:
            for name, text in files.items():
                f = Path(d) / name
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(text, encoding="utf-8")
            return site_private.errors(Path(d), {"personal_root": self.PID} if cfg is None else cfg)

    def test_detects_every_form(self):
        self.assertEqual(self._errs({"book/a.json": '{"goal": "読み終えたら言えること"}', "index.html": "<p>0123</p>"}), [])
        hyphen = "01234567-89ab-cdef-0123-456789abcdef"
        for name, text in {"book/a.json": f'{{"goal": "https://app.notion.com/p/{self.PID}"}}', "x.html": f"<a href='https://www.notion.so/{hyphen}'>",
                           "fig/a.svg": f"<!-- {self.PID.upper()} -->", "notes.md": self.PID}.items():
            e = self._errs({name: text})
            self.assertEqual(len(e), 1, name)
            self.assertIn(f"{name} に personal_root の id が出ている", e[0])

    def test_missing_key_or_site_stops(self):
        self.assertTrue(any("personal_root がない" in e for e in self._errs({"a.json": "{}"}, {"personal_page": self.PID})))
        self.assertEqual(self._errs({"a.json": self.PID}, {"personal_root": ""}), [])   # 配布先の設定（空）：照らす id がない
        import site_private
        with tempfile.TemporaryDirectory() as d:
            self.assertTrue(any("がない" in e for e in site_private.errors(Path(d) / "none", {"personal_root": self.PID})))

    def test_real_config_has_the_key(self):
        cfg = yaml.safe_load((ROOT / "publish" / "notion.yaml").read_text(encoding="utf-8"))
        self.assertIn("personal_root", cfg)


class TestProofUses(unittest.TestCase):
    """証明の段の uses（外の試験の点検 2026-12-13 の B07：止める所はあるが、壊して確かめる試験がなかった）。
    確かめる対象：uses に挙げた主張は、ある・自分でない・grounds の claim にも挙げてある。
    想定する故障：証明が別の主張に頼るのに、根拠の一覧（grounds）に出ず、画面の根拠から辿れない。
    見つけ方：CLM-1 の grounds の source.uses に、(1) grounds に挙げていない CLM-2、(2) ない主張、(3) 自分 を足すと、それぞれの理由で止まる。
    対照：CLM-2 を uses と grounds の両方に書くと止まらない"""

    def _errs(self, edit):
        import copy as _copy
        from unittest import mock

        import network
        from model import load_course
        claims = _copy.deepcopy(network.load_claims())
        edit(next(cl for cl in claims if cl["id"] == "CLM-1"))
        with mock.patch.object(network, "load_claims", lambda: claims):
            return [e for e in network.v2_source_errors(load_course()) if "CLM-1 の証明の段" in e]

    def _src(self, cl):
        g = next(g for g in cl.get("grounds") or [] if g.get("source"))
        return g["source"].setdefault("uses", [])

    def test_uses(self):
        self.assertEqual(self._errs(lambda cl: None), [])
        self.assertEqual(self._errs(lambda cl: self._src(cl).append("CLM-2")),
                         ["claims.yaml：CLM-1 の証明の段で CLM-2 を使うなら、grounds に claim: CLM-2 も挙げる"])
        self.assertIn("自分以外の主張にない", " ".join(self._errs(lambda cl: self._src(cl).append("CLM-999"))))
        self.assertIn("自分以外の主張にない", " ".join(self._errs(lambda cl: self._src(cl).append("CLM-1"))))

        def both(cl):
            self._src(cl).append("CLM-2")
            cl["grounds"].append({"claim": "CLM-2"})
        self.assertEqual(self._errs(both), [])


class TestExactOneSource(unittest.TestCase):
    """割り切れるかの判定の正本（build/rounding.py。独立審査 2026-12-14 の R9C-03・issue 868）。
    確かめる対象：表示（_fmt0）・知らせ（data_claims）・データの条件の式・検算の式が、同じ exact で割り切れるかを決める。
    想定する故障：条件の式が round(x, k) != x を浮動小数のまま比べ、√7.84（2.8000000000000003）を割り切れないと読んで
    1, 2, 5, 5, 9 を通し、「√7.84≒2.8」と書き出す。別の所に自分の許しの判定を書き足して、3か所に戻る。
    見つけ方：(1) exact が計算の誤差を割り切れると読み、本当の差は残す。(2) round の前と後を比べる式は _guard が止める。
    (3) 3つの道が同じ関数を呼ぶ（別の判定を書き足すと落ちる）。
    既存との違い：TestRounding は丸め方と「＝」、TestReviewVariants の R9C-03 はその q5 の組。
    検出の確かめ（2026-12-14）：datasets.yaml の q5 の条件を前の形（round(…, 2) != …）に戻すと (2) が止め、_guard の分岐を外して戻すと
    R9C-03 の組が止まらずに落ちた"""

    def test_exact(self):
        from fractions import Fraction

        from rounding import exact
        self.assertTrue(exact((39.2 / 5) ** 0.5, 1))        # √7.84 は 2.8000000000000003
        self.assertTrue(exact(0.1 + 0.2, 1))
        self.assertFalse(exact(2.3449999996, 2))
        self.assertFalse(exact(10 / 3, 3))
        self.assertTrue(exact(Fraction(7, 4), 2))
        self.assertFalse(exact(Fraction(1, 3), 9))
        with self.assertRaises(ValueError):
            exact(True)

    def test_round_self_compare_stops(self):
        from model import _guard
        # 比べの形を替えても止める（独立審査その2の S1C-05：前は「＝・≠ の1つの比べの両辺」だけを見て、abs(…) < 1e-9 と連なりは通った）
        for e in ["x == round(x)", "round(x, 2) != x", "round(s ** 0.5, 2) != s ** 0.5", "round(a / b) == a / b",
                  "abs(round(x, 1) - x) < 1e-9", "x <= round(x, 2) <= x", "round(f(x), 1) - f(x) == 0"]:
            with self.assertRaises(ValueError, msg=e):
                _guard(e)
        for e in ["exact(x, 2)", "round(x, 2) == 0.32", "round(a) != round(b)", "round(x) ** 2 == y", "x > 0 and round(x, 1) == 2.3"]:
            _guard(e)

    def test_one_source(self):
        import data_claims
        import datasets
        import figures
        import model
        import rounding
        self.assertIs(data_claims._exact, rounding.exact)
        self.assertIs(data_claims._tie, rounding.tie)
        self.assertIs(model.CHECK_ENV["exact"], rounding.exact)
        self.assertIs(datasets.exact, rounding.exact)
        self.assertIs(figures.exact, rounding.exact)


class TestRounding(unittest.TestCase):
    """丸めて書く数（第7章の G4 の R7-G4-01 と自己レビュー。2026-12-08）。
    確かめる対象：小数第 n 位への丸めが四捨五入（半分は切り上げ）で、丸めて変わる値を「＝」で結んだ文で展開が止まる。正確な値・「≒」は通る。
    想定する故障：3.755 が 3.75 と出る（四捨五入は 3.76）。7÷30＝0.233 と書いて、等しくない2つを等号で結ぶ。
    既存との違い：TestTextAssumptions は書式なしの割り切れない数を見る。ここは書式を付けた数の丸め方と等号"""

    def test_half_up(self):
        import datasets
        for t, want in [("{{val:751 / 200|.2f}}", "3.76"), ("{{val:0.125|.2f}}", "0.13"), ("{{val:2.5|.0f}}", "3"), ("{{val:1 / 3|.2f}}", "0.33"),
                        ("{{val:0.1 + 0.2|.1f}}", "0.3"), ("{{val:9 / 20|.2f}}", "0.45"), ("{{val:0 - 0.125|.2f}}", "−0.13"), ("{{val:28|.1f}}", "28.0"),
                        ("{{val:2.3449999996|.2f}}", "2.34"), ("{{val:3.7549999999999994|.2f}}", "3.76")]:
            self.assertEqual(datasets.expand_text(t, "t"), want, t)

    def test_equal_sign(self):
        import datasets
        for t in ["7÷30≒{{val:7 / 30|.3f}}", "9÷20＝**{{val:9 / 20|.2f}}**", "約 {{val:10 / 3|.2f}}"]:
            datasets.expand_text(t, "t")
        for t in ["7÷30＝{{val:7 / 30|.3f}}", "10÷30＝**{{val:10 / 30|.2f}}**", "＝{{val:751 / 200|.2f}}"]:
            with self.assertRaises(ValueError, msg=t):
                datasets.expand_text(t, "t")

    def test_equal_sign_with_round_in_expression(self):
        """式の全体を round(…, n) で丸めた数も、丸めて変わるなら「＝」で止める（issue 853。照らし表の M07：書式の形だけを見ていて、
        9.4 の「≒**{{val:round(…, 2)}}千円**」を「＝」にしても通った）。丸めても変わらない・式の一部だけの round・「≒」は通る。
        検出の確かめ（2026-12-13）：_round_guard の round の分岐を外すと、下の止まるべき3つで落ちる"""
        import datasets
        for t in ["√2≒{{val:round(2 ** 0.5, 2)}}", "＝{{val:round(9 / 20, 2)}}", "＝{{val:round(3.0)}}",
                  "＝{{val:round(10 / 3, 2) * 0 + 1}}"]:
            datasets.expand_text(t, "t")
        for t in ["√2＝{{val:round(2 ** 0.5, 2)}}", "＝**{{val:round(sum([1, 2]) / 7, 3)}}**", "＝{{val:round(10 / 3)}}"]:
            with self.assertRaises(ValueError, msg=t):
                datasets.expand_text(t, "t")


class TestTextAssumptions(unittest.TestCase):
    """例題データの「文章が成り立つ条件」（#719 の R-03）。
    確かめる対象：データを替えて、偶数個・最頻値が1つ・最大値が1つ・右に裾の条件が崩れると止まり、割り切れない数を書式なしで書くと止まる。
    想定する故障：数は自動で替わるが「偶数個なので真ん中2つの平均」などの文がそのまま残り、意味が壊れる。
    既存との違い：TestDatasets は数がいっしょに替わることを見る。ここは文の前提が崩れたことを見つけるか"""

    def _errs(self, values, name="buy10", key="values"):
        import datasets
        tmp = Path(tempfile.mkdtemp()) / "datasets.yaml"
        src = load_yaml(datasets.PATH)
        src[name][key] = values
        tmp.write_text(json.dumps(src, ensure_ascii=False), encoding="utf-8")
        old = datasets.PATH
        datasets.PATH = tmp
        datasets.datasets.cache_clear()
        try:
            return datasets.assumption_errors()
        finally:
            datasets.PATH = old
            datasets.datasets.cache_clear()

    def test_now_ok(self):
        import datasets
        self.assertEqual(datasets.assumption_errors(), [])

    def test_each_change_is_caught(self):
        cases = {
            "偶数個": [1, 1, 2, 2, 2, 3, 3, 4, 17],             # 9個
            "最頻値が1つ": [1, 1, 1, 2, 2, 2, 3, 4, 5, 17],     # 1 と 2 が3回ずつ
            "いちばん大きい値が1人だけ": [1, 1, 2, 2, 2, 3, 3, 4, 17, 17],
            "平均が中央値より右": [1, 13, 14, 14, 14, 15, 15, 16, 16, 17],  # 平均 ＜ 中央値
        }
        for why, vals in cases.items():
            with self.subTest(why):
                self.assertTrue(any(why in e for e in self._errs(vals)), (why, self._errs(vals)))

    def test_other_texts_are_guarded(self):
        """外部レビュー v0.4 の M-T04・M-T05（#719）：数は替わっても文が偽になる変更を止める"""
        cases = [
            ("alloc3", "values", [1, 2, 3], "どの値とも違う"),          # 平均 2 がデータの中にある
            ("five_top", "value", 0, "さらに大きくする"),               # 変更の向きが逆
            ("four", "values", [1, 2, 9, 10, 11, 12], "4つ"),          # 個数が変わる
            ("twin", "values", [10, 10, 90, 90, 90, 10], None),        # 並びだけ違う：成り立つ（止めない）
            ("wgroup_n", "values", [300, 100], "強く効く"),             # 人数の多い店が入れ替わる
        ]
        for name, key, v, why in cases:
            with self.subTest(name):
                errs = self._errs(v, name, key)
                if why is None:
                    self.assertEqual(errs, [])
                else:
                    self.assertTrue(any(name in e and why in e for e in errs), errs)

    def test_unrounded_value_needs_format(self):
        import datasets
        with self.assertRaises(ValueError):
            datasets.expand_text("{{val:10/3}}")
        self.assertEqual(datasets.expand_text("{{val:10/3|.1f}}"), "3.3")



# 確かめる対象：教科書の組版の決まりの検査と直し（build/typography.py。#762）。
# 想定する故障：機械の直しが囲みの行（::: def 題）・式（$…$・$$…$$）・数の部品の中を壊す（2026-12-09 に「::: def算術平均」にした）。
#   引用「> 」・和字と数字の間の空白を見逃す。「」の中の札の空白や、x₁ のあとの空白（画面の自動の空きが掛からない字）を誤って止める。
# 見つけ方：小さな原稿を直して、壊してはいけない所がそのままか、直すべき所が直ったかを見る。判定は止める・止めないの数で見る。
# 既存のテストとの違い：build の全体（第8章などの原稿）は「今の原稿で止まらない」しか見ない。ここは直しの壊し方と、判定の境目を見る。
# 検出の確かめ（2026-12-09）：fix_text の囲みの行の分岐を外すと test_fix_keeps_box で落ち、直しを前の別の正規表現に戻すと
#   test_fix_agrees_with_lint で落ちることを見た
class TestTypography(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(ROOT / "build"))
        import typography
        self.T = typography

    def test_fix_keeps_box(self):
        src = "::: def 算術平均\nn 個の値の合計を n で割る。\n:::\n::: toggle Excel・R・Python で確かめる\n:::"
        out = self.T.fix_text(src)
        self.assertIn("::: def 算術平均", out)
        self.assertIn("n個の値の合計をnで割る。", out)
        self.assertIn("::: toggle Excel・R・Pythonで確かめる", out)

    def test_fix_keeps_math_and_tokens(self):
        src = "平均 $\\bar{x}$ は {{val:mean(a)}} 日。\n$$\nL = 2 個\n$$\nx₁ から {{val:a[0]}} 万円"
        out = self.T.fix_text(src)
        self.assertIn("平均 $\\bar{x}$ は", out)          # 式の前後の空白は残す
        self.assertIn("は{{val:mean(a)}}日。", out)        # 数の部品の前後の空白は消す
        self.assertIn("L = 2 個", out)                    # 別行の式は触らない
        self.assertIn("x₁ から{{val:a[0]}}万円", out)      # x₁ のあとの空白は残す

    def test_code_fence_untouched(self):
        # コードの塊（```。issue 760）の中は、和字と欧字の間の空白も検査・直しの外（コピーして動く形のまま）
        src = "```python\nprint(1)  # 平均 x\n```"
        self.assertEqual(self.T.fix_text(src), src)
        self.assertEqual(self.T.lint(src, "x"), ([], []))

    def test_fix_agrees_with_lint(self):
        # 2026-12-09（#768 の再構築で実測）：直しが「」の中の札の空白を消し、和字どうしの空白を残していた。直しは検査と同じ判定を使う
        self.assertEqual(self.T.fix_line("帯グラフに「B店 徒歩 50%」とあった。"), "帯グラフに「B店 徒歩 50%」とあった。")
        self.assertEqual(self.T.fix_line("和字 どうし"), "和字どうし")
        # 公開中の全部の章で：1回直せば検査の T2 が残らず、もう1回直しても変わらない
        for f in self.T.chapter_files():
            once = self.T.fix_text(f.read_text(encoding="utf-8"))
            self.assertEqual(self.T.fix_text(once), once, f)
            err, _ = self.T.lint(once, str(f))
            self.assertFalse([e for e in err if "T2" in e], f)

    def test_subq_in_sentence_warns(self):
        # 文の途中の小問の番号は、画面で1問ずつの行に分かれない（11.1 の問い。渡辺さん 2026-12-29）。前の問いを指す番号では知らせない
        warn = lambda s: [w for w in self.T.lint(s, "t")[1] if "T5" in w]  # noqa: E731
        self.assertEqual(len(warn("この表で、(1) 行の合計、(2) 列の合計を答えよ。")), 1)
        self.assertEqual(len(warn("この数を、(a) 報告するときと、(b) 見込むときで比べよ。")), 1)
        self.assertEqual(warn("(1) 行の合計はいくつか。(2) 前の月と比べて、(1) の値は大きいか。(3) (2) のうち、(1) と同じものはどれか。"), [])

    def test_lint_stops_and_passes(self):
        err, _ = self.T.lint("> 問い\n20 日の売上\n。（1） 答え", "t")
        self.assertEqual(len(err), 3)
        err, _ = self.T.lint("「B店 徒歩 50%」とあった。\nとても不満（1）の人\n平均 $\\bar{x}$ は", "t")
        self.assertEqual(err, [])

    def test_lint_bold(self):
        _, warn = self.T.lint("それは**とても大事なことであり、忘れてはいけない**ことである。", "t")
        self.assertEqual(len(warn), 1)
        _, warn = self.T.lint("**要点の1文である。** 続き\n値を**階級**という。\n::: def 平均\n**算術平均**という。\n:::", "t")
        self.assertEqual(warn, [])


# 確かめる対象：教科書のコピーして動く式・コード（build/bookcode.py。issue 760）を動かして、結果の行と照らすこと。
# 想定する故障：Excel・R の関数の表の実装が違う（.INC と .EXC、不偏と標本の分散を取り違える）・結果がずれても通す・
#   表にない関数や読めない形を黙って通す・Python が止まっても通す・塊の行（=> の結果）が code に混ざる。
# 見つけ方：定義から手で出せる小さなデータ（1〜5）の値と、わざとずらした結果。
# 既存のテストとの違い：build の全体は「今の原稿の塊が通る」しか見ない。ここは照らす側が誤りを見つけられるかを見る。
# 検出の確かめ（2026-12-09）：_q6 を _q7 と同じ式にすると test_excel_r_table で落ち、_shown を桁の丸めに戻す・_q7 の
#   範囲の確かめを外すと test_mismatch_stops で落ち、8.5 の Excel の2行目を PERCENTILE.EXC にすると test_samples で
#   落ちることを見た。形の確かめ（_check_shape）を外すと test_spread_table で落ちることを見た
class TestBookCode(unittest.TestCase):
    def setUp(self):
        import bookcode
        self.B = bookcode

    def test_samples(self):
        # 本文の見本を、期待値と独立に手で決めた値で固定する（外部レビュー 2026-12-09：各塊は自分の結果の行とだけ照らすので、
        # 方式の取り違えや言語欄の欠けは見えない。書き出しでは結果の行を外すので、ここで原稿から確かめる）。
        # 購入額 1,1,2,2,2,3,3,4,5,17：平均＝40/10、中央値＝5番目と6番目の平均＝(2＋3)/2、
        # 0.75分位点は 7.75番目＝3＋0.75×1＝15/4、0.9分位点は 9.1番目＝5＋0.1×12＝31/5
        import re as _re
        from fractions import Fraction as F
        from datasets import expand_text
        cases = {
            "CH-08/s-mean.md": ([F(4)], {"excel": ["4"], "r": ["4"], "python": ["4.0"]}),
            "CH-08/s-median.md": ([F(5, 2)], {"excel": ["2.5"], "r": ["2.5"], "python": ["2.5"]}),
            "CH-08/s-quantile.md": ([F(15, 4), F(31, 5)], {k: ["3.75", "6.2"] for k in ("excel", "r", "python")}),
            # 範囲＝17−1。偏差平方和＝9×2＋4×3＋1×2＋0＋1＋169＝202。データの分散 202/10、標準偏差 √20.2＝4.494…→4.49、
            # 不偏分散 202/9＝22.44…→22.44、その平方根 4.737…→4.74（丸めは式・コードの中の ROUND・round）
            # 幾何平均：2 と 8 の積 16 の平方根
            "CH-08/s-kinds.md": ([F(4)], {"excel": ["4"], "r": ["4"], "python": ["4.0"]}),
            # 最頻値：2 が3回でいちばん多い（ほかは2回以下）。R は文字 "2"、Python は並び [2] で出る
            "CH-08/s-mode.md": ([F(2)], {"excel": ["2"], "r": ['"2"'], "python": ["[2]"]}),
            "CH-09/s-range.md": ([F(16)], {k: ["16"] for k in ("excel", "r", "python")}),
            "CH-09/s-sd.md": ([F(202, 10), F(449, 100)], {k: ["20.2", "4.49"] for k in ("excel", "r", "python")}),
            "CH-09/s-unbiased.md": ([F(2244, 100), F(474, 100)], {k: ["22.44", "4.74"] for k in ("excel", "r", "python")}),
        }
        for name, (want, outs) in cases.items():
            num = lambda g: float(str(g).strip("[]\"'"))   # 最頻値の並び・文字も数として比べる

            f = ROOT / "content/textbook" / name
            src = expand_text(f.read_text(encoding="utf-8"), str(f))
            blocks = _re.findall(r"^```(\w+)\n(.*?)\n```$", src, flags=_re.M | _re.S)
            self.assertEqual([b[0] for b in blocks], ["excel", "r", "python"], name)
            for lang, body in blocks:
                item = self.B.split(lang, body.split("\n"))
                got = {"excel": self.B.run_excel, "r": self.B.run_r, "python": self.B.run_python}[lang](item["code"])
                self.assertEqual(len(got), len(want), (name, lang))
                for g, w in zip(got, want):
                    self.assertAlmostEqual(num(g), float(w), places=12, msg=(name, lang))
                self.assertEqual(item["out"].split("\n"), outs[lang], (name, lang))
                self.assertEqual(self.B.errors(item, lang), [], (name, lang))

    def test_real_r(self):
        # 実際の R（webR）で動かす経路（2026-12-09）：表の評価と同じ値を R が出すか、止まる式を止めるか。
        # 想定する故障：webR の呼び出しが壊れて何も照らさない・名前つきの値（quantile の 75%）や文字の表示を取り違える
        import shutil
        need_tool((ROOT / "node_modules" / "webr").exists() and bool(shutil.which("node")), "webR（npm ci で入る）と node")
        got = self.B.run_r_real(["x <- c(1, 2, 2, 5)\nquantile(x, 0.75)\nvar(x)\nnames(which(table(x) == max(table(x))))",
                                 "x <- c(1)\nfoo(x)"])
        self.assertEqual(got[0], ["2.75", "3", '"2"'])
        self.assertIn("error", got[1])

    def test_spread_table(self):
        # 散らばりの表と式の読み方（レビューの受入例 x＝[1, 2, 2, 5]：偏差平方和 9、n で 2.25、n−1 で 3、範囲 4）。
        # 想定する故障：分母の取り違え（R の var は n−1）・範囲を端の2値のまま出す・同じ値だけのとき 0 にならない
        x = "1,2,2,5"
        self.assertEqual(self.B.run_excel(f"=VAR.P({{{x}}})\n=VAR.S({{{x}}})\n=STDEV.P({{{x}}})\n=MAX({{{x}}})-MIN({{{x}}})"), [2.25, 3, 1.5, 4])
        self.assertEqual(self.B.run_r(f"x <- c({x})\nmean((x - mean(x))^2)\nvar(x)\nround(sqrt(mean((x - mean(x))^2)), 2)\nmax(x) - min(x)"), [2.25, 3, 1.5, 4])
        # 載せてよい形だけを通す（外部レビュー 2026-12-09：Python の構文として読めれば、Excel・R で動かない書き方も通っていた）
        for bad in ("=AVERAGE([1,2])", "=AVERAGE({1,2})**2", "=2*AVERAGE({1,2})", "=AVERAGE({1,2})+MAX({1,2})"):
            with self.assertRaises(ValueError, msg=bad):
                self.B.run_excel(bad)
        for bad in ("diff(range(x))", "mean(x) * 2", "x <- [1, 2]", "sqrt(mean((x - mean(x))^2))"):
            with self.assertRaises(ValueError, msg=bad):
                self.B.run_r(f"x <- c({x})\n{bad}")
        self.assertEqual(self.B.run_excel("=MAX({3,3,3})-MIN({3,3,3})"), [0])
        with self.assertRaises(ValueError):   # 端の2値は1つの値でない（画面に2つ出る）
            self.B.run_r(f"x <- c({x})\nrange(x)")
        with self.assertRaises(ValueError):   # 表にない書き方（添字・print）は止める
            self.B.run_r(f"x <- c({x})\nx[1]")

    def test_standardize_table(self):
        # z得点（第10章 10.1。issue 890）：x＝[1, 2, 2, 5] は平均 5/2、n で割る標準偏差 3/2、n−1 で割る標準偏差 √3。
        # 5 の z は (5−5/2)÷(3/2)＝5/3→1.67、n−1 なら (5/2)÷√3＝1.443…→1.44。
        # 想定する故障：STANDARDIZE が標準偏差の引数を使わず自分で n−1 の標準偏差を出す・R の形で分母を取り違える・
        #   標準偏差0（全部が同じ値）を Excel の #NUM! と違って通す
        x = "1,2,2,5"
        self.assertEqual(self.B.run_excel(f"=ROUND(STANDARDIZE(5,AVERAGE({{{x}}}),STDEV.P({{{x}}})),2)"), [1.67])
        self.assertEqual(self.B.run_excel(f"=ROUND(STANDARDIZE(5,AVERAGE({{{x}}}),STDEV.S({{{x}}})),2)"), [1.44])
        self.assertEqual(self.B.run_r(f"x <- c({x})\nround((5 - mean(x)) / sqrt(mean((x - mean(x))^2)), 2)"), [1.67])
        with self.assertRaises(ValueError):
            self.B.run_excel("=ROUND(STANDARDIZE(3,AVERAGE({3,3}),STDEV.P({3,3})),2)")
        with self.assertRaises(ValueError):   # 丸めない STANDARDIZE は載せてよい形でない（どの塊も丸めて照らす）
            self.B.run_excel(f"=STANDARDIZE(5,AVERAGE({{{x}}}),STDEV.P({{{x}}}))")

    def test_skew_kurt_table(self):
        # 歪度・尖度（第10章 10.4・10.5。issue 890）。x＝[1, 2, 2, 5]：平均 5/2、n で割る標準偏差 3/2 で z＝−1, −1/3, −1/3, 5/3。
        # z³ の平均＝(−27−1−1＋125)/27÷4＝8/9→0.89、z⁴ の平均＝(81＋1＋1＋625)/81÷4＝59/27→2.19（この本の歪度・尖度）。
        # Excel の SKEW（s で割り n/((n−1)(n−2)) を掛ける）は 1.54、KURT（補正して3を引く）は 2.89（手で出した値。scipy の
        #   bias=False でも同じ値になることを 2026-12-15 に照らした）。
        # 想定する故障：SKEW と SKEW.P の取り違え（補正の有無）・KURT が3を引かない・R の形で3乗と4乗を取り違える・
        #   値が足りない（SKEW は3個、KURT は4個）・全部が同じ値を Excel の #DIV/0! と違って通す
        x = "1,2,2,5"
        self.assertEqual(self.B.run_excel(f"=ROUND(SKEW.P({{{x}}}),2)\n=ROUND(SKEW({{{x}}}),2)\n=ROUND(KURT({{{x}}}),2)"), [0.89, 1.54, 2.89])
        r = f"x <- c({x})\nround(mean(((x - mean(x)) / sqrt(mean((x - mean(x))^2)))^3), 2)\nround(mean(((x - mean(x)) / sqrt(mean((x - mean(x))^2)))^4), 2)"
        self.assertEqual(self.B.run_r(r), [0.89, 2.19])
        for bad in ("=ROUND(SKEW({1,2}),2)", "=ROUND(KURT({1,2,3}),2)", "=ROUND(SKEW.P({3,3,3}),2)", "=ROUND(KURT({3,3,3,3}),2)"):
            with self.assertRaises(ValueError, msg=bad):
                self.B.run_excel(bad)

    def test_mode_table(self):
        # 最頻値（レビューの受入例）：同率なら R は全部を返す（1つの値でないので止める＝同率の例は載せない）、Excel の表も止める。
        # 全部が1回ずつ（[1,2,3]）は Excel では #N/A なので止める
        r = "names(which(table(x) == max(table(x))))"
        self.assertEqual(self.B.run_r(f"x <- c(2, 3, 3, 1)\n{r}"), ["3"])
        for bad in ("x <- c(3, 2, 3, 2)", "x <- c(2, 3, 2, 3)"):
            with self.assertRaises(ValueError):
                self.B.run_r(f"{bad}\n{r}")
        for bad in ("=MODE.SNGL({3,2,3,2})", "=MODE.SNGL({1,2,3})"):
            with self.assertRaises(ValueError):
                self.B.run_excel(bad)
        with self.assertRaises(ValueError):   # 幾何平均は正の値だけ（0 があれば Excel は #NUM!）
            self.B.run_excel("=GEOMEAN({0,4})")
        with self.assertRaises(ValueError):   # table そのものは値と回数の表が出る
            self.B.run_r("x <- c(1, 1, 2)\ntable(x)")

    def test_median_table(self):
        # 中央値の表（レビューの受入例）：並びの順に依らない、偶数個で真ん中2つが違うときはその平均
        self.assertEqual(self.B.run_excel("=MEDIAN({9,4,2,1})"), [3])
        self.assertEqual(self.B.run_r("x <- c(1, 2, 4, 9)\nmedian(x)"), [3])
        self.assertEqual(self.B.run_excel("=MEDIAN({5,1,3})"), [3])

    def test_split(self):
        item = self.B.split("r", ["x <- c(1, 2)", "mean(x)", "=> 1.5"])
        self.assertEqual(item, {"t": "code", "lang": "r", "code": "x <- c(1, 2)\nmean(x)", "out": "1.5"})
        data = {"chapters": [{"id": "CH", "sections": [{"id": "s", "blocks": [{"t": "box", "kind": "toggle", "blocks": [item]}]}]}]}
        self.B.strip_out(data)   # 照らしたあと、画面には結果を出さない（渡辺さん 2026-12-09）
        self.assertNotIn("out", item)

    def test_excel_r_table(self):
        got = self.B.run_excel("=QUARTILE.INC({1,2,3,4,5},1)\n=QUARTILE.EXC({1,2,3,4,5},1)\n=VAR.S({1,2,3,4,5})\n=VAR.P({1,2,3,4,5})")
        self.assertEqual(got, [2, 1.5, 2.5, 2])   # 位置 1＋0.25×4＝2 番目、0.25×6＝1.5 番目、10/4、10/5
        got = self.B.run_r("x <- c(1, 2, 3, 4, 5)\nquantile(x, 0.25)\nsd(x)")
        self.assertEqual(got[0], 2)
        self.assertAlmostEqual(got[1], 2.5 ** 0.5)

    def test_mismatch_stops(self):
        ok = {"t": "code", "lang": "excel", "code": "=MEDIAN({1,2,3,4})", "out": "2.5"}
        self.assertEqual(self.B.errors(ok, "x"), [])
        self.assertTrue(self.B.errors({**ok, "out": "2.6"}, "x"))
        # 道具が画面に出す文字で照らす。丸めるなら式の中で明示する（2026-12-09 の外部レビュー：AVERAGE({2,2,3}) を 2 として通していた）
        self.assertTrue(self.B.errors({**ok, "code": "=AVERAGE({2,2,3})", "out": "2"}, "x"))
        self.assertEqual(self.B.errors({**ok, "code": "=ROUND(AVERAGE({2,2,3}),1)", "out": "2.3"}, "x"), [])
        self.assertEqual(self.B.errors({"t": "code", "lang": "r", "code": "x <- c(2, 2, 3)\nmean(x)", "out": "2.333333"}, "x"), [])
        # 範囲の外の分位は Excel・R でエラーになるので止める（同じレビュー：PERCENTILE.INC({1,2,3},1.1) を 3 として通していた）
        self.assertTrue(self.B.errors({**ok, "code": "=PERCENTILE.INC({1,2,3},1.1)", "out": "3"}, "x"))
        self.assertTrue(self.B.errors({**ok, "code": "=QUARTILE.INC({1,2,3},5)", "out": "3"}, "x"))
        self.assertTrue(self.B.errors({"t": "code", "lang": "r", "code": "x <- c(1, 2, 3)\nquantile(x, 1.1)", "out": "3"}, "x"))
        # 同じレビューの反例：四分位の番号の小数（Excel は切り捨てる）、大きな整数の 1 の違い、R の名前の形
        self.assertTrue(self.B.errors({**ok, "code": "=QUARTILE.INC({0,10,20,30,40},2.5)", "out": "25"}, "x"))
        self.assertTrue(self.B.errors({**ok, "code": "=MAX({1000000000,1000000001})", "out": "1000000000"}, "x"))
        self.assertTrue(self.B.errors({"t": "code", "lang": "r", "code": "_x <- c(1, 2)\nmean(_x)", "out": "1.5"}, "x"))
        self.assertTrue(self.B.errors({"t": "code", "lang": "r", "code": "if <- c(1, 2)\nmean(if)", "out": "1.5"}, "x"))
        self.assertTrue(self.B.errors({**ok, "code": "=FOO({1,2})"}, "x"))
        self.assertTrue(self.B.errors({**ok, "code": "=MEDIAN(A1:A4)"}, "x"))
        self.assertTrue(self.B.errors({**ok, "out": "2.5\n3"}, "x"))
        self.assertTrue(self.B.errors({"t": "code", "lang": "python", "code": "print(1/0)", "out": "0"}, "x"))
        self.assertEqual(self.B.errors({"t": "code", "lang": "python", "code": "print(sum([1, 2]) / 2)", "out": "1.5"}, "x"), [])
        # Python は印字した文字で照らす（6.199999999999996 を 6.2 として通さない。2026-12-09）
        self.assertTrue(self.B.errors({"t": "code", "lang": "python", "code": "print(0.1 + 0.2)", "out": "0.3"}, "x"))


class TestGrowthMath(unittest.TestCase):
    """確かめる対象：第6章 6.5 の本文に出る幾何平均・平均成長率の数が、データから正しく計算されていること（数学的な性質と独立に照らす）。
    想定する故障：{{val}} の式の書き間違い（第6章の外部レビュー第2回 R6-R2-01：3乗根の括弧が抜け、最後の倍率だけが3乗根になって
      平均成長率 32.75% と出た。データの成立条件・式の実行・build・CI はどれも通った）。
    見つけ方：データを替えた写しで 6.5 を展開し、本文の「その3乗根は約G」「平均成長率は約r%」「g≈…」「毎週約…%」を読み取って、
      statistics.geometric_mean（本文の式と別の計算）と、G^n＝倍率の積・G≦倍率の算術平均の性質に照らす。
    既存との違い：checks と assumptions はデータの性質を見る。ここは生成した本文の数が、意図した統計量かを見る（第3段階）。
    検出能力：括弧を外すと落ちることを確かめた（R6-R2 の T08）"""

    def _expand(self, **data):
        import datasets
        src = load_yaml(datasets.PATH)
        for k, v in data.items():
            src[k]["values"] = v
        tmp = Path(tempfile.mkdtemp()) / "datasets.yaml"
        tmp.write_text(json.dumps(src, ensure_ascii=False), encoding="utf-8")
        old = datasets.PATH
        datasets.PATH = tmp
        datasets.datasets.cache_clear()
        try:
            text = (ROOT / "content" / "textbook" / "CH-06" / "s-growth.md").read_text(encoding="utf-8")
            return datasets.expand_text(text, "test").replace("−", "-")
        finally:
            datasets.PATH = old
            datasets.datasets.cache_clear()

    def test_three_year_example(self):
        import statistics
        for rates in ([10, 30, -20], [10, 10, 10], [100, -50, 0], [30, -20, 10]):   # T01・T02・T03（0%）・T04（順を入れ替えても同じ）
            with self.subTest(rates=rates):
                t = self._expand(rates3=rates)
                m = [1 + r / 100 for r in rates]
                g = statistics.geometric_mean(m)
                G = float(re.search(r"その3乗根は約([\d.]+)", t).group(1))
                rate = float(re.search(r"平均成長率は約(-?[\d.]+)%", t).group(1))
                total = float(re.search(r"3年の全体の倍率は[^＝]*＝([\d.]+)", t).group(1))
                self.assertAlmostEqual(G, g, places=4)
                self.assertAlmostEqual(rate, (g - 1) * 100, places=2)
                self.assertAlmostEqual(G ** 3, total, delta=3e-4)          # T05：G の n 乗が倍率の積
                self.assertLessEqual(G, sum(m) / 3 + 5e-5)                 # 幾何平均は算術平均以下

    def test_two_week_story(self):
        import statistics
        for s in ([80, 100, 90], [400, 500, 440], [50, 100, 60]):
            with self.subTest(straw3=s):
                t = self._expand(straw3=s)
                g = statistics.geometric_mean([s[1] / s[0], s[2] / s[1]])
                self.assertAlmostEqual(float(re.search(r"\\approx([\d.]+)", t).group(1)), g, places=4)
                self.assertAlmostEqual(float(re.search(r"毎週約([\d.]+)%ずつ伸びた", t).group(1)), (g - 1) * 100, places=2)

    def test_plan_example(self):
        # 6.5「この判断ミスが生むもの」：増減率の算術平均・平均成長率・2年先の見込みと、その差（別の計算で照らす）。
        # 2年先の平均成長率の見込みは、同じ2年の動きがもう一度来たときの値（第3回レビュー R6-R3-02）
        for v in ([100, 150, 90], [200, 300, 180], [100, 140, 98]):
            with self.subTest(trap2=v):
                t = self._expand(trap2=v)
                a = ((v[1] - v[0]) / v[0] + (v[2] - v[1]) / v[1]) / 2
                g = (v[2] / v[0]) ** 0.5
                self.assertAlmostEqual(float(re.search(r"平均成長率は√[\d.]+-1≒(-?[\d.]+)%", t).group(1)), (g - 1) * 100, places=2)
                fa = float(re.search(r"算術平均の率では[^万]*[＝≒]([\d.]+)万円", t).group(1))
                fg = float(re.search(r"平均成長率の倍率を2回掛けると[^＝]*＝([\d.]+)万円", t).group(1))
                again = float(re.search(r"もう一度来たときの[^＝]*＝([\d.]+)万円", t).group(1))
                self.assertAlmostEqual(fa, v[2] * (1 + a) ** 2, places=2)
                self.assertAlmostEqual(fg, v[2] * g ** 2, places=6)
                self.assertAlmostEqual(again, v[2] * (v[1] / v[0]) * (v[2] / v[1]), places=6)
                self.assertEqual(int(re.search(r"約(\d+)万円", t[t.index("2つの見込みの差"):]).group(1)), round(v[2] * (1 + a) ** 2 - v[2] * g ** 2))


class TestNetWords(unittest.TestCase):
    """確かめる対象：概念のページの文の下の札（net の words。build/book_terms.py の net_words。issue 934）。
    想定する故障：字の一致に戻って「結論を広げたい範囲で」の「範囲」を統計量の〈範囲〉に結ぶ・概念の link_as が効かない・
      辞書にない複合語（確率密度）が、それより長い辞書の語（確率密度関数）を止める・文脈の見出し（母平均）が札から消える・
      台帳にない新しい札が黙って公開に出る。
    見つけ方：本物の辞書（COURSE）と、手で書いた小さな net（文は期待の札が目で分かる形）で、出た id を見る。期待は手で書いた id。
    既存との違い：画面のテスト（knowledge-net の words.spec）は画面が words を使うか。ここは build が words をどう決めるか
    検出の確かめ（2026-12-17）：book_link_skip を辞書で見ないようにすると1つ目が、_link_plain の「辞書の語のほうが長ければ」を外すと
      3つ目が、net_dictionary の見出しの足しを外すと4つ目が落ちることを見た"""

    def net(self, **fields):
        return {"course": {"id": "stats2", "units": []}, "concepts": [{"id": "stats2:TERM-population", **fields}]}

    def words(self, course=COURSE, **fields):
        import book_terms
        n = self.net(**fields)
        self.assertEqual(book_terms.net_words(course, n), [])
        return n["concepts"][0].get("words", {})

    def test_範囲は結ばない(self):
        w = self.words(definition="結論を広げたい範囲で、標本から言う")
        self.assertEqual(w["definition"], ["stats2:TERM-sample"])

    def test_概念の_link_as(self):
        c = copy.deepcopy(COURSE)
        c.terms["TERM-population"]["link_as"] = {"範囲": "TERM-range", "標本": None}
        w = self.words(course=c, definition="結論を広げたい範囲で、標本から言う")
        self.assertEqual(w["definition"], ["stats2:TERM-range"])

    def test_長い辞書の語は複合語より先(self):
        w = self.words(principle="確率密度関数で面積を求める")
        self.assertEqual(w["principle"], ["stats2:TERM-pdf"])

    def test_文脈の見出しも札にする(self):
        w = self.words(example="母平均を標本平均で推し量る")
        self.assertEqual(w["example"], ["stats2:TERM-pop-mean", "stats2:TERM-sample-mean"])

    # 以下 #941 の反例（02_counterexamples.csv の T 番号）。生成・台帳・知らせが同じ解析結果を使うか、公開前の整合を止めるか。
    # 検出の確かめ（2026-12-17）：net_joined を前の形（共通の辞書だけ・correspondence を見ない・自分を外さない）に戻すと T01・T03・T04 が、
    #   net_dictionary の衝突の止めを外すと T08 が、net_words_errors の各止めを外すとそれぞれ T09・T10・T13 が落ちることを見た
    def joined(self, course=COURSE, owner="stats2:TERM-population", **fields):
        import book_terms
        return book_terms.net_joined(course, {"course": {"id": "stats2", "units": []}, "concepts": [{"id": owner, **fields}]})

    def test_T01_link_as_null_なら知らせない(self):
        self.assertIn("母数値", self.joined(definition="母数値を出す"))
        c = copy.deepcopy(COURSE)
        c.terms["TERM-population"]["link_as"] = {"母数": None}
        self.assertEqual(self.joined(course=c, definition="母数値を出す"), [])

    def test_T02_生成と台帳と知らせが同じ読み替え(self):
        import book_terms
        c = copy.deepcopy(COURSE)
        c.terms["TERM-population"]["link_as"] = {"母数": "TERM-sample"}
        n = self.net(definition="母数値を出す")
        self.assertEqual(book_terms.net_words(c, n), [])
        self.assertEqual(n["concepts"][0]["words"]["definition"], ["stats2:TERM-sample"])
        self.assertEqual(book_terms.net_link_counts(c, n), {"stats2:TERM-population": {"definition": {"母数→TERM-sample": 1}}})
        self.assertIn("母数値", book_terms.net_joined(c, n))

    def test_T03_見出しの対応の文も知らせる(self):
        self.assertIn("母数値", self.joined(heading_of={"concept": "TERM-expect", "correspondence": "母数値を出す"}))

    def test_T04_自分への当たりは知らせない(self):
        self.assertEqual(self.joined(owner="stats2:TERM-parameter", definition="母数値を出す"), [])

    def test_T07_出現は2つ札は1つ(self):
        import book_terms
        n = self.net(definition="標本と標本")
        book_terms.net_words(COURSE, n)
        self.assertEqual(n["concepts"][0]["words"]["definition"], ["stats2:TERM-sample"])
        self.assertEqual(book_terms.net_link_counts(COURSE, n)["stats2:TERM-population"]["definition"], {"標本→TERM-sample": 2})

    def test_T08_見出しの名前の衝突で止まる(self):
        import book_terms
        c = copy.deepcopy(COURSE)
        c.terms["TERM-zz-heading"] = {"name": "標本", "heading_of": {"concept": "TERM-sample"}}
        self.assertTrue(any("TERM-zz-heading" in e for e in book_terms.net_dictionary(c)[1]))

    def full(self, **fields):
        import book_terms
        n = self.net(**fields)
        self.assertEqual(book_terms.net_words(COURSE, n), [])
        return n

    def test_T09_無い_id_で止まる(self):
        import book_terms
        n = self.full(definition="標本から言う")
        n["concepts"].append({"id": "stats2:TERM-sample"})
        self.assertEqual(book_terms.net_words_errors(n), [])
        n["concepts"][0]["words"]["definition"] = ["stats2:TERM-none"]
        self.assertTrue(any("TERM-none" in e for e in book_terms.net_words_errors(n)))

    def test_T10_文があるのに_words_がないと止まる(self):
        import book_terms
        n = self.full(definition="標本から言う", example="母数")
        del n["concepts"][0]["words"]["example"]
        self.assertTrue(any("欄" in e for e in book_terms.net_words_errors(n)))
        del n["concepts"][0]["words"]
        self.assertTrue(any("words がない" in e for e in book_terms.net_words_errors(n)))

    def test_T13_誤解の組の数がずれると止まる(self):
        import book_terms
        n = self.full(misconceptions=[{"misconception": "標本", "correction": "母数"}, {"misconception": "a", "correction": "b"}])
        self.assertEqual(len(n["concepts"][0]["words"]["misconceptions"]), 2)
        n["concepts"][0]["words"]["misconceptions"].pop()
        self.assertTrue(any("誤解の組" in e for e in book_terms.net_words_errors(n)))

    def test_台帳にない札で止まる(self):
        import book_terms
        n = self.net(definition="標本から言う")
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "net-links.json"
            f.write_text(json.dumps(book_terms.net_link_counts(COURSE, n)), encoding="utf-8")
            book_terms.NET_LINKS = f
            try:
                self.assertEqual(book_terms.net_link_lock_errors(COURSE, n), [])
                n["concepts"][0]["definition"] = "標本と母数から言う"
                self.assertTrue(any("新しく結んだ「母数→TERM-parameter」" in e for e in book_terms.net_link_lock_errors(COURSE, n)))
                n["concepts"][0]["definition"] = "言う"
                self.assertTrue(any("台帳より減った「標本→TERM-sample」" in e for e in book_terms.net_link_lock_errors(COURSE, n)))
            finally:
                book_terms.NET_LINKS = None


class TestFigureTextFit(unittest.TestCase):
    """確かめる対象：build/figures.py で描く図（教科書の章・単元・ラボの解説の全部）の字が、図の外へはみ出さず、同じ行で重ならない（全部の図に共通）。
    想定する故障：名を長くすると、隣の枠の名と重なる（第3章の図。渡辺さんの実機 2026-12-19）・凡例が図の幅を越える（第11章の表の図。2026-12-17）・
      区間が目盛りに比べて狭いと、端の2つの数と真ん中の名が重なる（U23 の解説の ci_bar）・並べた組の1行が図の幅を越える（U09 の解説の arrange）。
    見つけ方：本物の設定から描き、字の幅を wrap と同じ見積もりで並べる（figures.text_problems）。math-lab で描く型は画面の側の折り返しの試験に任せる。
    検出の確かめ（2026-12-18・19）：grid の枠の名の折り返しを外すと落ち、ci_bar の端の数を内向きに戻すと落ちることを見た"""

    def test_図の字がはみ出さず重ならない(self):
        import figures
        from model import load_course
        bad = {}
        for fid, f in figures.specs(load_course()).items():
            if f["spec"]["type"] in figures._ML_TYPES:
                continue
            pr = figures.text_problems(figures.TYPES[f["spec"]["type"]](f["spec"]))
            if pr:
                bad[fid] = pr
        self.assertEqual(bad, {})


class TestCrosstabFigure(unittest.TestCase):
    """確かめる対象：図の型 crosstab（第11章。issue 945）。行・列の合計と総数、割る数と割合の行を図の中で計算する。
    想定する故障：合計を行と列で取り違える・focus の by と塗る合計がずれる（行で割ると書いて列の合計を出す）・割り切れない割合に「＝」を付ける・
      度数と品の数が合わない設定を黙って描く。
    見つけ方：第11章と同じ形の小さな表で、出た SVG の文字を見る。期待は手で計算した数。
    既存との違い：validate_figures は図の数が本文にあるかだけを見る。ここは図の中で計算した数そのもの
    検出の確かめ（2026-12-17）：列の合計を行の合計にすり替えると1つ目が、≒ と ＝ の選び方を逆にすると2つ目が落ちることを見た"""

    SP = {"type": "crosstab", "head": "年代", "cats": ["弁当", "惣菜"], "rows": [["20代", [25, 5]], ["60代", [15, 30]]]}

    def svg(self, **kw):
        from figures import crosstab
        return crosstab({**self.SP, **kw})

    def test_合計と割る数(self):
        s = self.svg(focus={"cell": [1, 1], "by": "row"})
        for t in (">30<", ">45<", ">40<", ">35<", ">75<", "30÷45"):   # 行の合計 30・45、列の合計 40・35、総数 75
            self.assertIn(t, s)
        self.assertIn("30÷35", self.svg(focus={"cell": [1, 1], "by": "col"}))
        self.assertIn("枠＝割られる数", s)   # 印の意味を図の中に書く（R05）
        self.assertIn("薄い地＝全体にする列", self.svg(focus={"cell": [1, 1], "by": "col"}))
        self.assertIn("30÷75＝40%", self.svg(focus={"cell": [1, 1], "by": "total"}))

    def test_割り切れないときは約(self):
        self.assertIn("30÷45≒67%", self.svg(focus={"cell": [1, 1], "by": "row"}))
        self.assertNotIn("≒", self.svg(focus={"cell": [1, 1], "by": "total"}))

    def test_読み上げの代わりの文(self):
        """図の中の数を全部、言葉で言う（外部レビュー R11。kn-book 改訂10）。想定する故障：数が抜ける・列の合計を行の合計にする・
        図の式の行と割合の数がずれる。期待は手で計算した数。検出の確かめ（2026-12-18）：列の合計を行の合計にすり替えると落ちることを見た"""
        from figures import crosstab_alt, fig_alt
        a = crosstab_alt({**self.SP, "unit": "人", "focus": {"cell": [1, 1], "by": "row"}, "note": "60代のうち惣菜"})
        for t in ("行は年代、列は弁当・惣菜", "単位は人", "20代：弁当25・惣菜5、合計30。", "60代：弁当15・惣菜30、合計45。",
                  "合計の行：弁当40・惣菜35、総数75。", "60代の惣菜の30を、60代の行の合計45で割る。30÷45≒67%（60代のうち惣菜）"):
            self.assertIn(t, a)
        self.assertIn("惣菜の列の合計35で割る。30÷35", crosstab_alt({**self.SP, "focus": {"cell": [1, 1], "by": "col"}}))
        self.assertEqual(fig_alt({"type": "hist"}), None)   # 型が作らない図は、画面が説明（caption）を読む

    def test_棒と帯の読み上げの代わりの文(self):
        """棒グラフ・帯グラフの、説明にない数を言葉で言う（採点 S11-08）。想定する故障：数や注が抜ける・帯の割合の割る数を取り違える・
        言葉にしていない設定（平均の線など）の図で、一部だけを言う。期待は手で計算した数（30÷45＝66.7%）"""
        from figures import fig_alt
        self.assertEqual(fig_alt({"type": "bars", "unit": "%", "bars": [["A店 あり", 90], ["A店 なし", "80"]], "note": "右は約"}),
                         "棒グラフ。A店 あり 90%、A店 なし 80%。右は約。")
        band = {"type": "bands", "cats": ["惣菜", "弁当"], "rows": [["20代", ["5", "15"]], ["60代", [30, 15]]], "total": False, "lines": ["人数：20人・45人"]}
        self.assertEqual(fig_alt(band), "帯グラフ。帯は20代・60代、内訳は惣菜・弁当。20代：惣菜25%・弁当75%。60代：惣菜66.7%・弁当33.3%。人数：20人・45人。")
        self.assertIsNone(fig_alt({"type": "bars", "bars": [["A", 1]], "mean": True}))
        self.assertIsNone(fig_alt({k: v for k, v in band.items() if k != "total"}))

    def test_教科書の図に読み上げの文が届く(self):
        """本物の第11章の表の図で、教科書のデータの図に alt が付く（書き出しの道を通る。数は {{val}} を計算したあと）。
        想定する故障：book.py が alt を書き出さない・図の設定の {{val}} を計算する前の文字のまま渡す"""
        import book
        from model import load_course
        a = book._fig_alt(load_course(), "FIG-CH11-tally")
        self.assertTrue(a and "総数" in a and "{{" not in a, a)

    def test_設定の誤りで止まる(self):
        from figures import crosstab
        with self.assertRaises(ValueError):
            crosstab({**self.SP, "rows": [["20代", [25]], ["60代", [15, 30]]]})
        with self.assertRaises(ValueError):
            self.svg(focus={"cell": [1, 1], "by": "diag"})


class TestReviewPack(unittest.TestCase):
    """確かめる対象：外部レビューの束（build/review_pack.py）の依頼文と見つけ方の写し（docs/production/06 の決まり）。
    想定する故障：読者役に答え・過去の指摘を渡す（初読・適用が 02_・05_ を開ける書き方）・指摘の種類と状態・「未」・終える条件が
      依頼文から落ちる・見つけ方の写しに前の指摘の ID が混ざる・06 の表の行が写しから抜ける。
    見つけ方：本物の 06 から写しを作り、ID の形と行の数を数える。依頼文は小さな塊で作り、決まりの句があるかを見る。
    既存との違い：ほかの試験は教材の中身。ここは渡す物の作り（2026-12-17、手で作った束で決まりを外した）
    検出の確かめ（2026-12-17）：写しで記録の列を残すと1つ目が、依頼文から「02_ と 05_ は開かない」を外すと2つ目が落ちることを見た"""


    def test_束の下付き(self):
        """束（素の文字）でも、画面と同じく1字の下付きを下付きで見せる。数式（$…$）の中は TeX のまま。
        想定する故障：f_jx_j が下付きにならない（読者役が「添字に見えない」と3回書いた。A7-25）・数式の中まで替えて TeX が壊れる。
        検出の確かめ（2026-12-18）：_md の _sub を外すと落ちることを見た"""
        from review_pack import _md
        self.assertEqual(_md("人数をf_jと書く。Σf_jx_j²", set()), "人数をfⱼと書く。Σfⱼxⱼ²")
        self.assertEqual(_md("$x_{i+1}$ と $x_i+1$、$$\\sum x_j$$", set()), "$x_{i+1}$ と $x_i+1$、$$\\sum x_j$$")
    def test_見つけ方の写しに前の指摘の_ID_がなく行が抜けない(self):
        import review_pack
        t = review_pack.finding_ways()
        self.assertIsNone(re.search(r"\bR\d[A-Z]{1,2}-\d|BLK-[A-Z]\d*-\d|#\d{3}", t))
        doc = (ROOT / "docs" / "production" / "06_独立レビュー手順書.md").read_text(encoding="utf-8").split("### これまでのレビューで効いた見つけ方", 1)[1]
        n = sum(1 for ln in doc.split("\n") if ln.startswith("| ") and ln.rstrip().rstrip("|").split("|")[-1].strip().isdigit())
        self.assertEqual(t.count("\n| ") - 2, n)   # 見出しの行と区切りの行を除く

    def test_端の表は今の版だけを渡す(self):
        """想定する故障：issue のコメントに残る古い版の表が束に入り、決まりが変わる前の答えで審査される（第11章の外部レビュー EXT。#945 のコメント 8054925723 の 6）。
        今の版がない塊まで表を消す・表のレビューの記録（指摘の一覧）まで消す・同じ章の表が2つあるのに片方を黙って選ぶ、も落とす。
        検出の確かめ（2026-12-25）：外さずに返すと1つ目が、章がない塊でも外すと2つ目が落ちることを見た"""
        import tempfile
        from unittest import mock
        import review_pack
        old = "## 端の表 第5版（E11C を受けて）\n\n| # | 端 | 判定 |\n| --- | --- | --- |\n| 1-6 | 列が1つ | 判定しない |"
        rec = "## 端の表 第5版のレビューの記録\n\n| ID | 重さ |\n| --- | --- |\n| E11D-01 | P2 |"
        got = review_pack.without_old_edges([old, rec], ["CH-11"])
        self.assertNotIn("判定しない", got[0])
        self.assertIn("端の表 第5版", got[0])            # 外したことを残す
        self.assertIn("08_端の表/CH-11.md", got[0])
        self.assertEqual(got[1], rec)
        self.assertEqual(review_pack.without_old_edges([old], []), [old])
        self.assertEqual([p.name for p in review_pack.edge_files(["CH-11", "CH-99"])], ["CH-11.md"])   # 本物の置き場所。表のない章は飛ばす
        with tempfile.TemporaryDirectory(dir=ROOT / "docs") as d, mock.patch.object(review_pack, "EDGES", Path(d)):
            for b in ("BLK-X", "BLK-Y"):
                (Path(d) / b).mkdir()
                (Path(d) / b / "CH-11.md").write_text("x", encoding="utf-8")
            with self.assertRaises(ValueError):
                review_pack.edge_files(["CH-11"])

    def test_依頼文に決まりがそろう(self):
        import review_pack
        t = review_pack.request({"id": "BLK-X", "title": "t"}, [{"id": "CH-99", "title": "x", "status": "draft"}], "abc", ["01_本文_CH-99.md"])
        for w in ("`02_` と `05_` は開かない", "封印役", "**種類**", "状態（すべて open", "「未」",
                  "終える条件", "06_見つけ方.md", "前のレビューの指摘の ID", "太字・見出し・図の説明"):
            self.assertIn(w, t)
        at = [t.index(f"**{r}") for r in ("初読役（R2）", "封印役", "適用役（R3", "数学役（R1）", "整合役（R4）")]   # 役の順（06 の 2）
        self.assertEqual(at, sorted(at))
        # 役ごとに開いてよい物の表（外部レビュー BLK-A5-37）：読者役の行は答え・台帳・見つけ方・制作票を開かない側に置く
        rows = {ln.split("|")[1].strip(): ln for ln in t.split("\n") if ln.startswith("| ") and ln.split("|")[1].strip().endswith("役")}
        for r in ("初読役", "適用役"):
            opened, closed = rows[r].split("|")[2], rows[r].split("|")[3]
            for f in ("`04_`", "`05_`", "`06_`", "`08_`"):
                self.assertNotIn(f, opened, r)
                self.assertIn(f, closed, r)


class TestStageRules(unittest.TestCase):
    """試験の段（生成の前・後）と、飛ばした試験の数え方（build/run_tests.py。issue 976）。
    確かめる対象：生成物や道具がなくて走らなかった試験を、通ったに数えないこと。生成物を読む道と飛ばす道が1か所（run_tests）であること。
    想定する故障：試験ごとに「なければ飛ばす」を書き、段の順のせいで CI では毎回飛ばされる（PR 971 の直し忘れが CI を通った）。
    見つけ方：(1) 飛ばしが1件でもあれば止める理由が出る・生成の後の段が 0 件なら止める理由が出る。(2) 印の付いた試験だけが post に入る。
      (3) tests/ の中に、生成物の置き場の道と、飛ばす呼び出しの直書きがない。
    既存との違い：unittest は飛ばした数を出すだけで止めない。
    確かめられないこと：文字をつないで作った道（"ou" + "t"）。CI では out/ がない所で pre が走るので、そこで読めずに落ちる"""

    def test_skips_stop(self):
        import run_tests
        self.assertEqual(run_tests.verdict("pre", 10, [], True), [])
        self.assertTrue(any("飛ばした試験が 1 件" in e for e in run_tests.verdict("pre", 10, [("t.x", "生成物がない")], True)))
        self.assertTrue(any("0 件" in e for e in run_tests.verdict("post", 0, [], True)))
        self.assertTrue(any("0 件" in e for e in run_tests.verdict("pre", 0, [("t.x", "道具がない")], True)))   # 全部を飛ばした段も 0 件
        self.assertEqual(run_tests.verdict("post", 3, [], True), [])
        self.assertTrue(run_tests.verdict("pre", 10, [], False))

    def test_marks_split(self):
        import run_tests

        class T(unittest.TestCase):
            def test_a(self):
                pass

            @run_tests.after_build
            def test_b(self):
                pass

        @run_tests.after_build
        class U(unittest.TestCase):
            def test_c(self):
                pass

        parts = run_tests.split([T("test_a"), T("test_b"), U("test_c")])
        self.assertEqual([[t._testMethodName for t in parts[k]] for k in ("pre", "post")], [["test_a"], ["test_b", "test_c"]])

    def test_one_way_to_outputs_and_skips(self):
        q = '"'
        pats = {"生成物の置き場の道の直書き（generated・out_scratch を使う）": r"(?:ROOT|parent)\s*/\s*" + q + "out" + q + "|" + q + "out" + "/",
                "飛ばす呼び出しの直書き（generated・need_tool を使う）": "skip" + "Test|Skip" + "Test|unittest[.]skip"}
        hit = [f"{f.name}:{i}：{why}" for f in sorted(Path(__file__).resolve().parent.glob("test_*.py"))
               for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1)
               for why, pat in pats.items() if re.search(pat, line)]
        self.assertEqual(hit, [])
