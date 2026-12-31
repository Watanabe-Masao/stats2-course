#!/usr/bin/env bash
# 教材の生成物（out/site/net/stats2.json）を見本の代わりに入れて、知識ネットワークの画面のテストを走らせる（#483 の C。渡辺さん 2026-11-17）。
# 確かめる対象：教材の概念・関係・構造を変えた PR で、公開中の画面（knowledge-net の main）が新しいデータを読み、描け、画面のテストが通ること。
# 想定する故障：画面の型が新しいデータを拒む・画面のテストが語を数や名前で指していて落ちる（#302・#475 の公開のあと、knowledge-net #271 で起きた）。
# 見つけ方：knowledge-net の単体テスト（型・読み込み・ネットワークの計算）と、概念・関係のデータを読む画面のテストの一部を chromium で走らせる。
#   全部の画面のテストは時間がかかる（viewer だけで約6分）ので、まず概念・関係・見出し・分類・条件・主張のテストに絞る。足りなければ広げる。
# PART=webkit：Safari に近い webkit で、候補の教科書の試験だけを走らせる（CI で screen と並べて走る。外部の最終審査 2026-12-31：
#   候補の教材は chromium でしか確かめておらず、読む人の iPhone に近い側の証拠がなかった。想定する故障：webkit だけで字がはみ出す・つまみが動く・図が開かない）
# 既存との違い：knowledge-net の CI は、取り込んだ見本（公開済みの教材）で走る。ここは、まだ公開していない教材のブランチの生成物で走る。
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"
KN="${KN_DIR:-.kn}"
[ -f out/site/net/stats2.json ] || { echo "❌ out/site/net/stats2.json がない（python3 build/build.py を先に）"; exit 1; }
if [ ! -d "$KN/.git" ]; then
  git clone --quiet --depth 1 https://github.com/Watanabe-Masao/knowledge-net "$KN"
fi
echo "画面：knowledge-net@$(git -C "$KN" rev-parse --short HEAD)（公開中の main）"
cp out/site/net/stats2.json "$KN/public/sample/stats2.json"
cd "$KN"
[ -d node_modules ] || npm ci --silent
candidate() {
  # 教科書の生成物がない・原本の章（予定でない）が欠けているときは、飛ばさずに止める（下の「候補の教科書」）
  python3 "$ROOT/build/book_complete.py" "$ROOT/out/site/book/stats2.json"
  BOOK_JSON="$ROOT/out/site/book/stats2.json" FIG_DIR="$ROOT/out/site/fig" npx playwright test --project="$1" tests/e2e/book-candidate.spec.ts
}
if [ "${PART:-}" = webkit ]; then
  npx playwright install webkit >/dev/null
  npm run gen --silent
  npm run build --silent >/dev/null
  candidate webkit
  echo "✅ 候補の教科書（webkit）OK"
  exit 0
fi
npx playwright install chromium >/dev/null
npm run gen --silent
npx vitest run tests/unit
npm run build --silent >/dev/null
SPECS="${SCREEN_SPECS:-heading category-list concept-page claims conditions relation-open relmap-pairs v2-read map-icons}"
npx playwright test --project=chromium $(for s in $SPECS; do printf 'tests/e2e/%s.spec.ts ' "$s"; done)
# 候補の教科書（#741。章制作システム v1.0 の 05 の 3）：このブランチの教科書の生成物と図で、書いた全部の章の形を読書画面で確かめる。
# 確かめる対象・想定する故障・見つけ方は knowledge-net の tests/e2e/book-candidate.spec.ts の頭。ここは入力を渡すだけ
# 教科書の生成物がない・原本の章（予定でない）が欠けているときは、飛ばさずに止める（外の試験の点検 2026-12-13 の A12：前は JSON がないと
# この段を黙って飛ばし、候補の試験は生成物の章から期待を作るので、1章欠けても通った）
python3 "$ROOT/build/book_complete.py" "$ROOT/out/site/book/stats2.json"
# 体験ノート（content/hands.yaml）：場面の数の名前と、手順を最後まで進めるか（issue 1085）
BOOK_JSON="$ROOT/out/site/book/stats2.json" npx vitest run tests/unit/hands-data.test.ts
candidate chromium
echo "✅ 画面のテスト OK"
