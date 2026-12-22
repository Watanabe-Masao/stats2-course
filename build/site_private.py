"""公開サイト（out/site）に、個人の記録の場所（publish/notion.yaml の personal_root）が出ていないか（CLAUDE.md 守ること 4。issue 976）。

確かめる対象：公開する out/site/ のどのファイルにも、個人用の学習記録のページの id が出ていないこと。
想定する故障：公開サイトの生成に Notion の設定を読む所ができ、記録先のリンクが公開物に出る（build/book.py の export は設定を受け取っている）。
見つけ方：out/site の全部のファイルを種類を問わずバイトで読み、id の3つの形（設定に書いた形・ハイフンなし・ハイフンあり）を大文字小文字を問わず探す。
既存との違い：前は単体テスト（TestNoPersonalInSite）だけで、生成より前に走るため CI では毎回飛ばされ、公開（deploy_site.sh）の前にも走らなかった。
  種類を .json・.html・.js・.svg・.txt に限り、ハイフンありの形は見ていなかった。
確かめられないこと：id を符号化した形（URL の % 表記・base64 など）、個人の記録そのものの中身（原本にないので）。
使い方: python3 build/site_private.py   （出ていれば理由を出して終了コード 1。build.py の最後と deploy_site.sh が呼ぶ）
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRIVATE_KEYS = ("personal_root",)   # 公開物に出してはいけない設定の項目。足すときはここに1つ足す


def forms(value: str) -> set[bytes]:
    """id の書き方の違い：設定に書いた形・ハイフンなし・ハイフンあり（Notion の URL に出る形）。"""
    v = value.strip().lower()
    h = re.sub(r"[^0-9a-f]", "", v)
    out = {v, h}
    if len(h) == 32:
        out.add(f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:]}")
    return {x.encode("utf-8") for x in out if x}


def errors(site: Path, cfg: dict) -> list[str]:
    err, needles = [], {}
    for key in PRIVATE_KEYS:
        if key not in cfg:   # 鍵の名前が変わると、照らす id が取れずに見張りが黙って外れる
            err.append(f"publish/notion.yaml に {key} がない（配布先は空のまま残す。名前を変えたら build/site_private.py の PRIVATE_KEYS も直す）")
        elif str(cfg[key] or "").strip():
            needles[key] = forms(str(cfg[key]))
    if not site.is_dir():
        return err + [f"{site} がない（python3 build/build.py を先に）"]
    for f in sorted(p for p in site.rglob("*") if p.is_file()):
        data = f.read_bytes().lower()
        err += [f"公開サイトの {f.relative_to(site)} に {key} の id が出ている" for key, ns in needles.items() if any(n in data for n in ns)]
    return err


def main() -> int:
    import yaml
    cfg = yaml.safe_load((ROOT / "publish" / "notion.yaml").read_text(encoding="utf-8")) or {}
    err = errors(ROOT / "out" / "site", cfg)
    for e in err:
        print(f"❌ {e}", file=sys.stderr)
    if not err:
        empty = [k for k in PRIVATE_KEYS if not str(cfg.get(k) or "").strip()]
        print("✅ 公開サイトに個人の記録の場所は出ていない" + (f"（{'・'.join(empty)} は空：配布先の設定。照らす id がない）" if empty else ""))
    return 1 if err else 0


if __name__ == "__main__":
    sys.exit(main())
