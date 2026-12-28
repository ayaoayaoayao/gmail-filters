"""Minimal, conservative, offline Gmail-filter *screening* evaluation.

Important: this is NOT a Gmail query parser, and it cannot certify actual Gmail
classification. Queries and complex subjects are marked UNKNOWN instead of guessed.
No network/API access or third-party dependencies.
"""

import argparse
import json
from pathlib import Path
import re
import sys

# Isolated Python omits even the directory of this script from its search path.
if sys.flags.isolated:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from filters import NOTICE_PHRASES, ROOT, validate


def simple_subject(value):
    """Only approximate plain words, never Gmail expressions."""
    operators = {"AND", "OR", "NOT", "AROUND"}
    return (re.fullmatch(r"\w+(?: \w+)*", value) is not None
            and operators.isdisjoint(value.upper().split()))


def predict(rules, case):
    sender = case["from"].lower()
    subject = case.get("subject", "").casefold()
    found = []
    maybe = []
    excluded = []

    for rule in rules:
        if sender not in {address.lower() for address in rule["senders"]}:
            continue
        if "query" in rule or ("subject" in rule and not simple_subject(rule["subject"])):
            maybe.append(rule["id"])
            continue
        if rule.get("subject", "").casefold() not in subject:
            continue
        if rule.get("exclude_notices") and any(phrase in subject for phrase in NOTICE_PHRASES):
            excluded.append(rule["id"])
            continue
        found.append(rule)

    # Keep overlapping complex candidates out of the scored set.
    if maybe:
        return "unknown", ",".join(maybe)
    if not found and excluded:
        return "inbox", "excluded by " + ",".join(excluded)
    if not found:
        return "inbox", "no matching supported rule"
    action = "archive" if any(rule["archive"] for rule in found) else "inbox"
    return action, ",".join(rule["id"] for rule in found)


def evaluate(rules, cases):
    if not isinstance(cases, list) or not cases:
        raise ValueError("expected a nonempty list of cases")
    validate(rules)
    seen = set()
    rows = []
    for case in cases:
        case_id = case.get("id") if isinstance(case, dict) else None
        if not isinstance(case_id, str) or not case_id.strip():
            raise ValueError("each case must have a nonblank string id")
        if case_id in seen:
            raise ValueError(f"duplicate case id: {case_id!r}")
        seen.add(case_id)
        critical = case.get("critical", False)
        if type(case["expected_archive"]) is not bool or type(critical) is not bool:
            raise ValueError(f"{case_id}: expected_archive and critical must be booleans")
        predicted, reason = predict(rules, case)
        expected = "archive" if case["expected_archive"] else "inbox"
        rows.append({"id": case_id, "expected": expected, "predicted": predicted,
                     "critical": critical, "reason": reason})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rules", type=Path, default=ROOT / "rules.json")
    parser.add_argument("--cases", type=Path, default=ROOT / "eval_cases.json")
    args = parser.parse_args()
    try:
        rules = json.loads(args.rules.read_text(encoding="utf-8"))
        cases = json.loads(args.cases.read_text(encoding="utf-8"))
        results = evaluate(rules, cases)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Eval input error: {error}\n")
    scored = [r for r in results if r["predicted"] != "unknown"]
    correct = sum(r["predicted"] == r["expected"] for r in scored)
    critical_missed = [
        r["id"] for r in scored
        if r["critical"] and r["expected"] == "inbox" and r["predicted"] == "archive"
    ]
    print("OFFLINE SCREENING ONLY — not verified Gmail performance")
    print(f"Scorable: {len(scored)}/{len(results)} | PASS: {correct} | FAIL: {len(scored) - correct} "
          f"| UNKNOWN: {len(results) - len(scored)}")
    for r in results:
        status = "PASS" if r["predicted"] == r["expected"] else "FAIL"
        if r["predicted"] == "unknown":
            status = "UNKNOWN"
        print(f"{status:<8} {r['id']:<27} expected={r['expected']:<7} "
              f"predicted={r['predicted']:<7} rule={r['reason']}")
    if critical_missed:
        print("WARNING: hypothetical important messages archived:", ", ".join(critical_missed))
    if len(scored) < len(results):
        print("UNKNOWN cases require Gmail-level checks and are excluded from scoring.")
    # Nonzero means deliberately-defined protection gate failed.
    return 2 if critical_missed else 0


if __name__ == "__main__":
    raise SystemExit(main())
