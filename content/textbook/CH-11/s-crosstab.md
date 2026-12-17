昼に弁当・惣菜・パンのどれか1つを買った客に、年代を聞いて記録した。レジの記録では、品を番号で書く（1＝弁当、2＝惣菜、3＝パン）。初めの{{val:len(rec8_age)}}人は次のとおりだった。

| 客 | 年代 | 買った品の番号 |
| --- | --- | --- |
| 1 | {{val:rec8_age[0]}}代 | {{val:rec8_item[0]}} |
| 2 | {{val:rec8_age[1]}}代 | {{val:rec8_item[1]}} |
| 3 | {{val:rec8_age[2]}}代 | {{val:rec8_item[2]}} |
| 4 | {{val:rec8_age[3]}}代 | {{val:rec8_item[3]}} |
| 5 | {{val:rec8_age[4]}}代 | {{val:rec8_item[4]}} |
| 6 | {{val:rec8_age[5]}}代 | {{val:rec8_item[5]}} |
| 7 | {{val:rec8_age[6]}}代 | {{val:rec8_item[6]}} |
| 8 | {{val:rec8_age[7]}}代 | {{val:rec8_item[7]}} |

1行が1人の客（個体）で、年代と買った品は、どちらも分類を表す質的変数である（第5章5.3）。品の番号は名前の代わりで、足したり平均したりする数ではない（名義尺度。第5章5.2）。

1つの変数だけなら、分類ごとに数えて並べればよい。買った品だけを数えると、弁当{{val:rec8_item.count(1)}}人・惣菜{{val:rec8_item.count(2)}}人・パン{{val:rec8_item.count(3)}}人になる。質的変数の分類ごとの度数を並べたこの表を、度数表と呼ぶ（出題範囲表の「度数表」。第7章7.2の度数分布表は、量的変数を階級に分けて数えた表である）。

度数表では、年代と品の組み合わせが消える。弁当の{{val:rec8_item.count(1)}}人が若い客なのか、どの年代にもいるのかは、品の度数表からも年代の度数表からも分からない。2つの変数の関係を見たいときは、組ごとに数える。

::: def クロス集計表
2つの質的変数について、分類の組ごとに個体の数（度数）を数え、一方の分類を行、もう一方の分類を列に並べた表を**クロス集計表**という。行ごとの合計・列ごとの合計・総数を添える。出題範囲表の「2元クロス表」は、この表のことである。
:::

{{val:len(rec8_age)}}人を、年代（行）と買った品（列）の組ごとに数える。

{{fig:FIG-CH11-tally}}

20代は弁当{{val:sum(1 for x, y in zip(rec8_age, rec8_item) if x == 20 and y == 1)}}人・惣菜{{val:sum(1 for x, y in zip(rec8_age, rec8_item) if x == 20 and y == 2)}}人・パン{{val:sum(1 for x, y in zip(rec8_age, rec8_item) if x == 20 and y == 3)}}人、40代は弁当{{val:sum(1 for x, y in zip(rec8_age, rec8_item) if x == 40 and y == 1)}}人・惣菜{{val:sum(1 for x, y in zip(rec8_age, rec8_item) if x == 40 and y == 2)}}人・パン{{val:sum(1 for x, y in zip(rec8_age, rec8_item) if x == 40 and y == 3)}}人、60代は弁当{{val:sum(1 for x, y in zip(rec8_age, rec8_item) if x == 60 and y == 1)}}人・惣菜{{val:sum(1 for x, y in zip(rec8_age, rec8_item) if x == 60 and y == 2)}}人・パン{{val:sum(1 for x, y in zip(rec8_age, rec8_item) if x == 60 and y == 3)}}人である。行の合計は20代{{val:rec8_age.count(20)}}人・40代{{val:rec8_age.count(40)}}人・60代{{val:rec8_age.count(60)}}人、列の合計は弁当{{val:rec8_item.count(1)}}人・惣菜{{val:rec8_item.count(2)}}人・パン{{val:rec8_item.count(3)}}人で、総数は{{val:len(rec8_age)}}人になる。

**合計は2通りに足して確かめる。** 行の合計を全部足しても（{{val:rec8_age.count(20)}}＋{{val:rec8_age.count(40)}}＋{{val:rec8_age.count(60)}}）、列の合計を全部足しても（{{val:rec8_item.count(1)}}＋{{val:rec8_item.count(2)}}＋{{val:rec8_item.count(3)}}）、総数の{{val:len(rec8_age)}}人になる。1人がちょうど1つの組に入るからである。どちらかが合わなければ、数え漏れか二重に数えた人がいる。

**右の列と下の行は、それぞれの変数の度数表である。** 下の行（品ごとの合計）は、品だけを数えた度数表と同じである。クロス集計表は、2つの度数表を、組の数まで残したまま1枚にしたものと読める。

::: caution 表を作るときに気をつけること
- **1人を1つの組に入れる。** 2品を買った人を両方の列に数えると、列の合計を足した数が人数より多くなり、総数が人数を表さなくなる。この節の表は、1つだけを買った客を数えている。
- **どの客を数えたかを書く。** 何も買わなかった客や、ほかの品だけを買った客は入っていない。総数は「来た客全員」ではなく、「数えた客」の人数である（11.2）。
- **度数が0の組も表に残す。** 20代の惣菜の0は、「数えたが、いなかった」という結果である。空欄にすると、数え忘れと区別できない。
:::

::: check 問（組ごとに数える） {#q1}
{{val:len(rec8_age) + 1}}人目は60代でパンを買った。この客を足した表で、(1) 60代の行の合計、(2) パンの列の合計、(3) 総数を答えよ。(4) 足したあとも、行の合計の和と列の合計の和が等しいことを確かめよ。
:::

::: toggle 答え
(1) 60代は{{val:rec8_age.count(60) + 1}}人。(2) パンは{{val:rec8_item.count(3) + 1}}人。(3) 総数は{{val:len(rec8_age) + 1}}人。(4) 行の合計は{{val:rec8_age.count(20)}}＋{{val:rec8_age.count(40)}}＋{{val:rec8_age.count(60) + 1}}、列の合計は{{val:rec8_item.count(1)}}＋{{val:rec8_item.count(2)}}＋{{val:rec8_item.count(3) + 1}}で、どちらも{{val:len(rec8_age) + 1}}になる。1人を1つの組に足したので、行の側（60代）と列の側（パン）の両方に1人ずつ増える。
:::
