歪度は、平均からの離れ方の左右の釣り合いを見た。今度は、左右を問わず、平均から遠い値がどれだけ出るか（裾の重さ）を1つの数にする。z得点を4乗すると、符号が消え、遠い値はさらに強く効く。

::: def 尖度
データのz得点（データの標準偏差で割ったもの）を4乗して平均した値を**尖度**という。データの標準偏差が正のときに使う。この本の尖度は、3を引かない決め方である（下の注意）。
:::

$$
g_2=\frac{1}{n}\sum_{i=1}^{n}\left(\frac{x_i-\bar{x}}{\sqrt{v}}\right)^4
$$

**尖度は1より小さくならない。** z得点の2乗を1つのデータとみる。その平均は1である（{{sec:s-zprop}}）。このデータの分散は、2乗の平均から平均の2乗を引いた値で、0より小さくならない（{{sec:CH-09#s-variance}}）。z²の2乗の平均は尖度そのもので、平均の2乗は1の2乗で1なので、分散は「尖度−1」になる。これが0以上なので、尖度は1以上である。1になるのは、この分散が0のとき、つまりz得点の2乗が全部同じで、全部の値が平均からちょうど同じだけ離れているときだけである。

| データ | 尖度 | 形 |
| --- | --- | --- |
| 2つの山（{{data:twin}}） | {{val:sum(((x - mean(twin)) / statistics.pstdev(twin)) ** 4 for x in twin) / len(twin)}} | 半分ずつ2つの値に分かれ、どの値も平均から同じだけ離れている |
| 店B（{{data:shopB}}） | 約{{val:sum(((x - mean(shopB)) / statistics.pstdev(shopB)) ** 4 for x in shopB) / len(shopB)|.2f}} | 平均のまわりに広く並び、飛び離れた値がない |
| 店A（{{data:shopA}}） | {{val:sum(((x - mean(shopA)) / statistics.pstdev(shopA)) ** 4 for x in shopA) / len(shopA)}} | 平均の近くに多く集まり、両端に少し離れた値がある |
| 購入額（{{data:buy10}}） | 約{{val:sum(((x - mean(buy10)) / statistics.pstdev(buy10)) ** 4 for x in buy10) / len(buy10)|.2f}} | 1つの値だけが遠くに飛び出している |

購入額の尖度が大きいのは、{{val:max(buy10)}}千円の1人のzが約{{val:(max(buy10) - mean(buy10)) / statistics.pstdev(buy10)|.2f}}で、4乗すると約{{val:((max(buy10) - mean(buy10)) / statistics.pstdev(buy10)) ** 4|.0f}}になるからである。{{val:len(buy10)}}人で割っても、この1人の分だけで約{{val:((max(buy10) - mean(buy10)) / statistics.pstdev(buy10)) ** 4 / len(buy10)|.1f}}ある。尖度は、山のとがり方よりも、標準偏差で測って遠い値（zの絶対値が大きい値。裾）がどれだけ出るかで決まる。

::: toggle RとPythonで確かめる
下のコードは、購入額{{val:len(buy10)}}件の尖度を、この本の決め方（データの標準偏差で割ったzの4乗の平均）で求める。どちらでも{{val:sum(((x - mean(buy10)) / statistics.pstdev(buy10)) ** 4 for x in buy10) / len(buy10)|.2f}}（小数第2位に丸めた値）になることを確かめよう。

Excelには、3を引かないこの尖度の関数がない。Rには尖度の関数が初めからは入っていないので、式をそのまま書く。PythonのSciPyのkurtosisは、初めの設定では3を引いた値を返すので、fisher=Falseを付けて3を引かない方にする。

```r
x <- c({{list:buy10}})
round(mean(((x - mean(x)) / sqrt(mean((x - mean(x))^2)))^4), 2)
=> {{val:sum(((x - mean(buy10)) / statistics.pstdev(buy10)) ** 4 for x in buy10) / len(buy10)|.2f}}
```

```python
from scipy.stats import kurtosis
x = [{{list:buy10}}]
print(round(kurtosis(x, fisher=False), 2))
=> {{val:sum(((x - mean(buy10)) / statistics.pstdev(buy10)) ** 4 for x in buy10) / len(buy10)|.2f}}
```

ExcelのKURT関数と、pandasのkurt() は、不偏分散の平方根sで割って個数で決まる数で補正し、さらに3を引いた値を返す。この購入額では約{{val:len(buy10) * (len(buy10) + 1) / ((len(buy10) - 1) * (len(buy10) - 2) * (len(buy10) - 3)) * sum(((x - mean(buy10)) / statistics.stdev(buy10)) ** 4 for x in buy10) - 3 * (len(buy10) - 1) ** 2 / ((len(buy10) - 2) * (len(buy10) - 3))|.2f}}で、この本の尖度とも、3を引いただけの値（約{{val:sum(((x - mean(buy10)) / statistics.pstdev(buy10)) ** 4 for x in buy10) / len(buy10) - 3|.2f}}）とも違う。どの決め方の値かを添える。
:::

::: gist たまに起こる大きな外れに備える {TERM-kurt}
標準偏差が同じ2つの店でも、毎日少しずつぶれる店と、ふだんは動かず、たまに大きく外れる店では、備え方が違う。尖度が大きければ、標準偏差を見ただけの備えでは足りない日がないかを、記録に戻って探す。
:::

::: caution 尖度で気をつけること
- **3を引くかどうかを確かめる。** 多くのソフトは、この本の尖度から3を引いた値（**超過尖度**）を出す。3は、正規分布（山が1つで左右対称な釣り鐘の形の分布。確率の考え方を使うので、単元U16で学ぶ）の尖度で、超過尖度はその形と比べて裾が重いか軽いかを、正か負かで表す。補正の有無などほかの決め方が同じなら、3を引いた値と引かない値は、ちょうど3違う。補正のある超過尖度（ExcelのKURTなど）は、この本の尖度から3を引いた値とも違う（上の「確かめる」）。
- **山のとがり方だけの指標ではない。** 名前に「尖」とあるが、尖度を大きくするのは主に、標準偏差で測って遠い値（zの絶対値が大きい値）である。山がとがっていても、zで見て遠い値がなければ尖度は大きくならない。ただし、ほとんどの値が同じ所に集まると標準偏差が小さくなるので、元の単位では少ししか離れていない値でも、zでは遠くなり、尖度が大きくなることがある（上の表の店Aが店Bより大きいのも、このため）。
- **個数が少ないと、1つの値で大きく動く。** 購入額の尖度は、{{say:((max(buy10) - mean(buy10)) / statistics.pstdev(buy10)) ** 4 / len(buy10) > 0.9 * sum(((x - mean(buy10)) / statistics.pstdev(buy10)) ** 4 for x in buy10) / len(buy10)|ほとんど}}1人で決まっていた。歪度と同じく、図と一緒に見る。
- **個数が違うデータどうしでは、取れる値の幅が違う。** zに個数で決まる上限がある（{{sec:s-outlier}}）ように、歪度・尖度の取れる大きさも個数で限られる。個数が少ないデータの小さな尖度を、多いデータの大きな尖度とそのまま比べない（歪度も同じ）。
- **値の差に意味がないデータでは使わない**（{{sec:CH-05#s-unit}}）。
:::
