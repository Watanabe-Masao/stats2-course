気温を使わずに、どの日にも同じ1つの数でアイスを見込むなら、見込み違いの2乗の和がいちばん小さいのは平均の{{val:mean(ice5)}}個である（{{sec:CH-08#s-loss}}）。気温を使うと、見込み違いはどれだけ減るか。それを1つの数にする。

**1日のずれを、2つに分ける。** 月曜のアイスは{{val:ice5[0]}}個で、平均より{{val:mean(ice5) - ice5[0]}}個少なかった。回帰直線は、気温が低い月曜を{{val:statistics.linear_regression(tmp5, ice5).intercept + statistics.linear_regression(tmp5, ice5).slope * tmp5[0]}}個と見込んでいた。だから、平均からのずれ{{val:ice5[0] - mean(ice5)}}個は、直線が見込んでいた{{val:statistics.linear_regression(tmp5, ice5).intercept + statistics.linear_regression(tmp5, ice5).slope * tmp5[0] - mean(ice5)}}個と、直線でも見込めなかった{{val:[round(y - statistics.linear_regression(tmp5, ice5).intercept - statistics.linear_regression(tmp5, ice5).slope * x, 6) for x, y in zip(tmp5, ice5)][0]}}個（残差）に分けられる。

$$
\underbrace{y-\bar{y}}_{\text{平均からのずれ}}=\underbrace{(\hat{y}-\bar{y})}_{\text{直線の分}}+\underbrace{(y-\hat{y})}_{\text{残差}}
$$

| 日 | 直線の分（個） | 残差（個） |
| --- | --- | --- |
| 月曜 | {{val:statistics.linear_regression(tmp5, ice5).slope * (tmp5[0] - mean(tmp5))}} | {{val:[round(y - statistics.linear_regression(tmp5, ice5).intercept - statistics.linear_regression(tmp5, ice5).slope * x, 6) for x, y in zip(tmp5, ice5)][0]}} |
| 火曜 | {{val:statistics.linear_regression(tmp5, ice5).slope * (tmp5[1] - mean(tmp5))}} | {{val:[round(y - statistics.linear_regression(tmp5, ice5).intercept - statistics.linear_regression(tmp5, ice5).slope * x, 6) for x, y in zip(tmp5, ice5)][1]}} |
| 水曜 | {{val:statistics.linear_regression(tmp5, ice5).slope * (tmp5[2] - mean(tmp5))}} | {{val:[round(y - statistics.linear_regression(tmp5, ice5).intercept - statistics.linear_regression(tmp5, ice5).slope * x, 6) for x, y in zip(tmp5, ice5)][2]}} |
| 木曜 | {{val:statistics.linear_regression(tmp5, ice5).slope * (tmp5[3] - mean(tmp5))}} | {{val:[round(y - statistics.linear_regression(tmp5, ice5).intercept - statistics.linear_regression(tmp5, ice5).slope * x, 6) for x, y in zip(tmp5, ice5)][3]}} |
| 金曜 | {{val:statistics.linear_regression(tmp5, ice5).slope * (tmp5[4] - mean(tmp5))}} | {{val:[round(y - statistics.linear_regression(tmp5, ice5).intercept - statistics.linear_regression(tmp5, ice5).slope * x, 6) for x, y in zip(tmp5, ice5)][4]}} |
| 2乗の和 | {{val:sum((x - mean(ice5)) ** 2 for x in ice5) - (sum((x - mean(ice5)) ** 2 for x in ice5) - sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5)) ** 2 / sum((x - mean(tmp5)) ** 2 for x in tmp5))}} | {{val:sum((x - mean(ice5)) ** 2 for x in ice5) - sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5)) ** 2 / sum((x - mean(tmp5)) ** 2 for x in tmp5)}} |

アイスの偏差の2乗の和は{{val:sum((x - mean(ice5)) ** 2 for x in ice5)}}で、ちょうど{{val:sum((x - mean(ice5)) ** 2 for x in ice5) - (sum((x - mean(ice5)) ** 2 for x in ice5) - sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5)) ** 2 / sum((x - mean(tmp5)) ** 2 for x in tmp5))}}＋{{val:sum((x - mean(ice5)) ** 2 for x in ice5) - sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5)) ** 2 / sum((x - mean(tmp5)) ** 2 for x in tmp5)}}になる。2乗の和でも、同じように分かれる。分かれるのは2乗の和（と、それをnで割った分散）で、平方根をとった標準偏差は、ふつうは足しても元に戻らない。{{sec:CH-09#s-variance}}で、2乗の式は散らばりを部分に分けるときに使うと予告したのは、このことである。

**変動の分解。** yの偏差の2乗の和を**全変動**、直線の分の2乗の和を**回帰変動**、残差の2乗の和を**残差変動**という。順にyの偏差平方和（SST）、回帰平方和（SSR）、残差平方和（SSE）とも呼ぶ。切片のある直線を最小二乗法で当てはめたときは、いつも次の式が成り立つ。

$$
\underbrace{\sum_{i=1}^{n}(y_i-\bar{y})^2}_{\text{全変動}}=\underbrace{\sum_{i=1}^{n}(\hat{y}_i-\bar{y})^2}_{\text{回帰変動}}+\underbrace{\sum_{i=1}^{n}(y_i-\hat{y}_i)^2}_{\text{残差変動}}
$$

{{fig:FIG-CH13-parts}}

金曜なら、点線は平均{{val:mean(ice5)}}個から実際の{{val:ice5[4]}}個まで、実線は直線の見込み{{val:round(statistics.linear_regression(tmp5, ice5).intercept + statistics.linear_regression(tmp5, ice5).slope * tmp5[4], 6)}}個から実際の{{val:ice5[4]}}個までである。金曜では、直線を使うと、ずれを測る線が短くなる。水曜のように、どちらも同じ長さの日もある。{{val:len(tmp5)}}日全体では、ずれの2乗の和が{{val:sum((x - mean(ice5)) ** 2 for x in ice5)}}から{{val:sum((x - mean(ice5)) ** 2 for x in ice5) - sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5)) ** 2 / sum((x - mean(tmp5)) ** 2 for x in tmp5)}}に減る。

::: deep なぜ2乗の和でも分かれるか
(p＋q)² ＝p² ＋q² ＋2pqなので、1日ごとに見れば、2乗したものはふつう足し算にならない。月曜なら、({{val:statistics.linear_regression(tmp5, ice5).slope * (tmp5[0] - mean(tmp5))}})² ＋({{val:[round(y - statistics.linear_regression(tmp5, ice5).intercept - statistics.linear_regression(tmp5, ice5).slope * x, 6) for x, y in zip(tmp5, ice5)][0]}})² は{{val:round((statistics.linear_regression(tmp5, ice5).slope * (tmp5[0] - mean(tmp5))) ** 2 + [round(y - statistics.linear_regression(tmp5, ice5).intercept - statistics.linear_regression(tmp5, ice5).slope * x, 6) for x, y in zip(tmp5, ice5)][0] ** 2, 6)}}で、{{val:(ice5[0] - mean(ice5)) ** 2}}ではない。

全部の日で足すと、間の項2Σ(ŷ−ȳ)eが0になって消える。直線の分ŷ−ȳ はb(x−x̄) なので、間の項は2b(Σxe−x̄Σe) と書ける。{{sec:s-ols}}で見たとおり、最小二乗法で引いた切片のある直線では、Σeも Σxeも0だからである。
:::

::: def 決定係数
1から、残差の2乗の和をyの偏差の2乗の和で割った値を引いた数を**決定係数**といい、R² と書く。

$$
R^2=1-\frac{\sum(y_i-\hat{y}_i)^2}{\sum(y_i-\bar{y})^2}
$$

切片のある直線を最小二乗法で当てはめたときは、yの変動（偏差の2乗の和）のうち、直線で表せた分の割合と読める。「説明できた割合」ともいうが、xがyの原因だという意味ではない。値は0から1になる。yの値が全部同じときは、割る数が0になるので求められない。
:::

::: example 例題
{{val:len(tmp5)}}日間の気温とアイスの回帰直線の決定係数を求めよ。

R² ＝1−{{val:sum((x - mean(ice5)) ** 2 for x in ice5) - sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5)) ** 2 / sum((x - mean(tmp5)) ** 2 for x in tmp5)}}÷{{val:sum((x - mean(ice5)) ** 2 for x in ice5)}}≒**{{val:1 - (sum((x - mean(ice5)) ** 2 for x in ice5) - sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5)) ** 2 / sum((x - mean(tmp5)) ** 2 for x in tmp5)) / sum((x - mean(ice5)) ** 2 for x in ice5)|.2f}}**

アイスの変動の約{{val:100 * (1 - (sum((x - mean(ice5)) ** 2 for x in ice5) - sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5)) ** 2 / sum((x - mean(tmp5)) ** 2 for x in tmp5)) / sum((x - mean(ice5)) ** 2 for x in ice5))|.0f}}%を、気温の直線で表せた。残りの約{{val:100 * (sum((x - mean(ice5)) ** 2 for x in ice5) - sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5)) ** 2 / sum((x - mean(tmp5)) ** 2 for x in tmp5)) / sum((x - mean(ice5)) ** 2 for x in ice5)|.0f}}%は、気温の直線では表せない分である。
:::

**相関係数の2乗と同じ値になる。** 単回帰では、xもyも値が全部同じでなければ、R² ＝r² である。直線の分はどの組もb(x−x̄) なので、回帰変動はb² ×（xの偏差の2乗の和）で、{{sec:s-ols}}の式のbを入れて全変動で割ると、r² の式になる。第12章で求めた相関係数（約{{val:statistics.correlation(tmp5, ice5)|.3f}}）を2乗すると、約{{val:statistics.correlation(tmp5, ice5) ** 2|.2f}}になる。2乗すると符号が消えるので、R² だけでは、右上がりか右下がりかは分からない。傾きの符号と一緒に出す。

xとyを入れ替えて引き直しても、r² は同じなので、R² も同じ値になる。{{sec:s-coef}}の{{val:len(vis4)}}日では、2本の直線の傾き{{val:statistics.linear_regression(vis4, sal4).slope}}と{{val:statistics.linear_regression(sal4, vis4).slope}}を掛けると{{val:statistics.linear_regression(vis4, sal4).slope * statistics.linear_regression(sal4, vis4).slope}}になり、これがR² に等しい。2本の直線が図の上で重なるのは、R² が1のとき、つまり全部の点が1本の直線に乗るときだけである。

::: toggle Excel・R・Pythonで確かめる
下の式とコードは、{{val:len(tmp5)}}日間の決定係数を求める。どのソフトでも{{val:round(statistics.correlation(tmp5, ice5) ** 2, 2)}}（小数第2位に丸めた値）になることを確かめよう。ExcelのRSQ関数は、2つの並びの相関係数の2乗を返す。

```excel
=ROUND(RSQ({{{list:ice5|c}}},{{{list:tmp5|c}}}),2)
=> {{val:round(statistics.correlation(tmp5, ice5) ** 2, 2)}}
```

```r
t <- c({{list:tmp5}})
ice <- c({{list:ice5}})
round(cor(t, ice)^2, 2)
=> {{val:round(statistics.correlation(tmp5, ice5) ** 2, 2)}}
```

```python
import numpy as np
t = [{{list:tmp5}}]
ice = [{{list:ice5}}]
print(round(np.corrcoef(t, ice)[0, 1] ** 2, 2))
=> {{val:round(statistics.correlation(tmp5, ice5) ** 2, 2)}}
```
:::

::: gist 決定係数の高さで、発注は決まらない {TERM-r2}
決定係数が高い直線を手に入れても、「何個外れるか」は書かれていない。発注で困るのは、足りない個数と余る個数である。見込みを使う前に、これまでの残差が何個くらいだったかを見て、その外れで困らないかを考える。
:::

::: caution 決定係数を読むときに気をつけること
- **「当たる割合」でも「原因の割合」でもない。** R² が0.81でも、「81%の日を当てられる」とも「売上の81%は気温のおかげ」とも言えない。言えるのは「変動の81%を、この直線で表せた」までである。1でも同じで、手元の点が1本の直線に乗っていることだけを言う。別のデータでも当たるかは分からない。
- **0でも、関係がないとは限らない。** {{sec:CH-12#s-read}}の室温と電気の使用量は、はっきりした曲がった関係があるのに、直線では表せた分がなく、R² は0になる。
- **外れの大きさは、R² では分からない。** 下の表の2つのデータは、残差がどちらも同じ{{list:[round(y - statistics.linear_regression(nar_x, nar_y).intercept - statistics.linear_regression(nar_x, nar_y).slope * x, 6) for x, y in zip(nar_x, nar_y)]}}である。直線もどちらも ŷ＝{{val:statistics.linear_regression(nar_x, nar_y).intercept}}＋{{val:statistics.linear_regression(nar_x, nar_y).slope}}xで同じである。違うのはxの広がりだけだが（yはそれに合わせて広がる）、R² は{{val:statistics.correlation(nar_x, nar_y) ** 2|.1f}}と{{val:statistics.correlation(wid_x, wid_y) ** 2|.1f}}になる。見込みが何個くらい外れるかを知りたいなら、残差そのもの（yの単位の値）を見る。
:::

| x | y | R² |
| --- | --- | --- |
| {{list:nar_x}} | {{list:nar_y}} | {{val:statistics.correlation(nar_x, nar_y) ** 2|.1f}} |
| {{list:wid_x}} | {{list:wid_y}} | {{val:statistics.correlation(wid_x, wid_y) ** 2|.1f}} |

**R² を比べるときは、割合のもとになる変動が同じかを見る。** 同じデータでyの単位を替えただけなら、R² は同じ値になる。別の期間や別の店のR² とは、yの変動そのものが違うので、値の大小だけで直線の良し悪しを決めない。

**求め方が違うと、割合とは読めない。** 「0のときは0になるはずだ」と考えて、原点を通る直線 ŷ＝bxに限って引くことがある。xが1, 2, 3, 4, 5でyが{{list:zero_y}}のデータにこう引くと、残差の2乗の和は約{{val:sum(y * y for y in zero_y) - sum(x * y for x, y in zip(range(1, 6), zero_y)) ** 2 / 55|.1f}}で、yの偏差の2乗の和{{val:sum((x - mean(zero_y)) ** 2 for x in zero_y)}}より大きい。上の式で計算するとR² は負（約−{{val:(sum(y * y for y in zero_y) - sum(x * y for x, y in zip(range(1, 6), zero_y)) ** 2 / 55) / sum((x - mean(zero_y)) ** 2 for x in zero_y) - 1|.1f}}）になる。平均で見込むより悪い、ということである。目で引いた直線でも同じことが起こりうる。切片のない直線では、別の式で決定係数を出すソフトもあるので、出し方を確かめる。

xの値が全部同じで直線が決まらないときも、予測値はyの平均に決まるので（{{sec:s-ols}}）、yの値が全部同じでなければ、R² の式の値は0になる。このとき相関係数は求められないので、R² ＝r² とは言わない。

::: check 問（決定係数を求める） {#q1}
{{sec:s-ols}}の問の{{val:len(vis4)}}日（来店数と売上）では、残差の2乗の和が{{val:sum((x - mean(sal4)) ** 2 for x in sal4) - sum((x - mean(vis4)) * (y - mean(sal4)) for x, y in zip(vis4, sal4)) ** 2 / sum((x - mean(vis4)) ** 2 for x in vis4)}}、売上の偏差の2乗の和が{{val:sum((x - mean(sal4)) ** 2 for x in sal4)}}だった。(1) 決定係数を求め、言葉で読め。(2) 相関係数{{val:statistics.correlation(vis4, sal4)}}（{{sec:CH-12#s-corr}}）の2乗と比べよ。(3) 3日とも売上が同じだった店で、決定係数はいくつか。
:::

::: toggle 答え
(1) 1−{{val:sum((x - mean(sal4)) ** 2 for x in sal4) - sum((x - mean(vis4)) * (y - mean(sal4)) for x, y in zip(vis4, sal4)) ** 2 / sum((x - mean(vis4)) ** 2 for x in vis4)}}÷{{val:sum((x - mean(sal4)) ** 2 for x in sal4)}}＝{{val:1 - (sum((x - mean(sal4)) ** 2 for x in sal4) - sum((x - mean(vis4)) * (y - mean(sal4)) for x, y in zip(vis4, sal4)) ** 2 / sum((x - mean(vis4)) ** 2 for x in vis4)) / sum((x - mean(sal4)) ** 2 for x in sal4)}}。売上の変動の{{val:100 * (1 - (sum((x - mean(sal4)) ** 2 for x in sal4) - sum((x - mean(vis4)) * (y - mean(sal4)) for x, y in zip(vis4, sal4)) ** 2 / sum((x - mean(vis4)) ** 2 for x in vis4)) / sum((x - mean(sal4)) ** 2 for x in sal4))}}%を、来店数の直線で表せた。(2) {{val:statistics.correlation(vis4, sal4)}}² ＝{{val:statistics.correlation(vis4, sal4) ** 2}}で、同じ。(3) 求められない。売上の偏差の2乗の和が0なので、割れない。
:::

決定係数が高ければ、直線で表してよいと言えるだろうか。
