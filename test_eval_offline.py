import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from eval_offline import evaluate


EVAL_SCRIPT = Path(__file__).with_name("eval_offline.py").resolve()


class OfflineEvalTests(unittest.TestCase):
    def test_notice_exclusion_is_local_to_one_rule(self):
        sender = "news@example.org"
        rule = dict(id="news", senders=[sender], archive=True, label="News")
        guarded = dict(rule, id="guarded", exclude_notices=True)
        case = {"id": "notice", "from": sender, "subject": "SECURITY ALERT", "expected_archive": False}
        for rules, expected in [
            ([guarded], "inbox"),
            ([guarded, rule], "archive"),
            ([guarded, dict(rule, query="has:attachment")], "unknown"),
        ]:
            self.assertEqual(evaluate(rules, [case])[0]["predicted"], expected)

    def test_invalid_rules_cannot_be_scored(self):
        with self.assertRaises(ValueError):
            evaluate([], [{"id": "example", "from": "test@example.org", "expected_archive": False}])

    def test_invalid_case_sets_produce_no_score(self):
        case = {"id": "synthetic", "from": "sender@example.org", "expected_archive": False}
        inputs = [
            ([], "nonempty list"),
            ({"cases": [case]}, "nonempty list"),
            ([dict(case, id=" ")], "nonblank string id"),
            ([case, case], "duplicate case id"),
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cases.json"
            for cases, message in inputs:
                with self.subTest(message=message):
                    path.write_text(json.dumps(cases), encoding="utf-8")
                    result = subprocess.run(
                        [sys.executable, str(EVAL_SCRIPT), "--cases", str(path)],
                        capture_output=True, text=True, check=False,
                    )
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stdout, "")
                    self.assertIn(message, result.stderr)
