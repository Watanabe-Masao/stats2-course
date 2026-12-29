::: summary まとめ
1. 見込みたい方を目的変数（縦）、手がかりを説明変数（横）に置く。残差は、観測した値から予測値を引いた、縦のずれ（{{sec:s-line}}）。
2. 最小二乗法は、残差の2乗の和がいちばん小さい直線を選ぶ。傾きは「偏差の積の和÷xの偏差の2乗の和」で、直線は平均の点を通る。xの値が全部同じなら1本に決まらない。xの端の遠くの1点が、直線を大きく動かしうる（{{sec:s-ols}}）。
3. 傾きは「xが1大きいところで、yを平均していくつ大きいと見込むか」。「xを増やすとyが増える」とは言わない。単位で変わるので、関係の強さも表さない。yからxを見込むなら、引き直す（{{sec:s-coef}}）。
4. 切片のある最小二乗の直線では、yの変動が、直線の分と残差の分に分かれる。決定係数R² は、直線で表せた分の割合で、単回帰では相関係数の2乗と同じ（{{sec:s-r2}}）。
5. R² が高くても、曲がりが残ることがある。残差プロットで、曲がり・広がり・かたまりを見る。見えないことは、直線が正しい証拠ではない（{{sec:s-residplot}}）。
6. 当てはめに使ったxの範囲の外の予測は外挿で、データからは保証されない。使った範囲を添える（{{sec:s-extrap}}）。
7. xが1大きいごとに同じ倍率で変わる（増える・減る）データは、yの対数をとると直線に乗る。対数は正の数だけにある。傾きの読み方が変わり、対数をとる前と後のR² は比べない（{{sec:s-transform}}）。
:::

以下の問いで理解を確かめる。答えは書いてから開く。

::: check 問1（直線を引く） {#q1}
{{val:len(wk5)}}つの部屋の、駅から歩く時間x（分）と家賃y（万円）は、({{val:wk5[0]}}, {{val:rent5[0]}})({{val:wk5[1]}}, {{val:rent5[1]}})({{val:wk5[2]}}, {{val:rent5[2]}})({{val:wk5[3]}}, {{val:rent5[3]}})({{val:wk5[4]}}, {{val:rent5[4]}}) だった。(1) 回帰直線を求めよ。(2) 残差を求め、残差プロットを描け。(3) 決定係数を求めよ。(4) 歩いて7分の部屋の家賃を見込め。
:::

::: toggle 答え
(1) 平均は{{val:mean(wk5)}}分と{{val:mean(rent5)}}万円。偏差の積の和は{{val:sum((x - mean(wk5)) * (y - mean(rent5)) for x, y in zip(wk5, rent5))}}、xの偏差の2乗の和は{{val:sum((x - mean(wk5)) ** 2 for x in wk5)}}なので、b＝{{val:sum((x - mean(wk5)) * (y - mean(rent5)) for x, y in zip(wk5, rent5))}}÷{{val:sum((x - mean(wk5)) ** 2 for x in wk5)}}＝{{val:statistics.linear_regression(wk5, rent5).slope}}、a＝{{val:mean(rent5)}}＋{{val:-statistics.linear_regression(wk5, rent5).slope}}×{{val:mean(wk5)}}＝{{val:statistics.linear_regression(wk5, rent5).intercept}}。ŷ＝{{val:statistics.linear_regression(wk5, rent5).intercept}}−{{val:-statistics.linear_regression(wk5, rent5).slope}}x。

(2) 残差は{{list:[round(y - statistics.linear_regression(wk5, rent5).intercept - statistics.linear_regression(wk5, rent5).slope * x, 6) for x, y in zip(wk5, rent5)]}}（万円）。

{{fig:FIG-CH13-rv}}

この{{val:len(wk5)}}部屋では、真ん中が高く、両端が低い。ただし、家賃の下がり方は{{list:[a - b for a, b in zip(rent5, rent5[1:])]}}（万円）で、値下げの例（{{sec:s-residplot}}）のように毎回そろって変わってはいない。歩く時間ごとに1部屋ずつでもあるので、ほかの部屋でも曲がるかは、この{{val:len(wk5)}}部屋では決められない。(3) 残差の2乗の和は{{val:sum((x - mean(rent5)) ** 2 for x in rent5) - sum((x - mean(wk5)) * (y - mean(rent5)) for x, y in zip(wk5, rent5)) ** 2 / sum((x - mean(wk5)) ** 2 for x in wk5)}}、yの偏差の2乗の和は{{val:sum((x - mean(rent5)) ** 2 for x in rent5)}}。1−{{val:sum((x - mean(rent5)) ** 2 for x in rent5) - sum((x - mean(wk5)) * (y - mean(rent5)) for x, y in zip(wk5, rent5)) ** 2 / sum((x - mean(wk5)) ** 2 for x in wk5)}}÷{{val:sum((x - mean(rent5)) ** 2 for x in rent5)}}＝{{val:1 - (sum((x - mean(rent5)) ** 2 for x in rent5) - sum((x - mean(wk5)) * (y - mean(rent5)) for x, y in zip(wk5, rent5)) ** 2 / sum((x - mean(wk5)) ** 2 for x in wk5)) / sum((x - mean(rent5)) ** 2 for x in rent5)}}。(4) {{val:statistics.linear_regression(wk5, rent5).intercept}}−{{val:-statistics.linear_regression(wk5, rent5).slope}}×7＝{{val:statistics.linear_regression(wk5, rent5).intercept + statistics.linear_regression(wk5, rent5).slope * 7}}万円。
:::

::: check 問2（言えること・言えないこと） {#q2}
問1の結果について、次の文は言えるか。言えないものは、言える文に直せ。(1) 「駅から1分遠い部屋は、家賃を平均して{{val:-statistics.linear_regression(wk5, rent5).slope * 10000}}円安いと見込む」。(2) 「駅から20分の部屋は、家賃がマイナスになる」。(3) 「決定係数が{{val:1 - (sum((x - mean(rent5)) ** 2 for x in rent5) - sum((x - mean(wk5)) * (y - mean(rent5)) for x, y in zip(wk5, rent5)) ** 2 / sum((x - mean(wk5)) ** 2 for x in wk5)) / sum((x - mean(rent5)) ** 2 for x in rent5)}}なので、{{val:100 * (1 - (sum((x - mean(rent5)) ** 2 for x in rent5) - sum((x - mean(wk5)) * (y - mean(rent5)) for x, y in zip(wk5, rent5)) ** 2 / sum((x - mean(wk5)) ** 2 for x in wk5)) / sum((x - mean(rent5)) ** 2 for x in rent5))}}%の部屋の家賃を当てられる」。(4) 「家賃8万円の部屋が駅から何分かは、式を逆に解いて見込めばよい」。
:::

::: toggle 答えの例
(1) 言える。(2) 言えない。{{val:statistics.linear_regression(wk5, rent5).intercept}}−{{val:-statistics.linear_regression(wk5, rent5).slope}}×20＝{{val:statistics.linear_regression(wk5, rent5).intercept + statistics.linear_regression(wk5, rent5).slope * 20}}で式の値は負になるが、使ったデータは{{val:min(wk5)}}〜{{val:max(wk5)}}分なので外挿で、そこまで同じ直線が続く保証はない。式の値が、家賃としてありえない負の数になることも、この直線を20分までは延ばせない印である。「この直線からは、20分の部屋の家賃は見込めない」。(3) 言えない。「家賃の変動の{{val:100 * (1 - (sum((x - mean(rent5)) ** 2 for x in rent5) - sum((x - mean(wk5)) * (y - mean(rent5)) for x, y in zip(wk5, rent5)) ** 2 / sum((x - mean(wk5)) ** 2 for x in wk5)) / sum((x - mean(rent5)) ** 2 for x in rent5))}}%を、この{{val:len(wk5)}}つの部屋では、歩く時間の直線で表せた」。(4) 言えない。「歩く時間を目的変数に置いて、回帰直線を引き直して見込む」。
:::

::: check 問3（データを作る） {#q3}
次のデータの例を、それぞれ1つ作れ。作れないものは、理由を言え。(1) 傾きは大きいのに、決定係数は小さいデータ。(2) 傾きは小さいのに、決定係数は1のデータ。(3) 切片のある回帰直線の残差の和が、0にならないデータ。
:::

::: toggle 答えの例
(1) 例：(0, 0)(0, 400)(1, 200)(1, 600)。傾きは{{val:statistics.linear_regression([0, 0, 1, 1], [0, 400, 200, 600]).slope}}、決定係数は{{val:statistics.correlation([0, 0, 1, 1], [0, 400, 200, 600]) ** 2}}で、同じxの中でもyが大きく散らばっている。(2) 例：(1, 0.01)(2, 0.02)(3, 0.03)。傾きは{{val:statistics.linear_regression([1, 2, 3], [0.01, 0.02, 0.03]).slope}}で、全部の点が直線に乗る。(3) 作れない。切片のある直線を最小二乗法で引けば、どんなデータでも残差の和は0になる。
:::

::: check 問4（報告を直す） {#q4}
報告に「去年の30店のデータで、1日の営業時間（8〜14時間）から1日の売上（万円）を見込む回帰直線を引きました。傾きは3、決定係数は0.9です。営業時間を延ばすと売上がよく伸びるので、来年は全店を24時間営業にしましょう」とある。(1) おかしい所を2つ以上挙げよ。(2) 決める前に見たい図を2つ挙げよ。(3) 報告の文を書き直せ。
:::

::: toggle 答えの例
(1) 例：傾きは、営業時間の違う店どうしを比べた数で、同じ店の営業時間を延ばしたら売上が増えるとは言えない。人通りの多い駅前の店ほど、長く開けていて、売上も多いのかもしれない。例：24時間は、去年の8〜14時間の外で、外挿になる。例：決定係数の高さは、直線の形でよいことも、延ばす効き目も示さない。例：去年の関係が来年も続くかは、別の見立てである。(2) 例：散布図（外れた店、駅前と郊外のようなかたまり）。例：残差プロット（営業時間の長い所で、伸びが小さくなっていないか）。(3) 例：「去年の30店では、営業時間が1時間長い店は、1日の売上を平均して3万円多いと見込みました（営業時間8〜14時間、決定係数0.9）。ただし、人通りなどの違いが混ざっているかもしれず、延ばす効き目とは言えません。14時間より長い店の記録もありません。直線でよいかは、散布図と残差プロットでまだ確かめていません。まず何店かをくじで選び、14時間までの範囲で延ばして確かめませんか」。
:::

この章の直線は、手元のデータの並びを1本にまとめたものである。別のデータでも傾きが0でないと言えるか、見込みにどれだけの幅を付けるかは第32章で、説明変数が2つ以上のときは第33章で扱う。次の第14章では、横軸を時間にして、並びの順そのものに意味があるデータを見る。
