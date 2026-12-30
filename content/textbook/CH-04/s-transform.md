::: task この節の問い
ある品の{{val:len(sales3)}}日間の1日あたりの販売数（{{val:len(sales3)}}日の合計を{{val:len(sales3)}}で割った数）が{{val:mean(sales3)}}個だった。{{val:len(sales3)}}日間の合計は何個か。合計と1日あたりの数の式から、合計を取り出すにはどうすればよいか。
:::

合計を日数で割った数（**平均**。くわしくは{{sec:CH-08#s-mean}}）をx̄（エックスバー）と書くと、

$$
\bar{x}=\frac{1}{n}\sum_{i=1}^{n}x_i
$$

である。この式は「x̄ を知りたいとき」の形で、左辺にx̄ だけがある。合計 Σxᵢ を知りたいときは、式を書き換えて、左辺に Σxᵢ だけが残る形にする。

::: def 式の変形
等式の両辺に同じ操作（同じ数・式を足す・引く、0でない同じ数を掛ける・割る）をして、等式が成り立つことを変えずに、知りたい文字だけを片側に残すことを**式の変形**という。
:::

::: read 式を読む
等式は、天びんのつり合いと同じである。左右に同じことをすれば、つり合いは崩れない。上の式の両辺にnを掛けると、右辺の $\frac{1}{n}$ が消えて、

$$
\sum_{i=1}^{n}x_i=n\bar{x}
$$

になる。「合計は、個数×平均」と読む。{{val:len(sales3)}}日で1日あたり{{val:mean(sales3)}}個なら、合計は{{val:len(sales3)}}×{{val:mean(sales3)}}＝{{val:sum(sales3)}}個である（{{sec:s-sigma}}の{{data:sales3}}の合計と同じ）。さらに両辺をx̄ で割るとn＝Σxᵢ÷x̄ になり、合計と平均から個数が出る。ただし、x̄ が0のときは割れないので、この形は使えない。
:::

**知りたい文字にかかっている操作を、外側から順に逆の操作で外す。** 売上金額（円）＝単価（円）×販売数（個）なら、販売数を知りたいときは両辺を単価で割って、販売数＝売上金額÷単価とする。{{say:3600 / 120 == 30|単価120円の品の売上金額が3,600円なら、販売数は3,600÷120＝30個}}である。送料200円を足した請求額（円）＝単価×販売数＋200なら、外側の＋200を先に外して（両辺から200を引く）、次に×単価を外す（両辺を単価で割る）。{{say:(3800 - 200) / 120 == 30|請求額が3,800円なら、(3,800−200)÷120＝30個}}である。掛けたものは割って、足したものは引いて、外側から1つずつ外す。

**展開して書き直す。** 片側に1つの文字を残す式の変形とは別に、同じ値を、展開して別の形に書き直すこともある。{{sec:CH-09#s-variance}}の「2乗の平均から平均の2乗を引く」形は、次のように{{sec:s-sigma}}の Σ の決まりで書き直して出る。各項の (xᵢ−x̄)² を展開するとxᵢ²−2x̄xᵢ＋x̄² で、

$$
\sum_{i=1}^{n}(x_i-\bar{x})^2=\sum_{i=1}^{n}x_i^2-2\bar{x}\sum_{i=1}^{n}x_i+n\bar{x}^2
$$

になる（足し算は分けられ、どの項にも掛かっている −2x̄ は外に出せ、同じ数x̄² をn個足すとn x̄²）。ここで Σxᵢ＝n x̄ を入れると、真ん中の項は −2n x̄² になり、

$$
\sum_{i=1}^{n}(x_i-\bar{x})^2=\sum_{i=1}^{n}x_i^2-n\bar{x}^2
$$

が出る。両辺をnで割ると、左辺は「各値と平均の差の2乗の平均」、右辺は「2乗の平均から平均の2乗を引いた数」で、{{sec:CH-09#s-variance}}の2つの形が同じ値になることが分かる。{{data:sales3}}で確かめると、左辺は ({{val:sales3[0]}}−{{val:mean(sales3)}})²＋({{val:sales3[1]}}−{{val:mean(sales3)}})²＋({{val:sales3[2]}}−{{val:mean(sales3)}})²＝{{val:sum((x - mean(sales3)) ** 2 for x in sales3)}}、右辺は{{val:sum(x * x for x in sales3)}}−{{val:len(sales3)}}×{{val:mean(sales3)}}²＝{{val:sum(x * x for x in sales3)}}−{{val:len(sales3) * mean(sales3) ** 2}}＝{{val:sum(x * x for x in sales3) - len(sales3) * mean(sales3) ** 2}}で、同じになる。

::: gist 覚える式は1つでよい {TERM-eqtransform}
「売上金額＝単価×販売数」を1つ覚えておけば、目標の売上に要る販売数も、要る単価も、変形して出せる（割る数が0でないとき）。3つの式を別々に覚えると、割る向きを取り違えても気づきにくい。出した答えは、もとの式に入れて、売上金額に戻るかで確かめる。
:::

::: caution 変形・展開で崩しやすい所
- **0で割らない。** n＝Σxᵢ÷x̄ はx̄ が0のとき使えない。割る文字が0になりうるときは、0の場合を別に考える。
- **両辺の全体に同じことをする。** 3x＋6＝21の両辺を3で割るとき、左辺は (3x＋6)÷3＝x＋2で、x＋6ではない。片側の一部の項だけを割ると、等式が崩れる。
- **まとめるときに、x̄² の個数を落とさない。** Σ(xᵢ−x̄)² を Σxᵢ²−x̄² としてしまうと、{{data:sales3}}では{{val:sum(x * x for x in sales3)}}−{{val:mean(sales3) ** 2}}＝{{val:sum(x * x for x in sales3) - mean(sales3) ** 2}}になり、正しい{{val:sum((x - mean(sales3)) ** 2 for x in sales3)}}と合わない。展開してまとめると Σxᵢ²−n x̄² で、引くのはn回分のx̄² である。誤った式は、これを1回分にしている。
:::

::: check 問（式を変形する・展開する） {#q1}
(1) {{val:len(week5_q)}}日間の1日あたりの販売数（合計を日数で割った数）が{{val:mean(week5_q)}}個だった。Σxᵢ＝n x̄ を使って、{{val:len(week5_q)}}日間の合計を求めよ。(2) 販売数が{{data:sales4}}個のとき、Σ(xᵢ−x̄)² を、書き下す方法と Σxᵢ²−n x̄² の両方で求め、同じになることを確かめよ。
:::

::: toggle 答え
(1) Σxᵢ＝n x̄＝{{val:len(week5_q)}}×{{val:mean(week5_q)}}＝**{{val:sum(week5_q)}}個**。(2) x̄＝{{val:mean(sales4)}}なので、書き下すと ({{val:sales4[0]}}−{{val:mean(sales4)}})²＋({{val:sales4[1]}}−{{val:mean(sales4)}})²＋({{val:sales4[2]}}−{{val:mean(sales4)}})²＋({{val:sales4[3]}}−{{val:mean(sales4)}})²＝{{val:(sales4[0] - mean(sales4)) ** 2}}＋{{val:(sales4[1] - mean(sales4)) ** 2}}＋{{val:(sales4[2] - mean(sales4)) ** 2}}＋{{val:(sales4[3] - mean(sales4)) ** 2}}＝**{{val:sum((x - mean(sales4)) ** 2 for x in sales4)}}**。Σxᵢ²＝{{val:sum(x * x for x in sales4)}}なので、Σxᵢ²−n x̄²＝{{val:sum(x * x for x in sales4)}}−{{val:len(sales4)}}×{{val:mean(sales4)}}²＝{{val:sum(x * x for x in sales4)}}−{{val:len(sales4) * mean(sales4) ** 2}}＝**{{val:sum(x * x for x in sales4) - len(sales4) * mean(sales4) ** 2}}**で、同じになる。
:::
