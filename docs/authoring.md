# 原本の書き方（参考）

CLAUDE.md の決まりを、原本に書くときの形（記法・YAML の例・項目の一覧・build が止めるもの）と公開の手順。決まりそのもの（何をどこに置くか・なぜか）は CLAUDE.md が元で、ここはその書き方。食い違ったら CLAUDE.md に合わせて直す。

## 本文の記法（content/units/*/S*.md）

| 書き方 | 意味 |
| --- | --- |
| `::: task` 〜 `:::` | 問題文の枠（他に ask・key・summary・pattern・warn・info） |
| `::: toggle 題名` 〜 `:::` | 開閉する欄（答えなど） |
| `{{problem:Q-U09-001}}` | 問題を差し込む（番号・難度・答えの開閉は自動） |
| `{{lab:LAB-count}}` | ラボを埋め込む（自由に動かす版） |
| `{{lab:LAB-scale@s1-temp}}` | 場面ごとの版（最初のモード・数値・課題・予測を tool.yaml の presets に書く） |
| `{{fig:FIG-U03-population}}` | 図を入れる（説明文は content/assets.yaml） |
| `{{ref:REF-PQ-DB}}` | 旧版の問題集などへのリンク（shared.yaml の refs） |
| `{{unit:U14}}` `{{term:TERM-perm}}` | 単元・用語へのリンク（ID で書く。番号や名前を直接書かない） |
| `{{power:P3}}` `{{icon:lab}}` `{{stage:S2}}` | 力・補助・段階の印 |
| `{{shared:explain_pattern}}` | 共通文言 |
| `^ 文` | 灰色の補足行 |
| `**太字**` `$$数式$$` 表・リスト | そのまま |

**文の中の式**（本文・問題・用語・関係・主張の文。#366、2026-11-12）：記号が Unicode にあれば Unicode で書く（Xₙ・λᵏ・x̄・σ²・p̂）。ないもの（上付きの λ、下付きの y など）は `_` と `^( )` で書く（e^(−λ)・s_xy・r_xy）。TeX の `{ }`（t_{α/2}・Σ_{j=1}^{m}）は文に書かない（t(α/2)・言葉で言い換える）。1行で見せる式は `$$…$$`、確かめる式は概念の式の木（CLAUDE.md の式の決まり）。build では止めない（誤検出が多く、読み違いの害が小さい）。KaTeX で文の中の式を描く形は、画面に式の多い文が増えて iPhone で実際に読みにくくなったら見直す。

**Notion での出方**（#489、2026-11-17）：原本の書き方は上のまま。Notion に書き出すときだけ build（render_notion.py の for_phone）が変える：`_` の下付きは、行の中の下付きが全部 Unicode にある字（a e h i j k l m n o p r s t u v x と数字）なら Unicode の下付き（x̄_st → x̄ₛₜ）、1つでもない字（b・y・大文字・漢字）があれば、その行の下付きを全部 Notion の数式（$s_{xy}$）にする。コードの欄（```txt の式のまとめ）は iPhone の Notion で折り返さないので、🧮 の灰色の枠（1行ずつ）にする。3列以上の表は iPhone の Notion で右が切れる（列の幅が決まっていて、ページ幅に合わせる設定でも縮まない。2026-11-17 の実画面）ので、2列にまとめる：1列目はそのまま、2列目に残りの列を改行で重ね、3列目からは灰色の列の見出し（「気をつけること：」）を付ける（#492）。原本は3列のまま書いてよい。公開サイトの画面での出し方は #483 B。

## 例題のデータ（content/datasets.yaml。#717）

本文・図・ラボ・作業台・検算に同じ例題のデータを出すときは、値を書き写さず content/datasets.yaml に1か所だけ書く（条件の数は設定から、結果の数は計算から。渡辺さん 2026-12-05）。

```yaml
buy10: {name: 10人の購入額, unit: 千円, values: [1, 1, 2, 2, 2, 3, 3, 4, 5, 17]}
buy10_top: {name: いちばん大きい値を替える先, unit: 千円, value: 40}   # 1つの数の条件
```

- 本文・yaml の文：`{{data:buy10}}`（値の並び）、`{{val:mean(buy10)}}`（計算した数。式は検算の式と同じ関数と mean・median・mode。書式は `{{val:式|.1f}}`。小数第3位で割り切れない数は書式が要る。丸めは四捨五入で、丸めて値が変わる数のすぐ前に「＝」を書くと build が止まるので「≒」か「約」にする）、`{{list:sorted(buy10)[:5]}}`（計算した数の並び。「, 」でつなぐ。`{{list:式|sp}}` で空白でつなぐ：幹葉図の葉）。yaml の値そのものを `{{val:式}}` にすると数のまま、`{{list:式}}` にすると数の並びのまま入る（図のデータ：値を1つ変えたデータなど）
- 文章が成り立つ条件：データに `assumptions: [{expr, why, used_in}]`（偶数個・最頻値が1つ・右に裾など）。データを替えて崩れたら build が止める（#719 の R-03）
- yaml の値：`data: {dataset: buy10}`（図の spec・作業台の values）、`ticks: {dataset: buy10, distinct: true}`。値が `'{{val:式}}'` だけの文字列は数になる（ラボの expect）。`{{` で始まる値は引用符で囲む
- ラボの HTML：`v:{{data:buy10|json}}`（build/labs.py が展開する）
- 検算の式からもデータの id が使える。データの性質を固定する検算（`buy10 == [...] and statistics.median(buy10) == 2.5`）を単元の checks に置くと、データを替えたときに落ち、説明が成り立つかを確かめ直せる
- 展開は読み込みのとき（build/datasets.py）。ほかの build は展開した文だけを見る

## 教科書（content/textbook/。#717・#719）

組版の決まり（太字の意味・和字と数字の間の空白・引用・小問の番号）は docs/production/03 の 4.1「組版の表」が正本（#762）。build/typography.py が止める・知らせる。

読んで筋道をつかむ入口（CLAUDE.md の在り方）。index.yaml に章の並び、CH-xx.yaml に章、CH-xx/<節の id>.md に節の本文を書く。初学の体系的な説明の正本は章で、単元の初学からは `{{book:CH-08#s-mean}}` で章の節を指す（同じ説明を2か所に書かない）。

```yaml
id: CH-08
title: 代表値
version: 2
goal: …（ラボなしで言えるようになること。2〜3文。何を判断できるようになるか・取り違えるとどうなるかを、身近な場面で言う。手法の一覧にしない。渡辺さん 2026-12-10。issue 783）
requires:   # 本文が必須として使う概念：前の章（by）か、この章の節で補う（supplement は節の id、why）
  - {concept: TERM-sigma, supplement: s-mean, why: …}
  - {concept: TERM-freqtable, by: CH-07}
sections:   # id は URL の bs に出るので変えない。number は表示の番号（YAML の no は真偽になるので number と書く）
  - {id: s-mean, number: "8.2", title: 算術平均, lead: 合計・均等配分・重心, teaches: [TERM-mean]}
figures:    # 章の静止図（数は章の本文にある数だけ）
  - {id: FIG-CH08-shops, caption: …, spec: {type: dev, plain: true, rows: [{label: 店A, data: {dataset: shopA}}]}}
checks: [...]   # 本文に手で書いた数の検算
moved: {s-1: s-summary}   # 前に公開した節の印 → 今の節
practice: U06
```

- 節の本文の箱（表現の型）：def（定義）・read（式を読む）・words（統計の言葉）・deep（考え方を深める）・compare（比べて理解する）・caution（適用上の注意）・example（例題）・check（理解の確認。答えは続けて ::: toggle）。全部の節に機械的に入れず、読む流れを切らない所だけに使う
- build が止めるもの（build/book.py の先頭）：節の印・公開した印の消失（R-01）、⑥ の前提（前の章・この章の補い・章の中の順・補いが使う前か）と公開の審査（R-02）、章の checks を書くこと（使わない。issue 846）。単元と同じ止め（issue 851）：原稿の枠の誤り・本文の部品（{{term:}}・{{book:}}・{{lab:…@版}}・{{fig:}}）の行き先・問いのすぐ後ろに答えがない・公開した章の節が台帳にない・節の number が並びの順でない・表が3列を超える・practice の単元がない・章の YAML の文の組版（T1〜T3）。問いの答えの数（{{val}} も手書きも）は、tests/test_answers.py の一覧に、問いから独立に計算し直す小さな計算（ORACLES）を1つ足す。計算した数でないもの（章の番号・数え方の数）は EXEMPT に理由を書く。足し忘れは試験が止める（issue 846・855）。本文の「第8章8.8」「（9.6）」の節の番号はその章にあること、「〇〇の章で扱う」「後の章（〇〇）」の予告の話題は単元の題か語にあることを build が止める（中身が合うかは目で見る）
- まだ書いていない章は index.yaml に `status: planned` と予定の teaches だけ。公開した章の印は `python3 build/book.py --lock-ids` で docs/book-ids.json に固定する
- 例題の数は content/datasets.yaml から計算する（上の「例題のデータ」）。データに文章が成り立つ条件（assumptions）を書く
  - **数で言い切る文は {{say:式|文}} で、式と一緒に書く**（issue 846。2026-12-14）。画面には文だけが出て、式が偽なら止まる。文の中の数は全部、式にも書く（「8割」は 0.8 か 8、「1.7」は Fraction('1.7') など）。文の数だけを替えると止まる。章の checks（本文と別の所の検算）は使わない。文の数は単位で読む：「8割」は 8 か 0.8、「20%」は 20 か 0.2、単位のない数はその数だけ（issue 868）。数のすぐ後ろに不等号に写せる言葉（超える・以上・未満・以下）があれば、その数を片側に持つ同じ向きの比べを式に書く（「8割を超える」→ … > 0.8）。数のない言葉（「半分以下」）は、その向きの比べが式のどこかにあればよい。計算のない比べ（0.8 == 0.8）は止まる。写せない強さの言葉（だけ・ほとんど・ずっと）は止めず、レビューの目で見る
  - **割り切れるかは exact(x, k) で書く**（build/rounding.py。issue 868）：データの条件・検算の式で「小数第 k 位まで割り切れる」は `exact(x, k)`、整数かは `exact(x)`。`round(x, k) != x` のように round の前と後を比べる式は止まる（浮動小数のまま比べると、√7.84 を割り切れないと読んだ。R9C-03）
  - **1つの例の数は、全部 datasets から出すか、全部手で書いて {{say:}} で守るかのどちらか。混ぜない**。datasets にある例のデータから決まる数（最大・最小・「20日」「10人」などの個数）は手で書かない（build が止める。データと関係のない数は shared.yaml の data_label_ok に理由を書く。issue 846）（第9章の R9-09・第6章の R6-13 で2度出た：同じ例の数の一部だけが {{val}} で、残りが手書きだと、データを替えたとき本文・図・コードで違う数が出る）。例題・図・ラボ・コードに出る例は datasets から。説明の中だけに出る小さな例は手書き＋checks でよく、どちらにしたかを章の yaml の checks の前に1行書く
  - G2 を閉じる前に、例のデータを assumptions を満たす別の値に1つ替えて build を通し、生成した本文・図・ラボ・コードに元の数が残っていないかを確かめる（第6章では 80→100→90 を 400→500→440 に替えた。替える値も、そのデータの assumptions（ラボのつまみの範囲を含む）を満たすものにする）。止まった所は、文の言い方を assumptions で守るか、{{val}} にする
  - データがつながっていても、{{val}} の式そのものが意図した統計量とは限らない（第6章の R6-R2-01：3乗根の括弧が抜けた式が build・CI を通った）。章の中心の統計量（平均成長率・幾何平均など）は、生成した本文から数を読み取り、本文の式と別の計算と数学の性質（Gⁿ＝積・G≦算術平均など）で照らすテストを tests/ に置き、式をわざと崩すと落ちることを確かめる（例：TestGrowthMath）
  - ラボに渡す値（tool.yaml の set）は '{{val:…}}' だけ・'{{list:…}}' だけにする。文の書式（|c・負の数の「−」）を通すと JS が数に読めない（build が止める）。値の範囲（つまみの最小・最大・刻み）と、ラボが固定している値（最初の値など）も、そのデータの assumptions に used_in: [LAB-…] で書く（第6章の R6-R3-05：本文は最初の値200、ラボは100のまま、の組が通っていた）
  - 本文に見せる式には、丸めた値を入れない。丸める前の形（√0.9、(1＋20÷300)³）で書き、結果だけを丸める（R6-R3-03：0.9487³ から計算すると 76.85 になり、書いた 76.84 と合わなかった）
  - 先を見込む例は、仮定を数と同じ文に書き、見込む期間は、その仮定を読み手が確かめられる長さにする（R6-R3-01・02：「積み過ぎる」と言い切り、3年先では「同じ動きが続く」と平均成長率の見込みが合わなかった）
- 書き出し：out/site/book/stats2.json（型は knowledge-net の schema/kn-book-v1.json）。画面は知識ネットワークの読む画面
- Excel・R・Python で確かめる所には、コピーして動く式・コードの塊を置く（issue 760。書き方は docs/production/03 の 4、照らし方は build/bookcode.py の先頭）。値は塊の中に書き（データのセルを前提にしない）、結果の行（`=> {{val:…}}`。照らすためだけ）を必ず書き、本文で「どれで求めても○○になることを確かめよう」と1回言う
- 道具・関数・略語（表計算ソフトの関数など）を出すときは、初めて出た所で何をするものかを1文で添える。知っている前提で書かない（渡辺さん 2026-12-06。8.5 の QUARTILE.INC）
- 本文の語は build が概念につなぐ（#723）。手で印を付けない。概念の名前（括弧の外）と `aliases`（terms.yaml。どの文脈でも置き換えられる別名。製本 ① の 2）に当たる語を、出てくるたびに `[[stats2:TERM-…|語]]` にする（画面は薄い波線・長押しでちょっと見る・押すとひと目）。長い言い方が先。結ばない所：式・リンク・見出し・その語を定める定義の箱の中の語。ふだんの言葉の意味でも使う語（「範囲に入る」の範囲など）は shared.yaml の `book_link_skip` に理由と書く。辞書にない複合語の一部は結ばない：直前が漢字なら漢字の複合語（調和平均・母平均・名義尺度）の後ろとみなし、送り仮名を含む複合語（重み付き平均）は shared.yaml の `book_link_compounds` に書く（レビュー v0.5 の V05-02）。同じ言い方が2つの概念に当たると build が止まる。太字にしたのに辞書にない語は build が「辞書にない本文の用語」として数える（止めない。波線を消すかの目安）

- **場合の名前（case_names）**（#726。2026-12-11）：概念の基準の定義の中にある場合の名前（尺度の「名義尺度・順序尺度・間隔尺度・比例尺度」）は、互いの別名ではない（① の 2）ので aliases に書かず、terms.yaml の `case_names` に書く。教科書ではその語をその概念へ結ぶ。画面の別名には出さない
- **章ごとの読み替え（link_as）**（#740）：文脈で指すものが決まる語は、章の YAML に `link_as: {分散: TERM-data-var}` と書くと、その章ではその概念に結ぶ（第9章の「分散」はデータの分散）。別名（aliases）はどの文脈でも置き換えられる名前なので、文脈の読み替えは章に書く。長い語（不偏分散）はそのまま長い方に結ぶ。結んだ語のすぐ後ろに漢字が続く所は build が知らせる（複合語なら shared.yaml の book_link_compounds、語の意味のままなら book_link_joined_ok）
- **新しく結んだ語は台帳で止まる**（docs/book-links.json。06 §8・issue 868）：節ごとの「語→概念」の数が台帳より増えると build が止まる（直した文に新しく入った「平均」「倍率」が別の量のカードを開いたのが3回続いた）。カードの意味がその文に合うかを確かめ、合えば `python3 build/build.py --lock-links` で台帳を更新する。合わなければ文を直すか、link_as で読み替える。減っただけなら止めずに知らせる

## 問題の答えに「ラボで確かめる」を付ける

問題に `lab:` を書くと、答えの中にその問題の数値が入ったラボが入る。

```yaml
  lab:
    id: LAB-scale
    mode: unit                      # 最初に開くモード
    set: {kind: temp, a: 10, b: 15} # 問題の数値
    task: 課題の文（ラボの上に出る）
    predict: {type: number, key: "ratio:1", label: "K で B÷A", unit: "倍"}   # 予測するまで結果を隠す
    expect: 1.018                   # 予測の答え。テストでラボの計算値と照合する（HTML には入れない）
    why: 結果のあとに出す一言
```

場面の版はタブを1つ（mode）に絞る。複数見せるときは presets に `modes: [judge, bin]`。予測のある版では `set` で決めた選択欄（`data-key` の select）は文字になり、選べない。
Notion の埋め込み（高さ約320pxで固定）では小さい表示になる：予測の前は課題カードだけ、結果のあとは要点と操作だけ、表・式は「くわしく」、広く使うときは「大きく開く ↗」。`build/check_all.sh` が 360×320 で予測の前が枠に収まるかを調べる。

答えに問題文にない数が出るのに `checks` がないと build が止まる。計算した数でなければ `no_checks: 理由` を書く。

## 法則を見つける・解説付き再生（tool.yaml の presets）

法則を見つける（tool.yaml の presets、または問題の lab。応用・転用で使う）：

```yaml
  s3-rule:
    mode: power
    steps:                       # 2段以上。各段で予測する
      - label: n＝25             # 記録の表に出る条件の名前
        set: {n: 25}             # その段で変える値（前の段からの差分でよい）
        task: 課題の文
        predict: {type: number, key: power, label: "検出力"}
        expect: 0.516            # テストで照合（HTML には入れない）
        why: 結果のあとの一言
    law: {title: 式で説明する, lines: [式…], text: 説明, limit: この式で言えないこと}
```

解説付き再生（tour。#90、試作は LAB-pois@rel-approx-tour）：同じ段階データから「図で解説」（段ごとの静止図）・「アニメで解説」（ラボの再生）・「自分で触る」を作る。関係（変換・対比・導出）の説明に使う。予測は置かない。

```yaml
  rel-approx-tour:
    mode: approx
    tour:
      kmax: 10          # 棒を出す範囲。ラボと静止図で共有する
      decimals: 3       # 丸め。ラボと静止図で共有する
      steps:            # 2段以上
        - title: λ を決める
          text: 二項分布で **n×p＝λ** を一定に保つ。   # **…** を強調。埋め込み（360×320）に収まる長さ（2行まで）
          set: {n: 10, lam: 3, k: 3}                     # 段の始め＝前の段の終わり＋set
          focus: np                                      # 囲む場所（ラボの data-focus）
        - title: n を大きく
          text: '**n を大きく**すると p＝λ÷n は小さくなる。'
          frames: [{n: 15}, {n: 20}, {n: 30}]            # 再生で順に渡す値。補間しない（整数は整数で書く）
          ms: 900                                        # 1つの frame の時間（省略 900）
```

- 再生は今の段だけ動かして止まる（自動で次へ進めない）。操作は「前へ／再生／次へ」。「自分で動かす」で解説を止め、「解説に戻る」で値・説明・強調を止めた frame に戻す。
- 静止図は build が set か frames のある段ごとに作る（図ID `FIG-<ラボ>-<版>-<段>`）。関係の `figures:` に書くとネットワークに出る。
- 状態から静止図と照合する数を作る計算は build/tour.py の MODES に、ラボのモードごとに書く（今は LAB-pois の approx・geom・hyper・pois、LAB-binom の path・pmf、LAB-expect の joint）。段に `mode:` を書くと別のモードへ移る（値は持ち越さない。対比で2つの分布を段ごとに並べるときに使う）。テスト（test_labs.js）が段と frame ごとにラボの値と照合し、再生・戻る・埋め込みの収まりを確かめる。
- build が止めるもの：tour と predict・steps・task の同居、2段未満、text がない・`**` が閉じない、モードの set にない値、整数の値を小数で書く、MODES にないモード。

## 概念データの書き方（content/terms.yaml・relations.yaml）

ここは書き方（記法・項目・build が止めるもの）だけ。何を1つの概念にするか・どの関係で結ぶか・どの条件かの判断は製本（docs/rules/。① 概念・② 式と記号・③ 成立条件・④ 主張・⑤ 関係・⑥ 学ぶ順）。

### 概念のページの概要（`question`・`gist`。#577）

```yaml
  question: 同じ条件で n 回くり返すと、成功は何回くらいになる？
  gist: 成功確率が毎回同じで、前の結果に左右されない試行を n 回行い、成功回数を数える。何回成功するかの起こりやすさを並べたのが二項分布。
```

- 説明ありの概念に必ず書く（build が欠けを数えて警告する。docs/rollout.md の 1-5）。問いは1文で「？」で終わる。つまりは日常の言葉で1〜2文。
- 画面は 問い → つまり → 定義 の順に出す。面（シート）ではつまりを3行で切る。

**3つの欄の役割**（渡辺さん 2026-11-23）：

| 欄 | 役割 | 自分に聞くこと |
| --- | --- | --- |
| 問い | 学習者が考えることを1つ示す | この問いは、何を予想するよう求めているか |
| つまり | 「それはつまりどういうことか」を先に渡す：その考え方で何が判断でき、取り違えると何が起きるか。やりがちな判断・身近な場面を1つ入れる（渡辺さん 2026-12-10。前は「予想するための場面や手掛かり」（2026-11-23）で、場面の説明で終わり、何を意味するかが残らなかった。issue 783） | 結果や現象の説明で終わっていないか。読み手が自分の仕事・暮らしの判断に引き寄せられるか。1〜2文に収まるか |
| 定義 | 概念の意味と適用範囲を示す | 具体的な場面を離れても、何を指す概念か説明できるか |

**自己レビュー**：1語ずつ、3回に分けて読む。

1. 問い → つまり まで読む。問いの答えを先に一言で書き出し、その答えをつまりが与えていないか確かめる。
2. つまり → 定義 を続けて読む。つまりを省くと何が失われるかを一言で書く。具体的に言えれば残す理由がある。2文とも同じ手順を説明しているなら、言い方を変えて類似度を下げても重複は残る。
3. 成立条件を1つ外して読む。外した場面まで文案から同じ結論が出てしまうなら、条件を補うか、結論を含まない場面の描写に戻す。

差し替える前に確かめること：

- 旧文の後半も見る。定義と重なる冒頭を削るとき、後半にあった誤解の防止まで消えていないか。問いを考えるのに要るなら新文に残す。原理・誤解の欄で説明している内容は、そこで追えることを確かめる。
- 具体例の設定と、一般に成り立つ条件を見分ける。店や数字を変えても、概念との対応が崩れないか。
- つまりだけを見ても、何に注目すればよいか分かるようにする。場面を足して、ただの情景の描写にならないように。
- 確率の主張（近づく・起きる割合）の場面は、1回の流れだけを描かない。1回だと「必ずそうなる」と読める。くり返す・何人もが行う場面にして、数える物を書く（大数の法則・検出力など。2026-11-23 のレビュー）。
- 場面を、同じページの例の欄・反例の欄・誤解の欄と同じにしない。数だけでなく、場面（同じ対象・同じ日数）と、答えになる値（比など）も比べる。同じだと、問いの答えが例・反例の欄に出てしまう（データの標準化・標準偏差・無相関などで起きた）。
- 場面の設定が、成立条件をこっそり崩していないか見る。たとえば、同じ時刻に並んだ人の待ち時間は独立でない（中心極限定理）、データを見てから極端の向きを決める（p値）。
- 手続きを問う概念と、取り直しを前提にする推定の概念では、手続きの要件（開始位置をくじで選ぶ・店をくじで引いて全員を調べる・何からどう選んだか）を場面に入れる。入れないと、別の手続き（層別など）や、偏った取り方でも同じ結論になると読み違えられる。

**概要の図**（`chart:`。#577 の段3）：概念のページの先頭（つまりの下）に、画面がその場で描く図を1枚出す。

```yaml
  chart: {kind: poisson, lam: 3, kmax: 10, unit: 件, note: λ＝3 では 2件と3件がいちばん起こりやすい（どちらも約0.22）。}
```

- `kind` は分布（binom・bernoulli・poisson・geom・hyper・uniform・expo・normal・t・chi2・f）とデータの図（hist・boxplot・centers・scatter・line）。項目の名前は図の型（build/figures.py の dist・hist など）と同じで、描くのは math-lab の draw（math-lab の CLAUDE.md「図を描く関数」）。数は図を作るときにデータ・engine から求め、`note` に書いた数は `checks` で確かめる。
- `note` に ASCII のカンマを含むときは、YAML の流れの形が切れるので引用符で囲む。
- 付けるかは、その語の問いに図の設定（塗る範囲・柵・残差など）が答えるかで決める。付けない語は docs/completion-plan.md の段3 の表に理由と一緒に書く。
- 図の場面は、つまり（gist）の場面と同じにしない（上の「場面を…同じにしない」と同じ理由。つまりの問いの答えを図が先に見せない）。

類似度（つまりの1文目と定義の重なり）は読む順に使い、直すかどうかは「考える手掛かりが増えたか」で決める。1語ごとに次の記録を書き、独立なレビューが書き手の想定した手掛かりと、読者が受け取る意味を照らす。

```
概念名：
問いで考えてほしいこと：
つまりで渡す手掛かり：
読んだあとも学習者に残る判断：
直後の定義で初めて分かること：
削ると失われる説明と、その説明が残る場所：
成立条件を1つ外した例と、文案の読み取られ方：
判定と理由：採用／要修正／現状維持
```

### 問題 → 確かめる概念（`concepts:`）


```yaml
- id: Q-U13-021
  stage: S3
  concepts: [TERM-expect, TERM-var, TERM-sd, TERM-indep]   # 用語（説明のある概念）か REL-… の id
```

- build が止めるもの：用語・関係にない id、まだ説明のない用語（先に概念にする）、`concepts_linked` の単元で `concepts:` のない問題。
- 書いた概念は、ネットワークの概念の「確かめる問題」に出る。

### 概念・関係からラボを開く（`labs:`）

```yaml
  labs:
  - {id: LAB-expect, preset: s1-var, purpose: ずれの2乗の期待値として分散を組み立てる}
```

- 概念（terms.yaml）と関係（relations.yaml）に書ける。書けるのは id・preset・purpose だけ。URL は build が `site_base_url` から作る（配布先で空なら出さない）。
- build が止めるもの：ないラボ、そのラボにない場面の版（tool.yaml の presets）、id・preset・purpose 以外の項目。
- 公開サイトのネットワークでは、版を HTML のラボの iframe で開かず、JS の部品（math-lab の場面：Scene・Tour・Explore）で描く（#188 04b・#192）。build が版の mode・modes・set・task と、解説の段の状態（tour.states と同じ重ね方）を `play` として書き出す。予測の答え（expect・why・predict）は出さない。部品にないモードの版をネットワークから指すと、knowledge-net のテスト（tests/unit/scene.test.ts）が止まるので、先に math-lab の場面にモードを足す。本文（Notion）の `{{lab:…}}` は今までどおりHTML のラボ。

### 概念・関係に図を出す（`figures:`）

```yaml
  figures: [FIG-U14-concept]
```

- 概念と関係に書ける。書けるのは図の id だけ（unit.yaml の figures か content/assets.yaml にある図）。説明と URL は build が図の定義と `site_base_url` から作る（配布先で空なら出さない）。
- ネットワークの概念の詳細・関係の説明に出る（#88）。図の要らない線（前提など）には書かない。
- build が止めるもの：ない図、id 以外の書き方。

### 関係を開いたときの段と図（`stages:`・`chart:`。#188 04）

```yaml
  - id: REL-binom-hyper-contrast
    type: 比べる
    stages:          # 比べるは same・differ・so。移るは origin・operation・result。ほかの種類には書かない
      same: 当たりの数を数える。…
      differ: 戻して取る…か、戻さずに取る…か。
      so: 戻さない方が散らばりが小さい。…
    chart:           # pair＝2つの分布を並べた棒（binom・hyper・poisson）。normal＝二項分布に正規分布の曲線を重ねる（n・p）
      kind: pair
      a: {model: binom, n: 10, p: 0.3, label: 戻す（二項分布 n＝10・p＝0.3）}
      b: {model: hyper, n: 10, total: 20, success: 6, label: 戻さない（20個のうち当たり6個から10個）}
      note: どちらも平均は3個。…
    checks:          # 段・図の一言に数があれば書く（build が止める）
      - abs(10*0.3-3) < 1e-12 and abs(10*6/20-3) < 1e-12
```

- `focus`（任意）：このつながりが効く式の部品 `{formula: F-…, parts: [番号]}`。両端の概念のどちらかの式の parts の番号（ない式・範囲の外の番号は build が止める）。つながりの地図で選ぶと、その部品を光らせる（前提のつながりに使う。#188 07c）。
- `question`（任意）：このつながりで考える問い。概念のページのつながりの地図で点を選ぶと、最初に出る（その下に解説の段。#188 07c）。答えを書かない（問いの形にする）。
- 面の並びは つまり → 段 → 図 → 成立条件 → 解説・触る。段の名前（同じ所・違う所・だから／元の形・変える操作・行き着く形）は画面が付ける。ほかの種類は段を書かず、説明が1段（なぜその一種か・何に従うか など）になる。
- 図は画面がその場で engine の確率から描く（画像にしない）。`chart` のある関係では、画像の `figures` を面に重ねて出さない（`figures` は Notion の側で使う）。
- 図の中で学習者に予測させる数（実験室で確かめる数）を先に見せない。図は設定を1つに固定し、条件を変えて確かめるのは実験室に任せる。

### 関係図に移す（`group:`・一種・定める・`axis:`。#233）

決まりは定義書 docs/relation-map.md、手順と見本（確率分布）は設計書 docs/relation-map-design.md の 2・4。1つの分類ずつ移す。

```yaml
# shared.yaml
concept_groups:
  - {id: GRP-dist-count, category: 確率分布, name: くり返して数える, summary: 同じ条件でくり返して、成功の数を数える}
relation_map_ready: [確率分布]   # 書き終えた分類だけ
# terms.yaml
- id: TERM-binom
  group: GRP-dist-count
# relations.yaml
- {id: REL-comb-binom, from: TERM-comb, to: TERM-binom, type: 定める, description: …, version: 2}
- {id: REL-binom-hyper-contrast, …, type: 比べる, axis: 取り出し方, same: …, differ: …}
```

- まとまりの id は `GRP-`。まとまりの分類と語の category は同じにする（build が止める）。
- 一種の親は1つまで。比べるには axis。どの種類で書くかの判断は製本 ⑤・⑥。
- 関係の種類を変えたら version を1つ上げ、description を新しい意味に直す。ID は変えない。
- 定義の依存（定める）と前提知識は直接の1段だけ。定義の依存の輪と、たどれば着く前提知識の重ね（A → B → C があるのに A → C を前提知識で書く）は build が止める（#249 ③。前提知識の重ねは学ぶ順の候補でたどる。下の「学ぶ順」）。

### 学ぶ順（content/learning.yaml。M6・#266）

学ぶ順 ＝ 関係から求める候補 ＋ 足す − 外す（製本 ⑥ の 2）。候補は build（build/learning.py）が ⑥ の 3 の向きで関係から求めるので、原本には書かない。前提（learning）を関係（relations.yaml）に書くと build が止める。

```yaml
learning:
  - id: LRN-indep-binom      # 足す：関係にはないが先に知っておきたいもの
    op: add
    from: TERM-indep          # 先に学ぶ
    to: TERM-binom            # 後に学ぶ
    version: 1
    reason: 各回が独立なので、1通りの確率が掛け算で求まる。
    units: [U14]              # 任意：その前提知識を使う単元（⑥ の 5 の 4 の根拠）
    question: なぜ並び1つの確率を掛け算で出せるのか？   # 任意：画面の前提知識のつながりで最初に出る問い
    focus: {formula: F-binom-pmf, parts: [1, 2]}        # 任意：効く式の部品
  - id: LRN-remove-t-normal  # 外す：候補のうち、学ぶ順では先に要らないもの
    op: remove
    from: TERM-t
    to: TERM-std-normal
    version: 1
    reason: 標準正規分布は t 分布の定義に使うので先に学ぶ。
```

- id は `LRN-`。理由の1文は必須（足す・外すとも）。version は1から、組か理由の意味が変わる書き直しで上げる。
- build が止めるもの：外す組が候補にない・足す組が候補と同じ・たどれば着く足す（直接の1段だけ）・合わせた学ぶ順の輪（輪の組と、来た関係の id を出す）・用語にない概念。
- 書き出し（型 v2 の改訂4）：`learning`（この行）と `learning_order`（仕上がりの組と、どこから来たか〔candidate は関係・導出の id、add は LRN- の id〕）。画面は learning_order だけで並べ、足すを「前提知識」として描く。
- 関係を足す・種類を変えると候補が変わる。輪や重ねで止まったら、⑥ の 3 の向きは変えず、組ごとに外すか足すを見直す（⑥ の 5 の 7）。

### 製本の形（型 v2）で書く（`type` を ⑤ の種類に・`forms`・`claims`。#287）

製本への移行（M5）で分類ごとに移すときの書き方。意味の判断は製本（関係は ⑤、概念は ①③、主張は ④）、項目の意味は設計書 docs/schema-v2-design.md。

```yaml
# relations.yaml：移した行は、その場で type を ⑤ の種類にし、⑤ の項目を足す（id は変えない。意味が変わるので version を1つ上げる）
- {id: REL-bernoulli-binom, from: TERM-bernoulli, to: TERM-binom, type: 特別な場合, fix: param_value, fix_text: 二項分布の n を 1 にする, …}
- {id: REL-…, type: 導ける, claim: CLM-13, …}            # 主張は claims.yaml の id
# terms.yaml
- id: TERM-binom
  forms: [distribution]          # 姿（① の 3）。2つ以上なら関係の側に from_form・to_form
  claims: [CLM-6]                # この概念が主語の主張
- id: TERM-indep
  basis: {text: P(A∩B)＝P(A)P(B), terms: [TERM-prob]}   # 基準の定義が文のとき（式なら basis_formula）
# claims.yaml
claims:
  - id: CLM-6                    # ④ の番号（④-28b → CLM-28b、13 の反例 → CLM-13-counter）
    label: ④-6
    kind: 等しい
    statement: {text: X ～ B(n, p) なら E(X)＝np}
    premises: {subjects: [TERM-binom]}
    conclusion: {subjects: [TERM-expect]}
    conditions: [{text: …, kind: 仮定}]   # 主張の仮定（掛かる先は claim）
    version: 1
```

- 関係の種類は ⑤ の10種類だけ（v1 の種類と premise は build が止める。M7・#267）。種類ごとの項目（fix・claim・properties など）は relation-types.yaml の required。
- 姿のない端・基準の定義に出る概念の扱いの漏れなどを build が止める（設計書 3.2。shared.yaml の `v2_ready` の分類）。
- 主張を claims.yaml に移したら、製本 ④ の §6 からその行を消し、「原本へ移した」と書く（記録の置き場は1つ。README の運用の決まり 5）。
- 線にしない主張（⑤ の 4 の帰結の例など）に解説付きのラボ・図・つまりを置くときは、主張に `labs`・`figures`・`gist` を書く（関係と同じ形。型 v2 の改訂3）。問題の `concepts:` とまとまりの矢印（shared.yaml の group_relations の `claims`）からも主張を指せる。
- 移した主張の確かめの記録は claims.yaml の `verification`（④ の §9 から行を外す）。新しく足した主張は、④ の §6 に番号だけを取り（「原本で足した」）、確かめが済むまで確認済みに数えない。

### 文脈の見出し（`heading_of`。#302）

意味を共有し、対象と文脈が違う語（母平均と期待値など）は、共有する概念に意味を1つだけ持ち、見出しの語は `heading_of` だけを書く（判断の正本は製本 ① の 2）。

```yaml
- id: TERM-pop-mean
  name: 母平均
  category: 推定                 # 見出しにも分類・姿・版を書く（推定するなどの関係の端になる）
  forms: [number]
  heading_of:
    concept: TERM-expect         # 共有する概念（説明のある概念。見出しは指せない）
    correspondence: 母集団の分布の期待値（μ＝E(X)。X は母集団から無作為に1つ取り出した要素の値）
    object_diff: 期待値は確率分布（確率変数）について言う。母平均は母集団について言う
    context_diff: 母平均は推測統計の中で…として出る。期待値は確率の計算の中で…として出る
  version: 1
```

- 同じ手続きを取り方ごとに読む見出し（独立性検定・同質性の検定）は、`heading_of.context` に取り方・H₀・この文脈の成立条件を構造で書く（#475。型 v2 の改訂7）：
  ```yaml
    context:
      sampling: 行ごとの標本数 n₁, …, n_r を先に決め、…
      null_hypothesis: {text: どの行でも、列の区分の確率が等しい, terms: [TERM-…]}   # terms は文に出る概念（任意）
      conditions:                  # ③ の区分の行（仮定は保証する主張 claim。build が止める）
      - {text: …, kind: 仮定, claim: CLM-28c, outside: …}
  ```
  文脈によらない条件（要件・目安）は共有する概念の conditions に書く（文脈の見出しに同じ行を重ねない）。
- 見出しは definition・short・basis・式・conditions（共有する概念の成立条件）・原理・例・反例・誤解・ラボ・図・主張を持たない（共有する概念に書く。build が止める）。文脈ごとの仮定の行は、上の context に書く。書き出しの状態は `heading`（画面は定義の代わりに3つの文を出し、共有する概念へ1手で行く）。
- 共有する概念の前に読む順は、学ぶ順の足すで書く（共有する概念 → 見出し。⑥ の 5 の 9）。
- 問題の `concepts:` は見出しを指さない。共有する概念か、見出しを端にする関係（標本平均 → 母平均 の推定する など）を指す（build が止める）。

### 成立条件の区分（`conditions` の行。#249 ①）

成立条件の1行は、文字のままか、区分を書いた形のどちらか。移した分類（`relation_map_ready`）では、概念の `conditions.math` の全部の行と、行き先がその分類の関係の `conditions` の全部の行に区分を書く（build が止める）。`conditions.data` で区分のない行は「データで確かめる手掛かり」になる。

仮定の行を主張の条件へ移して要件の行が残らない概念は `math: []` と書く（#532。例：標準正規分布の仮定は ④-2 の条件）。そのときは、その概念を結論の述語にする主張（retired でなく、条件の行のあるもの）が要る（build が止める）。どの主張に移したかは build では見ないので、移したら主張の version を上げ、独立な確かめを記録する。画面は、要件も手掛かりもない概念に成立条件の段を出さない。

```yaml
# terms.yaml（概念）
- id: TERM-binom
  basis_formula: F-binom-pmf          # 基準にする定義の式（定義1文は学習者向けの導入のまま）
  conditions:
    math:
    - text: n は1以上の整数・0≦p≦1
      kind: 要件                       # 定義の母数の範囲
      outside: 母数が範囲の外なら、この定義の二項分布として扱えない
    - text: 各回が独立
      kind: 仮定                       # その分布になることを保証する仮定
      claim: 成功回数が B(n, p) に従う
      outside: 成功回数に二項分布を使えるとは保証できない（偶然に一致することはある）
      terms: [TERM-indep]              # 文に出る概念（画面は押せる札にする）
    data:
    - 客ごとの購入が互いに影響しないかを確かめる   # 区分なし＝手掛かり
# relations.yaml（関係）
  conditions:
  - text: np≧5 かつ n(1−p)≧5
    kind: 目安
    outside: この目安では近似を勧められない。精度を別に確かめる
    target: 二項分布の正規近似
    source: {source: …, locator: …}    # shared.yaml の sources の名前
```

区分の意味と掛かる先の判断の正本は製本 ③（docs/rules/conditions.md）。下は書くときの要約。

- **要件**：採用している定義を満たさない（母数が範囲の外など）。外れると、この定義のものとして扱えない。
- **仮定**：その定理・モデルによる保証が使えない。結論が偽とは限らない（独立でなくても、たまたまその分布になることはある）。`claim` に何を保証する仮定かを書く。
- **目安**：この目安では適用を勧められない。精度を別に確かめる。`target`（対象の近似）と `source`（出典）を書く。
- 定義そのもの（「確率密度が f(x) の式で表される」など）は成立条件に書かない。手順（連続修正で境目を 0.5 ずらす）も書かない（説明か段に書く）。
- 区分を書いても、行の文（`text`）は文字の一覧として読まれる（実験室の反例の `breaks`・式のレビューの指紋）。文を変えると、その式のレビューは古くなる。
- 分布は確率関数・確率密度の式を基準の定義にする（`basis_formula`。判断は製本 ①）。「独立な試行の成功回数」などの生まれ方は、その分布になることを保証する仮定。
- 基準の定義の式の木に出る記号に `concept` があると、その概念は定めるの候補になる（#86）。名前が定義に出るのは必要条件で、十分条件ではない（製本 ⑤ の構成）。候補ごとに、材料を書くか、構成要素にしないなら `basis_excludes` に理由を書く（種類の親は書かない。関係から外れる）。build は扱っていない候補を警告し、移した分類（`v2_ready`）では止める。

```yaml
- id: TERM-binom
  basis_formula: F-binom-pmf
  basis_excludes:                      # 公開データでは basis.excludes（型 v2 の改訂2）
  - concept: TERM-dist
    kind: 使われる場                   # ⑤ の「構成要素にしないもの」のどれか。合わないときは書かず ⑤ の未決にする
    text: 外す理由の1文
```

### 式の分解の木（`formulas[].tree`）


```yaml
  formulas:
  - id: F-std-def                 # 式 ID（F-…。変えない・消さない。#118 D1）。tex は書かない（build が木から作る）
    symbols:
    - {symbol: Z, meaning: 標準化した値, key: Z, kind: rv}
    - {symbol: X, meaning: 確率変数, key: X, kind: rv}
    - {symbol: μ, meaning: X の期待値, key: mu, concept: TERM-expect, kind: param}
    - {symbol: σ, meaning: X の標準偏差, key: sigma, concept: TERM-sd, kind: param}
    tree: {"op": "eq", "args": [{"sym": "Z"}, {"op": "div", "args": [{"op": "sub", "args": [{"sym": "X"}, {"sym": "mu"}]}, {"sym": "sigma"}]}]}
```

- 葉は `{"sym": key}` か `{"num": 数}`。演算は eq・add・sub・mul・div・pow・neg・sqrt・abs・sum・prod・int・fn（kn-schema の formulaNode）。sum・prod・int は `var`（動かす記号）と `lower`・`upper`。
- `fn` の `name` は、その式の symbols の key（E・V・P・Cov・comb・fact など。記号に `concept` を書けば、その概念の式へ開く）か、記号に書かなくてよい共通の関数（exp・log）。
- 比べる（＜・≦・＞・≧）は `op` の `lt`・`le`・`gt`・`ge` で書く。引数は2つ以上で、左から読む関係の連なり（X＞x は `{op: gt, args: [X, x]}`、a≦X≦b は `{op: le, args: [a, X, b]}`）。値は隣どうしが全部成り立てば 1、どれか崩れれば 0。前の fn の gt・between などは build が止める（#72 案 A。2026-11-26）。契約の conditions の木も、一番上は比べる op。
- 記号の `kind`：value（1つの値）・data（データの一覧）・rv（確率変数）・param（母数）・index（添え字）・const（定数）。
- build が止めるもの：symbols の key にない葉・関数・動かす記号、記号の `concept` が用語にない、知らない演算。
- build が型で検査し、out/site/net/stats2.json を書き出す。画面はこの JSON だけを読む。個人の理解度・得点・復習日は概念の原本に入れない（個人用の学習記録へ）。

## 実験室の定義の書き方（content/experiments.yaml）

ここは書き方だけ。何を問いにし、何ができれば理解したとするかの判断は製本 ⑦（docs/rules/inquiry.md）。

### 式の作業台

概念の `workspace`（パターン1：式で決まる分布。型の改訂8・10）は、`formula`（主役の式の番号）・`vary`（つまみで動かす記号。主役の式の、定義域のある記号）・`over`（横軸の記号。下限のある整数）・任意の `mean`（期待値の式の番号）・`linear`（E(aX＋b) の式の番号）・`initial`（開いたときの記号の値。`vary` か `over` の記号と数）を持つ。

- 横軸に上限がない分布（ポアソン・幾何・負の二項の k）も書ける。画面が、その先の確率が 0.01% 未満になる所まで並べ、切った先の確率を図の下に出す（#608）。
- `initial` を書かない記号は、画面が定義域から決める（整数は 10、0〜1 は 0.3、それ以外は範囲の真ん中）。例の値で始めたいとき（ポアソン分布の λ＝3 など）に書く。
- 例：`workspace: {formula: 0, vary: [lambda], over: k, mean: 1, initial: {lambda: 3, k: 3}}`

### 値の表の作業台

概念の `table_workspace`（型の改訂15、#119）は `formula`（期待値の定義の式の番号）、任意の `linear`（E(aX＋b)の式の番号）、`tables`（実験室の値の表のテーマを指す：`{experiment: EXP-…, theme: テーマ id, use: start か compare}`。値・重みを2か所に書かない）を持つ。build がテーマから値・重み・呼び名・単位を写して公開の JSON（型の valueTable）にし、式の参照・テーマの有無・値・重みを検査する。同じテーマなら作業台と実験室で値・重み・期待値が一致する。

概念の `curve_workspace`（連続の分布の作業台＝パターン3。型の改訂19、#608。渡辺さん 2026-11-28）は、境目を指で引くと塗った面積（区間の確率）・結果・計算の段が動く作業台。

```yaml
  curve_workspace: {formula: 1, family: normal, vary: [mu, sigma], lo: a, hi: b, dir: between, initial: {mu: 500, sigma: 4, a: 496, b: 504}}
```

- `formula`：主役の式の番号。P(a≦X≦b)＝∫ₐᵇ f(x)dx＝（分布ごとの閉じた形）の連なりにし、f は分布の概念を指す（作業台で密度の式に開ける）。`parts` に面積と閉じた形の2つを書く
- `family`：normal・std-normal・expo・uniform（engine の連続の分布）。`vary` はその母数の記号（正規 mu・sigma、指数 lambda、一様 a・b）だけで、開いたときの値を `initial` に書く（画面がつまみの範囲をその大きさで決める）
- `lo`・`hi`：区間の両端の値の記号（一様分布は母数の a・b と分けて c・d）。`dir`：開いたときの向き（le 以下・ge 以上・between 間・out 外側）
- build が、式の番号・母数・端の記号・向き・開いたときの値（lo ≦ hi）を止める

概念の `data_workspace`（データの作業台＝パターン4。型の改訂20、#673。渡辺さん 2026-12-04）は、データの値（札のつまみ・点を横に引く）を変えると、主役の式の値・計算の段・点の図と箱ひげ図が一緒に動く作業台。

```yaml
  data_workspace:
    formula: 0
    sets:
    - {id: b5, name: 売場B の5日, unit: 個, values: [4, 7, 10, 13, 16], lo: 0, hi: 30}
```

- `formula`：主役の式の番号。データの値は記号 x（`kind: data`）を添え字で呼ぶ `{op: fn, name: x, args: [{sym: i}]}`（xᵢ と下付きで出る）、Σ は `var: i, lower: 1, upper: n`。画面がデータから値を入れる記号は n・x̄（xbar）・v・S・s²（s2）・s・CV の key だけ（ほかの記号は build が止める）
- `sets`：場面。値は 1〜20 個（主役の式の n の下限以上）、`lo`〜`hi` は値のつまみと点を引ける範囲、`step` は刻み（既定 1）。build が、値の個数・範囲・id の重なりを止める

### 項目

- `links`：つなぐ概念（説明のある用語）と線（関係・導出）。地図と実験室を行き来する
- `start`（前の条件）と `compare`（問いで変える条件）、`vary`（条件の範囲）。`reason`（考察の段＝理由を考える段：概念の式と1〜3行。段の名前は 2026-11-05 に「理由」から「考察」へ。#224）
- `themes`：場面（こういう時に使う）。計算は同じで、並びの絵・言葉・最初の p が変わる
- `counterexamples`：反例を実験する。成り立つ条件（`breaks`。概念の `conditions.math` の言葉で）を1つ崩した起き方（urn・streak・mix）で理論とのずれを見る。数は概念しだい
- 反例の `effect`（平均・散らばりの向き。mean: same・spread: larger／smaller）：build（build/effects.py）が起き方の定義から分布を分数で求め、vary の全部の n・p とテーマの p で確かめる。端（n＝1・割合 0・1）は「同じ」になることも確かめる。公開の JSON には出さない（画面は engine の mechanismMoments から答えを求める）
- `model`：`binom`（二項分布。vary・start・compare）か `table`（値の表。#119：テーマごとに values・labels・start と compare の重み・change、反例は values と weights の表）。値の表は、値が小さい順・重みと呼び名が値と同じ数・前と変えた重みが違うことを build が確かめる
- 値の表のテーマの `same_mean`（型の改訂6。#119 の D-01）：`{weights, change}`。期待値が `start` と同じ別の表と、何を変えたかの文（「期待値が同じ」とは書かない。予測の答えになる）。開く先は問いの `open: same-mean`。build が、重みが全部正（`start` も）・期待値が分数でちょうど等しい・分散の比が 1.4 以上（実験で差が見える）を止める。考察の式は `spread_reason`（形は `reason` と同じ。分散の値ごとの和 F-var-sum を指す）

## 図の型（build/figures.py）

図は設定から作る：`bands`（クロス集計表の帯グラフ。行ごとの割合を100%の横帯にし、全体の区切りを点線で通す。rows に度数、cats に列の名前。割合は図の中で計算する。凡例は右端を越えたら次の行へ。`total: false` で全体の帯と区切りの点線を足さない）、`pie`（円グラフ。`{type: pie, parts: [[野菜, 80], [果物, 60]], unit: 万円}`。割合と中心角は図の中で合計から計算する。同じ分類は帯と同じ色。#696）、`popsample`（母集団と標本・どちらの側の数か）、`frame`（母集団の中に抽出枠、その中に標本の丸。枠の中の包含確率 n÷N と枠の外の確率0。`{type: frame, unit: 店, pop: {label: 地域の全店, n: 105}, frame: {label: 店舗台帳, n: 100}, sample: {label: 選んだ店, n: 10}}`）、`ladder`（尺度の段にデータを置く）、`bars`、`pairs`、`product`、`capture`、`fpc`、`hist`、`boxplot`（`iqr: false` で下の数の行から IQR を外す。四分位範囲を教える前の章で使う）、`line`、`dev`（平均からの偏差。`grand: true` で群に分けたデータとし、全体の平均の点線と、群の平均から全体の平均までの太い線を足し、群間と群内の平方和を下に出す）、`scatter`（散布図。`show: cov` で平均の点からの偏差の積を長方形にし、共分散を下に出す。`show: resid` で平均の線からの偏差と最小二乗の直線からの残差を並べ、それぞれの2乗の和を出す。`{type: scatter, show: resid, points: [[1, 3], [2, 5]], x: {label: x, lo: 1, hi: 5, step: 1}, y: {label: y, lo: 3, hi: 7, step: 1}}`。目盛りの数も本文にある数にする）、`grid`（格子で抽出の選び方を並べる。行がまとまり〔地域〕で、塗った升が選んだ要素。`{type: grid, rows: 10, cols: 10, panels: [{label: 層化, pick: strat}, {label: 集落, pick: cluster}]}`。pick は strat・cluster・systematic・srs・half（全体の半分。`rest: true` で残りの升を別の色で塗り、2つの群に分けた形にする）で、升の位置は図の側で決める）、`paths`（n 回中ちょうど k 回成功する並びを全部書き出す。解説付き再生の静止図）、`joint`（2つの 0/1 の同時確率の2×2の表。独立なら の値つき）、`sets`（標本空間の結果を並べ、2つの事象 A・B を上下の帯で、両方を太い枠で示す。加法定理の数の行つき。例：`{type: sets, outcomes: [1, 2, 3, 4, 5, 6], a: [2, 4, 6], b: [4, 5, 6], name_a: 偶数, name_b: 4以上}`）、`count_tree`（1000 個で数える樹形図。原因の個数 → 結果の個数、結果ありの2本を太く、下に全確率と事後確率。`{type: count_tree, n: 1000, prior: 0.02, sens: 0.9, fpr: 0.05, name: 不良, other: 良品, event: 検出}`）、`tree`（袋から2回引く樹形図。枝に確率、道すじの先に掛けた確率。`{type: tree, red: 2, blue: 3, replace: false, highlight: [赤, 赤], products: highlight}`。products: highlight で掛けた確率は太くした道すじだけ）、`arrange`（n 人から r 人の組と、役割ありならその中の並べ方を書き出す。下に順列・組合せの数。解説付き再生の静止図）、`dist`（確率分布の棒か曲線。期待値の▲・±標準偏差の帯・確率の面積。例：`{type: dist, family: binom, n: 4, p: 0.25, unit: 人, highlight: [1]}`、`{type: dist, family: normal, mu: 100, sigma: 10, ticks: [70, 130, 10], shade: [{from: 90, to: 110, label: 約68%}]}`。family は table・binom・poisson・geom・hyper・normal・uniform・expo・xbar_expo・t（`df`）・f（`d1`・`d2`。分子の自由度 1・2 は縦を切る）（平均 mu の指数分布の n 個の平均。`{family: xbar_expo, mu: 5, n: 30}`）。`upto: k` で k 以下の棒を全部塗る。`band_label` で帯の見出しを替える（例：±2標準誤差）。連続の分布にも `overlay: {family: normal, …}` で正規分布の曲線を点線で重ねられる。`overlay` で2つ目の分布を点線の棒か正規分布の曲線で重ね、`lines` で数の行、`maxdiff` で差の最大（丸めて0になるときは「0.001未満」）を出す）。新しい形が要るときは figures.py に型を足す（設定から作れない図を手で描かない）。

**図の色とダーク**（#582。2026-11-27）：図の色は svgkit の名前の付いた色（tokens.json の写しの色）だけを使う。公開サイトに置くとき、build（labs.fig_bytes → svgkit.themed）が、ダークの画面で明るい値を暗い値に置き換える規則を SVG に足す（アプリも Notion も、端末が暗い設定なら暗い図になる）。置き換えのない色が図にあると build が止まる。あわせて、色そのものを暗い値にした暗い版（`fig/<ID>.dark.svg`。svgkit.dark）も置き、公開データの図の参照に `url_dark` として載せる。画面はページの media（`<picture>`）で版を選ぶ（SVG の中の規則は、iPhone の Safari で前へ・次へで替えた図に効かなかった。2026-11-27）。Notion は明るい版（規則つき）を読む。図の URL の `?v=` は、それぞれの版の中身から作る。手で描いた図（assets/figures の2枚）は明るいまま出し、暗い版を作らない。

**重なる2つの量は両方見せる**（2026-12-10。第6章の R6-R3-08。review761 に続く2例目）：同じ所に2つの線・量が重なる図とラボでは、片方が隠れないようにする。折れ線（line）は、あとの線と重なる区間（続けて2点が同じ値）を持つ系列だけを math-lab が太く描くので、図の側で書くことはない（重ならない線は太くしない。太さが強調に見えるため。R6-R4-01）。ほかの型やラボで重なるときは、太さの入れ子（下を太く、上を細く）で両方の色が見えるようにする。決定は knowledge-net の docs/decisions.md。

## 直したら一緒に直すもの（#336）

1つを直すと、別の所も直さないと build・CI・記録が食い違うもの。M5 で取りこぼした（件数の誤り・見本の作り直し忘れなど）ので、一覧にする。数は手で数えず、原本から数える。

| 直したもの | 一緒に直すもの |
| --- | --- |
| 式の契約（content/formula-contracts.yaml の kinds など） | `python3 build/formula_fixture.py` で式の見本（docs/formula-correctness/formulas.json）を作り直す。分類の表（docs/formula-correctness/classification.md）の種類 |
| 式の木・記号・概念の conditions・basis_formula、契約の review_refs が指すもの（導出・実験室の反例と問い） | `python3 build/formulas.py --fingerprint F-…` で指紋を見る。代表の式なら独立なレビューの記録を同じ PR で新しくし、`--publish-check` を通す（`check_changed.py` が掛かると知らせる。2026-11-11：#357 で実験室の反例を直して main を公開できなくなった） |
| 主張（content/claims.yaml）を足す・移す | docs/rules/claims.md の §6 の行と §9 の確かめの記録。verification の version は文字列で書く（`'4660318'`。数だけの短い SHA は数として読まれる） |
| 関係を足す・外す・種類を変える | 外した id を原本・テストから探す。記録（check-pairs.md）に書く件数は原本から数える |
| 分類を移す（v2_ready に足す） | docs/rules/migration.md の 2・4。テストが原本の中身（ある種類の行・まだ移していない分類）に頼っていないか（頼るテストは写しの中で例を作る） |
| 骨格の語に説明（definition）を書く | テストがその語を「骨格の例」に使っていないか（tests/test_build.py の `as_skeleton` でテストの中だけ骨格に戻す。2026-11-15：W1 で TERM-perm に説明を書いて3つのテストが落ちた）。式を足したら `python3 build/formula_fixture.py` |
| 概念（語）を足す・分ける・ラボの付け先を移す・骨格の語に説明を書く | build/term_icons.py の印。knowledge-net の見本を取り込むとき、画面のテストが語を名前・ID・数で指していないかを探す（tests/e2e/・tests/unit/ で語の名前・`TERM-`・数を grep）。数は見本から数え、骨格・特定の状態の語はテストの中で作る（page.route は `/sample\/stats2\.json(\?\|$)/` のように問い合わせ付きの URL も拾う形で）。手元で画面のテストを走らせる前に `npm run build`（dist がないと画面が空のまま落ちる）。2026-11-17：#312・#53 で3つの画面のテストと1つの単体テストが落ちた（knowledge-net #266） |
| 文脈の見出しを足す（heading_of）・概念の状態で数える所を足す | 概念の状態（説明あり・見出し・骨格・まだ）は build/model.py の `term_state`・`term_written` の1か所で決める（#483）。新しく状態で数える・選ぶ所を足すときは、`definition` の有無で直接数えず、これを呼ぶ（test_term_state_is_shared が4か所をそろえて確かめる）。見出しは定義を持たないが、書き終えた形。2026-11-17：#302・#475 のあと、進み具合が 137/141・旧版の統計用語辞典が「まだ」に戻った |
| 製本の未決を足す・決める | 担当する製本の「未決」と履歴（check-pairs.md だけに書かない） |
| 応用の数の組（solve・choices）を替える | その method の apply-texts・walk-texts の文を全部読み直す（前の組の言い方が残る。#401：binom-D-02 の「平均が同じでも」） |
| 実験室のテーマを足す・替える | 全部の問いの全部の段（予測・観察・考察の見出し・応用）を、そのテーマで画面に出して読む。数える語・単位・見出しの向きが結果と合うか（#401：E-01 の見出しがさいころで逆・C-01 の単位） |
| レビューの指摘を直す | 同じ言い方が出る所（原本・画面の文・解き方の文）を grep で探してから閉じる（#401：B-01 の「期待値が有限なら」を judge だけ直して画面に残した） |

作業の順の決まり：
- 確かめ（`check_changed.py`）を走らせている間は、同じ作業フォルダの原本を書き換えない。並べて作業するときは `git worktree add` で別の作業フォルダを使う。
- 公開は main の別の作業フォルダで build してから行う（#330）。

## 公開

### ラボの数の出し方（issue 761。渡辺さん 2026-12-09）

- 並べて比べる数（ラボの結果の欄・図の中の数・「式で計算」の答え）は、1つの並びで同じ桁にそろえ、末尾の0も付ける（`LK.approx(v, 桁)`）。目で比べられ、値が変わっても幅が変わらず表示がちらつかない（数の字は等幅：labkit.css の tabular-nums）
- 丸めて値が変わったときだけ「≈」を付ける（ちょうどの値は 6.500、丸めた値は ≈6.325）。「式で計算」では、ちょうどの形（√40・80/13）を見せてから ≈ で小数にする
- 桁は、そのラボで見分けたい差が丸めで消えない最小の桁にし、その数え方を書く（例：3つの平均は、つまみで作れる380組で並びが同じに見えない最小の桁＝小数第3位）
- 文の中の1つの数（本文・課題）は、そろえず末尾の0も付けない（`LK.fmtNum`）

### 公開サイト（ラボと図）

`publish/notion.yaml` に `site_base_url` があると、ラボと図はアップロードせず URL で埋め込む（`<slug>/?p=場面`、`fig/<図ID>.svg`）。
`python3 build/build.py` で `out/site/` ができる。`build/check_all.sh` を通してから `build/deploy_site.sh <公開用リポジトリの手元のパス>` で公開する。公開されるのは out/site/ だけ（原本・予測の答え・個人データは出ない）。
公開は main の別の作業フォルダ（`git worktree add <場所> origin/main`）で `python3 build/build.py` してから行い、作業中のフォルダでは公開しない。build は out/site がどのコミットから作られたかの印（out/site.stamp。公開しない）を書き、deploy_site.sh はまず `build/site_stamp.py --check` で、今の HEAD が origin/main と同じか・作業フォルダに書きかけの変更がないか・out/site が今の HEAD から作られたかを確かめ、違えば止める（#330。2026-11-10 にブランチの build を公開した）。

deploy_site.sh はそのあと push の前に2つを確かめて、合わなければ止める：公開する代表の式が今の版でレビュー済みか（`build/formulas.py --publish-check`）、公開中の画面（knowledge-net の GitHub Pages）の型の改訂がデータの改訂以上か（`build/screen_check.py`。#207）。画面が古いときは、knowledge-net を先に公開してからやり直す。
ラボの `slug` と図の ID は URL の一部なので変えない。

### Notion への公開手順

`site_base_url` があるので、ラボと図はアップロードせず公開サイトの URL で埋め込む（out/notion/<ID>.md をそのまま使う）。

1. `build/check_all.sh` を通し、`build/deploy_site.sh <公開用リポジトリの手元のパス>` で公開サイトを更新する（ページより先に。埋め込み先が無いと空の枠になる）。
2. 既にあるページは、`out/notion/<ID>.md` の全文で `publish/notion.yaml` のページへ replace_content。長いので、別のエージェントにファイルを読ませて一字も変えずに送らせてよい。
3. 新しい単元ページは、入口ページを親に create-pages（アイコン 📘、題名 `NN｜単元名`、本文は out/notion/<ID>.md）。返ったページ ID を `publish/notion.yaml` の `units:` に番号順で書く。
4. もう一度 build し、`out/notion/*.md` で新しい ID を参照しているページを探して、それぞれ旧版の ID へのメンションを新しい ID に置き換える（update_content、replace_all）。
5. 入口ページ：旧版一覧の行を消し、末尾に自動で付いた子ページを、前の単元の子ページの後ろへ移す。
6. 公開したページを読み戻して、生成物と照らす（#483 の D。2026-11-17）：ページごとに Notion の fetch の `<content>` の中身をそのまま `<フォルダ>/<名前>.md` に保存し（長いので別のエージェントに任せてよい。手で写さず、fetch の返り値から切り出す）、`python3 build/notion_compare.py <フォルダ> <名前> …` を走らせる。本文の文・概念 ID・ラボの版（問題 ID）・図・ページへの参照・見出しの並び・数（タブ・開く段・囲み・埋め込み・画像・表の行）を照らし、Notion が自動で直した書き方（メンション・画像・`<br>`・span の区切り・エスケープ）は同じとみる。「❌」が出たページは入れ直して、もう一度読み戻す。全部「✅」になってから、そのページの公開を済みとする（実装の完了と、公開内容の照合の完了は分けて記録する）。`--record` を付けると、一致したページの生成物の指紋と日付を publish/published.yaml に書き、進み具合の「公開」が ✓ になる（#58。手で書かない）。生成物が変わると、入れ直して照らし直すまで ✓ でなくなる。記録で「進み具合」のページの中身が変わるので、「進み具合」は最後に入れ直して照らす
   公開内容の確かめは3層に分けて記録する（渡辺さん 2026-11-17）：**生成物との一致**（この照合）・**構造の妥当性**（build の止めと、読み戻しを読んで禁止された形がないか。見つけたら build の止めに変える）・**実画面での表示**（iPhone の Notion で、意図した表示になっているか。Claude は画面を見られないので、渡辺さんに場所を伝えて見てもらう）。生成物と一致していても、表示が崩れていることはある（2026-11-17：U31 のコードブロックの中の参照、コードブロックの長い行・下線の下付き。#489）。
7. 移行した単元は `python3 build/audit.py <ID>` で旧版との欠落がないことを確かめる（落とす項目は migration/waivers に理由を書く）。

`site_base_url` が空の配布先では、`python3 build/publish_prep.py <ID>` で素材を一覧してアップロードし（返った content_length が一覧のバイト数と一致することを確かめる）、`python3 build/publish_prep.py <ID> <json>` で作る `out/notion/<ID>.publish.md` を使う。

旧版（Notion）の残りは `publish/legacy.yaml` で管理する。build が各項目を「まだ参照あり／削除の候補／アーカイブ済み／削除済み」で出す。build が確かめるのは原本・生成物からの参照と require だけで、「削除の候補」は削除してよいではない。削除してよいのは、6条件（内容の移行・参照の移行・公開内容の一致・機能の代替・復元できる・依存がない。項目の `checks`）がすべて確認済み（evidence つき）で、対象ごとに渡辺さんの削除の承認（`approved`）があるときだけ（渡辺さん 2026-11-17）。そのあと二段階で、まずアーカイブ（`archived:`）し、参照や同期に問題がないことを確かめてから削除して `deleted:` に日付を書く。build は、6条件・承認・アーカイブのない `archived`・`deleted` を止める。削除済みの ID が原本や生成物に戻ると build が止まる。旧版を新しく参照しない（refs に足さない）。

入口ページ（root.md）の子ページは `<page url>` ブロックのまま置く（mention に変えると子ページが消えるため Notion が拒否する）。新しい単元ページを作ると入口の末尾に子ページが付くので、root.md の並びに合わせて動かす。

個人用の学習記録（publish/notion.yaml の personal_root）：解答記録・到達記録・学習ログの3つのDB。問題は「問題ID」の文字列で指す。教材の生成物から個人データを読み書きしない。

Notion の記法の注意：`<sup>` は消える（ʳ や ² を使う）。メンションは `<mention url="https://app.notion.com/p/ID" />`。

### 公開中の文の訂正（2026-11-22。#564）

公開中の本文・概念の文に数学の誤りが見つかったら、ほかの作業（移し替え・機能）とは別の PR で直す（#560・#561 と同じ形）。PR に書くこと：

1. 前と後の文。正しい部分は残し、誤った部分だけを直す。
2. 根拠：誤りを示す反例か計算。誰が見つけ、誰が別に計算して確かめたか。数は、PR を書く直前に計算で出したものだけを使う。
3. 版：概念・主張の version を上げるか、その理由。定義・原理・数学の条件（conditions.math）が変わらず、data の手掛かりや本文の例の文だけを直すなら上げない（#543・#560）。主張の指紋に入る項目を変えたら確かめ直す（docs/rules/README.md の 6）。
4. 影響：式のレビュー（`build/formulas.py --publish-check`。レビューの指紋には、式・記号・conditions のほかに、概念の反例・誤解の訂正も入る。誤解の文だけの訂正でも、その概念の式のレビューはやり直しになる。#565）、Notion のページ（変わるなら公開のあとに入れ直して読み戻す）、同じ型の言い切りがほかにないか（見つけたら、同じ PR で直さず候補として書く）。

公開のあとに、公開サイトか Notion で新しい文が出ていることを確かめる。
