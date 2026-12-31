直線 ŷ＝12＋xの残差は、順に{{list:[y - 12 - x for x, y in zip(tmp5, ice5)]}}だった。残差が全体として小さい直線ほど、点によく合っている。では、「全体として小さい」をどう測るか。

**足すだけでは測れない。** この残差の和は{{val:sum(y - 12 - x for x, y in zip(tmp5, ice5))}}になる。だからといって、ずれがないわけではない。正のずれと負のずれが打ち消し合っただけである。気温を見ずに、どの日も平均の{{val:mean(ice5)}}個と見込んでも、残差（この場合は偏差）の和はやはり0になる（{{sec:CH-08#s-mean}}）。

そこで{{sec:CH-08#s-loss}}と同じように、2乗してから足す。ŷ＝12＋xでは、{{list:[(y - 12 - x) ** 2 for x, y in zip(tmp5, ice5)]}}を足して{{val:sum((y - 12 - x) ** 2 for x, y in zip(tmp5, ice5))}}になる。この数がいちばん小さくなる直線を選ぶ。

::: def 最小二乗法
直線の式 ŷ＝a＋bxの係数aとbを、残差の2乗の和がいちばん小さくなるように決める方法を**最小二乗法**という。xの値が全部同じでなければ、aとbは1組に決まる。
:::

{{hands:HANDS-ols}}

::: def 単回帰
1つの説明変数xで目的変数yを見込む直線 ŷ＝a＋bxを、最小二乗法で求める分析を**単回帰**という。求めた直線を**回帰直線**、aを**切片**、bを**傾き**という。
:::

傾きと切片は、次の式で求められる。

$$
b=\frac{\sum_{i=1}^{n}(x_i-\bar{x})(y_i-\bar{y})}{\sum_{i=1}^{n}(x_i-\bar{x})^2}
\qquad
a=\bar{y}-b\bar{x}
$$

::: read 式を読む
傾きbの分子は、{{sec:CH-12#s-cov}}で共分散を求めたときの「偏差の積の和」、分母は、xの偏差の2乗の和である。分子と分母をどちらもnで割れば、b＝（共分散）÷（xの分散）とも書ける。符号は共分散と同じになる。

切片aの式を ȳ＝a＋b x̄と書き直すと、x＝x̄ のときの予測値がȳ になる、と読める。回帰直線は必ず、平均の点(x̄, ȳ)を通る。
:::

::: example 例題
{{val:len(tmp5)}}日間の気温（x）とアイス（y）の回帰直線を求めよ。

平均は、気温が{{val:mean(tmp5)}}℃、アイスが{{val:mean(ice5)}}個。偏差の積の和は{{val:sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5))}}（{{sec:CH-12#s-cov}}）、気温の偏差の2乗の和は{{val:sum((x - mean(tmp5)) ** 2 for x in tmp5)}}である。

b＝{{val:sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5))}}÷{{val:sum((x - mean(tmp5)) ** 2 for x in tmp5)}}＝{{val:statistics.linear_regression(tmp5, ice5).slope}}

a＝{{val:mean(ice5)}}−{{val:statistics.linear_regression(tmp5, ice5).slope}}×{{val:mean(tmp5)}}＝{{val:statistics.linear_regression(tmp5, ice5).intercept}}

回帰直線は **ŷ＝{{val:statistics.linear_regression(tmp5, ice5).intercept}}＋{{val:statistics.linear_regression(tmp5, ice5).slope}}x**。23℃の日は、{{val:statistics.linear_regression(tmp5, ice5).intercept}}＋{{val:statistics.linear_regression(tmp5, ice5).slope}}×23＝{{val:statistics.linear_regression(tmp5, ice5).intercept + statistics.linear_regression(tmp5, ice5).slope * 23}}個と見込む。
:::

2本の直線を比べる。

{{fig:FIG-CH13-two}}

| 日 | 12＋xの残差 | 回帰直線の残差 |
| --- | --- | --- |
| 月曜 | {{val:ice5[0] - 12 - tmp5[0]}} | {{val:[round(y - statistics.linear_regression(tmp5, ice5).intercept - statistics.linear_regression(tmp5, ice5).slope * x, 6) for x, y in zip(tmp5, ice5)][0]}} |
| 火曜 | {{val:ice5[1] - 12 - tmp5[1]}} | {{val:[round(y - statistics.linear_regression(tmp5, ice5).intercept - statistics.linear_regression(tmp5, ice5).slope * x, 6) for x, y in zip(tmp5, ice5)][1]}} |
| 水曜 | {{val:ice5[2] - 12 - tmp5[2]}} | {{val:[round(y - statistics.linear_regression(tmp5, ice5).intercept - statistics.linear_regression(tmp5, ice5).slope * x, 6) for x, y in zip(tmp5, ice5)][2]}} |
| 木曜 | {{val:ice5[3] - 12 - tmp5[3]}} | {{val:[round(y - statistics.linear_regression(tmp5, ice5).intercept - statistics.linear_regression(tmp5, ice5).slope * x, 6) for x, y in zip(tmp5, ice5)][3]}} |
| 金曜 | {{val:ice5[4] - 12 - tmp5[4]}} | {{val:[round(y - statistics.linear_regression(tmp5, ice5).intercept - statistics.linear_regression(tmp5, ice5).slope * x, 6) for x, y in zip(tmp5, ice5)][4]}} |
| 2乗の和 | {{val:sum((y - 12 - x) ** 2 for x, y in zip(tmp5, ice5))}} | {{val:sum((x - mean(ice5)) ** 2 for x in ice5) - sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5)) ** 2 / sum((x - mean(tmp5)) ** 2 for x in tmp5)}} |

{{val:sum((y - 12 - x) ** 2 for x, y in zip(tmp5, ice5))}}が{{val:sum((x - mean(ice5)) ** 2 for x in ice5) - sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5)) ** 2 / sum((x - mean(tmp5)) ** 2 for x in tmp5)}}まで小さくなった。ほかのどんな直線を引いても、この{{val:len(tmp5)}}日では{{val:sum((x - mean(ice5)) ** 2 for x in ice5) - sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5)) ** 2 / sum((x - mean(tmp5)) ** 2 for x in tmp5)}}より小さくならない。

**点を通るかどうかでは選ばない。** 12＋xは火曜の点をぴったり通るが、回帰直線は、この{{val:len(tmp5)}}日のどの点も通らない。それでよい。選ぶ基準は、通る点の数ではなく、残差の2乗の和だからである。見当をつけたいのは、まだ記録のない日なので、どれか1日にぴったり合うことより、{{val:len(tmp5)}}日全体に合うことを優先する。

::: gist 当てはまりの良さ {TERM-ols HANDS-ols}
見込みに使う線を2本から選ぶなら、「先週の火曜にぴったり当たった線だから」では選ばない。1日にぴったり合わせた線は、その日だけの偶然に合わせてしまったのかもしれない。同じ{{val:len(tmp5)}}日で残差の2乗の和を比べれば、この{{val:len(tmp5)}}日によく合うのがどちらかは決まる。まず小さい方を候補にし、まだ記録のない日にもよく当たるかは、別の日の記録で残差を比べて確かめる。
:::

{{hands:HANDS-level}}

**回帰直線の残差の和は0になる。** 2本を比べた表の右の列を足すと、ちょうど0になる。切片のある直線を最小二乗法で求めれば、どのデータでもそうなる。さらに、xと残差を組ごとに掛けて足した和も0になる。残った残差には、xにつれて直線的に増える分も減る分も残っていない、ということである。{{sec:CH-12#s-partial}}で「残り」と呼んだのも、回帰直線の残差である。

**ほかの引き方では、そうなるとは限らない。** ŷ＝12＋xの残差は、和は{{val:sum(y - 12 - x for x, y in zip(tmp5, ice5))}}だが、気温と掛けて足すと{{val:sum(x * (y - 12 - x) for x, y in zip(tmp5, ice5))}}になる。原点を通すと決めた直線（切片なし）を最小二乗法で引くと、逆に、xと掛けた和は0でも、残差の和は0とは限らない。

::: gist 平均の点を通ることの使い道 {TERM-ols HANDS-level}
気温がちょうど{{val:len(tmp5)}}日の平均の日なら、回帰直線の見込みは、気温を見ずに、{{val:len(tmp5)}}日の販売数の平均を答えたのと同じになる。気温を見て見込みが変わるのは、平均から離れた日で、1℃離れるごとに傾きの分だけ変わる。検算にも使える。切片のある直線を最小二乗法で求め、丸める前の係数で計算したのに、平均の点を通っていなければ、どこかで計算を間違えている（切片なしと決めて引いた直線なら、通らなくてもよい）。
:::

::: deep なぜこの式で最小になるか
傾きbを、まずどれか1つの値に止めておく。残差は (yᵢ−b xᵢ)−aと書けるので、aを選ぶことは、yᵢ−b xᵢ という値の並びから、2乗の和がいちばん小さくなる1つの数を選ぶことと同じである。{{sec:CH-08#s-loss}}で見たとおり、それは平均で、a＝ȳ−b x̄ になる。

このaを入れると、残差は (yᵢ−ȳ)−b(xᵢ−x̄) になる。2乗して足すと、

$$
\begin{aligned}
&\sum(y_i-\bar{y})^2\\
&\quad-2b\sum(x_i-\bar{x})(y_i-\bar{y})\\
&\quad+b^2\sum(x_i-\bar{x})^2
\end{aligned}
$$

になる。この{{val:len(tmp5)}}日では{{val:sum((x - mean(ice5)) ** 2 for x in ice5)}}−2×{{val:sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5))}}b＋{{val:sum((x - mean(tmp5)) ** 2 for x in tmp5)}}b² で、bの2次式である。{{val:sum((x - mean(tmp5)) ** 2 for x in tmp5)}}(b−{{val:statistics.linear_regression(tmp5, ice5).slope}})²＋{{val:sum((x - mean(ice5)) ** 2 for x in ice5) - sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5)) ** 2 / sum((x - mean(tmp5)) ** 2 for x in tmp5)}}と書き直せるので、b＝{{val:statistics.linear_regression(tmp5, ice5).slope}}のときだけいちばん小さく、その値は{{val:sum((x - mean(ice5)) ** 2 for x in ice5) - sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5)) ** 2 / sum((x - mean(tmp5)) ** 2 for x in tmp5)}}になる。このとき、xと残差の積の和は、偏差の積の和からbの分を引いた{{val:sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5))}}−{{val:statistics.linear_regression(tmp5, ice5).slope}}×{{val:sum((x - mean(tmp5)) ** 2 for x in tmp5)}}＝0になる（残差の和が0なので、xの代わりにx−x̄ を掛けても同じ和になる）。同じ書き直しを文字のまますれば、上のbの式が出る。xの値が全部同じだと、b² に掛かる数が0になってこの書き直しができず、bは決まらない。
:::

::: toggle Excel・R・Pythonで確かめる
下の式とコードは、{{val:len(tmp5)}}日間の回帰直線の傾きを求める。どのソフトでも{{val:statistics.linear_regression(tmp5, ice5).slope}}になることを確かめよう。

ExcelのSLOPE関数は、yの並びを先、xの並びを後に書く。順を逆にすると、アイスから気温を見込む別の直線の傾きが返る。切片はINTERCEPT関数で、書く順は同じである。Rでは、cov() とvar() がどちらもn−1で割るので、割り算をするとn−1が消え、本文の式と同じ値になる。Pythonのlinear_regressionは、xの並びを先に渡す。3.10より前の版にはない。

```excel
=ROUND(SLOPE({{{list:ice5|c}}},{{{list:tmp5|c}}}),2)
=> {{val:statistics.linear_regression(tmp5, ice5).slope}}
```

```r
t <- c({{list:tmp5}})
ice <- c({{list:ice5}})
round(cov(t, ice) / var(t), 2)
=> {{val:statistics.linear_regression(tmp5, ice5).slope}}
```

```python
import statistics
t = [{{list:tmp5}}]
ice = [{{list:ice5}}]
print(round(statistics.linear_regression(t, ice).slope, 2))
=> {{val:statistics.linear_regression(tmp5, ice5).slope}}
```
:::

**1本に決まらないとき、決まっても当てにならないとき。**

- **xの値が全部同じ**：3日とも{{val:mean(tmp5)}}℃で、アイスが{{val:mean(ice5) - 2}}, {{val:mean(ice5)}}, {{val:mean(ice5) + 2}}個だったとする。平均の点({{val:mean(tmp5)}}, {{val:mean(ice5)}})を通る直線なら、傾きがいくつでも残差は同じで、2乗の和も同じ{{val:2 ** 2 + 2 ** 2}}になる。直線は1本に決まらない。1組しかないときも同じである。{{val:mean(tmp5)}}℃の日の予測値だけは、どの直線でも平均の{{val:mean(ice5)}}個になる。
- **組が2つだけ**：xが違えば、2点を結ぶ直線が回帰直線になり、残差はどちらも0になる。2点ならいつもそうなるので（{{sec:CH-12#s-corr}}）、「よく当たる」証拠にはならない。
- **yの値が全部同じ**：xが違えば直線は決まり、傾きは0、切片はそのyの値になる。

::: caution 外れた1点が直線を動かすことがある
2乗して足すので、大きく外れた点ほど、2乗の和を大きくする。どれだけ直線を動かすかは、その点の横の位置でも変わる。もとの{{val:len(tmp5)}}日に、1日を加えて比べる。

- **xの平均ちょうど（{{val:mean(tmp5)}}℃）で{{val:far_mid}}個売れた日を加える**：傾きは{{val:statistics.linear_regression(tmp5 + [24], ice5 + [far_mid]).slope}}のままで、切片だけが{{val:statistics.linear_regression(tmp5, ice5).intercept}}から{{val:statistics.linear_regression(tmp5 + [24], ice5 + [far_mid]).intercept}}に上がる。直線が平行に持ち上がる。
- **xの端の遠く（{{val:hot_t}}℃）で{{val:hot_i}}個だった日を加える**：傾きは{{val:statistics.linear_regression(tmp5, ice5).slope}}から−{{val:-statistics.linear_regression(tmp5 + [hot_t], ice5 + [hot_i]).slope}}になる。暑すぎて客が減った1日のために、「暑いほど売れる」がほとんど消える（下の図）。

しかも、直線がその点に引き寄せられるので、その点の残差がいちばん大きいとは限らない。{{val:hot_t}}℃の日の残差は−{{val:round(-(hot_i - statistics.linear_regression(tmp5 + [hot_t], ice5 + [hot_i]).intercept - statistics.linear_regression(tmp5 + [hot_t], ice5 + [hot_i]).slope * hot_t), 6)}}個だが、金曜の残差は{{val:round(ice5[4] - statistics.linear_regression(tmp5 + [hot_t], ice5 + [hot_i]).intercept - statistics.linear_regression(tmp5 + [hot_t], ice5 + [hot_i]).slope * tmp5[4], 6)}}個で、こちらの方が大きい。残差の大きさだけで外れた点を探さず、散布図を見る。見つけたときの扱いは、{{sec:CH-12#s-read}}と同じである。残すなら、その点を含めた直線と、除いた直線を並べて示す。
:::

{{fig:FIG-CH13-out}}

{{hands:HANDS-stock}}

::: gist 見込みと実際のずれ {TERM-ols HANDS-stock}
気温から用意する数を見込むときは、回帰直線に気温を入れて読み、そのうえでずれを見込む。27℃の日なら、{{val:statistics.linear_regression(tmp5, ice5).intercept + statistics.linear_regression(tmp5, ice5).slope * 27}}個である。これは見込みで、そのとおりに売れる約束ではない。この{{val:len(tmp5)}}日でも、回帰直線と実際の数は、いちばん離れた日で{{val:round(max(abs(y - statistics.linear_regression(tmp5, ice5).intercept - statistics.linear_regression(tmp5, ice5).slope * x) for x, y in zip(tmp5, ice5)), 6)}}個ずれていた。しかも、これは直線を決めるのに使った日のずれで、新しい日は、もっと大きくずれることがある。だから、用意する数は、見込みの数だけでは決めない。
:::

::: check 問（回帰直線を求める） {#q1}
{{sec:s-line}}の問の{{val:len(vis4)}}日（来店数xと売上y）について答えよ。(1) 回帰直線を求めよ。偏差の積の和は{{val:sum((x - mean(vis4)) * (y - mean(sal4)) for x, y in zip(vis4, sal4))}}、来店数の偏差の2乗の和は{{val:sum((x - mean(vis4)) ** 2 for x in vis4)}}である。(2) 残差を順に求め、和が0になることを確かめよ。(3) 残差の2乗の和を、{{sec:s-line}}の問の直線 ŷ＝1＋xのものと比べよ。
:::

::: toggle 答え
(1) 平均は来店数が{{val:mean(vis4)}}、売上が{{val:mean(sal4)}}。b＝{{val:sum((x - mean(vis4)) * (y - mean(sal4)) for x, y in zip(vis4, sal4))}}÷{{val:sum((x - mean(vis4)) ** 2 for x in vis4)}}＝{{val:statistics.linear_regression(vis4, sal4).slope}}、a＝{{val:mean(sal4)}}−{{val:statistics.linear_regression(vis4, sal4).slope}}×{{val:mean(vis4)}}＝{{val:statistics.linear_regression(vis4, sal4).intercept}}。ŷ＝{{val:statistics.linear_regression(vis4, sal4).intercept}}＋{{val:statistics.linear_regression(vis4, sal4).slope}}x。(2) 予測値は{{list:[round(statistics.linear_regression(vis4, sal4).intercept + statistics.linear_regression(vis4, sal4).slope * x, 6) for x in vis4]}}、残差は{{list:[round(y - statistics.linear_regression(vis4, sal4).intercept - statistics.linear_regression(vis4, sal4).slope * x, 6) for x, y in zip(vis4, sal4)]}}で、和は0。(3) 回帰直線は{{val:sum((x - mean(sal4)) ** 2 for x in sal4) - sum((x - mean(vis4)) * (y - mean(sal4)) for x, y in zip(vis4, sal4)) ** 2 / sum((x - mean(vis4)) ** 2 for x in vis4)}}、ŷ＝1＋xは{{val:sum((y - 1 - x) ** 2 for x, y in zip(vis4, sal4))}}。回帰直線の方が小さい。
:::

直線が決まった。では、傾き{{val:statistics.linear_regression(tmp5, ice5).slope}}と切片{{val:statistics.linear_regression(tmp5, ice5).intercept}}は、何を言っている数なのか。
