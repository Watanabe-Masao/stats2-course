// 教科書の R のコードを、実際の R（webR：WebAssembly の R。npm の webr）で動かす（issue 760。外部レビュー 2026-12-09 が
// webr.sh で8節を確かめた。build/bookcode.py の関数の表の評価とは別に、本物の R の値と表示で照らす）。
// 入力（標準入力の JSON）：["コード", …]。出力（標準出力の JSON）：[["表示", …] | {"error": "…"}, …]
// 表示は、代入でない式ごとに、R が画面に出す値（名前は外し、数は有効数字7桁の format、文字は " で囲む）
import { WebR } from "webr";

const src = await new Promise((ok) => {
  let s = "";
  process.stdin.on("data", (d) => (s += d));
  process.stdin.on("end", () => ok(s));
});
const codes = JSON.parse(src);
const webR = new WebR({ interactive: false });
await webR.init();
await webR.evalRVoid(`
run_book <- function(src) {
  ex <- parse(text = src)
  env <- new.env()
  out <- character()
  for (e in ex) {
    v <- eval(e, env)
    if (!(is.call(e) && identical(e[[1]], as.name("<-")))) {
      v <- unname(v)
      s <- if (is.character(v)) paste0('"', v, '"') else format(v, digits = 7)
      out <- c(out, paste(s, collapse = " "))
    }
  }
  out
}`);
const res = [];
for (const code of codes) {
  try {
    const v = await webR.evalRRaw("run_book(src)", "string[]", { env: { src: code } });
    res.push(v);
  } catch (e) {
    res.push({ error: String(e?.message ?? e).split("\n")[0] });
  }
}
process.stdout.write(JSON.stringify(res));
process.exit(0);
