"""Run offline. Set MAOXUAN_TEST_SRC for tests using the complete referenced corpus."""
from pathlib import Path
import contextlib
import io
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[1]
SKILL = PROJECT / ".agents/skills/maoxuan-advisor"
sys.path.insert(0, str(SKILL / "scripts"))
import lookup


class TestLookup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = lookup.catalog()
        cls.idx = lookup.index(cls.rows)

    def candidates(self, q):
        return [k for k, (_, mask) in self.idx.items()
                if lookup.maybe(mask, lookup.normalize(q))]

    def test_catalog(self):
        self.assertEqual(list(self.rows), [f"{i:03d}" for i in range(229)])
        self.assertEqual([sum(r[0] == str(v) for r in self.rows.values()) for v in range(1, 6)],
                         [18, 40, 31, 70, 70])
        self.assertEqual(self.rows["147"], ("4", "党委会的工作方法"))

    def test_location(self):
        self.assertIn("006", self.candidates("没有调查，没有发言权"))
        self.assertIn("016", self.candidates("实践、认识、再实践、再认识"))
        self.assertIn("017", self.candidates("主要的矛盾和主要的矛盾方面"))

    def test_title_and_offline(self):
        with patch.object(lookup, "urlopen", side_effect=AssertionError("unexpected network")):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(lookup.main(["title", "《矛盾论》"]), 0)
                self.assertIn("017", out.getvalue())
                self.assertEqual(lookup.main(["locate", "没有调查没有发言权"]), 0)
                self.assertIn("尚未核对", out.getvalue())
                self.assertEqual(lookup.main(["title", "虚构标题占位符"]), 1)

    def test_local_mismatch_no_network(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(lookup, "urlopen") as download:
            key = "006"
            p = Path(tmp) / lookup.filename(key, self.rows[key])
            p.write_text("unverified", encoding="utf-8")
            with self.assertRaises(ValueError):
                lookup.get_text(key, self.rows[key], self.idx[key][0], tmp)
            p.unlink()
            with self.assertRaises(FileNotFoundError):
                lookup.get_text(key, self.rows[key], self.idx[key][0], tmp)
            download.assert_not_called()

    def test_raw_url_contains_only_work(self):
        import hashlib
        q = "不应上传的自定义业务问题"
        payload = q.encode()
        with patch.object(lookup, "urlopen", return_value=io.BytesIO(payload)) as request:
            body = lookup.get_text("006", self.rows["006"], hashlib.sha256(payload).hexdigest())
            self.assertEqual(body, q)
            self.assertEqual(request.call_args.args[0],
                             "https://raw.githubusercontent.com/" + lookup.REPO + "/" +
                             lookup.REV + "/src/" + lookup.quote("006-反对本本主义.md"))

    def test_line_numbers_and_punctuation(self):
        text = "# 标题\n\n甲，乙。\n丙丁"
        self.assertEqual(lookup.find_excerpt(text, "甲，乙")[:3], (3, 3, True))
        self.assertEqual(lookup.find_excerpt(text, "甲乙丙丁")[:3], (3, 4, False))
        self.assertIsNone(lookup.find_excerpt(text, "戊己"))

    def test_false_positive_is_not_evidence(self):
        with patch.object(lookup, "get_text", return_value="完全不同的文字"):
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(lookup.main(["verify", "没有调查没有发言权"]), 1)

    def test_bad_arguments(self):
        for args in [["locate", "无"], ["verify", "---"], ["verify", "测试", "--id", "999"],
                     ["verify", "检索一下", "--limit", "0"]]:
            with self.subTest(args=args), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as e:
                    lookup.main(args)
                self.assertEqual(e.exception.code, 2)

    @unittest.skipUnless(os.environ.get("MAOXUAN_TEST_SRC"), "optional full corpus")
    def test_all_229_works(self):
        source = os.environ["MAOXUAN_TEST_SRC"]
        for k, row in self.rows.items():
            with self.subTest(key=k):
                sha, mask = self.idx[k]
                text = lookup.get_text(k, row, sha, source)
                clean = lookup.normalize(text)
                self.assertEqual(lookup.make_filter(text), mask)
                for i in (0, len(clean) // 2, len(clean) - 12):
                    self.assertTrue(lookup.maybe(mask, clean[i:i+12]))
                self.assertIsNotNone(lookup.find_excerpt(text, clean[len(clean)//2:len(clean)//2+12]))

    @unittest.skipUnless(os.environ.get("MAOXUAN_TEST_SRC"), "optional full corpus")
    def test_wrong_attribution(self):
        source = os.environ["MAOXUAN_TEST_SRC"]
        q = "没有调查，没有发言权"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(lookup.main(["verify", q, "--id", "017", "--source", source]), 1)
            self.assertEqual(lookup.main(["verify", q, "--id", "006", "--source", source]), 0)


if __name__ == "__main__":
    unittest.main()
