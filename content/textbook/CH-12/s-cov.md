散布図の「右上がり」を数にするには、右上がりに寄与する点と、右下がりに寄与する点を見分ければよい。

**平均で4つに分ける。** 気温の平均は{{val:mean(tmp5)}}℃、アイスの平均は{{val:mean(ice5)}}個である。散布図に、この2つの平均を通る縦の線と横の線を引くと、図が4つに分かれる。

{{fig:FIG-CH12-cross}}

右上にある点は、気温もアイスも平均より大きい。左下の点は、どちらも平均より小さい。どちらも「平均から同じ向きにずれた日」である。左上と右下の点は、片方が平均より大きく、もう片方が小さい。「逆の向きにずれた日」である。右上がりに並ぶ図では、右上と左下に点が多くなりやすい。

**偏差を掛ける。** 平均からのずれは偏差で表せた（{{sec:CH-08#s-mean}}）。1つの日について、気温の偏差とアイスの偏差を掛けると、同じ向きにずれた日は、正×正か負×負なので正になる。逆の向きにずれた日は負になる。片方が平均ちょうどなら0になる。図の長方形は、面積がこの積の大きさを表す。

| 日 | 気温の偏差×アイスの偏差 | 積 |
| --- | --- | --- |
| 月曜 | ({{val:tmp5[0] - mean(tmp5)}})×({{val:ice5[0] - mean(ice5)}}) | {{val:(tmp5[0] - mean(tmp5)) * (ice5[0] - mean(ice5))}} |
| 火曜 | ({{val:tmp5[1] - mean(tmp5)}})×({{val:ice5[1] - mean(ice5)}}) | {{val:(tmp5[1] - mean(tmp5)) * (ice5[1] - mean(ice5))}} |
| 水曜 | {{val:tmp5[2] - mean(tmp5)}}×({{val:ice5[2] - mean(ice5)}}) | {{val:(tmp5[2] - mean(tmp5)) * (ice5[2] - mean(ice5))}} |
| 木曜 | {{val:tmp5[3] - mean(tmp5)}}×{{val:ice5[3] - mean(ice5)}} | {{val:(tmp5[3] - mean(tmp5)) * (ice5[3] - mean(ice5))}} |
| 金曜 | {{val:tmp5[4] - mean(tmp5)}}×{{val:ice5[4] - mean(ice5)}} | {{val:(tmp5[4] - mean(tmp5)) * (ice5[4] - mean(ice5))}} |

積の和は{{val:sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5))}}で、日数の{{val:len(tmp5)}}で割って平均すると、{{val:sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5))}}÷{{val:len(tmp5)}}＝{{val:sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5)) / len(tmp5)}}になる。

::: def データの共分散
2つの量的変数のデータで、組ごとにxの偏差とyの偏差を掛け、その積を平均した値を**データの共分散**という。n組のデータなら、積の和をnで割る。単位は、xの単位とyの単位の積になる。
:::

$$
s_{xy}=\frac{1}{n}\sum_{i=1}^{n}(x_i-\bar{x})(y_i-\bar{y})
$$

::: read 式を読む
Σの中は、i番目の組の「偏差の積」で、それを1番目からn番目の組まで全部足し、組の数nで割る（Σは{{sec:CH-04#s-sigma}}）。正なら、同じ向きにずれた分の合計が、逆の向きにずれた分の合計より大きい。負ならその反対で、0なら両方がちょうど釣り合っている。記号の $s_{xy}$ は、添字のxとyで「xとyの組の共分散」を表す。{{sec:CH-09#s-unbiased}}で不偏分散の平方根に使ったsとは別の量である。yの代わりにxをもう1度使うと、偏差の2乗の平均になり、データの分散（{{sec:CH-09#s-variance}}）と同じ形になる。
:::

この本では、第9章のデータの分散と同じく、手元のデータを表す数なのでnで割る。n−1で割る本や道具もあり、2組以上なら、値はn÷(n−1)倍になる（この{{val:len(tmp5)}}日では、{{val:sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5))}}÷{{val:len(tmp5) - 1}}＝{{val:sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5)) / (len(tmp5) - 1)}}）。1組だけなら、n−1で割る方は求められない。どちらで割ったかを添える。

{{hands:HANDS-cross}}

使えるのは、散布図に打てる組だけである（{{sec:s-scatter}}）。片方の値がない組は、平均を求めるときも除く。そろった組が1つだけなら、平均がその値そのものなので、共分散は0になり、関係については何も分からない。1つもなければ、共分散は求められない。

**符号は、点の数では決まらない。** 積の和で決まるので、大きくずれた1組が、小さくずれた多くの組を打ち消すことがある。たとえば、xが{{list:mix6_x}}、yが{{list:mix6_y}}の{{val:len(mix6_x)}}組では、平均が{{val:mean(mix6_x)}}と{{val:mean(mix6_y)}}で、偏差の積は{{list:[(x - mean(mix6_x)) * (y - mean(mix6_y)) for x, y in zip(mix6_x, mix6_y)]}}である。{{val:sum(1 for x, y in zip(mix6_x, mix6_y) if (x - mean(mix6_x)) * (y - mean(mix6_y)) > 0)}}組が同じ向きにずれているのに、和は{{val:sum((x - mean(mix6_x)) * (y - mean(mix6_y)) for x, y in zip(mix6_x, mix6_y))}}で、共分散は負になる。

::: gist 離れた1日と符号 {TERM-data-cov HANDS-cross}
「共分散が正だから、暑い日ほど多めに仕入れる」と決める前に、散布図で、離れた1日だけが符号を決めていないかを見る。離れた日があれば、その日に何があったかを確かめる。
:::

::: toggle Excel・R・Pythonで確かめる
下の式とコードは、{{val:len(tmp5)}}日間の気温とアイスの、データの共分散（nで割る）を求める。どのソフトでも{{val:sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5)) / len(tmp5)}}になることを確かめよう。

ExcelのCOVARIANCE.P関数は、2つの並びを受け取り、nで割った共分散を返す（COVARIANCE.Sはn−1で割る）。Rのcov() はn−1で割るので、ここでは「偏差の積の平均」をそのまま式に書く。PythonのNumPyのcovは、分散と共分散を2行2列に並べて返し、右上の [0, 1] が2つの並びの共分散になる。初めの設定ではn−1で割るので、bias=Trueと書いてnで割る。

```excel
=COVARIANCE.P({{{list:tmp5|c}}},{{{list:ice5|c}}})
=> {{val:sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5)) / len(tmp5)}}
```

```r
t <- c({{list:tmp5}})
ice <- c({{list:ice5}})
mean((t - mean(t)) * (ice - mean(ice)))
=> {{val:sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5)) / len(tmp5)}}
```

```python
import numpy as np
t = [{{list:tmp5}}]
ice = [{{list:ice5}}]
print(round(np.cov(t, ice, bias=True)[0, 1], 2))
=> {{val:sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5)) / len(tmp5)}}
```
:::

::: caution 共分散を読むときに気をつけること
- **大きさから、関係の強さは読めない。** 共分散は単位で変わる。アイスを個数ではなく売上（1個{{val:ice_yen}}円）で数えると、偏差が{{val:ice_yen}}倍になり、共分散も{{val:sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5)) / len(tmp5)}}×{{val:ice_yen}}＝{{val:(sum((x - mean(tmp5)) * (y - mean(ice5)) for x, y in zip(tmp5, ice5)) / len(tmp5)) * ice_yen}}になる。同じ{{val:len(tmp5)}}日の同じ関係なのに、値は{{val:ice_yen}}倍である。同じ単位でも、値の散らばりが大きいデータほど大きくなりやすい。
- **符号が言うのは、偏差の積を差し引きした向きまでである。** 正でも、点が右上がりに並んでいるとは限らない。並び方は散布図で見る。0も「偏差の積の和が0」というだけで、関係がないとは限らない（{{sec:s-read}}）。
- **外れた1組が、値を大きく動かす。** 両方の偏差が大きい組ほど、積も大きいからである。先に散布図で外れた点を見る。
:::

xとyを入れ替えても、掛ける順が替わるだけなので、共分散は同じである。

::: check 問（共分散を求める） {#q1}
{{val:len(vis4)}}日の来店数（十人）と売上（万円）は、({{val:vis4[0]}}, {{val:sal4[0]}})({{val:vis4[1]}}, {{val:sal4[1]}})({{val:vis4[2]}}, {{val:sal4[2]}})({{val:vis4[3]}}, {{val:sal4[3]}}) だった。(1) データの共分散（nで割る）を求めよ。(2) 売上を千円で書き直すと、共分散はいくつになるか。(3) (2) で値が変わったことから、来店数と売上の関係が強くなったと言えるか。
:::

::: toggle 答えの例
(1) 平均は来店数が{{val:mean(vis4)}}十人、売上が{{val:mean(sal4)}}万円。偏差の積は順に{{list:[(x - mean(vis4)) * (y - mean(sal4)) for x, y in zip(vis4, sal4)]}}で、和は{{val:sum((x - mean(vis4)) * (y - mean(sal4)) for x, y in zip(vis4, sal4))}}。{{val:sum((x - mean(vis4)) * (y - mean(sal4)) for x, y in zip(vis4, sal4))}}÷{{val:len(vis4)}}＝{{val:sum((x - mean(vis4)) * (y - mean(sal4)) for x, y in zip(vis4, sal4)) / len(vis4)}}（十人×万円）。(2) 1万円は10千円なので、売上の値も偏差も10倍になり、共分散も{{val:sum((x - mean(vis4)) * (y - mean(sal4)) for x, y in zip(vis4, sal4)) / len(vis4)}}×10＝{{val:10 * (sum((x - mean(vis4)) * (y - mean(sal4)) for x, y in zip(vis4, sal4)) / len(vis4))}}になる。(3) 言えない。単位を替えただけで、{{val:len(vis4)}}日の記録も点の並び方も変わっていない。
:::

単位を替えると変わる数では、「気温とアイス」と「来店数と売上」のどちらがよくそろって動いているかを比べられない。
