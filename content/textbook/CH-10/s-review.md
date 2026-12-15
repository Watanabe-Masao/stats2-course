::: summary まとめ
1. z得点は、値から平均を引き、データの標準偏差で割った値。平均から「標準偏差いくつ分」離れているかを表し、単位や平均の大きさが違うデータの値を、それぞれのデータの中の位置として比べられる（10.1）。この本はnで割るデータの標準偏差で割る。n−1で割るsで割ると値が少し0に近くなるので、どちらで割ったかを添える。
2. z得点は平均0・データの標準偏差1になり、正の数を掛けて数を足す替え方では変わらない。分布の形・並び順は変わらず、元の値の大きさは消える。偏差値は50＋10z（10.2）。
3. 外れた値は平均と標準偏差を引っ張るので、zの目安は外れた値に弱い。n個のデータでは、zはデータの標準偏差で割れば√(n−1)、sで割れば(n−1)÷√nを超えない。外れ値はどの決め方で決めたかを添え、消す前に理由を確かめる（10.3）。
4. 歪度はzの3乗の平均。右に裾が長いと多くは正、左なら多くは負、左右対称なら0。0でも左右対称とは限らない（10.4）。
5. 尖度はzの4乗の平均で、遠い値（裾）がどれだけ出るかを表す。この本は3を引かない決め方で、いつも1以上。ソフトの多くは3を引いた超過尖度を出し、補正をしている道具もある（10.5）。
6. 一様な頻度からのずれのカイ二乗値は、分類ごとの度数と、どの分類も同じ数ずつのときの度数Eとの差を2乗してEで割り、足した値。総数が違うと比べられない。ずれがたまたまかどうかの判断（検定）は単元U27で扱う（10.6）。
:::

以下の問いで理解を確かめる。答えは書いてから開く。

::: check 問1（知識） {#q1}
z得点・歪度・尖度・一様な頻度からのずれのカイ二乗値は、それぞれデータの何を1つの数にしたものか。1文ずつで答えよ。
:::

::: toggle 答えの例
z得点は、1つの値がデータの中のどのあたりにあるか（平均から標準偏差いくつ分か）。歪度は、平均から遠い値が左右のどちらに多いか。尖度は、平均から遠い値がどれだけ出るか（裾の重さ）。カイ二乗値は、分類ごとの度数が、どの分類も同じ数ずつのときからどれだけずれているか。
:::

::: check 問2（計算） {#q2}
5つの値{{list:q5}}で、{{val:max(q5)}}のz得点（データの標準偏差で割る）と、偏差値を、小数第1位まで求めよ。
:::

::: toggle 答え
平均は{{val:mean(q5)}}、偏差平方和は{{val:sum((x - mean(q5)) ** 2 for x in q5)}}、データの標準偏差は √({{val:sum((x - mean(q5)) ** 2 for x in q5)}}÷{{val:len(q5)}})≒{{val:statistics.pstdev(q5)|.2f}}。z＝({{val:max(q5)}}−{{val:mean(q5)}})÷{{val:statistics.pstdev(q5)|.2f}}≒**{{val:(max(q5) - mean(q5)) / statistics.pstdev(q5)|.1f}}**、偏差値は50＋10z≒**{{val:50 + 10 * (max(q5) - mean(q5)) / statistics.pstdev(q5)|.1f}}**（zは丸める前の値で計算する）。
:::

::: check 問3（計算・判断） {#q3}
ある病棟の{{val:len(q9)}}人の在院日数（日）は{{list:q9}}だった（第9章の問9と同じデータ）。(1) {{val:max(q9)}}日の人のz得点を、データの標準偏差で割ったものと、不偏分散の平方根sで割ったもので、小数第2位まで求めよ。(2) 「|z|が3を超えたら外れ値」とすると、この人は外れ値になるか。柵（Q₃＋1.5×四分位範囲）ではどうか。
:::

::: toggle 答え
(1) 平均は{{val:mean(q9)}}日。データの標準偏差は約{{val:statistics.pstdev(q9)|.2f}}日でz≒**{{val:(max(q9) - mean(q9)) / statistics.pstdev(q9)|.2f}}**、sは約{{val:statistics.stdev(q9)|.2f}}日でz≒**{{val:(max(q9) - mean(q9)) / statistics.stdev(q9)|.2f}}**。(2) どちらも3を超えないので、**外れ値にならない**。{{val:len(q9)}}人のデータでは、zはデータの標準偏差で割れば√{{val:len(q9) - 1}}＝{{val:(len(q9) - 1) ** 0.5}}、sで割れば約{{val:(len(q9) - 1) / len(q9) ** 0.5|.2f}}を超えないので、この目安はどの値にも当たらない（10.3）。柵では、Q₃＝{{val:median(sorted(q9)[len(q9)//2:])}}、四分位範囲{{val:median(sorted(q9)[len(q9)//2:]) - median(sorted(q9)[:len(q9)//2])}}で上の柵は{{val:median(sorted(q9)[len(q9)//2:]) + 1.5 * (median(sorted(q9)[len(q9)//2:]) - median(sorted(q9)[:len(q9)//2]))}}なので、**外れ値になる**。
:::

::: check 問4（反例） {#q4}
「歪度が0なら、分布は左右対称である」は正しいか。反例を1つ挙げよ。
:::

::: toggle 答えの例
正しくない。たとえば{{val:len(ret6)}}つの値{{list:ret6}}は、平均{{val:mean(ret6)}}、偏差{{list:[x - mean(ret6) for x in ret6]}}で、偏差の3乗の和が{{val:sum((x - mean(ret6)) ** 3 for x in ret6)}}になり、歪度は0。けれども平均の左には{{val:mean(ret6) - min(ret6)}}離れた値が2つ、右には{{val:max(ret6) - mean(ret6)}}離れた値が1つで、左右対称ではない（10.4）。
:::

{{fig:FIG-CH10-shapes}}

::: check 問5（比較：2つの図を並べる） {#q5}
上の図の2つのデータ、P{{list:twin}}とQ{{list:shape5}}は、平均もデータの標準偏差も同じである。(1) それぞれの歪度と尖度を求めよ。(2) 歪度・尖度で言える違いと、図を並べて初めて見える違いを、1つずつ挙げよ。
:::

::: toggle 答えの例
(1) どちらも平均{{val:mean(twin)}}、データの標準偏差{{val:statistics.pstdev(twin)}}。Pのz得点は全部±1なので、歪度**{{val:round(sum(((x - mean(twin)) / statistics.pstdev(twin)) ** 3 for x in twin) / len(twin), 10)}}**、尖度**{{val:sum(((x - mean(twin)) / statistics.pstdev(twin)) ** 4 for x in twin) / len(twin)}}**。Qのz得点は{{list:sorted(set((x - mean(shape5)) / statistics.pstdev(shape5) for x in shape5))}}（−{{val:-(min(shape5) - mean(shape5)) / statistics.pstdev(shape5)}}が{{val:shape5.count(min(shape5))}}つ）で、歪度**{{val:sum(((x - mean(shape5)) / statistics.pstdev(shape5)) ** 3 for x in shape5) / len(shape5)}}**、尖度**{{val:sum(((x - mean(shape5)) / statistics.pstdev(shape5)) ** 4 for x in shape5) / len(shape5)}}**。(2) 歪度・尖度で言える違い：Qは右に1つ遠い値があり（歪度が正）、遠い値の重みが大きい（尖度が大きい）。Pは左右対称で、尖度が最小の1なので、全部の値が平均からちょうど同じだけ離れている。図で初めて見える違いの例：Pは値が2か所に固まった2つの山で、平均{{val:mean(twin)}}の近くには1つも値がない。Qは{{val:shape5.count(min(shape5))}}つの値が同じ{{val:min(shape5)}}に重なっている。平均と標準偏差が同じでも、形はまったく違う。
:::

::: check 問6（応用） {#q6}
10.6の店Eと同じ質問を、店Gでは{{val:sum(cat4g)}}人に聞き、青果{{val:cat4g[0]}}人・精肉{{val:cat4g[1]}}人・鮮魚{{val:cat4g[2]}}人・惣菜{{val:cat4g[3]}}人だった。店Gのカイ二乗値を求めよ。店Gの方が店Eより、売場の使われ方がかたよっていると言えるか。
:::

::: toggle 答え
E＝{{val:sum(cat4g)}}÷{{val:len(cat4g)}}＝{{val:sum(cat4g) // len(cat4g)}}。差は{{list:[x - sum(cat4g) // len(cat4g) for x in cat4g]}}で、2乗して足すと{{val:sum((x - sum(cat4g) // len(cat4g)) ** 2 for x in cat4g)}}、{{val:sum(cat4g) // len(cat4g)}}で割って**{{val:sum((x - sum(cat4g) / len(cat4g)) ** 2 / (sum(cat4g) / len(cat4g)) for x in cat4g)}}**。店Eの{{val:sum((x - sum(cat4a) / len(cat4a)) ** 2 / (sum(cat4a) / len(cat4a)) for x in cat4a)}}の2倍だが、**かたよっているとは言えない**。どの売場も店Eのちょうど2倍の人数で、割合は同じである。人数が2倍なので、カイ二乗値も2倍になっただけである（10.6）。
:::
