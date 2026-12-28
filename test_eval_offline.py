import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


EVAL_SCRIPT = Path(__file__).with_name("eval_offline.py").resolve()


class OfflineEvalTests(unittest.TestCase):
    def test_invalid_inputs_produce_no_score(self):
        case = {"id": "synthetic", "from": "sender@example.org", "expected_archive": False}
        rule = {"id": "news", "senders": [case["from"]], "archive": True, "label": "News"}
        inputs = [
            ("--cases", [], "nonempty list"),
            ("--cases", {"cases": [case]}, "nonempty list"),
            ("--cases", [dict(case, id=" ")], "nonblank string id"),
            ("--cases", [case, case], "duplicate case id"),
            ("--rules", [], "nonempty list"),
            ("--rules", [dict(rule, subjec="Update")], "unknown field"),
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            for option, data, message in inputs:
                with self.subTest(option=option, message=message):
                    path.write_text(json.dumps(data), encoding="utf-8")
                    result = subprocess.run(
                        [sys.executable, str(EVAL_SCRIPT), option, str(path)],
                        capture_output=True, text=True, check=False,
                    )
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stdout, "")
                    self.assertIn(message, result.stderr)
