回帰直線 ŷ＝{{val:statistics.linear_regression(tmp5, ice5).intercept}}＋{{val:statistics.linear_regression(tmp5, ice5).slope}}xの傾き{{val:statistics.linear_regression(tmp5, ice5).slope}}は、気温が1℃高いところでは、アイスを{{val:statistics.linear_regression(tmp5, ice5).slope}}個多く見込む、という数である。23℃なら{{val:statistics.linear_regression(tmp5, ice5).intercept + statistics.linear_regression(tmp5, ice5).slope * 23}}個、24℃なら{{val:statistics.linear_regression(tmp5, ice5).intercept + statistics.linear_regression(tmp5, ice5).slope * 24}}個で、差は{{val:statistics.linear_regression(tmp5, ice5).slope}}個になる。

::: def 回帰係数
最小二乗法で求めた回帰直線で、説明変数xに掛かる係数（傾きb）を**回帰係数**という。手元のデータで、xが1大きいところでは、yを平均してb大きいと見込むことを表す。単位は「yの単位÷xの単位」になる。
:::

気温とアイスなら、傾きの単位は「個/℃」である。

**個々の日が必ず{{val:statistics.linear_regression(tmp5, ice5).slope}}個ずつ増えるわけではない。** 月曜から火曜は気温が{{val:tmp5[1] - tmp5[0]}}℃高く、アイスは{{val:ice5[1] - ice5[0]}}個増えた。火曜から水曜も{{val:tmp5[2] - tmp5[1]}}℃高いが、増えたのは{{val:ice5[2] - ice5[1]}}個だけである。傾きが言うのは平均しての見込みで、個々の日は残差の分だけずれる。

**切片は、直線の位置を決める数である。** 式の上では、切片{{val:statistics.linear_regression(tmp5, ice5).intercept}}はx＝0のときの予測値になる。しかし、記録した気温は{{val:min(tmp5)}}〜{{val:max(tmp5)}}℃で、0℃の日は1日もない。「0℃の日には{{val:statistics.linear_regression(tmp5, ice5).intercept}}個売れる」と読むのは、データのないところまで直線を延ばした読み方になる（{{sec:s-extrap}}）。0が、観測したxの範囲に入っているときだけ、切片をそのまま見込みとして読む。

::: gist 傾きを、約束にしない {TERM-regcoef}
広告費の多い月ほど売上が多い記録から傾きを出し、「あと1万円使えば、その分売上が増える」と約束しない。もともと売れる時期に広告を多く出していたのかもしれない。傾きは「多く使った月は、平均してこれだけ多かった」と言う。増やして試すなら、比べるための月を先に決めておく。
:::

::: caution 傾きを読むときに気をつけること
- **「xを1増やすと、yがb増える」とは言えない。** 言えるのは「xが1大きいところでは、yが平均してb大きいと見込む」までである。40店の記録で、広告費（万円）から売上（万円）を見込む傾きが2だったとする。広告費が1万円多い店は、売上が平均して2万円多いと見込む。これは、広告費の違う店どうしを比べた数である。同じ店の広告費を増やしたら売上がどうなるか、つまり広告費が売上に効くか（{{sec:CH-12#s-spurious}}）は、傾きからは分からない。売場の広い店ほど、広告費も売上も多いのかもしれない。
- **傾きが大きいほど関係が強い、とは言えない。** 傾きは単位で変わる。アイスを売上の円（1個{{val:ice_yen}}円）で数えれば、傾きは{{val:statistics.linear_regression(tmp5, ice5).slope}}×{{val:ice_yen}}＝{{val:statistics.linear_regression(tmp5, ice5).slope * ice_yen}}円/℃になる。同じ{{val:len(tmp5)}}日の同じ関係なので、相関係数は変わらない。予測値も、個に戻せば同じである。
- **群が混ざると、傾きの向きまで変わりうる。** {{sec:CH-12#s-layer}}の勉強時間と得点では、どちらのクラスの中でも右上がりなのに、2つのクラスを合わせて引いた直線は右下がりになる。傾きの符号は相関係数の符号と同じだからである。
:::

店ごとの広告費をくじで決めた実験なら、傾きを広告の効き目の見積もりとして読む根拠になる（{{sec:CH-03#s-obs-exp}}）。それでも、1回のくじで出た傾きには、偶然の分も入っている（第34章）。

係数を丸めるのは、見せるときだけにする。傾き0.09を0.1に丸めると、x＝100の予測値は100×0.01＝{{val:100 * 0.01}}ずれる。xが0から離れるほど、ずれも大きくなる。計算には丸める前の値を使う。

**相関係数とのつながり。** 傾きは、相関係数rと2つのデータの標準偏差から求めることもできる（xもyも、値が全部同じでないとき）。

$$
b=r\times\frac{\sqrt{v_y}}{\sqrt{v_x}}
$$

{{val:len(tmp5)}}日のデータでは、{{val:statistics.correlation(tmp5, ice5)|.3f}}×{{val:statistics.pstdev(ice5)|.3f}}÷{{val:statistics.pstdev(tmp5)|.3f}}≒{{val:statistics.linear_regression(tmp5, ice5).slope|.2f}}になる（{{val:statistics.correlation(tmp5, ice5)|.3f}}は、第12章で{{val:statistics.correlation(tmp5, ice5)|.2f}}とした値を、もう1桁多く書いたもの）。相関係数は「xが標準偏差1つ分大きいところで、yを標準偏差いくつ分大きいと見込むか」を表し、傾きは、それをもとの単位に戻した数だと読める。xとyをどちらもz得点に直してから回帰直線を引けば、切片は0、傾きは相関係数そのものになる。

**xが0と1だけのとき。** 広告をしなかった日を0、した日を1として、来店数（十人）を見込む。しなかった{{val:len(ad0_y)}}日は{{list:ad0_y}}、した{{val:len(ad1_y)}}日は{{list:ad1_y}}だった。回帰直線は ŷ＝{{val:statistics.linear_regression([0] * len(ad0_y) + [1] * len(ad1_y), ad0_y + ad1_y).intercept}}＋{{val:statistics.linear_regression([0] * len(ad0_y) + [1] * len(ad1_y), ad0_y + ad1_y).slope}}xになる。切片{{val:statistics.linear_regression([0] * len(ad0_y) + [1] * len(ad1_y), ad0_y + ad1_y).intercept}}は、しなかった日の平均で、傾き{{val:statistics.linear_regression([0] * len(ad0_y) + [1] * len(ad1_y), ad0_y + ad1_y).slope}}は、した日の平均{{val:mean(ad1_y)}}との差である。2つの群の平均の差も、傾きの一種として読める。0と1の付け方を逆にすると、傾きの符号も逆になるので、どちらを1にしたかを添える。

**yからxを見込みたいときは、引き直す。** {{sec:s-ols}}の問の{{val:len(vis4)}}日の回帰直線は、来店数xから売上yを見込む ŷ＝{{val:statistics.linear_regression(vis4, sal4).intercept}}＋{{val:statistics.linear_regression(vis4, sal4).slope}}xだった。では、売上が{{val:max(sal4)}}万円の日の来店数はいくつと見込むか。

- この直線を逆に解くと、({{val:max(sal4)}}−{{val:statistics.linear_regression(vis4, sal4).intercept}})÷{{val:statistics.linear_regression(vis4, sal4).slope}}＝{{val:(max(sal4) - statistics.linear_regression(vis4, sal4).intercept) / statistics.linear_regression(vis4, sal4).slope}}（十人）。
- 来店数を縦、売上を横に置いて引き直すと、傾きは{{val:sum((x - mean(vis4)) * (y - mean(sal4)) for x, y in zip(vis4, sal4))}}÷{{val:sum((x - mean(sal4)) ** 2 for x in sal4)}}＝{{val:statistics.linear_regression(sal4, vis4).slope}}、切片は{{val:statistics.linear_regression(sal4, vis4).intercept}}で、{{val:statistics.linear_regression(sal4, vis4).intercept}}＋{{val:statistics.linear_regression(sal4, vis4).slope}}×{{val:max(sal4)}}＝{{val:statistics.linear_regression(sal4, vis4).intercept + statistics.linear_regression(sal4, vis4).slope * max(sal4)}}（十人）。

2つの答えは違う。前の直線は売上のずれを小さくするように、後の直線は来店数のずれを小さくするように引いてあるからである。見込みたい方を目的変数に置いて引き直した、{{val:statistics.linear_regression(sal4, vis4).intercept + statistics.linear_regression(sal4, vis4).slope * max(sal4)}}の方を使う。傾きが0なら、逆に解くこと自体ができない。

::: check 問（係数を読む） {#q1}
ある店で30日間、x＝チラシの枚数（百枚）、y＝来店数（人）を記録し、ŷ＝80＋12xを得た。チラシは毎日3〜10（百枚）配った。次の (1)〜(4) の文は、この結果から言えるか。言えないものは直せ。(1) チラシが100枚多い日は、来店数を平均して12人多いと見込む。(2) チラシを100枚増やすと、来店が12人増える。(3) チラシを配らない日には、80人来る。(4) チラシの枚数を1枚単位で数えると、傾きは0.12になる。
:::

::: toggle 答えの例
(1) 言える。(2) 言えない。(1) のように「多い日は、多いと見込む」に直す。休日にチラシも来店も多いのかもしれない。(3) 言えない。0枚の日は観測していない。「80は、直線の位置を決める数」に直す。(4) 言える。1枚あたり12÷100＝{{val:12 / 100}}人で、同じ関係を別の単位で書いただけである。
:::

傾きと切片は読めた。しかし、この直線がどれだけよく合っているかは、傾きを見ても分からない。
