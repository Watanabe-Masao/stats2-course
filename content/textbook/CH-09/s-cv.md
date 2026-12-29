身長の散らばりと体重の散らばりは、どちらが大きいか。標準偏差はそれぞれcmとkgで表されるので、そのままでは比べられない。

同じ単位でも、平均の大きさが違うと、散らばりの受け止め方は変わる。たとえば、店Cと店Dの1日ごとの販売数について、不偏分散の平方根sがどちらも{{val:statistics.stdev(cv_shop_c)}}個だったとする。

| 1日ごとの販売数 | 店C | 店D |
| --- | --- | --- |
| 平均 | {{val:mean(cv_shop_c)}}個 | {{val:mean(cv_shop_d)}}個 |
| 不偏分散の平方根s | {{val:statistics.stdev(cv_shop_c)}}個 | {{val:statistics.stdev(cv_shop_d)}}個 |
| 平均に対するsの割合 | {{val:100 * statistics.stdev(cv_shop_c) / mean(cv_shop_c)}}% | {{val:100 * statistics.stdev(cv_shop_d) / mean(cv_shop_d)}}% |

同じ{{val:statistics.stdev(cv_shop_c)}}個でも、店Cでは平均の{{val:100 * statistics.stdev(cv_shop_c) / mean(cv_shop_c)}}%、店Dでは平均の{{val:100 * statistics.stdev(cv_shop_d) / mean(cv_shop_d)}}%にあたる。このように、平均の大きさを物差しにして散らばりを比べるのが、次に説明する変動係数である。

::: def 変動係数
値が2個以上あり、平均が正のとき、散らばりの大きさを平均で割った値を**変動係数**（CV）という。この本では、散らばりの大きさに不偏分散の平方根sを使う（統計検定2級の出題範囲表が分散をn−1で割ると書き、多くの道具もsを使うため。nで割ったデータの標準偏差を使う本もある）。比べる2つのデータの個数が同じなら、どちらを使っても大小は変わらない。単位のない数で、平均に対してどれくらい散らばっているかを表す。
:::

$$
CV=\frac{s}{\bar{x}}
$$

::: example 例題
{{val:len(cv_h)}}人の身長{{data:cv_h}}（cm）と体重{{data:cv_w}}（kg）の変動係数を求め、どちらの散らばりが大きいか答えよ。

平均は身長{{val:mean(cv_h)}} cm、体重{{val:mean(cv_w)}} kg。偏差平方和はどちらも{{val:sum((x - mean(cv_h)) ** 2 for x in cv_h)}}なので、sはどちらも √({{val:sum((x - mean(cv_h)) ** 2 for x in cv_h)}}÷{{val:len(cv_h) - 1}})≒{{val:round(statistics.stdev(cv_h), 2)}}（cmとkg）。変動係数は身長が √({{val:sum((x - mean(cv_h)) ** 2 for x in cv_h)}}÷{{val:len(cv_h) - 1}})÷{{val:mean(cv_h)}}≒**{{val:round(statistics.stdev(cv_h) / mean(cv_h), 3)}}**、体重が √({{val:sum((x - mean(cv_w)) ** 2 for x in cv_w)}}÷{{val:len(cv_w) - 1}})÷{{val:mean(cv_w)}}≒**{{val:round(statistics.stdev(cv_w) / mean(cv_w), 3)}}**。sの数は同じでも、平均に対する散らばりは**{{say:statistics.stdev(cv_h) == statistics.stdev(cv_w) and statistics.stdev(cv_w) / mean(cv_w) > statistics.stdev(cv_h) / mean(cv_h)|体重の方が大きい}}**。
:::

{{fig:FIG-CH09-cv}}

変動係数は、平均を物差しにしているので、単位を何倍かに替えても変わらない。身長をmmにすると、平均もsも10倍になり、割った値は同じである（{{sec:s-sd}}のa倍）。ただし、摂氏から華氏のように数を足す替え方では、sが正なら変わる（下の注意）。

::: caution 変動係数が使えるとき
- **定義できるのは平均が正のとき。比べて意味があるのは、0に意味がある量（比例尺度）のとき。** 前者は式の条件、後者は使い方の条件で、別のことである。 長さ・重さ・金額・個数のように、0が「何もない」を表し、2倍に意味がある量である（{{sec:CH-05#s-scale}}）。
- **0の位置を人が決めた量では使えない。** 摂氏の気温のような間隔尺度では、0の置き方で平均だけが変わり（sは変わらない）、sが正なら、平均を正の側から0に近づける置き方ほど変動係数は大きくなる（全部が同じ値ならsも変動係数も0だが、それでも比べる物差しにはならない）。摂氏と華氏で値も変わる。散らばりの大きさの比較としては意味をなさない。
- **平均に比べてsが大きいと、変動係数は大きくなる。** 平均とsに同じ正の数を掛けても変動係数は変わらないので、平均が小さいことだけでは、変動係数が大きいとは言えない。
- **変動係数が小さくても、散らばりの量そのものが小さいとは限らない。** 在庫や資金の手当てのように量そのものが要るときは、標準偏差そのものでも見る。
- **標準偏差の分母を添える。** この本はs（n−1）を使うが、nで割った標準偏差で求める本や道具もある。
:::
