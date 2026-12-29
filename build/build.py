"""検証 → 検算 → 生成 → 生成物の検査。

使い方:
    python3 build/build.py            # 全部
    python3 build/build.py --check    # 検証と検算だけ（生成しない）
出力: out/notion/<ID>.md・guide.md・root.md と out/labs/（ラボの場面ごとの版）
どこかで誤りが見つかったら、何も公開せずに止まる（終了コード 1）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from figures import build_figures, validate_figures  # noqa: E402
from legacy import legacy_report, legacy_status  # noqa: E402
from progress import notion_page as progress_page  # noqa: E402
from network import export_v2, network_checks, schema_errors, validate_network, write_network  # noqa: E402
from v2_checks import v2_errors  # noqa: E402
from labs import build_labs, build_site, validate_labs  # noqa: E402
from lint import lint_page  # noqa: E402
from model import ROOT, load_course, load_yaml, run_check, run_checks, validate  # noqa: E402
from render_notion import NotionRenderer  # noqa: E402


def fail(title: str, errors: list[str]) -> int:
    print(f"❌ {title}")
    for e in errors:
        print("  -", e)
    return 1


def main(argv: list[str]) -> int:
    try:
        course = load_course()
    except ValueError as ex:   # 原本の部品が計算できない（データを替えて0で割るなど）。先にデータの条件を出す（独立審査 2026-12-14 の R9C-07）
        from datasets import assumption_errors
        return fail("原本を読めない（データの条件が崩れていないかを先に見る）", assumption_errors() + [str(ex)])
    errors = validate(course) + validate_labs(course) + validate_figures(course) + validate_network(course)
    n, check_errors = run_checks(course)
    errors += check_errors
    for tid, e in network_checks(course):   # 概念の説明に出てくる数の検算
        n += 1
        try:
            if not run_check(e):
                errors.append(f"{tid}: 検算が合わない → {e}")
        except Exception as ex:  # noqa: BLE001
            errors.append(f"{tid}: 検算式のエラー {ex} → {e}")
    from exp_numbers import errors as exp_number_errors
    from network import load_experiments
    errors += exp_number_errors(load_experiments())   # 実験室の原本の文に手で書いた数（#714）
    from datasets import assumption_errors
    errors += assumption_errors()   # 例題のデータを替えたときに、文章が成り立つ条件（#719 の R-03）
    from data_claims import errors as data_claim_errors   # 条件を書き忘れた文（型 C。Tally 設計レビューの段 3 の試し。2026-12-11）
    errors += data_claim_errors(course.shared)
    print(f"単元 {len(course.units)}・問題 {sum(len(u['problems']) for u in course.units.values())}・検算 {n} 件")
    if errors:
        return fail("エラー", errors)
    print("✅ 検証・検算 OK")
    from data_claims import notices as data_claim_notices   # 表示の丸めの見張り（試し。知らせるだけ。issue 819。2026-12-19 まで）
    rn = data_claim_notices()
    if rn:
        print(f"⚠ 表示の丸め（試し。止めない）{len(rn)}：" + " ／ ".join(rn[:3]) + ("（ほかは python3 build/data_claims.py）" if len(rn) > 3 else ""))
    pending = [uid for uid, u in course.units.items() if u.get("visuals_pending")]
    if pending:
        print(f"⚠ 例題・問題のラボか図がまだの単元：{', '.join(pending)}（unit.yaml の visuals_pending）")
    from network import relations_without_figures
    nofig = relations_without_figures()
    if nofig:
        print(f"⚠ 図のない関係（移る・比べる・導ける・特別な場合）{len(nofig)}本：{', '.join(nofig)}（relations.yaml の figures。#95）")
    from network import concepts_without_overview
    noov = concepts_without_overview(course)
    if noov:
        print(f"⚠ 概要の問い・つまりがない説明ありの概念 {len(noov)}語（terms.yaml の question・gist。#577。"
              f"docs/rollout.md の 1-5。全部そろったら止める形にする）")
    from network import gist_overlaps
    ov = gist_overlaps(course)
    if ov:   # 知らせるだけ（場面の重なりは独立な確かめで見る。issue 790）
        print(f"⚠ つまりと、同じ概念の例・反例・誤解が同じ値を使っている {len(ov)}（docs/authoring.md：場面・答えになる値を重ねない）")
        for x in ov:
            print(f"    {x}")
    from network import basis_gaps, load_network
    gaps = basis_gaps(course, load_network()[0])
    if gaps:
        print(f"⚠ 定めるの候補（基準の定義の式に出る記号の概念）で、材料・種類の親・basis_excludes のどれもないもの {len(gaps)}件："
              f"{', '.join(f'{a} → {b}' for a, b in gaps)}（#86。材料にするか、⑤ の理由で basis_excludes に書く。移した分類（v2_ready）では止める）")
    from network import skeleton_gaps
    sk = skeleton_gaps(course)
    from network import learning_only_terms
    lo = sorted(learning_only_terms(course))
    if lo:
        print(f"ℹ ⑤ のつながりがなく、学ぶ順の足すだけでつながる語 {len(lo)}：{', '.join(lo)}"
              f"（⑤ で線にしないと判定した語は check-pairs に記録がある。ない語は ⑤ の判定の順を当てる。#343）")
    if any(sk.values()):
        print(f"⚠ 骨格（#105）：定義1文がない語 {len(sk['no_short'])}・分類がない語 {len(sk['no_category'])}・孤立した語 {len(sk['isolated'])}"
              f"（P1 を閉じるとき shared.yaml の skeleton_required を true にして 0 にする）")
    if "--check" in argv:
        return 0

    figs = build_figures(course)
    labs = build_labs(course)
    site = build_site(course)
    assets = set(course.figures) | {v["asset"] for v in labs} | set(course.labs)
    r = NotionRenderer(course, load_yaml(ROOT / "publish" / "notion.yaml"))
    pages = {"guide": r.guide_page(), "root": r.root_page()}
    pages.update({uid: r.unit_page(uid) for uid in course.units})
    if r.t.get("home_page"):
        pages["home"] = r.home_page()
    if r.t.get("progress_page"):
        pages["progress"] = progress_page(course, r.t, pages)   # 単元のページの公開確認済み（#58）
    if r.t.get("legacy_page"):
        pages["legacy"] = r.legacy_page(legacy_report(pages))
    lint = [e for name, md in pages.items() for e in lint_page(name, md, assets)]
    if lint:
        return fail("生成物の検査", lint)
    net = export_v2(course, r.t)   # 型 v2 で書き出す（M4。#264）
    import book_terms   # 文の下の語の札を、教科書と同じ辞書・決まりで決める（概念・単元の words。issue 934）
    word_errors = book_terms.net_words(course, net) or book_terms.net_words_errors(net)   # 公開前の整合（#941 の ②）
    if word_errors:
        return fail("知識ネットワークの語の札（content/terms.yaml の名前・aliases・link_as）", word_errors)
    if "--lock-links" in argv:
        (ROOT / "docs" / "net-links.json").write_text(json.dumps(book_terms.net_link_counts(course, net), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("知識ネットワークの語の札の台帳を更新した：docs/net-links.json")
    word_join = book_terms.net_joined(course, net)
    if word_join:   # 複合語の前の部分だけを札にしたかもしれない（教科書の joined と同じ。止めない）
        print(f"⚠ 知識ネットワーク：札にした語のすぐ後ろに漢字が続く所 {len(word_join)}：{'・'.join(word_join[:20])}（語の意味のままなら shared.yaml の book_link_joined_ok、複合語なら book_link_compounds へ）")
    word_lock = book_terms.net_link_lock_errors(course, net)
    if word_lock:
        return fail("知識ネットワークの語の札（台帳 docs/net-links.json との違い。新しい札は、ひと目の意味がその文に合うかを確かめ、合えば "
                    "python3 build/build.py --lock-links、合わなければ文を直すか概念の link_as。issue 934）", word_lock)
    net_errors = schema_errors(net) or v2_errors(net)   # 型で止められないものは、型が通ってから（設計書 3.2。#264）
    if net_errors:
        return fail("知識ネットワークのデータ（docs/knowledge-net/schema/kn-schema-v2.json）", net_errors)
    import book   # 教科書の入口（#717）：章の前提（製本 ⑥ の 4）と節の原稿を確かめてから書き出す
    book_errors = book.errors(course, net["learning_order"])
    import range_table   # 範囲表の写し（content/range/）が指す概念・章・節があるか（issue 821。planned_sections の節も数える）
    book_errors += range_table.errors(set(course.terms))
    if book_errors:
        return fail("教科書（content/textbook/）", book_errors)
    import section_refs
    import typography   # 組版の決まり（#762。正本は docs/production/03 の 4.1）。T1〜T3 は止め、T4（強調の太字）は知らせる
    ty_err, ty_warn = [], []
    for f in typography.chapter_files():
        e, w = typography.lint(section_refs.read_text(f), str(f.relative_to(typography.ROOT)))
        ty_err += e
        ty_warn += w
    ty_err += typography.chapter_yaml_lint()[0]   # 章の YAML の文にも（issue 851）
    if ty_err:
        return fail("教科書の組版（docs/production/03 の 4.1）", ty_err)
    if ty_warn:
        print(f"⚠ 教科書の組版：強調かもしれない太字 {len(ty_warn)}（T4）：{'・'.join(x.split('：')[0] for x in ty_warn[:12])}")
    book_data = book.export(course, r.t, net["course"]["id"])
    if book_data:   # 本文の語を概念につなぐ（長押しでちょっと見る・押すとひと目。#723）
        import book_terms
        term_errors = book_terms.link_book(course, book_data)
        if term_errors:
            return fail("教科書の語の辞書（content/terms.yaml の名前と aliases）", term_errors)
        if "--lock-links" in argv:   # 結んだ語の台帳（意味を確かめたあとで更新する。06 §8・issue 868）
            (ROOT / "docs" / "book-links.json").write_text(json.dumps(book_terms.link_counts(book_data), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print("教科書の語の結びの台帳を更新した：docs/book-links.json")
        link_err = book_terms.link_lock_errors(book_data)
        if link_err:
            return fail("教科書の語の結び（台帳 docs/book-links.json との違い。新しい結びはカードの意味がその文に合うかを確かめ、合えば "
                        "python3 build/build.py --lock-links、合わなければ文を直すか章の link_as。減った結びも台帳を詰める。06 §8）", link_err)
    if book_data and book.leftover_errors(book_data):
        return fail("教科書の書き出し（部品の記号の残り）", book.leftover_errors(book_data))
    if book_data:
        import bookcode   # コピーして動く式・コードを動かし、結果の行と照らす（issue 760）
        code_errors = bookcode.walk_errors(book_data)
        if code_errors:
            return fail("教科書のコードの塊（動かした結果）", code_errors)
        bookcode.strip_out(book_data)
    if book_data and book.schema_errors(book_data):
        return fail("教科書の書き出し（docs/knowledge-net/schema/kn-book-v1.json）", book.schema_errors(book_data))
    legacy_errors, legacy_lines = legacy_status(pages)
    if legacy_errors:
        return fail("旧版の削除の管理表（publish/legacy.yaml）", legacy_errors)
    outdir = ROOT / "out" / "notion"
    outdir.mkdir(parents=True, exist_ok=True)
    for name, md in pages.items():
        (outdir / f"{name}.md").write_text(md, encoding="utf-8")
    print(f"生成：out/notion/ に {len(pages)} ページ、out/labs/ に {len(labs)} 版、out/site/ にラボ {sum(1 for e in site if not e['query'])} 本・図 {len(course.figures)}（問題・例題の図 {len(figs)}）（生成物の検査 OK）")
    from site_stamp import write_stamp
    write_stamp()   # out/site がどのコミットから作られたかの印（公開の前に deploy_site.sh が照らす。#330）
    if book_data:
        print(f"教科書：{book.write(book_data)}（章 {len(book_data['chapters'])}・書いた章 {sum(1 for x in book_data['chapters'] if x['status'] != 'planned')}）")
        miss = book_terms.unlinked_groups(course, book_data)
        join = book_terms.joined(course, book_data)
        if join:   # 複合語の前の部分だけを結んだかもしれない（レビュー v0.6）。止めない
            print(f"⚠ 教科書：結んだ語のすぐ後ろに漢字が続く所 {len(join)}：{'・'.join(join[:20])}（語の意味のままなら shared.yaml の book_link_joined_ok、複合語なら book_link_compounds へ）")
        order = book.order_notices(course, book.load_book())
        if order:   # 語の順（教える節より前の使用。試験の照らし表の順5）。止めない
            print(f"⚠ 教科書：教える節より前の節に出る語 {len(order)}（予告・案内なら行に節の番号か「次の節」を添える）：" + "／".join(x.split("：")[0] for x in order[:8]))
        stale = book.stale_supplements(book.load_book())
        wn = book.words_notices(book.load_book())
        if wn:   # 語と記号の台帳の避ける言い方（docs/production/11 の Z4）。止めない
            print(f"⚠ 教科書：語と記号の台帳（content/book-words.yaml）で避ける言い方 {len(wn)}：" + "／".join(wn[:8]))
        unl = book.unlisted_requires(book.load_book(), book_terms.link_counts(book_data))
        if unl:   # 本文で結んだ語の概念を、前の章が教えているのに requires にない（issue 901）。止めない
            per: dict = {}
            for cid, tid, _, _ in unl:
                per.setdefault(cid, []).append(tid.replace("TERM-", ""))
            print(f"⚠ 教科書：本文で使う前の章の概念が requires にない所 {len(unl)}（必須で使うなら by を書く。予告・一言の言及なら残してよい）："
                  + "／".join(f"{k}（{'・'.join(v)}）" for k, v in per.items()))
        if stale:   # 前の公開済みの章が教える概念を、まだ補っている（issue 901）。止めない
            print(f"⚠ 教科書：前の公開済みの章が教える概念を補っている所 {len(stale)}（by に替えるか、補いを残す理由を why に）：" + "／".join(stale))
        # 太字なのに概念に結ばれない語（#723）。直し方で分けて、全部を出す（包括レビュー ST-03）。止めない
        if miss["missing"]:
            n = sum(len(v) for v in miss["missing"].values())
            print(f"⚠ 教科書：文中の太字で、どの概念にもない語 {n}（概念にする・辞書だけの語にする。#726）")
            for cid, ws in miss["missing"].items():
                print(f"    {cid}（{len(ws)}）：{'／'.join(ws)}")
        if miss["heads"]:
            n = sum(len(v) for v in miss["heads"].values())
            print(f"⚠ 教科書：項目の頭の太字で、どの概念にもない語 {n}（語の定義なら上と同じ。見方の見出しなら語ではない）")
            for cid, ws in miss["heads"].items():
                print(f"    {cid}（{len(ws)}）：{'／'.join(ws)}")
        if miss["pending"]:
            print(f"⚠ 教科書：概念はあるが説明がまだの太字の語 {len(miss['pending'])}：{'・'.join(miss['pending'])}（定義1文を書けば結ばれる）")
        if miss["keep"]:
            print(f"  教科書：太字のまま結ばないと決めた語 {sum(len(v) for v in miss['keep'].values())}（shared.yaml の book_bold_keep：" + "・".join(f"{k} {len(v)}" for k, v in miss["keep"].items()) + "）")
        if miss["skip"]:
            print(f"  教科書：意図して結ばない太字の語 {len(miss['skip'])}：{'・'.join(miss['skip'])}（shared.yaml の book_link_skip・book_link_compounds）")
        for line in book.silent_counts(course, book.load_book()):   # 止めが黙って飛ばす所の数（issue 868）
            print(f"  教科書の止めの外：{line}")
        for line in section_refs.notices():   # issue 1082
            print(f"  ⚠️ 教科書：同じ章の節の番号と同じ数を手で書いている（節を指すなら {{{{sec:節の id}}}}、値ならそのまま）：{line}")
    filled = sum(1 for x in net["concepts"] if x["status"] == "filled")
    print(f"知識ネットワーク：{write_network(net)}（概念 {filled}・まだ説明のない概念 {len(net['concepts']) - filled}・関係 {len(net['relations'])}・導出 {len(net['derivations'])}）")
    if legacy_lines:
        print("旧版（publish/legacy.yaml）")
        print("\n".join(legacy_lines))
    import site_private   # 生成物の検査の最後：公開サイトに個人の記録の場所が出ていないか（守ること 4。全部を書き出したあとで見る）
    private_errors = site_private.errors(ROOT / "out" / "site", r.t)
    if private_errors:
        return fail("公開サイトに個人の記録の場所（publish/notion.yaml の personal_root）", private_errors)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
