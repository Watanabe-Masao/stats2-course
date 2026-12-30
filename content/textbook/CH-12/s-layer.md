海の近くの店で、{{val:len(cool_ice + hot_ice)}}日分の、アイスの売れた数と、近くの海で起きた水の事故の件数を記録した。左の図は、全部の日を同じ印で打ったもの、右の図は、涼しい日と暑い日で印を替えたものである。

{{fig:FIG-CH12-layer}}

左の図では、点は右上がりに見え、相関係数は{{val:statistics.correlation(cool_ice + hot_ice, cool_acc + hot_acc)|.2f}}になる。右の図で、涼しい{{val:len(cool_ice)}}日だけを見ると、右上がりには見えない。相関係数は{{val:statistics.correlation(cool_ice, cool_acc)}}である。暑い{{val:len(hot_ice)}}日だけでも{{val:statistics.correlation(hot_ice, hot_acc)}}になる。

涼しい日・暑い日のような集まりを、この章では群と呼ぶ（{{sec:CH-11#s-layer}}で層と呼んだもの。第11章で「群」と言ったのは、キャンペーンをした日の客（あり）と、しない日の客（なし）のことで、これとは別である）。群ごとに色や印を替えて打った散布図を、**層別した散布図**という。どの点がどの群かが分かると、「右上がり」が、群の中の並びから来たのか、群どうしの位置の違いから来たのかを見分けられる。

**合わせた偏差の積の和は、2つに分けられる。** どの組もちょうど1つの群に入るとき、次の関係がいつも成り立つ（「平日」と「雨の日」のように重なる分け方では、同じ日を2度数えるので成り立たない）。

$$
\begin{aligned}&\text{合わせた積の和}\\&=\text{群の中の積の和の合計}\\&\quad+\text{群の平均のずれから来る分}\end{aligned}
$$

::: read 式を読む
左辺は、全部の組を合わせて、合わせた平均から測った偏差の積の和である。右辺の1つ目は、群ごとに、その群の平均から測った偏差の積の和を求めて足したもの。2つ目は、どの点もその群の平均の位置にあると見なして求めた積の和で、群ごとに「群の平均が、合わせた平均からxでどれだけずれているか」と「yでどれだけずれているか」を掛け、群の組の数を掛けて足す。

どの組の偏差も「群の平均からのずれ」と「群の平均の、合わせた平均からのずれ」の和に分けられるので、積の和もこの2つに分かれる（混ざった項は、群の中の偏差の和が0なので消える）。組の数が違う群を合わせた平均は、群の平均を組の数で重み付けした平均になる（{{sec:CH-08#s-wmean}}）。
:::

上の例で確かめる。涼しい日の平均は、アイス{{val:mean(cool_ice)}}個・事故{{val:mean(cool_acc)}}件、暑い日は{{val:mean(hot_ice)}}個・{{val:mean(hot_acc)}}件、全部の日では{{val:mean(cool_ice + hot_ice)}}個・{{val:mean(cool_acc + hot_acc)}}件である。群の中の積の和は、どちらも0。群の平均のずれから来る分は、涼しい日が({{val:mean(cool_ice) - mean(cool_ice + hot_ice)}})×({{val:mean(cool_acc) - mean(cool_acc + hot_acc)}})×{{val:len(cool_ice)}}＝{{val:(mean(cool_ice) - mean(cool_ice + hot_ice)) * (mean(cool_acc) - mean(cool_acc + hot_acc)) * len(cool_ice)}}、暑い日が{{val:mean(hot_ice) - mean(cool_ice + hot_ice)}}×{{val:mean(hot_acc) - mean(cool_acc + hot_acc)}}×{{val:len(hot_ice)}}＝{{val:(mean(hot_ice) - mean(cool_ice + hot_ice)) * (mean(hot_acc) - mean(cool_acc + hot_acc)) * len(hot_ice)}}で、合わせて{{val:sum((x - mean(cool_ice + hot_ice)) * (y - mean(cool_acc + hot_acc)) for x, y in zip(cool_ice + hot_ice, cool_acc + hot_acc))}}。合わせた積の和も{{val:sum((x - mean(cool_ice + hot_ice)) * (y - mean(cool_acc + hot_acc)) for x, y in zip(cool_ice + hot_ice, cool_acc + hot_acc))}}である。合わせた相関は、全部が「暑い日は、アイスも事故も多い」という群どうしの違いから来ている。

**向きが逆になることもある。** ある塾の基礎クラスと応用クラスで、1週間の勉強時間と試験の得点を調べた。

{{fig:FIG-CH12-reverse}}

基礎クラスは{{list:hr_a}}時間で{{list:sc_a}}点、応用クラスは{{list:hr_b}}時間で{{list:sc_b}}点だった。どちらのクラスの中でも、長く勉強した人ほど得点が高く、相関係数は{{val:statistics.correlation(hr_a, sc_a)|.2f}}と{{val:statistics.correlation(hr_b, sc_b)|.2f}}である。2つのクラスを合わせると{{val:statistics.correlation(hr_a + hr_b, sc_a + sc_b)|.2f}}で、向きが逆になる。上の式で見ると、群の中の積の和は{{val:sum((x - mean(hr_a)) * (y - mean(sc_a)) for x, y in zip(hr_a, sc_a))}}と{{val:sum((x - mean(hr_b)) * (y - mean(sc_b)) for x, y in zip(hr_b, sc_b))}}で合計{{val:sum((x - mean(hr_a)) * (y - mean(sc_a)) for x, y in zip(hr_a, sc_a)) + sum((x - mean(hr_b)) * (y - mean(sc_b)) for x, y in zip(hr_b, sc_b))}}、群の平均のずれから来る分は{{val:sum((x - mean(hr_a + hr_b)) * (y - mean(sc_a + sc_b)) for x, y in zip(hr_a + hr_b, sc_a + sc_b)) - sum((x - mean(hr_a)) * (y - mean(sc_a)) for x, y in zip(hr_a, sc_a)) - sum((x - mean(hr_b)) * (y - mean(sc_b)) for x, y in zip(hr_b, sc_b))}}で、合わせると{{val:sum((x - mean(hr_a + hr_b)) * (y - mean(sc_a + sc_b)) for x, y in zip(hr_a + hr_b, sc_a + sc_b))}}になる。基礎クラスは、勉強時間が長いが得点はまだ低い。この群どうしの位置の違いが、群の中の右上がりを打ち消した。

{{sec:CH-11#s-layer}}で割合の向きが逆になったのも、店によって、キャンペーンの日の客の多さも、買った人の割合も違い、その違いが混ざったからで、群どうしの違いが混ざる点は同じである。違うのは、合わせた割合は層ごとの割合の最小と最大の間に入るのに対し、合わせた相関係数は、群ごとの相関係数の間に入るとは限らないことである。

群に分けると、群ごとの組の数は減る。1組だけの群や、片方の値が全部同じ群では、その群の相関係数は求められない（{{sec:s-corr}}）。

::: gist 「全員に勧める」と決める前に {TERM-corr}
全部の会員をまとめた図で右上がりに見えても、「どの会員にも勧めれば増える」とは決めない。会員の種類ごとに色を分けて描くと、種類の中では並びが見えないことがある。そのときは、種類の違いを見ていただけかもしれない。
:::

::: caution 分けて見るときに気をつけること
- **合わせた相関係数は、群ごとの相関係数の平均になるとは限らない。** どちらの群も0なのに、合わせると{{val:statistics.correlation(cool_ice + hot_ice, cool_acc + hot_acc)|.2f}}になったのがその例である。
- **分けた値が、いつも正しいわけではない。** どちらで判断するかは、知りたいことと、群がどう決まったかで決まる（{{sec:CH-11#s-layer}}）。相関係数だけでは決まらない。
- **分けたら相関が消えた、だけでは理由は決まらない。** 言えるのは、合わせた相関が、群の平均のずれから来ていたことまでである。相関が残ったときも、ほかの分け方で消えることがある。
:::

::: check 問（分けると、どう変わるか） {#q1}
駅前の2店と郊外の2店で、値引き率（%）と売れた数（個）を調べると、駅前は({{val:st_d[0]}}, {{val:st_s[0]}})({{val:st_d[1]}}, {{val:st_s[1]}})、郊外は({{val:sb_d[0]}}, {{val:sb_s[0]}})({{val:sb_d[1]}}, {{val:sb_s[1]}})だった。(1) 4店を合わせた偏差の積の和を求め、相関係数の符号を答えよ。(2) 駅前だけ、郊外だけの相関係数をそれぞれ答えよ。(3) (2) の値から、「どちらの地域でも、値引き率と売れた数の関係はとても強い」と言えるか。
:::

::: toggle 答えの例
(1) 平均は値引き率{{val:mean(st_d + sb_d)}}%、売れた数{{val:mean(st_s + sb_s)}}個。偏差の積は順に{{list:[(x - mean(st_d + sb_d)) * (y - mean(st_s + sb_s)) for x, y in zip(st_d + sb_d, st_s + sb_s)]}}で、和は{{val:sum((x - mean(st_d + sb_d)) * (y - mean(st_s + sb_s)) for x, y in zip(st_d + sb_d, st_s + sb_s))}}。相関係数は負である。(2) 駅前は、値引き率が上がると売れた数も増えていて、2組なので{{val:statistics.correlation(st_d, st_s)}}。郊外も{{val:statistics.correlation(sb_d, sb_s)}}。(3) 言えない。組が2つのときは、値がどちらも違えば必ず1か−1になる。1になったことは、関係の強さを表さない。言えるのは、この2店ずつでは、どちらの地域も値引き率の高い店の方が多く売れたことまでである。
:::

アイスと水の事故は、一緒に増えていた。では、アイスが売れると事故が増えるのだろうか。
