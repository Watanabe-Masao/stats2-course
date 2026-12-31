共分散が単位で変わるのは、偏差をもとの単位のまま掛けるからである。第10章では、偏差をデータの標準偏差で割ると、単位が消えて「標準偏差いくつ分か」になった（z得点。{{sec:CH-10#s-z|no}}）。同じことを共分散にもする。

::: def 相関係数
データの共分散を、xのデータの標準偏差とyのデータの標準偏差の積で割った値を**相関係数**といい、rと書く。2つの量的変数の直線的な関係の強さと向きを、−1から1までの単位のない数で表す。xかyの値が全部同じときは、その標準偏差が0になる。0では割れないので、相関係数は求められない。
:::

$$
r=\frac{s_{xy}}{\sqrt{v_x}\,\sqrt{v_y}}
$$

::: read 式を読む
分子はデータの共分散、分母の $\sqrt{v_x}$ と $\sqrt{v_y}$ は、xとyそれぞれのデータの標準偏差である（{{sec:CH-09#s-sd}}）。分子の単位は「xの単位×yの単位」、分母の単位も同じなので、割ると消える。符号は分子の共分散で決まる。
:::

::: example 例題
{{val:len(tmp5)}}日間の気温とアイスの相関係数を求めよ。

共分散は{{val:sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5)) / len(tmp5)}}（{{sec:s-cov}}）。偏差の2乗の和は、気温が{{val:sum((x - mean(tmp5)) ** 2 for x in tmp5)}}、アイスが{{val:sum((x - mean(ice5)) ** 2 for x in ice5)}}で、{{val:len(tmp5)}}で割ると{{val:sum((x - mean(tmp5)) ** 2 for x in tmp5) / len(tmp5)}}と{{val:sum((x - mean(ice5)) ** 2 for x in ice5) / len(ice5)}}になる。データの標準偏差は、気温が√{{val:sum((x - mean(tmp5)) ** 2 for x in tmp5) / len(tmp5)}}≒{{val:statistics.pstdev(tmp5)|.2f}}℃、アイスが√{{val:sum((x - mean(ice5)) ** 2 for x in ice5) / len(ice5)}}≒{{val:statistics.pstdev(ice5)|.2f}}個である。

r＝{{val:sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5)) / len(tmp5)}}÷(√{{val:sum((x - mean(tmp5)) ** 2 for x in tmp5) / len(tmp5)}}×√{{val:sum((x - mean(ice5)) ** 2 for x in ice5) / len(ice5)}})≒**{{val:statistics.correlation(tmp5, ice5)|.2f}}**

1に近い正の値である。この{{val:len(tmp5)}}日は、{{sec:s-scatter}}の図でも、点が右上がりの1本の直線の近くに並んでいた（値だけでは、並び方は決まらない。{{sec:s-read}}）。
:::

この章では、割り切れない相関係数を小数第2位に丸めて書く。

**「相関がある」という言い方。** 手元のデータで、相関係数が0でないとき「相関がある」、0のとき「相関がない」という。求められないときは、どちらとも言わない。この決め方では、0.02でも「相関がある」になる。だから、言うときは値と組の数を添える。「相関がない」は、「関係がない」という意味ではない（{{sec:s-read}}）。

共分散も2つの標準偏差も、どれもnで割っているので、nは分子と分母で消える。偏差の積の和と、偏差の2乗の和だけからも、{{val:sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5))}}÷√({{val:sum((x - mean(tmp5)) ** 2 for x in tmp5)}}×{{val:sum((x - mean(ice5)) ** 2 for x in ice5)}})≒{{val:statistics.correlation(tmp5, ice5)|.2f}}と求められる。このため、共分散と標準偏差をどちらもn−1で割っても、相関係数は同じ値になる。片方だけをn−1で割って混ぜると、相関係数が0のとき以外は違う値になり、1を超えることもある。

**z得点の積の平均と同じ。** 先にxとyをそれぞれz得点に直し、組ごとに掛けて平均しても、相関係数と同じ値になる。共分散の偏差を、掛ける前に標準偏差で割っておくか、平均したあとで割るかの違いだけだからである。相関係数は、「xのずれが標準偏差いくつ分か」と「yのずれが標準偏差いくつ分か」を組ごとに掛けて、平均した数だと読める。

::: deep なぜ−1から1までなのか
xのz得点を $z_x$、yのz得点を $z_y$ と書く。z得点の2乗の平均はどちらも1で（{{sec:CH-10#s-zprop}}）、$z_xz_y$ の平均はrである。

2つのz得点の差の2乗 $(z_x-z_y)^2$ を開くと、$z_x^2-2z_xz_y+z_y^2$ になる。組ごとに求めて平均すると、1−2r＋1＝2(1−r) になる。2乗の平均は負にならないので、2(1−r)≧0、つまりr≦1である。差の代わりに和の2乗 $(z_x+z_y)^2$ で同じことをすると、2(1＋r)≧0、つまりr≧−1になる。

r＝1になるのは、差の2乗の平均が0、つまり、どの組でも $z_x=z_y$ のときである。このとき、yはxに同じ数を掛けて同じ数を足した値になり、全部の点が右上がりの1本の直線に乗る。r＝−1のときは、どの組でも $z_y=-z_x$ で、右下がりの1本の直線に乗る。逆に、全部の点が傾きのある（水平でも垂直でもない）1本の直線に乗っていれば、rは1か−1になる。
:::

**単位を替えても変わらない。** {{val:len(tmp5)}}日の記録を、単位を替えて計算し直す。

| xとyの単位 | 共分散 | 相関係数 |
| --- | --- | --- |
| ℃と個 | {{val:sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5)) / len(tmp5)}} | {{val:statistics.correlation(tmp5, ice5)|.2f}} |
| ℃と円（1個{{val:ice_yen}}円） | {{val:(sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5)) / len(tmp5)) * ice_yen}} | {{val:statistics.correlation(tmp5, [ice_yen * y for y in ice5])|.2f}} |
| ℉と個 | {{val:(sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5)) / len(tmp5)) * 1.8}} | {{val:statistics.correlation([1.8 * x + 32 for x in tmp5], ice5)|.2f}} |

℉（華氏）は、℃を1.8倍して32を足した温度の目盛りである。正の数を掛けて何かを足す替え方なら、偏差も標準偏差も同じ数だけ倍になり、割ると消える。片方だけに負の数を掛けると、相関係数は符号だけが逆になる。アイスを「売れた数」ではなく「50個のうち売れ残った数」で数えれば、右上がりが右下がりになり、−{{val:statistics.correlation(tmp5, ice5)|.2f}}になる。それ以外の替え方（2乗する、など）では、値も変わりうる。

::: toggle Excel・R・Pythonで確かめる
下の式とコードは、{{val:len(tmp5)}}日間の気温とアイスの相関係数を求める。どのソフトでも{{val:round(statistics.correlation(tmp5, ice5), 2)}}（小数第2位に丸めた値）になることを確かめよう。

ExcelのCORREL関数とRのcor() は、2つの並びを受け取って相関係数を返す。PythonのNumPyのcorrcoefは、相関係数を2行2列に並べて返し（下の相関行列）、右上の [0, 1] が2つの並びの相関係数になる。

```excel
=ROUND(CORREL({{{list:tmp5|c}}},{{{list:ice5|c}}}),2)
=> {{val:round(statistics.correlation(tmp5, ice5), 2)}}
```

```r
t <- c({{list:tmp5}})
ice <- c({{list:ice5}})
round(cor(t, ice), 2)
=> {{val:round(statistics.correlation(tmp5, ice5), 2)}}
```

```python
import numpy as np
t = [{{list:tmp5}}]
ice = [{{list:ice5}}]
print(round(np.corrcoef(t, ice)[0, 1], 2))
=> {{val:round(statistics.correlation(tmp5, ice5), 2)}}
```
:::

使える組の条件は、散布図・共分散と同じである（{{sec:s-scatter}}）。xとyを入れ替えても、値は変わらない。

::: gist 店長が知りたいのは、何個増えるか {TERM-corr}
「気温と販売数の相関係数は{{val:statistics.correlation(tmp5, ice5)|.2f}}です」と報告しても、暑い日に何個多く用意すればよいかは分からない。相関係数が答えるのは、点が直線の近くにまとまっているかまでである。仕入れの数を決めたいなら、{{sec:CH-13#s-ols}}の回帰直線で、何個多いと見込むかを出す。
:::

::: caution 相関係数の値を言う前に
- **「求められない」と「0」は違う。** 毎日ちょうど同じ数だけ売れたときや、組が1つだけのときは、割る数が0になり、求められない。点が全部、水平か垂直の1本の線に乗るときがこれに当たる。0は、求められたうえで0だったときの値である。
- **組が2つなら、関係の強さは読めない。** xもyも違う2組なら、2点を結ぶ直線は必ず引けるので、相関係数は必ず1か−1になる。
- **直線の傾きの大きさは表さない。** 1℃高い日に2個多くても20個多くても、点が1本の直線に乗っていれば、相関係数はどちらも1である。何個多いと見込むかは第13章で扱う。
:::

**変数が3つ以上あるとき。** 2つずつの相関係数を、縦と横に変数を並べた表にまとめる。これを**相関行列**という。たとえば、5つの店の広告費・売上・売場面積（もとの値は{{sec:s-partial}}の表にある）では、上からも左からも広告費・売上・売場面積の順に並べて、次のようになる。

$$
\begin{pmatrix}1&{{val:statistics.correlation(ad5, sale5)|.2f}}&{{val:statistics.correlation(ad5, area5)|.2f}}\\{{val:statistics.correlation(ad5, sale5)|.2f}}&1&{{val:statistics.correlation(sale5, area5)|.2f}}\\{{val:statistics.correlation(ad5, area5)|.2f}}&{{val:statistics.correlation(sale5, area5)|.2f}}&1\end{pmatrix}
$$

1行目の2列目が、広告費と売上の相関係数である。左上から右下への対角線には、同じ変数どうしの相関係数が並び、値が全部同じ変数でなければ1になる。入れ替えても同じ値なので、対角線をはさんで同じ数が向かい合う。値が全部同じ変数があれば、その行と列は求められない。値の欠けた個体があるとマスごとに使った組が違うことがあるので、使った組の数を添えるか、全部の値がそろった個体だけで作る。

また、xとy、yとzの相関係数がどちらも正でも、xとzの相関係数が正とは限らない。たとえば、xが{{list:tri_x}}、yが{{list:tri_y}}、zが{{list:tri_z}}の{{val:len(tri_x)}}組では、順に{{val:statistics.correlation(tri_x, tri_y)|.2f}}と{{val:statistics.correlation(tri_y, tri_z)|.2f}}だが、xとzは{{val:statistics.correlation(tri_x, tri_z)|.2f}}になる。2つずつ、別々に見る。

::: check 問（相関係数を求める） {#q1}
{{sec:s-cov}}の問の{{val:len(vis4)}}日（来店数と売上）では、データの共分散が{{val:sum((x - mean(vis4)) * (y - mean(sal4)) for x, y in zip(vis4, sal4)) / len(vis4)}}、データの標準偏差は来店数が√{{val:sum((x - mean(vis4)) ** 2 for x in vis4) / len(vis4)}}、売上が√{{val:sum((x - mean(sal4)) ** 2 for x in sal4) / len(sal4)}}だった。(1) 相関係数を求めよ。(2) 売上を千円で書き直すと、相関係数はいくつになるか。(3) ある店では、{{val:len(vis4)}}日とも売上が同じだった。来店数と売上の相関係数はいくつか。
:::

::: toggle 答え
(1) {{val:sum((x - mean(vis4)) * (y - mean(sal4)) for x, y in zip(vis4, sal4)) / len(vis4)}}÷(√{{val:sum((x - mean(vis4)) ** 2 for x in vis4) / len(vis4)}}×√{{val:sum((x - mean(sal4)) ** 2 for x in sal4) / len(sal4)}})＝{{val:statistics.correlation(vis4, sal4)}}。(2) {{val:statistics.correlation(vis4, sal4)}}のまま。売上の偏差も標準偏差も10倍になり、割ると消える。(3) 求められない。売上のデータの標準偏差が0なので、割れない。0ではない。
:::
