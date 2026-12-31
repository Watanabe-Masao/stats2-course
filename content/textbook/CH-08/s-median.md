平均は値の大きさを全部使う。これに対して、値を小さい順に並べ、その順番だけで真ん中を決めるのが中央値である。

::: def 中央値
値を小さい順に並べたとき、ちょうど真ん中にくる値を**中央値**（メディアン）という。個数nが奇数なら (n＋1)/2番目の値、偶数ならn/2番目と (n/2＋1) 番目の2つの値の平均を中央値とする。
:::

偶数個のときに「真ん中2つの平均」とするのは、この本を含む多くの教科書の決め方で、2つの値を足して割れる数のデータのための約束である。満足度のように順序だけがあるデータで真ん中の2つが違う回答なら、平均はとれないので、中央値は「その2つの間」としか言えない。1〜5の番号を振っても、番号の差に同じ意味があるとは限らないので、順序だけのデータとして扱う。痛みの0〜10のスコアのような評定も同じで、平均や「4.5」のような間の値を使うなら、番号の差に同じ意味があると仮定していることを書き添える。真ん中2つの間のどの値をとっても「下と上に半分ずつ」という性質は同じなので（くわしくは{{sec:s-loss}}）、その中から1つに決める約束と考えるとよい。

::: example 例題1（奇数個）
5つの値{{data:five}}の平均と中央値を求めよ。

並べると{{data:five}}。5個なので、3番目の**{{val:median(five)}}**が中央値。平均は{{val:sum(five)}}÷{{val:len(five)}}＝**{{val:mean(five)|.1f}}**。
:::

{{hands:HANDS-top}}

ここで、いちばん大きい{{val:max(five)}}を{{data:five_top}}に替えてみる。平均は（残りの{{list:sorted(five)[:-1]}}の和{{val:sum(five) - max(five)}}と{{data:five_top}}を足して）({{val:sum(five) - max(five)}}＋{{data:five_top}})÷{{val:len(five)}}＝{{val:mean(sorted(five)[:-1] + [five_top])}}に跳ね上がる。中央値は、並べた順番が変わらないので**{{val:median(sorted(five)[:-1] + [five_top])}}のまま**である。

| いちばん大きい値 | 平均 | 中央値 |
| --- | --- | --- |
| {{val:max(five)}} | {{val:mean(five)|.1f}} | {{val:median(five)}} |
| {{data:five_top}} | {{val:mean(sorted(five)[:-1] + [five_top])}} | {{val:median(sorted(five)[:-1] + [five_top])}} |

中央値が見ているのは「真ん中に何が来るか」だけで、端の値がどれだけ大きいかは見ていない。このように、極端な値の大きさに引っ張られにくい性質を**頑健**（ロバスト）という。

::: example 例題2（偶数個）
客{{val:len(buy10)}}人の購入額（千円）{{data:buy10}}の中央値を求めよ。

{{val:len(buy10)}}人は偶数なので、{{val:len(buy10)//2}}番目の{{val:sorted(buy10)[len(buy10)//2 - 1]}}と{{val:len(buy10)//2 + 1}}番目の{{val:sorted(buy10)[len(buy10)//2]}}の平均で、中央値は**{{val:median(buy10)}}千円**。平均の{{val:mean(buy10)}}千円より小さい。{{val:max(buy10)}}千円の1人が平均だけを右へ引っ張っているからで、平均より少ない客は{{val:len(buy10)}}人中{{val:sum(1 for x in buy10 if x < mean(buy10))}}人いる。
:::

{{fig:FIG-U06-concept}}

::: toggle Excel・R・Pythonで確かめる
下の式とコードは、例題2の購入額{{val:len(buy10)}}件の中央値を求める。並べ替えなくてよい。どのソフトでも{{val:median(buy10)}}千円になることを確かめよう。貼り方は{{sec:s-mean}}と同じで、ExcelのMEDIAN関数は中央値を返す。

```excel
=MEDIAN({{{list:buy10|c}}})
=> {{val:median(buy10)}}
```

```r
buy <- c({{list:buy10}})
median(buy)
=> {{val:median(buy10)}}
```

```python
import numpy as np
buy = [{{list:buy10}}]
print(np.median(buy))
=> {{val:median(buy10)}}
```
:::

::: caution 中央値も動くことがある
中央値が動かないのは、動かした値が並びの真ん中の2つ（{{val:len(buy10)//2}}番目・{{val:len(buy10)//2 + 1}}番目）に入れ替わらないあいだである。購入額の例で、いちばん大きい{{val:max(buy10)}}千円を下げていっても、{{val:sorted(buy10)[len(buy10)//2]}}千円以上なら中央値は{{val:median(buy10)}}千円のまま。{{val:sorted(buy10)[len(buy10)//2]}}千円より下げると真ん中の値が入れ替わり始め、中央値は少しずつ下がって、{{val:sorted(buy10)[len(buy10)//2 - 1]}}千円まで下げると{{val:median(sorted(buy10)[:-1] + [sorted(buy10)[len(buy10)//2 - 1]])}}千円になる。値が1つ増えたり減ったりして真ん中の位置がずれるときも、中央値は大きく変わりうる。「中央値は動かない」ではなく「端の値の大きさには引っ張られにくい」と覚える。
:::

::: gist 平均と中央値を並べてみる {TERM-median HANDS-top}
「うちの客は、ふつういくら買うか」を言うときは、平均と中央値を両方出してみる。2つが大きく離れていたら、少数の大きな買い物が平均を動かしていないかを探す。平均だけを見て「ふつうの客」の額を決めると、多くの客には高すぎる品ぞろえになることがある。
:::

**平均と中央値の違いは、大きさで見るか、順番で見るかの違いである。** なぜこの違いが生まれるのかは{{sec:s-loss}}で、どちらを選ぶかは{{sec:s-choose}}で考える。
