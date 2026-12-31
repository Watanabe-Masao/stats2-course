{{sec:CH-07#s-shape}}では、分布の形を図と言葉で読んだ。山の数・山の位置・対称性と裾・飛び離れた値である。ここでは、平均から遠い値を3乗で強く数えたとき、左右のどちらの側が勝つかを1つの数にする。裾の向きの目安になる。

z得点は、平均より大きい値で正、小さい値で負になる。そのまま平均すると、いつも0になる（{{sec:s-zprop}}）。そこで3乗してから平均する。3乗しても符号は残り、平均から遠い値ほど大きく効く。平均より大きい側の離れ方を3乗した分が、小さい側の分より大きければ、正になる。数えているのは値の個数ではなく、3乗で重み付けした離れ方である。平均の左に近い値がたくさんあっても、右に1つ遠い値があれば正になることがある。

::: def 歪度
データのz得点（データの標準偏差で割ったもの）を3乗して平均した値を**歪度**という。データの標準偏差が正（値がすべて同じではない）のときに使う。
:::

$$
g_1=\frac{1}{n}\sum_{i=1}^{n}\left(\frac{x_i-\bar{x}}{\sqrt{v}}\right)^3
$$

::: example 例題
{{val:len(buy10)}}人の購入額{{data:buy10}}（千円）の歪度を求め、分布の形と並べて読め。

z得点は、平均{{val:mean(buy10)}}を引いてデータの標準偏差 √{{val:sum((x - mean(buy10)) ** 2 for x in buy10) / len(buy10)}}≒{{val:statistics.pstdev(buy10)|.2f}}で割った値である。{{val:max(buy10)}}千円の1人のzは約{{val:(max(buy10) - mean(buy10)) / statistics.pstdev(buy10)|.2f}}（丸める前の標準偏差で割った値）で、3乗すると約{{val:((max(buy10) - mean(buy10)) / statistics.pstdev(buy10)) ** 3|.1f}}になる（丸める前のzを3乗した値）。ほかの{{val:len(buy10) - 1}}人のzは、{{say:all(abs((x - mean(buy10)) / statistics.pstdev(buy10)) < 1 for x in sorted(buy10)[:-1])|どれも絶対値が1より小さく}}、3乗はさらに小さい。全部を足して{{val:len(buy10)}}で割ると、歪度は約**{{val:sum(((x - mean(buy10)) / statistics.pstdev(buy10)) ** 3 for x in buy10) / len(buy10)|.2f}}**。

この歪度は、{{val:max(buy10)}}千円の1人の分でほぼ決まる。この1人の分（3乗を{{val:len(buy10)}}で割った値）は約{{val:((max(buy10) - mean(buy10)) / statistics.pstdev(buy10)) ** 3 / len(buy10)|.2f}}で、{{say:((max(buy10) - mean(buy10)) / statistics.pstdev(buy10)) ** 3 / len(buy10) > sum(((x - mean(buy10)) / statistics.pstdev(buy10)) ** 3 for x in buy10) / len(buy10) and sum(((x - mean(buy10)) / statistics.pstdev(buy10)) ** 3 for x in sorted(buy10)[:-1]) < 0|歪度そのものより少し大きく、ほかの}}{{val:len(buy10) - 1}}人の分は合わせて少し負である。ほかの値は{{val:min(buy10)}}〜{{val:sorted(buy10)[-2]}}千円に集まり、右に1人だけ飛び出している。右に裾が長い形が、正の大きな歪度になって表れた。右に裾が長いと、歪度は多くは正になる。

{{fig:FIG-CH10-buy}}
:::

**左右対称なら、歪度は0。** {{sec:CH-08#s-summary}}・{{sec:CH-09#s-why-spread}}の店B（{{data:shopB}}個）は、平均{{val:mean(shopB)}}のまわりで左右対称に並んでいる（平均より同じだけ小さい値と大きい値が、組になる）。組になった2つの値のzは、符号だけが逆なので、3乗も符号だけが逆になって打ち消し合う。歪度は{{val:round(sum(((x - mean(shopB)) / statistics.pstdev(shopB)) ** 3 for x in shopB) / len(shopB), 10)}}である。

**左に裾が長いと、多くは負。** すべての値に−1を掛けると、分布は左右が入れ替わり、z得点も符号が逆になる（{{sec:s-zprop}}）。3乗も符号が逆になるので、歪度も符号だけが逆になる。購入額の左右を入れ替えた形なら、歪度は約−{{val:sum(((x - mean(buy10)) / statistics.pstdev(buy10)) ** 3 for x in buy10) / len(buy10)|.2f}}である。

::: toggle Excel・R・Pythonで確かめる
下の式とコードは、例題の購入額{{val:len(buy10)}}件の歪度を、この本の決め方（データの標準偏差で割ったzの3乗の平均）で求める。どのソフトでも{{val:sum(((x - mean(buy10)) / statistics.pstdev(buy10)) ** 3 for x in buy10) / len(buy10)|.2f}}（小数第2位に丸めた値）になることを確かめよう。

ExcelのSKEW.P関数は、この本の歪度を返す。Rには歪度の関数が初めからは入っていないので、式をそのまま書く。PythonのSciPy（統計の計算をまとめた道具）のskewは、初めの設定でこの本の歪度を返す。

```excel
=ROUND(SKEW.P({{{list:buy10|c}}}),2)
=> {{val:sum(((x - mean(buy10)) / statistics.pstdev(buy10)) ** 3 for x in buy10) / len(buy10)|.2f}}
```

```r
x <- c({{list:buy10}})
round(mean(((x - mean(x)) / sqrt(mean((x - mean(x))^2)))^3), 2)
=> {{val:sum(((x - mean(buy10)) / statistics.pstdev(buy10)) ** 3 for x in buy10) / len(buy10)|.2f}}
```

```python
from scipy.stats import skew
x = [{{list:buy10}}]
print(round(skew(x), 2))
=> {{val:sum(((x - mean(buy10)) / statistics.pstdev(buy10)) ** 3 for x in buy10) / len(buy10)|.2f}}
```

ExcelのSKEW関数（.Pのない方）と、表のデータでよく使うpandasのskew() は、不偏分散の平方根sで割り、さらに個数で決まる数を掛けて補正した値を返す。この購入額では約{{val:len(buy10) / ((len(buy10) - 1) * (len(buy10) - 2)) * sum(((x - mean(buy10)) / statistics.stdev(buy10)) ** 3 for x in buy10)|.2f}}で、この本の歪度と違う。どちらの値かを添える。
:::

::: gist 歪度だけを報告しない {TERM-skew}
「歪度は正なので、右に裾が長い」とだけ報告すると、1人のまとめ買いのせいか、少し多く買う客がたくさんいるのかが伝わらない。前なら特別な1件を調べ、後なら品ぞろえを考える、と次にすることが違う。歪度を書くときは、図を並べる。
:::

::: caution 歪度で気をつけること
- **歪度が0でも、左右対称とは限らない。** {{val:len(ret6)}}日の返品数{{data:ret6}}（個）は、平均{{val:mean(ret6)}}、偏差{{list:[x - mean(ret6) for x in ret6]}}で、偏差の3乗の和は{{val:sum((x - mean(ret6)) ** 3 for x in ret6)}}、歪度は0になる。けれども、左には{{val:mean(ret6) - min(ret6)}}離れた値が2つ、右には{{val:max(ret6) - mean(ret6)}}離れた値が1つで、左右対称ではない。歪度0は「3乗した離れ方が釣り合っている」だけである。形は図でも見る（{{sec:CH-07#s-shape}}）。
- **右に裾が長くても、歪度が正とは限らない。** 「多くは正」で、いつもではない。たとえば{{val:len(tail23)}}個の値（下の図）は、いちばん多い{{val:mode(tail23)}}の山から、低い柱が右へ{{val:max(tail23) - mode(tail23)}}つ、左へ{{val:mode(tail23) - min(tail23)}}つのびていて、{{sec:CH-07#s-shape}}の見方では右に裾が長い。ところが歪度は約{{val:sum(((x - mean(tail23)) / statistics.pstdev(tail23)) ** 3 for x in tail23) / len(tail23)|.3f}}で、負になる。歪度は山からではなく平均から測り、遠い値を3乗で強く数えるので、裾の長さを目で見た印象と、数が食い違うことがある。

{{fig:FIG-CH10-tail}}
- **個数が少ないと、1つの値で大きく動く。** 購入額の歪度は、ほとんど1人で決まっていた。外れ値があるなら、含めた歪度と除いた歪度を並べるか、図と一緒に示す。
- **値の差に意味がないデータでは使わない。** 満足度の段階に付けた点では、点の付け方しだいで値も符号も変わる（{{sec:CH-05#s-unit}}）。
:::
