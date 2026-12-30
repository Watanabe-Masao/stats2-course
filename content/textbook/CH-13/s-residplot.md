値下げの幅x（十円）と、その日の販売数y（個）を{{val:len(cut_x)}}日記録した。

| 値下げ（十円） | 販売数（個） | 残差（個） |
| --- | --- | --- |
| {{val:cut_x[0]}} | {{val:cut_y[0]}} | {{val:[round(y - statistics.linear_regression(cut_x, cut_y).intercept - statistics.linear_regression(cut_x, cut_y).slope * x, 6) for x, y in zip(cut_x, cut_y)][0]}} |
| {{val:cut_x[1]}} | {{val:cut_y[1]}} | {{val:[round(y - statistics.linear_regression(cut_x, cut_y).intercept - statistics.linear_regression(cut_x, cut_y).slope * x, 6) for x, y in zip(cut_x, cut_y)][1]}} |
| {{val:cut_x[2]}} | {{val:cut_y[2]}} | {{val:[round(y - statistics.linear_regression(cut_x, cut_y).intercept - statistics.linear_regression(cut_x, cut_y).slope * x, 6) for x, y in zip(cut_x, cut_y)][2]}} |
| {{val:cut_x[3]}} | {{val:cut_y[3]}} | {{val:[round(y - statistics.linear_regression(cut_x, cut_y).intercept - statistics.linear_regression(cut_x, cut_y).slope * x, 6) for x, y in zip(cut_x, cut_y)][3]}} |
| {{val:cut_x[4]}} | {{val:cut_y[4]}} | {{val:[round(y - statistics.linear_regression(cut_x, cut_y).intercept - statistics.linear_regression(cut_x, cut_y).slope * x, 6) for x, y in zip(cut_x, cut_y)][4]}} |

回帰直線は ŷ＝{{val:statistics.linear_regression(cut_x, cut_y).intercept}}＋{{val:statistics.linear_regression(cut_x, cut_y).slope}}xで、決定係数は約{{val:statistics.correlation(cut_x, cut_y) ** 2|.2f}}と高い。ところが、残差の列を上から読むと、負・正・正・正・負と並んでいる。両端では見込みより少なく、真ん中では見込みより多い。

**残差を図にする。** 横軸にx、縦軸に残差をとって点を打つ。これを**残差プロット**という。横軸を予測値にした図もあるが、傾きが負なら左右が逆になり、傾きが0なら点が縦1列に並ぶ。この章ではxにする。元の散布図では直線の傾きに隠れて見えにくい形が、残差だけにすると見えやすくなる。

{{fig:FIG-CH13-resid}}

左の気温とアイスでは、山や谷の曲がりは、はっきり見えない。右の値下げでは、この{{val:len(cut_x)}}日の記録に、山の形が残っている。値下げの幅が大きくなるにつれて、販売数の増え方が{{val:cut_y[1] - cut_y[0]}}, {{val:cut_y[2] - cut_y[1]}}, {{val:cut_y[3] - cut_y[2]}}, {{val:cut_y[4] - cut_y[3]}}個と毎回小さくなっているのに、直線は同じ増え方で見込んでいるからである。ただし、どの値下げ幅も1日ずつなので、同じ値下げ幅の日を何日も集めたときの平均も曲がるかは、この{{val:len(cut_x)}}日では決められない。

**決定係数が高くても、直線でよいとは限らない。** 決定係数が見るのは、残差の2乗の和が、yの変動に対してどれだけかだけである。残差がどう並んでいるかは、残差プロットで見る。

::: read 残差プロットで見るもの
| 見える形 | 読み方 | 次にすること |
| --- | --- | --- |
| 山や谷の曲がり | 直線では表せない曲がりが残っている | 使う範囲を狭めるか、曲がり方に合う変換をする（{{sec:s-transform}}） |
| 右へ行くほど広がる（または狭まる） | xの場所で、見込みの外れの大きさが違う | 外れの大きさを、xの場所ごとに分けて伝える |
| 2つ以上のかたまり | 性質の違う群が混ざっているかもしれない。xの記録に間があるだけのこともある | 群があるかを確かめ、あれば分けて見る（{{sec:CH-12#s-layer}}） |
| 1つだけ離れた点 | 記録の誤りか、事情のある個体かもしれない | 記録と事情を確かめる。理由なく除かない |
:::

広がりが変わる例を1つ見る。1日の来店数x（百人）と、レジの待ち人数yの{{val:len(fan_x)}}つの記録で、回帰直線は ŷ＝{{val:statistics.linear_regression(fan_x, fan_y).intercept}}＋{{val:statistics.linear_regression(fan_x, fan_y).slope}}xになる。残差は、来店数が{{val:fan_x[0]}}のところでは±{{val:[round(y - statistics.linear_regression(fan_x, fan_y).intercept - statistics.linear_regression(fan_x, fan_y).slope * x, 6) for x, y in zip(fan_x, fan_y)][0]}}、{{val:fan_x[-1]}}のところでは±{{val:[round(y - statistics.linear_regression(fan_x, fan_y).intercept - statistics.linear_regression(fan_x, fan_y).slope * x, 6) for x, y in zip(fan_x, fan_y)][-2]}}である。

{{fig:FIG-CH13-fan}}

直線は引けるし、平均しての見込みにも使える。ただし「外れは±{{val:[round(y - statistics.linear_regression(fan_x, fan_y).intercept - statistics.linear_regression(fan_x, fan_y).slope * x, 6) for x, y in zip(fan_x, fan_y)][0]}}人くらい」と1つの数で言うと、混む日の外れを小さく見積もってしまう。

時間の順に取ったデータは、残差を時間の順にも並べる。xに対しては形が見えなくても、日付の順に並べると波が残っていることがある（時間の順に並べたときの見方は、第14章で扱う）。

::: gist 直線を使い続ける前に {TERM-resid}
気温の低い日と高い日ではいつも余り、中ほどの日ではいつも足りないなら、直線の引き方ではなく、直線で見込むこと自体が合っていないのかもしれない。残差を気温の順に並べて描き、曲がりが見えたら、気温の範囲を分けて見込むか、別の式を考える。
:::

::: caution 残差プロットを読むときに気をつけること
- **右上がり・右下がりは探さない。** 切片のある直線を最小二乗法で引けば、残差とxの相関係数は必ず0になる（残差が全部0なら求められない）。見るのは、曲がり・広がり・かたまりである。観測したyを横軸にすると、直線でよいときでも、R² が1でない限り残差とyの相関係数は正になるので、横軸には使わない。{{sec:s-r2}}の来店数と売上の{{val:len(vis4)}}日では、残差とxの相関係数は0なのに、残差とyでは{{val:statistics.correlation(sal4, [round(y - statistics.linear_regression(vis4, sal4).intercept - statistics.linear_regression(vis4, sal4).slope * x, 6) for x, y in zip(vis4, sal4)])}}になる。
- **点が少ないと、形に見えてしまう。** xが等しい間隔で3つだけのときは、残差の符号の並びは「正・負・正」か「負・正・負」か「全部0」しかない。3点の山は、曲がっている証拠にならない。
- **形が見えないことは、直線が正しい証拠ではない。** 「この範囲・この数の点では、曲がりは見えない」までを言う。気温とアイスも、{{val:len(tmp5)}}日では、曲がりがないとまでは言えない。
:::

::: check 問（残差から読む） {#q1}
次の (1)〜(3) の人に、何と答えるか。(1) 「決定係数が0.95なので、直線でよいですね」。(2) 「残差プロットが右上がりでも右下がりでもないので、直線でよいですね」。(3) 「残差がいちばん大きい日は、間違ったデータなので消しました」。
:::

::: toggle 答えの例
(1) まだ言えない。値下げの例のように、決定係数が高くても曲がりが残ることがある。残差プロットを見る。(2) 右上がりや右下がりにならないのは、最小二乗法で引けば必ずそうなるからで、直線でよい理由にはならない。曲がり・広がり・かたまりを見る。(3) 残差が大きいだけでは、間違いとは言えない。記録と、その日の事情を確かめる。本当にあった値なら残し、その日を入れた結果と入れない結果を並べて示す。
:::

形を確かめた直線でも、どこまでも使ってよいわけではない。
