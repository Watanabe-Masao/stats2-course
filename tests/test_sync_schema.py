"""写しの元（knowledge-net）を読めないとき、build/sync_schema.py が待って読み直し、読めないままなら止まるか。

確かめる対象と想定する故障：一時的な 503 の1回で CI が落ちる（PR 997 で起きた）／読み直しを足したことで、読めないまま・元と違うままの写しが通る／
  元がない（404）のに待ち続ける。
見つけ方：通信の口（urlopen）だけを偽物に替え、main() の終了コードを見る。元の中身は今の写しから返す（対照：1回目から読めれば、待たずに通る）。
既存のテストとの違い：sync_schema.py の試験はなかった。CI の 1b は本物の GitHub を読むので、読めない場合を起こせない。
"""
import contextlib
import io
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "build"))

import sync_schema as ss  # noqa: E402

FIRST = ss.FILES[0][1]


def http_error(code):
    return urllib.error.HTTPError("https://example.invalid/", code, "偽の失敗", None, None)


class TestSyncSchemaRetry(unittest.TestCase):
    def run_main(self, failures, changed=False):
        """FILES の最初の1つを読むときに failures を順に起こして main() を走らせ、（終了コード, 出力, 最初の1つを読んだ回数, 待った秒数）を返す。"""
        failures, reads, waits = iter(failures), [], []

        def urlopen(req, timeout=None):
            url = req.full_url
            if url.startswith("https://api.github.com/"):   # main は固定した版のまま
                sha = ss.json.loads(ss.LOCK.read_text(encoding="utf-8"))["knowledge-net"]
                return io.BytesIO(ss.json.dumps({"sha": sha}).encode())
            path, copy = next((p, c) for _, p, c in ss.FILES if url.endswith("/" + p))
            text = copy.read_text(encoding="utf-8")
            if path == FIRST:
                reads.append(url)
                e = next(failures, None)
                if e is not None:
                    raise e
                text += "違う" if changed else ""
            return io.BytesIO(text.encode("utf-8"))

        out = io.StringIO()
        with mock.patch.object(ss.urllib.request, "urlopen", urlopen), mock.patch.object(ss.time, "sleep", waits.append), contextlib.redirect_stdout(out):
            code = ss.main([])
        return code, out.getvalue(), len(reads), waits

    def test_reads_again_after_temporary_failures(self):
        self.assertEqual(self.run_main([])[::2], (0, 1))   # 対照
        for e in (http_error(503), http_error(429), urllib.error.URLError("届かない"), TimeoutError("遅い"), ss.http.client.IncompleteRead(b"")):
            with self.subTest(e=repr(e)):
                code, out, reads, waits = self.run_main([e, e])
                self.assertEqual((code, reads, waits), (0, 3, list(ss.RETRY_WAITS[:2])))
                self.assertIn("待って読み直す", out)   # 読み直したことを隠さない

    def test_stops_when_it_stays_unreadable(self):
        tries = len(ss.RETRY_WAITS) + 1
        code, out, reads, _ = self.run_main([http_error(503)] * (tries + 5))
        self.assertEqual((code, reads), (1, tries))
        self.assertIn("❌ 元を読めない", out)
        self.assertNotIn("✅", out)

    def test_does_not_wait_for_a_missing_source(self):
        code, out, reads, waits = self.run_main([http_error(404)])
        self.assertEqual((code, reads, waits), (1, 1, []))
        self.assertIn("❌ 元を読めない", out)

    def test_difference_found_after_reading_again_still_stops(self):
        code, out, _, _ = self.run_main([http_error(503)], changed=True)
        self.assertEqual(code, 1)
        self.assertIn("❌ 写しが固定した版の元と違う", out)


if __name__ == "__main__":
    unittest.main()
