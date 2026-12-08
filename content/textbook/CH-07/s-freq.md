ある店の20日の売上（万円）は、小さい順に {{list:sorted(sales20)}} だった。どのあたりの日が多いかを見るには、値を区間に分けて数えればよい。

::: def 度数分布表
量的なデータを、重ならずにすべての値を含む区間に分け、各区間に入る値の個数を区間の順に並べた表を**度数分布表**という。区間を**階級**、区間の幅を**階級の幅**、各階級に入る値の個数を**度数**という。
:::

10万円から幅10万円で区切ると、次の表になる。階級は「10〜20」を 10以上20未満と読む（境目の値は上の階級に入れる）。

| 階級（万円） | 度数（日） | 相対度数 |
| --- | --- | --- |
| 10〜20 | {{val:sum(1 for x in sales20 if 10 <= x < 20)}} | {{val:sum(1 for x in sales20 if 10 <= x < 20) / len(sales20)|.2f}} |
| 20〜30 | {{val:sum(1 for x in sales20 if 20 <= x < 30)}} | {{val:sum(1 for x in sales20 if 20 <= x < 30) / len(sales20)|.2f}} |
| 30〜40 | {{val:sum(1 for x in sales20 if 30 <= x < 40)}} | {{val:sum(1 for x in sales20 if 30 <= x < 40) / len(sales20)|.2f}} |
| 40〜50 | {{val:sum(1 for x in sales20 if 40 <= x < 50)}} | {{val:sum(1 for x in sales20 if 40 <= x < 50) / len(sales20)|.2f}} |
| 50〜60 | {{val:sum(1 for x in sales20 if 50 <= x < 60)}} | {{val:sum(1 for x in sales20 if 50 <= x < 60) / len(sales20)|.2f}} |
| 合計 | {{val:len(sales20)}} | 1.00 |

**相対度数**は、度数を全体の個数で割った割合である（20〜30 なら {{val:sum(1 for x in sales20 if 20 <= x < 30)}}÷{{val:len(sales20)}}）。全部の相対度数を足すと 1 になる。日数の違うデータどうし（20日と30日）を比べるときは、度数ではなく相対度数で比べる。20日のうちの9日と、30日のうちの9日では、同じ9日でも占める割合が違うからである。

**ある値より小さい日はどれだけあるか**を知りたいときは、度数を上から足していく。足した度数を**累積度数**、足した相対度数を**累積相対度数**という。

| ○万円未満 | 累積度数（日） | 累積相対度数 |
| --- | --- | --- |
| 20 | {{val:sum(1 for x in sales20 if x < 20)}} | {{val:sum(1 for x in sales20 if x < 20) / len(sales20)|.2f}} |
| 30 | {{val:sum(1 for x in sales20 if x < 30)}} | {{val:sum(1 for x in sales20 if x < 30) / len(sales20)|.2f}} |
| 40 | {{val:sum(1 for x in sales20 if x < 40)}} | {{val:sum(1 for x in sales20 if x < 40) / len(sales20)|.2f}} |
| 50 | {{val:sum(1 for x in sales20 if x < 50)}} | {{val:sum(1 for x in sales20 if x < 50) / len(sales20)|.2f}} |
| 60 | {{val:sum(1 for x in sales20 if x < 60)}} | {{val:sum(1 for x in sales20 if x < 60) / len(sales20)|.2f}} |

各階級の上の端に累積相対度数を打って結ぶと、**累積度数グラフ**（ここでは累積相対度数のグラフ）になる。線は右へ行っても下がることはなく、最後は 1 に着く。線が急に上がる所は、値が多く集まっている所である。

{{fig:FIG-CH07-cum}}

「30万円未満の日は全体の何割か」は、30万円の所の高さを読めばよい（{{val:sum(1 for x in sales20 if x < 30) / len(sales20)|.2f}}）。反対に、累積相対度数が 0.5 をまたぐ階級（ここでは 20〜30）に、並べた真ん中の値（中央値）がある。どの値ちょうどかまでは、この表からは決まらない（分位点は第8章 8.5）。

**まとめると何が消えるか。** 度数分布表は「どの階級に何日」だけを残し、1つ1つの値を手放す。20〜30 の {{val:sum(1 for x in sales20 if 20 <= x < 30)}}日が 21万円ばかりなのか 29万円ばかりなのかは、表からは分からない。どの日の値だったか（日付の順）も消える。その代わりに、値の集まり方が一目で読める。

表から平均（値を全部足して個数で割った値。第8章 8.2）を出すときは、各階級の値を真ん中の値（**階級値**。10〜20 なら 15）で代表させ、階級値×度数を足して全体の個数で割る。

（15×{{val:sum(1 for x in sales20 if 10 <= x < 20)}}＋25×{{val:sum(1 for x in sales20 if 20 <= x < 30)}}＋35×{{val:sum(1 for x in sales20 if 30 <= x < 40)}}＋45×{{val:sum(1 for x in sales20 if 40 <= x < 50)}}＋55×{{val:sum(1 for x in sales20 if 50 <= x < 60)}}）÷{{val:len(sales20)}}
＝{{val:sum((a + 5) * sum(1 for x in sales20 if a <= x < a + 10) for a in range(10, 60, 10))}}÷{{val:len(sales20)}}＝**{{val:sum((a + 5) * sum(1 for x in sales20 if a <= x < a + 10) for a in range(10, 60, 10)) / len(sales20)|.1f}}**（万円）

元の20個の値の平均は {{val:mean(sales20)|.1f}}万円で、一致しない。同じ階級の中の値を全部その真ん中の値とみなしたので、階級の中で値がかたよっていれば、その分だけずれる。表から求めた平均は近似である（これは第5章 5.5 の「年代で記録した年齢」と同じ）。元の値が手に入るなら、元の値で計算する。

::: caution 度数分布表を作るときに気をつけること
- **境目の値をどちらに入れるかを書く。** {{val:min(x for x in sales20 if x % 10 == 0 and 10 < x < 60)}}万円の日を、「以上・未満」で数えると {{val:min(x for x in sales20 if x % 10 == 0 and 10 < x < 60)}}〜{{val:min(x for x in sales20 if x % 10 == 0 and 10 < x < 60) + 10}} に入り、「より大きく・以下」で数えると {{val:min(x for x in sales20 if x % 10 == 0 and 10 < x < 60) - 10}}〜{{val:min(x for x in sales20 if x % 10 == 0 and 10 < x < 60)}} に入る。決め方を書かないと、同じデータから {{val:min(x for x in sales20 if x % 10 == 0 and 10 < x < 60) - 10}}〜{{val:min(x for x in sales20 if x % 10 == 0 and 10 < x < 60)}} が {{val:sum(1 for x in sales20 if min(x for x in sales20 if x % 10 == 0 and 10 < x < 60) - 10 <= x < min(x for x in sales20 if x % 10 == 0 and 10 < x < 60))}}日の表と {{val:sum(1 for x in sales20 if min(x for x in sales20 if x % 10 == 0 and 10 < x < 60) - 10 < x <= min(x for x in sales20 if x % 10 == 0 and 10 < x < 60))}}日の表ができる。
- **階級は重ならず、すき間なく、全部の値を含むようにする。** 「10〜20」と「20〜30」で 20 を両方に数えると、合計が個数を超える。
- **値が分類（部門・来店手段）のときは、この形の表ではない。** 分類ごとに数えた表は 7.7 で扱う。
:::
