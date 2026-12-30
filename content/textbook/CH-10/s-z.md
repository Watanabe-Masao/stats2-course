第9章では、散らばりを1つの数にした。データの標準偏差は「平均から、ふつうどれくらい離れているか」の目安である（{{sec:CH-09#s-sd}}）。この章では、その物差しを使って、1つ1つの値がデータの中のどのあたりにあるかを測る。

{{sec:CH-08#s-summary}}・{{sec:CH-09#s-why-spread}}の2つの店の{{val:len(shopA)}}日間の販売数を、もう一度使う。店Aは{{data:shopA}}、店Bは{{data:shopB}}（個）で、平均はどちらも{{val:mean(shopA)}}個だった。それぞれの店でいちばん多く売れた日は、店Aが{{val:max(shopA)}}個、店Bが{{val:max(shopB)}}個である。その店にとって「多い日」だったのは、どちらの日か。

平均との差で比べると、店Aは{{val:max(shopA) - mean(shopA)}}個、店Bは{{val:max(shopB) - mean(shopB)}}個多い。差だけを見ると、店Bの日の方がずっと多い。ところが店Bは、ふだんから日によって大きく上下する店だった。データの標準偏差は、店Aが約{{val:statistics.pstdev(shopA)|.2f}}個、店Bが約{{val:statistics.pstdev(shopB)|.2f}}個である（{{sec:CH-09#s-sd}}では小数第1位まで、約{{val:statistics.pstdev(shopB)|.1f}}個と書いた）。店Bで平均より{{val:max(shopB) - mean(shopB)}}個多い日は、店Aで{{val:max(shopA) - mean(shopA)}}個多い日ほど、ふだんと違う日とは限らない。

そこで、平均との差を、その店のデータの標準偏差で割って測り直す。

::: def データの標準化
データの各値から平均を引き、データの標準偏差で割ることを**データの標準化**という。標準化した値を**z得点**（zスコア）という。z得点は、その値が平均から「データの標準偏差いくつ分」離れているかを表す。データの標準偏差が0（全部が同じ値）のときは、割れないので標準化しない。
:::

$$
z=\frac{x-\bar{x}}{\sqrt{v}}
$$

::: read 式を読む
分子のx−x̄は偏差で、平均からいくら離れているかを元の単位（個）で表す（{{sec:CH-08#s-mean}}）。分母の√vはデータの標準偏差で、同じ単位（個）である。割ると単位が消え、「標準偏差いくつ分か」という単位のない数になる。z＝2なら平均より標準偏差2つ分上、z＝−1なら1つ分下、z＝0なら平均ちょうどである。
:::

この本のz得点は、**nで割るデータの標準偏差で割る**（{{sec:CH-09#s-sd}}）。手元のデータの中での位置を言うためである。n−1で割る不偏分散の平方根s（{{sec:CH-09#s-unbiased}}）で割る本や道具もある。sはデータの標準偏差より大きいので、sで割ったzは、データの標準偏差で割ったzの√((n−1)÷n)倍になり、0に近くなる（{{val:len(shopA)}}日なら約{{val:((len(shopA) - 1) / len(shopA)) ** 0.5|.2f}}倍。個数が少ないほど、近づき方が大きい）。どちらで割ったかを、zの数に添える。

::: example 例題
店Aの{{val:max(shopA)}}個の日と、店Bの{{val:max(shopB)}}個の日のz得点を、それぞれの店の{{val:len(shopA)}}日間の平均とデータの標準偏差で求めよ。その店にとって多い日だったのはどちらか。

店Aはz＝({{val:max(shopA)}}−{{val:mean(shopA)}})÷{{val:statistics.pstdev(shopA)|.2f}}≒**{{val:(max(shopA) - mean(shopA)) / statistics.pstdev(shopA)|.2f}}**、店Bはz＝({{val:max(shopB)}}−{{val:mean(shopB)}})÷{{val:statistics.pstdev(shopB)|.2f}}≒**{{val:(max(shopB) - mean(shopB)) / statistics.pstdev(shopB)|.2f}}**（割る数は丸める前のデータの標準偏差を使う）。

平均との差は店Bの方が大きいが、その店のふだんの散らばりで測ると、**{{say:(max(shopA) - mean(shopA)) / statistics.pstdev(shopA) > (max(shopB) - mean(shopB)) / statistics.pstdev(shopB) and max(shopB) - mean(shopB) > max(shopA) - mean(shopA)|店Aの日の方が平均から遠い}}**。その店の標準偏差を物差しにすると、店Aの{{val:max(shopA)}}個の日の方が、店Bの{{val:max(shopB)}}個の日より、平均から上へ遠い日だった（どれくらい珍しい日かは、zだけでは決まらない。下の注意）。
:::

{{fig:FIG-CH10-z}}

z得点で比べると、数え方の単位も平均の大きさも違うデータの値を、同じ物差しに乗せられる。2つの科目の得点、2つの店の売上、身長と体重のように、元の単位では比べられない値でも、「それぞれのデータの中で、平均から標準偏差いくつ分か」なら比べられる。たとえば、国語は平均65点・標準偏差10点、数学は平均30点・標準偏差8点のテストで、国語80点と数学45点を比べる。差はどちらも15点だが、zは{{say:(80 - 65) / 10 == Fraction('1.5') and (45 - 30) / 8 == Fraction('1.875') and (80 - 65) / 10 < (45 - 30) / 8|国語が1.5、数学が1.875}}で、それぞれのテストの中では、数学45点の方が平均から上へ遠い。平均も標準偏差も違っても、平均を引いてから標準偏差で割るので、それぞれの中の位置として比べられる。

::: toggle Excel・R・Pythonで確かめる
下の式とコードは、店Aの{{val:max(shopA)}}個の日のz得点を、nで割るデータの標準偏差で求める。どのソフトでも{{val:(max(shopA) - mean(shopA)) / statistics.pstdev(shopA)|.2f}}（小数第2位に丸めた値）になることを確かめよう。

ExcelのSTANDARDIZE関数は、値・平均・標準偏差の3つを受け取ってz得点を返す。標準偏差は自分で渡すので、nで割るSTDEV.Pを渡す（STDEV.Sを渡すとn−1で割った方になる）。Rのscale() も平均を引いて割る関数だが、n−1で割る方（s）で割るので、ここでは式をそのまま書く。PythonのNumPyのstdは、初めの設定でnで割る（{{sec:CH-09#s-sd}}）。ROUND（Rとpythonはround）は表示を小数第2位までに丸める。

```excel
=ROUND(STANDARDIZE({{val:max(shopA)}},AVERAGE({{{list:shopA|c}}}),STDEV.P({{{list:shopA|c}}})),2)
=> {{val:(max(shopA) - mean(shopA)) / statistics.pstdev(shopA)|.2f}}
```

```r
a <- c({{list:shopA}})
round(({{val:max(shopA)}} - mean(a)) / sqrt(mean((a - mean(a))^2)), 2)
=> {{val:(max(shopA) - mean(shopA)) / statistics.pstdev(shopA)|.2f}}
```

```python
import numpy as np
a = [{{list:shopA}}]
print(round(({{val:max(shopA)}} - np.mean(a)) / np.std(a), 2))
=> {{val:(max(shopA) - mean(shopA)) / statistics.pstdev(shopA)|.2f}}
```
:::

::: gist 違う店の「よく売れた日」を比べる {TERM-data-std}
本部が「今月いちばんよく売れた日」を店ごとに表彰するとき、販売数の多い順に並べると、大きい店ばかりが選ばれる。店ごとの平均とばらつきで測り直せば、その店にとって珍しいほど売れた日どうしを比べられる。選んだら、もとの販売数も一緒に書く。
:::

::: caution z得点で気をつけること
- **どのデータの平均と標準偏差で測ったzかを添える。** 同じ{{val:max(shopB)}}個でも、店Aの物差しで測れば、店Bの物差しで測ったときとまったく違うzになる。zは値そのものではなく、「そのデータの中での位置」である。
- **nで割るかn−1で割るかをそろえる。** 比べる2つのzで割り方が違うと、同じ物差しにならない。
- **比べたい値が外れた値なら、zの大小は当てにならない。** 外れた値は自分の平均と標準偏差を引っ張るので、zは大きくなりにくい。その値も含めて平均と標準偏差を出したときは、データの個数で決まる上限もある（{{sec:s-outlier}}で確かめる）。個数が違うデータどうしでは上限も違う。外れた値を除いた平均と標準偏差で測ったzも並べる（除いて測ったzには、この上限はない）。
- **向きが逆の2つのzは、絶対値で比べる。** 平均より上へ遠いか下へ遠いかを問わずに離れ方を比べるときは、＋と−を外した大きさで比べる。
- **値の差に意味がないデータでは使わない。** 満足度の段階に付けた点では、段階の間の幅が決まっていない。幅の取り方（点の付け方）を替えると、zも変わる（{{sec:CH-05#s-unit}}）。1〜5点を10〜50点にするように全部に同じ数を掛けるだけならzは変わらない（{{sec:s-zprop}}）が、段階の間の幅を変えるとzが変わる。
- **zが同じでも、同じくらい珍しいとは限らない。** zは平均と標準偏差だけで決まる。分布の形（山の数・裾の向き）が違えば、そのzより上にある値の割合は違うことがある。形のうち、左右の釣り合いと裾の重さは、この章の{{sec:s-skew}}・{{sec:s-kurt}}で歪度・尖度として数にする（山の数は図で見る）。
:::

::: check 問（計算・比較） {#q1}
上の2つの店で、いちばん少なく売れた日は、店Aが{{val:min(shopA)}}個、店Bが{{val:min(shopB)}}個だった。それぞれのz得点を、その店の平均とデータの標準偏差で求め（小数第2位まで）、その店にとって少ない日だったのはどちらかを答えよ。
:::

::: toggle 答え
店Aはz＝({{val:min(shopA)}}−{{val:mean(shopA)}})÷{{val:statistics.pstdev(shopA)|.2f}}≒**{{val:(min(shopA) - mean(shopA)) / statistics.pstdev(shopA)|.2f}}**、店Bはz＝({{val:min(shopB)}}−{{val:mean(shopB)}})÷{{val:statistics.pstdev(shopB)|.2f}}≒**{{val:(min(shopB) - mean(shopB)) / statistics.pstdev(shopB)|.2f}}**。平均との差は店Bの方が大きい（{{val:mean(shopB) - min(shopB)}}個と{{val:mean(shopA) - min(shopA)}}個）が、zは**{{say:(min(shopA) - mean(shopA)) / statistics.pstdev(shopA) < (min(shopB) - mean(shopB)) / statistics.pstdev(shopB) < 0|店Aの方が小さく}}**（どちらも負なので、絶対値では店Aの方が大きい）、店Aの{{val:min(shopA)}}個の日の方が、その店の標準偏差を物差しにすると、平均から下へより遠い日だった。
:::
