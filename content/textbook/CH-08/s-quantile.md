中央値は「下から半分の位置」の値だった。半分に限らず、下から決めた割合の位置にある値を考えると、分布の中の位置を表せる。

::: def 分位点
値を小さい順に並べたとき、下から割合p（0≦p≦1）の位置にある値を**p分位点**という。100pパーセンタイルともいう。中央値は0.5分位点（50パーセンタイル）である。
:::

よく使うのは、下から4分の1・半分・4分の3の位置で、これを**四分位数**（四分位点とも）という。下から順に第1四分位数Q₁、第2四分位数Q₂（＝中央値）、第3四分位数Q₃ と書く。ただし、この本では四分位数だけ別の決め方（下の定義）をとるので、Q₂ はいつも中央値と同じだが、Q₁・Q₃ は0.25・0.75分位点と一致しないことがある（節の最後の表）。四分位数だけを手で求めるなら、例題と表の1行目で足りる。表計算ソフトで求めるなら、表の2行目と「Excel・R・Pythonで確かめる」を読む。

有限個のデータでは、「ちょうど0.25の位置」に値があるとは限らないので、決め方がいくつかある。この本では次の決め方を使う。

::: def この本の四分位数の決め方
中央値で下半分と上半分に分け（個数が奇数なら、中央値そのものはどちらにも入れない）、下半分の中央値をQ₁、上半分の中央値をQ₃ とする。
:::

奇数個の例：{{sec:s-summary}}の店Aの7日{{list:sorted(shopA)}}では、中央値は4番目の{{val:median(shopA)}}。それを外した下半分{{list:sorted(shopA)[:len(shopA)//2]}}の中央値がQ₁＝{{val:median(sorted(shopA)[:len(shopA)//2])}}、上半分{{list:sorted(shopA)[len(shopA)//2 + 1:]}}の中央値がQ₃＝{{val:median(sorted(shopA)[len(shopA)//2 + 1:])}}である。

::: example 例題
客{{val:len(buy10)}}人の購入額{{data:buy10}}（千円）の四分位数を求めよ。

{{val:len(buy10)}}人は偶数なので、下半分は{{list:sorted(buy10)[:len(buy10)//2]}}、上半分は{{list:sorted(buy10)[len(buy10)//2:]}}。それぞれの中央値をとって、**Q₁＝{{val:median(sorted(buy10)[:len(buy10)//2])}}千円**、**Q₃＝{{val:median(sorted(buy10)[len(buy10)//2:])}}千円**。中央値（Q₂）は{{val:median(buy10)}}千円。

Q₁ とQ₃ は、真ん中あたりの広がりを表す境目である。ただし{{val:median(sorted(buy10)[:len(buy10)//2])}}〜{{val:median(sorted(buy10)[len(buy10)//2:])}}千円の範囲に入る客は{{val:len(buy10)}}人中{{val:sum(1 for x in buy10 if median(sorted(buy10)[:len(buy10)//2]) <= x <= median(sorted(buy10)[len(buy10)//2:]))}}人で、ちょうど半分ではない。同じ値が何人もいるときや、決め方の違いによって、この範囲に入る人数は全体のちょうど半分とは限らない。四分位数は「順番で見たおおよその位置」を言う数で、「ちょうど何割が入る」を約束する数ではない。

{{fig:FIG-CH08-quartile}}
:::

四分位数以外のp分位点は、次の決め方を使う。

::: def この本のp分位点の決め方
小さい順に並べたn個の値の、1＋p(n−1) 番目の値とする（p＝0で1番目の最小値、p＝1でn番目の最大値になるように、位置を等しい間隔で割り振った形）。位置が値と値の間に来たら、前後の2つの値を直線で結んで読む（補間。下の注意に例がある）。
:::

::: gist 「平均5分」より「9割以上が8分以内」 {TERM-quantile}
「待ち時間は平均5分」と案内しても、何割の人が何分以内に入れたかは伝わらない。「これまでの客の9割以上が、8分以内に入れた」なら伝わる。そう言うときは、8分以内だった人数を数えて、9割に届くかを確かめる。計算で求めた0.9分位点は位置を表す数で、間を埋めて求めると、その値以下の人が9割に届かないことがある。これから先の約束にするなら、新しい記録でも9割に届くかを見る。
:::

::: caution 決め方の違いは誤りではない
上のp分位点の決め方で購入額の0.75分位点を求めると、位置は1＋{{val:len(buy10) - 1}}×0.75＝{{val:1 + (len(buy10) - 1) * 0.75}}番目になる。位置が値と値の間に来たので、{{val:math.floor(1 + (len(buy10) - 1) * 0.75)}}番目の{{val:sorted(buy10)[math.floor(1 + (len(buy10) - 1) * 0.75) - 1]}}から{{val:math.floor(1 + (len(buy10) - 1) * 0.75) + 1}}番目の{{val:sorted(buy10)[math.floor(1 + (len(buy10) - 1) * 0.75)]}}までを、差の{{val:(1 + (len(buy10) - 1) * 0.75) % 1}}倍だけ進んだ値をとる（直線で結んで読む）。{{val:sorted(buy10)[math.floor(1 + (len(buy10) - 1) * 0.75) - 1]}}＋{{val:(1 + (len(buy10) - 1) * 0.75) % 1}}×({{val:sorted(buy10)[math.floor(1 + (len(buy10) - 1) * 0.75)]}}−{{val:sorted(buy10)[math.floor(1 + (len(buy10) - 1) * 0.75) - 1]}})＝**{{val:statistics.quantiles(buy10, n=4, method='inclusive')[2]}}**で、この本のQ₃＝{{val:median(sorted(buy10)[len(buy10)//2:])}}と違う。見ている位置が違うからで、この本のQ₃ は上半分の真ん中の{{val:len(buy10)//2 + (len(buy10)//2 + 1)//2}}番目、0.75分位点は{{val:1 + (len(buy10) - 1) * 0.75}}番目を見ている。どちらも「下から4分の3くらいの位置」を表すための約束で、片方が誤りなのではない。計算ソフトでは、選んだ決め方によって値が変わることがある。結果を示すときは、使った関数や決め方も添える。データが多ければ、決め方による違いはふつう小さくなる。
:::

::: toggle Excel・R・Pythonで確かめる
下の式とコードは、購入額{{val:len(buy10)}}件の0.75分位点と0.9分位点を、上のp分位点の決め方（1＋p(n−1) 番目の補間）で求める。どのソフトでも、順に{{val:statistics.quantiles(buy10, n=4, method='inclusive')[2]}}千円と{{val:statistics.quantiles(buy10, n=10, method='inclusive')[8]}}千円になることを確かめよう。この本で上半分の中央値として求めた第3四分位数は{{val:median(sorted(buy10)[len(buy10)//2:])}}千円だった。求め方が違うので値も違う。

Excel・Googleスプレッドシートでは、下も空いているセルを1つ選び、セルの中に入らずに貼る。2行が1つのセルに入ったときは、式を1行ずつ別のセルへ貼る。{ }の中は購入額の一覧である（QUARTILE.INC関数は「第3四分位数」の名前で、この0.75分位点を返す）。Rではコンソールに貼る。「75%」「90%」の下に出る数が答えである。PythonではNumPyを使い、位置を75・90のように百分率で渡す。NumPyが入っていない所では、Pythonに初めから付いているstatisticsのquantiles（method="inclusive"）でも同じ値になる。

```excel
=QUARTILE.INC({{{list:buy10|c}}},3)
=PERCENTILE.INC({{{list:buy10|c}}},0.9)
=> {{val:statistics.quantiles(buy10, n=4, method='inclusive')[2]}}
=> {{val:statistics.quantiles(buy10, n=10, method='inclusive')[8]}}
```

```r
buy <- c({{list:buy10}})
quantile(buy, 0.75)
quantile(buy, 0.9)
=> {{val:statistics.quantiles(buy10, n=4, method='inclusive')[2]}}
=> {{val:statistics.quantiles(buy10, n=10, method='inclusive')[8]}}
```

```python
import numpy as np
buy = [{{list:buy10}}]
# 表示を小数第2位までに丸める
print(round(np.percentile(buy, 75), 2))
print(round(np.percentile(buy, 90), 2))
=> {{val:statistics.quantiles(buy10, n=4, method='inclusive')[2]}}
=> {{val:statistics.quantiles(buy10, n=10, method='inclusive')[8]}}
```

レポートには「購入額の0.75分位点は{{val:statistics.quantiles(buy10, n=4, method='inclusive')[2]}}千円（ExcelのQUARTILE.INCで算出）」のように、値と方式を添える。
:::

分位点は「下からどのくらいの位置か」を言う数なので、目的がはっきりした言い方に向く。「配達の9割は○分以内に届いた」の○分は0.9分位点の考え方である。ただし、補間（上のp分位点の決め方）で求めた値は観測された値の間をとるので、その値以下の実績が9割以上あるとは限らない。

「実績の少なくとも9割が収まる」と言いたいなら、累積相対度数が初めて0.9以上になる観測値（その値以下に9割以上が入る、いちばん小さい観測値）をとる決め方を使う。並べた値なら、n×0.9番目（割り切れなければ、それより大きい最小の整数番目。15人なら13.5なので14番目）の値である。補間で求めた値を使うときは、その値以下の人数を数えて、9割に届くかを確かめる。度数分布表なら、この決め方でのp分位点は累積相対度数が初めてp以上になる階級の中にある（{{sec:CH-07#s-freq}}）。購入額の例では、補間の0.9分位点は1＋{{val:len(buy10) - 1}}×0.9＝{{val:1 + (len(buy10) - 1) * 0.9}}番目で{{val:statistics.quantiles(buy10, n=10, method="inclusive")[8]}}千円、この決め方では{{val:math.ceil(0.9 * len(buy10))}}番目で累積相対度数がちょうど0.9に届くので{{val:sorted(buy10)[math.ceil(0.9 * len(buy10)) - 1]}}千円になる。どちらの値以下にも{{val:sum(1 for x in buy10 if x <= sorted(buy10)[math.ceil(0.9 * len(buy10)) - 1])}}人が入るが、{{val:statistics.quantiles(buy10, n=10, method="inclusive")[8]}}千円はだれの購入額でもない。「9割の客は○千円以下だった」と観測された値で言えるのは後者である。pによっては、補間の値以下がpに届かない。0.95分位点なら、位置は1＋{{val:len(buy10) - 1}}×0.95＝{{val:1 + (len(buy10) - 1) * 0.95}}番目で{{val:statistics.quantiles(buy10, n=20, method="inclusive")[18]}}千円だが、その値以下は{{val:sum(1 for x in buy10 if x <= statistics.quantiles(buy10, n=20, method="inclusive")[18])}}人で、割合は{{val:sum(1 for x in buy10 if x <= statistics.quantiles(buy10, n=20, method="inclusive")[18]) / len(buy10)}}で、0.95に届かない。なお、これは手元の実績の言い方で、これから先も9割が収まることまでは約束しない。

この節には決め方が3つ出てきた。同じ「下から4分の3の位置」でも、決め方で値が違う。

| 決め方 | 使う所 | 購入額の例（4分の3の位置） |
| --- | --- | --- |
| 下半分・上半分の中央値 | 四分位数（高校と同じ） | Q₃＝{{val:median(sorted(buy10)[len(buy10)//2:])}} |
| 1＋p(n−1) 番目の補間 | 四分位数以外のp分位点（表計算ソフトのQUARTILE.INCが返す「四分位数」も、R・numpyもこれ） | 0.75分位点＝{{val:statistics.quantiles(buy10, n=4, method="inclusive")[2]}} |
| 累積相対度数が初めてp以上になる観測値 | 実績の「少なくともpが収まる」 | {{val:sorted(buy10)[math.ceil(0.75 * len(buy10)) - 1]}} |

3行目がこの例でQ₃ と同じ値になったのはたまたまで、決め方は別である。3行目の決め方でp＝0.5とすると、偶数個では真ん中2つの小さい方になり、中央値（真ん中2つの平均）とは違うことがある（{{sec:s-loss}}の範囲外（参考）の囲み）。この本では、Q₃ と0.75分位点は決め方が違うので、一致しないことがある。問いが「四分位数」なら1行目、「p分位点」なら2行目で求め、人に伝えるときは決め方を添える。

表計算ソフトのQUARTILE.EXC関数は、両端を含まないさらに別の決め方（p(n＋1) 番目の補間）を使う。購入額では0.75×{{val:len(buy10) + 1}}＝{{val:0.75 * (len(buy10) + 1)}}番目を補間するので{{val:statistics.quantiles(buy10, n=4)[2]}}千円になり、表のどの値とも違う。関数の名前だけでなく、INCかEXCかも添える。

なお、連続な確率分布のp分位点は、左側の面積（累積確率）がちょうどpになる値として決まる（第20章で扱う）。
