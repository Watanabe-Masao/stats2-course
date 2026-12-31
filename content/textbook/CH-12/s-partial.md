5つの店で、広告費（万円）、売上（十万円）、売場面積（百㎡）を調べた。

| 売場面積 | 広告費 | 売上 |
| --- | --- | --- |
| {{val:area5[0]}} | {{val:ad5[0]}} | {{val:sale5[0]}} |
| {{val:area5[1]}} | {{val:ad5[1]}} | {{val:sale5[1]}} |
| {{val:area5[2]}} | {{val:ad5[2]}} | {{val:sale5[2]}} |
| {{val:area5[3]}} | {{val:ad5[3]}} | {{val:sale5[3]}} |
| {{val:area5[4]}} | {{val:ad5[4]}} | {{val:sale5[4]}} |

広告費と売上の相関係数は{{val:statistics.correlation(ad5, sale5)|.2f}}である。ただし、広い店の方が、広告費も売上も多い傾向がある。売場面積が両方に効いているなら、この{{val:statistics.correlation(ad5, sale5)|.2f}}には、広さの違いの分が混ざっている。同じ広さの店どうしで比べたいが、どの店も広さが違う。

**広さから見込める分を引く。** 売場面積1（百㎡）で広告費{{val:statistics.linear_regression(area5, ad5).intercept + statistics.linear_regression(area5, ad5).slope|.0f}}万円・売上{{val:statistics.linear_regression(area5, sale5).intercept + statistics.linear_regression(area5, sale5).slope|.0f}}（十万円）から始めて、1広くなるごとに、広告費は{{val:statistics.linear_regression(area5, ad5).slope|.0f}}万円ずつ、売上は{{val:statistics.linear_regression(area5, sale5).slope|.0f}}（十万円）ずつ増える、という直線を引くと、点の並びにいちばんよく合う（「いちばんよく合う」の決め方は第13章で扱う）。この直線で、広さだけから広告費と売上を見込み、実際の値からの残りを求める。

| 売場面積 | 広告費の残り（実際−見込み） | 売上の残り（実際−見込み） |
| --- | --- | --- |
| {{val:area5[0]}} | {{val:ad5[0]}}−{{val:statistics.linear_regression(area5, ad5).intercept + statistics.linear_regression(area5, ad5).slope * area5[0]|.0f}}＝{{val:ad5[0] - statistics.linear_regression(area5, ad5).intercept - statistics.linear_regression(area5, ad5).slope * area5[0]|.0f}} | {{val:sale5[0]}}−{{val:statistics.linear_regression(area5, sale5).intercept + statistics.linear_regression(area5, sale5).slope * area5[0]|.0f}}＝{{val:sale5[0] - statistics.linear_regression(area5, sale5).intercept - statistics.linear_regression(area5, sale5).slope * area5[0]|.0f}} |
| {{val:area5[1]}} | {{val:ad5[1]}}−{{val:statistics.linear_regression(area5, ad5).intercept + statistics.linear_regression(area5, ad5).slope * area5[1]|.0f}}＝{{val:ad5[1] - statistics.linear_regression(area5, ad5).intercept - statistics.linear_regression(area5, ad5).slope * area5[1]|.0f}} | {{val:sale5[1]}}−{{val:statistics.linear_regression(area5, sale5).intercept + statistics.linear_regression(area5, sale5).slope * area5[1]|.0f}}＝{{val:sale5[1] - statistics.linear_regression(area5, sale5).intercept - statistics.linear_regression(area5, sale5).slope * area5[1]|.0f}} |
| {{val:area5[2]}} | {{val:ad5[2]}}−{{val:statistics.linear_regression(area5, ad5).intercept + statistics.linear_regression(area5, ad5).slope * area5[2]|.0f}}＝{{val:ad5[2] - statistics.linear_regression(area5, ad5).intercept - statistics.linear_regression(area5, ad5).slope * area5[2]|.0f}} | {{val:sale5[2]}}−{{val:statistics.linear_regression(area5, sale5).intercept + statistics.linear_regression(area5, sale5).slope * area5[2]|.0f}}＝{{val:sale5[2] - statistics.linear_regression(area5, sale5).intercept - statistics.linear_regression(area5, sale5).slope * area5[2]|.0f}} |
| {{val:area5[3]}} | {{val:ad5[3]}}−{{val:statistics.linear_regression(area5, ad5).intercept + statistics.linear_regression(area5, ad5).slope * area5[3]|.0f}}＝{{val:ad5[3] - statistics.linear_regression(area5, ad5).intercept - statistics.linear_regression(area5, ad5).slope * area5[3]|.0f}} | {{val:sale5[3]}}−{{val:statistics.linear_regression(area5, sale5).intercept + statistics.linear_regression(area5, sale5).slope * area5[3]|.0f}}＝{{val:sale5[3] - statistics.linear_regression(area5, sale5).intercept - statistics.linear_regression(area5, sale5).slope * area5[3]|.0f}} |
| {{val:area5[4]}} | {{val:ad5[4]}}−{{val:statistics.linear_regression(area5, ad5).intercept + statistics.linear_regression(area5, ad5).slope * area5[4]|.0f}}＝{{val:ad5[4] - statistics.linear_regression(area5, ad5).intercept - statistics.linear_regression(area5, ad5).slope * area5[4]|.0f}} | {{val:sale5[4]}}−{{val:statistics.linear_regression(area5, sale5).intercept + statistics.linear_regression(area5, sale5).slope * area5[4]|.0f}}＝{{val:sale5[4] - statistics.linear_regression(area5, sale5).intercept - statistics.linear_regression(area5, sale5).slope * area5[4]|.0f}} |

残りは、「その広さの店としては、広告費が多い方か少ない方か」「売上が多い方か少ない方か」を表す。残りの平均はどちらも0なので、残りをそのまま掛けて足すと{{val:sum((x - mean(ad5)) * (y - mean(sale5)) for x, y in zip(ad5, sale5)) - sum((x - mean(area5)) * (y - mean(ad5)) for x, y in zip(area5, ad5)) * sum((x - mean(area5)) * (y - mean(sale5)) for x, y in zip(area5, sale5)) / sum((x - mean(area5)) ** 2 for x in area5)|.0f}}、残りの2乗の和は広告費が{{val:sum((x - mean(ad5)) ** 2 for x in ad5) - sum((x - mean(area5)) * (y - mean(ad5)) for x, y in zip(area5, ad5)) ** 2 / sum((x - mean(area5)) ** 2 for x in area5)|.0f}}、売上が{{val:sum((x - mean(sale5)) ** 2 for x in sale5) - sum((x - mean(area5)) * (y - mean(sale5)) for x, y in zip(area5, sale5)) ** 2 / sum((x - mean(area5)) ** 2 for x in area5)|.0f}}になる。残りどうしの相関係数は、{{val:sum((x - mean(ad5)) * (y - mean(sale5)) for x, y in zip(ad5, sale5)) - sum((x - mean(area5)) * (y - mean(ad5)) for x, y in zip(area5, ad5)) * sum((x - mean(area5)) * (y - mean(sale5)) for x, y in zip(area5, sale5)) / sum((x - mean(area5)) ** 2 for x in area5)|.0f}}÷√({{val:sum((x - mean(ad5)) ** 2 for x in ad5) - sum((x - mean(area5)) * (y - mean(ad5)) for x, y in zip(area5, ad5)) ** 2 / sum((x - mean(area5)) ** 2 for x in area5)|.0f}}×{{val:sum((x - mean(sale5)) ** 2 for x in sale5) - sum((x - mean(area5)) * (y - mean(sale5)) for x, y in zip(area5, sale5)) ** 2 / sum((x - mean(area5)) ** 2 for x in area5)|.0f}})≒{{val:(lambda a, b, c: (a - b * c) / ((1 - b * b) * (1 - c * c)) ** 0.5)(statistics.correlation(ad5, sale5), statistics.correlation(ad5, area5), statistics.correlation(sale5, area5))|.2f}}である。

{{fig:FIG-CH12-partial}}

::: def 偏相関係数
3つの量的変数x・y・zで、zの直線で見込める分をxとyの両方から除いた、残りどうしの相関係数を、zの分を除いたxとyの**偏相関係数**という。
:::

残りを1つずつ求めなくても、2つずつの相関係数から計算できる。いつも同じ値になることの証明は、この本では省く。

$$
r_{xy\cdot z}=\frac{r_{xy}-r_{xz}\,r_{yz}}{\sqrt{(1-r_{xz}^2)(1-r_{yz}^2)}}
$$

::: read 式を読む
$r_{xy}$・$r_{xz}$・$r_{yz}$ は、2つずつの相関係数である。左辺の「・z」は、zの分を除いたことを表す（このzは第3の量の名前で、z得点ではない）。分子は、もとの相関係数から、xとyがどちらもzと直線的に一緒に動くために出る分 $r_{xz}r_{yz}$ を引いている。分母は、除いたあとの残りの散らばりに合わせて割り直すためのものである。$r_{xz}$ も $r_{yz}$ も0（zがどちらとも直線的に関係しない）なら、もとの相関係数と同じ値になる。
:::

この例では、広告費と売上が{{val:statistics.correlation(ad5, sale5)|.2f}}、広告費と売場面積が{{val:statistics.correlation(ad5, area5)|.2f}}、売上と売場面積が{{val:statistics.correlation(sale5, area5)|.2f}}で、丸める前の値を式に入れると、残りどうしの相関係数と同じ{{val:(lambda a, b, c: (a - b * c) / ((1 - b * b) * (1 - c * c)) ** 0.5)(statistics.correlation(ad5, sale5), statistics.correlation(ad5, area5), statistics.correlation(sale5, area5))|.2f}}になる。{{val:statistics.correlation(ad5, sale5)|.2f}}のうちの多くは、広さの違いと直線的に一緒に動く分だった、と読める。

丸めた値を式に入れるときは気をつける。$r_{xz}$ や $r_{yz}$ が1に近いと、分母が小さくなり、丸めのわずかな違いが大きく広がる。符号まで変わることもある。例えば、$r_{xz}$ も $r_{yz}$ も0.95で、$r_{xy}$ が0.904なら、約{{val:(0.904 - 0.95 * 0.95) / (1 - 0.95 ** 2)|.2f}}になる。0.904を0.90に丸めてから入れると、約{{val:(0.90 - 0.95 * 0.95) / (1 - 0.95 ** 2)|.2f}}になってしまう。

求めるときは、3つの値がそろった個体だけを使う。2つずつの相関係数を違う個体から求めて式に入れると、−1から1の外の数が出ることもある。xかyの値がzの直線で完全に決まると、残りが全部0になり、求められない（円で書いた売上と千円で書いた売上など）。どれか1つの値が全部同じときも求められない。店が3つだけなら、求められても必ず1か−1になる。5つでもまだ少ないので、上の{{val:(lambda a, b, c: (a - b * c) / ((1 - b * b) * (1 - c * c)) ** 0.5)(statistics.correlation(ad5, sale5), statistics.correlation(ad5, area5), statistics.correlation(sale5, area5))|.2f}}は計算の仕方の例として読む。

::: gist 「広さは考えました」で終わらない {TERM-partial-corr}
「店の広さの分は除いてあります」という報告を受けたら、除いたのは、広さと直線的に動く分だけだと読む。広さとの曲がった関係の分や、駅からの近さのように、広さだけでは表せない違いは、残っているかもしれない。残った相関を「だから広告が効いている」とまでは読まない。何を除き、何を除いていないかを、数の隣に書いてもらう。
:::

::: caution 偏相関係数で言えること・言えないこと
- **「広さの影響を取り除いた」とは言わない。** 除いたのは、広さの直線で見込める分だけである。曲がった形で一緒に動く分は残る。
- **値だけでは、効くかどうかも、擬相関かどうかも決まらない。** zが、xがyに効くときの通り道（広告→来店→売上の来店）でも、偏相関係数は0に近くなりうる。0から離れていても、データにない別の共通の原因が残っているかもしれない。効く道と、相関が出た元の見立ては、別に要る（{{sec:s-spurious}}）。
- **何でも除けばよいのではない。** zが、xとyの両方の結果として決まる量（国語と数学の得点に対する合計点など）のとき、もともと0だった相関係数が、除くことで0から離れることがある。除くのは、両方に効くと見立てた量にする。
:::

::: check 問（偏相関係数を求めて読む） {#q1}
夏の30日で、アイスの売れた数xと飲み物の売れた数yの相関係数は0.8、気温zとの相関係数は、アイスも飲み物も0.9だった。(1) 気温の分を除いた、xとyの偏相関係数を求めよ（どれもちょうどの値とする）。(2) (1) の値から何が読めるか。(3) 「アイスと飲み物の相関は擬相関だと証明された」と言えるか。
:::

::: toggle 答えの例
(1) (0.8−0.9×0.9)÷√((1−0.9²)×(1−0.9²))＝−0.01÷0.19≒−0.05。(2) 気温の直線で見込める分を両方から除くと、残りどうしには、直線的な関係がほとんどない。0.8のほとんどは、気温と直線的に一緒に動く分だった。(3) 言えない。相関が、両方に効く気温のために出ていて、2つの間に効く道はないと見立てれば、擬相関を疑う。偏相関係数が0に近いことは、その見立てと食い違わない、というところまでである。
:::
