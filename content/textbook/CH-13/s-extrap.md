気温とアイスの回帰直線 ŷ＝{{val:statistics.linear_regression(tmp5, ice5).intercept}}＋{{val:statistics.linear_regression(tmp5, ice5).slope}}xで、{{val:hot_t}}℃の猛暑日を見込むと、{{val:statistics.linear_regression(tmp5, ice5).intercept}}＋{{val:statistics.linear_regression(tmp5, ice5).slope}}×{{val:hot_t}}＝{{val:statistics.linear_regression(tmp5, ice5).intercept + statistics.linear_regression(tmp5, ice5).slope * hot_t}}個になる。50個仕入れておけば安心だろうか。

{{sec:s-ols}}で加えてみた{{val:hot_t}}℃の日に売れたのは、{{val:hot_i}}個だった。この日は、暑さで店に来る人が減っていた。もとの{{val:len(tmp5)}}日の気温は{{val:min(tmp5)}}〜{{val:max(tmp5)}}℃で、それより暑い日に何が起きるかは、{{val:len(tmp5)}}日の記録のどこにも入っていなかった。

{{fig:FIG-CH13-extrap}}

::: def 外挿
回帰直線を、当てはめに使ったデータの、説明変数の最小から最大までの範囲の外の値に当てはめて、目的変数を予測することを**外挿**という。
:::

**範囲の中でどれだけよく合っていても、範囲の外の形は分からない。** 決定係数も残差プロットも、範囲の中の点だけで決まる。外でも同じ直線が続くかは、データの外の知識（仕組み、上限、別の記録）で確かめるしかない。

どこまでが外挿かを、{{val:len(tmp5)}}日の記録で確かめる。

| 見込みたい日 | 外挿か | 添えること |
| --- | --- | --- |
| 23℃ | 外挿ではない | 使った気温の範囲と日数 |
| ちょうど{{val:max(tmp5)}}℃ | 外挿ではない（範囲の端） | 端の近くは、点が片側にしかない |
| {{val:max(tmp5) + 1}}℃ | 外挿である | 近くても、保証がないことは同じ |
| 0℃（切片） | 外挿である | 直線の位置を決める数で、見込みとしては読まない（{{sec:s-coef}}） |
| 来年の23℃の日、別の店の23℃の日 | 気温の値だけを見れば、外挿ではない | 同じ関係が続くか、その店でも同じかは、別の見立てが要る |

どうしても範囲の外を見込むときは、使ったxの範囲を書き、「この先も同じ直線が続くと仮定すると」と前提を言う。

::: gist 記録のない暑さの日が来たら {TERM-extrap}
記録にない暑さの日の仕入れを、直線を延ばした1つの数だけで決めない。暑すぎて客が減るのか、もっと売れるのかは、手元の記録からは分からない。「記録の外なので、直線が続くと仮定した数」と書き添え、少なくなった場合と多くなった場合の両方の備えを決めておく。
:::

::: caution 範囲の中でも気をつけること
- **間があいているとき。** xが1, 2, 3と19, 20, 21だけのデータで、x＝10を見込むのは、上の定義では外挿ではない。しかし、間の形はデータで確かめられていない。「4〜18の記録はない」と添える。
- **遠くの1点が、範囲を広げているとき。** {{val:hot_t}}℃の日を加えると、使った気温は{{val:min(tmp5)}}〜{{val:hot_t}}℃に広がる。32℃は範囲の中に入るが、{{val:max(tmp5)}}℃と{{val:hot_t}}℃の間に記録はない。見込みは、{{val:hot_t}}℃の1日に大きく頼っている。
- **外挿が1回当たっても、次も当たるとは言えない。** 当たったら、その日も記録に加えて、範囲を広げたデータで直線を引き直す。
:::

::: check 問（どこまで使えるか） {#q1}
{{sec:s-residplot}}の値下げの例では、値下げの幅が{{val:min(cut_x)}}〜{{val:max(cut_x)}}（十円）で、ŷ＝{{val:statistics.linear_regression(cut_x, cut_y).intercept}}＋{{val:statistics.linear_regression(cut_x, cut_y).slope}}xだった。(1) 80円の値下げで、販売数はいくつと見込む式になるか。(2) その見込みを使ってよいか。理由を2つ言え。
:::

::: toggle 答えの例
(1) {{val:statistics.linear_regression(cut_x, cut_y).intercept}}＋{{val:statistics.linear_regression(cut_x, cut_y).slope}}×8＝{{val:statistics.linear_regression(cut_x, cut_y).intercept + statistics.linear_regression(cut_x, cut_y).slope * 8}}個。(2) そのままは使えない。1つは、80円が当てはめに使った10〜50円の外（外挿）で、そこまで同じ直線が続く保証がないから。もう1つは、続かないと疑う理由があるから。残差に山の形が残っていて、値下げの幅が大きいところでは増え方が小さくなっていた。範囲の中の端でも、直線は販売数を多く見込みすぎていた（残差が{{val:[round(y - statistics.linear_regression(cut_x, cut_y).intercept - statistics.linear_regression(cut_x, cut_y).slope * x, 6) for x, y in zip(cut_x, cut_y)][-1]}}）。
:::

では、点がまっすぐに並ばないときは、直線をあきらめるしかないのだろうか。曲がり方によっては、値を置き換えると直線が使える。
