import json
import unittest
from xml.etree import ElementTree as ET

from filters import APPS, ATOM, ROOT, render, search


def parse(data):
    feed = ET.fromstring(data)
    assert feed.tag == f"{{{ATOM}}}feed"
    entries = feed.findall(f"{{{ATOM}}}entry")
    return {
        entry.findtext(f"{{{ATOM}}}id").split(":")[-1]: {
            p.get("name"): p.get("value")
            for p in entry.findall(f"{{{APPS}}}property")
        }
        for entry in entries
    }


class FilterTests(unittest.TestCase):
    def setUp(self):
        self.rules = json.loads((ROOT / "rules.json").read_text(encoding="utf-8"))
        self.xml = render(self.rules)
        self.filters = parse(self.xml)

    def test_checked_in_feed(self):
        self.assertEqual(self.xml, (ROOT / "filters.xml").read_bytes())
        self.assertEqual(len(self.rules), len(self.filters))
        self.assertEqual(set(self.filters), {"reading", "tasks", "openai-news",
                                            "claude-google", "github", "community"})

    def test_action_allowlist(self):
        for row in self.filters.values():
            self.assertLessEqual(set(row), {"from", "subject", "hasTheWord",
                                           "label", "shouldArchive", "smartLabelToApply",
                                           "shouldNeverSpam"})
            self.assertNotIn("noreply-accounts@google.com", row["from"])
            self.assertTrue(row["from"])

    def test_reading(self):
        row = self.filters["reading"]
        self.assertIn("thedankoe@substack.com", row["from"].split(" OR "))
        self.assertEqual(row["label"], "1-优先阅读")
        self.assertEqual(row["shouldArchive"], "true")

    def test_openai(self):
        row = self.filters["openai-news"]
        self.assertEqual(row["from"], "noreply@email.openai.com")
        self.assertEqual(row["label"], "2-AI官方更新")
        include, exclude = row["hasTheWord"].split(" -subject:")
        self.assertIn('"OpenAI Dev News"', include)
        for term in ["验证码", "security", "订阅", "billing", "privacy"]:
            self.assertIn(term, exclude)

    def test_tasks_are_scoped(self):
        self.assertEqual(self.filters["tasks"], {
            "from": "noreply@tm.openai.com", "subject": "Task Update",
            "label": "3-自动任务通知", "shouldArchive": "true", "shouldNeverSpam": "true"
        })
        self.assertEqual({key for key, row in self.filters.items() if "shouldNeverSpam" in row},
                         {"tasks"})

    def test_never_spam_is_optional(self):
        rule = next(rule for rule in self.rules if rule["id"] == "tasks")
        expected = {key: value for key, value in self.filters["tasks"].items()
                    if key != "shouldNeverSpam"}
        self.assertEqual(parse(render([dict(rule, never_spam=False)]))["tasks"], expected)
        rule = dict(rule)
        del rule["never_spam"]
        self.assertEqual(parse(render([rule]))["tasks"], expected)

    def test_never_spam_requires_bool(self):
        for value in ["true", 1, None]:
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "never_spam"):
                render([dict(self.rules[0], never_spam=value)])

    def test_github_stays_in_inbox(self):
        row = self.filters["github"]
        self.assertNotIn("shouldArchive", row)
        for kind in ["author", "mention"]:
            self.assertIn(f"-cc:{kind}@noreply.github.com", row["hasTheWord"])

    def test_community(self):
        row = self.filters["community"]
        self.assertNotIn("label", row)
        self.assertEqual(row["smartLabelToApply"], "^smartlabel_group")
        self.assertIn('"password"', row["hasTheWord"])
        self.assertEqual(row["shouldArchive"], "true")

    def test_preview_escapes_and_round_trips(self):
        row = dict(self.rules[0], query='subject:"C++ & AI"')
        self.assertEqual(parse(render([row]))["reading"]["hasTheWord"], row["query"])
        self.assertIn(row["query"], search(row))

    def test_trial_mode(self):
        data = render(self.rules, keep_inbox=True)
        self.assertEqual(data, (ROOT / "trial.xml").read_bytes())
        trial = parse(data)
        for key, props in self.filters.items():
            self.assertEqual(trial[key], {k: v for k, v in props.items() if k != "shouldArchive"})

    def test_reject_unsafe_edits(self):
        for patch in [{"archive": "false"}, {"senders": []}, {"senders": ["*"]},
                      {"label": ""}, {"forwardTo": "test@example.org"},
                      {"senders": ["test@example.org OR from:me"]}, {"category": "forums"}]:
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                render([dict(self.rules[0], **patch)])
        with self.assertRaises(ValueError):
            render(self.rules * 2)
