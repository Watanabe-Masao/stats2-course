データの分散は、単位が2乗になる（{{sec:s-variance}}）。販売数なら「個²」で、元の値と同じ物差しで読めない。2乗をほどいて、元の単位に戻す。

::: def データの標準偏差
データの分散vの0以上の平方根 √vを**データの標準偏差**という（記号Sで書くこともある）。元のデータと同じ単位で、散らばりの大きさを表す。
:::

$$
\sqrt{v}=\sqrt{\frac{1}{n}\sum_{i=1}^{n}(x_i-\bar{x})^2}
$$

2つの店では、店Aが √({{val:sum((x - mean(shopA)) ** 2 for x in shopA)}}÷{{val:len(shopA)}})≒**{{val:((sum((x - mean(shopA)) ** 2 for x in shopA)) / len(shopA)) ** 0.5|.2f}}個**、店Bが √({{val:sum((x - mean(shopB)) ** 2 for x in shopB)}}÷{{val:len(shopB)}})≒**{{val:((sum((x - mean(shopB)) ** 2 for x in shopB)) / len(shopB)) ** 0.5|.1f}}個**である。店Aは平均から約{{val:round((sum((x - mean(shopA)) ** 2 for x in shopA) / len(shopA)) ** 0.5)}}個、店Bは約{{val:round((sum((x - mean(shopB)) ** 2 for x in shopB) / len(shopB)) ** 0.5)}}個、というように、元の単位で比べられる。

データの標準偏差は「平均から、ふつうどれくらい離れているか」の目安として読む。ただし「2乗して平均してから根号をとった」値なので、離れ方（偏差の絶対値）の単純な平均ではない。データの標準偏差は、離れ方の単純な平均と同じか、それより大きい（同じになるのは、すべての値が平均からちょうど同じだけ離れているときだけ）。大きく外れた値があると、その差が開く。

::: example 例題
{{val:len(buy10)}}人の購入額{{data:buy10}}（千円）のデータの分散とデータの標準偏差を求めよ。

平均は{{val:mean(buy10)}}千円。偏差は{{list:[x - mean(buy10) for x in buy10]}}で、2乗して足すと偏差平方和は{{val:sum((x - mean(buy10)) ** 2 for x in buy10)}}。データの分散は{{val:sum((x - mean(buy10)) ** 2 for x in buy10)}}÷{{val:len(buy10)}}＝**{{val:sum((x - mean(buy10)) ** 2 for x in buy10) / len(buy10)}}（千円²）**、データの標準偏差は √{{val:sum((x - mean(buy10)) ** 2 for x in buy10) / len(buy10)}}≒**{{val:round((sum((x - mean(buy10)) ** 2 for x in buy10) / len(buy10)) ** 0.5, 2)}}千円**。

偏差平方和{{val:sum((x - mean(buy10)) ** 2 for x in buy10)}}のうち、{{val:max(buy10)}}千円の1人の分（偏差{{val:max(buy10) - mean(buy10)}}の2乗＝{{val:(max(buy10) - mean(buy10)) ** 2}}）が{{say:(max(buy10) - mean(buy10)) ** 2 / sum((x - mean(buy10)) ** 2 for x in buy10) > 0.8|8割を超える}}。標準偏差の大きさは、ほとんどこの1人で決まっている（{{sec:s-choose}}）。
:::

{{fig:FIG-CH09-buy-dev}}

::: toggle Excel・R・Pythonで確かめる
下の式とコードは、例題の購入額{{val:len(buy10)}}件の偏差の2乗の和をnで割ってデータの分散を求め、その平方根をデータの標準偏差とする。どのソフトでも、データの分散は{{val:sum((x - mean(buy10)) ** 2 for x in buy10) / len(buy10)}}、データの標準偏差は{{val:round((sum((x - mean(buy10)) ** 2 for x in buy10) / len(buy10)) ** 0.5, 2)}}（小数第2位に丸めた値）になることを確かめよう。

ExcelのVAR.P関数とSTDEV.P関数は、nで割った分散とその平方根を返す。2行あるので、{{sec:CH-08#s-quantile}}と同じく、下も空いているセルを選んで貼る。Rのvar() とsd() はn−1で割る（{{sec:s-unbiased}}）ので、ここでは「偏差の2乗の平均」をそのまま式に書く。PythonのNumPyのvarとstdは、初めの設定でnで割った分散と、その平方根を返す（表のデータでよく使うpandasのvar() とstd() は、初めの設定でn−1で割る。逆なので気をつける）。round（ExcelはROUND）は表示を小数第2位までに丸める。端数がちょうど半分のとき、ExcelのROUNDは0から遠い方へ、RとPythonのroundは偶数の方へ丸めるので、最後の桁が食い違うことがある。

```excel
=VAR.P({{{list:buy10|c}}})
=ROUND(STDEV.P({{{list:buy10|c}}}),2)
=> {{val:sum((x - mean(buy10)) ** 2 for x in buy10) / len(buy10)}}
=> {{val:round((sum((x - mean(buy10)) ** 2 for x in buy10) / len(buy10)) ** 0.5, 2)}}
```

```r
buy <- c({{list:buy10}})
mean((buy - mean(buy))^2)
round(sqrt(mean((buy - mean(buy))^2)), 2)
=> {{val:sum((x - mean(buy10)) ** 2 for x in buy10) / len(buy10)}}
=> {{val:round((sum((x - mean(buy10)) ** 2 for x in buy10) / len(buy10)) ** 0.5, 2)}}
```

```python
import numpy as np
buy = [{{list:buy10}}]
print(np.var(buy))
print(round(np.std(buy), 2))
=> {{val:sum((x - mean(buy10)) ** 2 for x in buy10) / len(buy10)}}
=> {{val:round((sum((x - mean(buy10)) ** 2 for x in buy10) / len(buy10)) ** 0.5, 2)}}
```
:::

**単位を替えると、どう変わるか。** すべての値に同じ数cを足すと（たとえば毎日10個ずつ多く売れる）、平均もcだけ増え、偏差は変わらない。だから分散も標準偏差も変わらない。散らばりは「位置」をずらしても変わらない。

すべての値をa倍すると（たとえば千円を円にすると1000倍）、平均も偏差もa倍になる。偏差の2乗はa² 倍になるので、データの分散はa² 倍、データの標準偏差は |a| 倍になる。購入額を円で表すと、データの標準偏差は約{{val:round((sum((x - mean(buy10)) ** 2 for x in buy10) / len(buy10)) ** 0.5 * 1000)}}円、データの分散は{{val:sum((x - mean(buy10)) ** 2 for x in buy10) / len(buy10) * 1000000}}（円²）になる。

| 変える操作 | データの分散 | データの標準偏差 |
| --- | --- | --- |
| 全部にcを足す | 変わらない | 変わらない |
| 全部をa倍する | a² 倍 | （aの絶対値）倍 |

::: gist 平均の隣に、標準偏差を書く {TERM-data-sd}
1日の平均が同じ50個の店でも、標準偏差が2個の店と20個の店では、日々の数が50個から離れる大きさが違う。平均だけを書くと、この違いが読む人に伝わらない。だから、平均の隣に標準偏差を書く。用意する予備の数は、標準偏差からそのままは決まらない。50個より多い側と少ない側のどちらへ、どれだけ外れた日があったかを図で見て、足りないことと余ることのどちらが困るかも考えて決める。
:::

::: caution データの標準偏差で気をつけること
- **0以上で、0なのは全部が同じ値のときだけ。** 分散と同じである。
- **外れた値に強く引っ張られる。** 偏差を2乗してから平均するので、1つの大きな偏差が大きく効く。外れ値がある・片側に長い裾があるときは、四分位範囲も添える（{{sec:s-choose}}）。
- **標準偏差は、分母がnかn−1かで、全部が同じ値のときを除いて値が変わる。** この本のデータの標準偏差はnで割る方で、n−1で割る方は不偏分散の平方根（{{sec:s-unbiased}}）である。全部が同じ値ならどちらも0で、そのほかはn−1で割った方が大きい（n≧2）。表計算ソフトのSTDEV.Pはn、STDEV.Sはn−1で割った分散の平方根を返す（{{sec:s-unbiased}}）。どちらで求めたかを添える。
:::
