"""Minimal, conservative, offline Gmail-filter *screening* evaluation.

Important: this is NOT a Gmail query parser, and it cannot certify actual Gmail
classification. Complex `query` conditions are marked UNKNOWN instead of guessed.
No network/API access, no file writes, and no third-party dependencies.
"""

import argparse
import json
from pathlib import Path


def predict(rules, case):
    sender = case["from"].lower()
    subject = case.get("subject", "").casefold()
    found = []
    maybe = []

    for rule in rules:
        if sender not in {address.lower() for address in rule["senders"]}:
            continue
        if "subject" in rule and rule["subject"].casefold() not in subject:
            continue
        # Never claim to emulate Gmail hasTheWord, boolean operators or exclusions.
        if "query" in rule:
            maybe.append(rule["id"])
        else:
            found.append(rule)

    # A complex-query candidate could coexist with a certain result and alter
    # actions/labels. Prefer unresolved over misleading confidence.
    if maybe:
        return "unknown", ",".join(maybe)
    if not found:
        return "inbox", "no matching supported rule"
    if any(rule.get("archive") for rule in found):
        return "archive", ",".join(rule["id"] for rule in found)
    return "inbox", ",".join(rule["id"] for rule in found)


def evaluate(rules, cases):
    rows = []
    for case in cases:
        predicted, reason = predict(rules, case)
        expected = "archive" if case["expected_archive"] else "inbox"
        rows.append({"id": case["id"], "expected": expected, "predicted": predicted,
                     "critical": bool(case.get("critical", False)), "reason": reason})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rules", type=Path, default=Path("rules.json"))
    parser.add_argument("--cases", type=Path, default=Path(__file__).with_name("eval_cases.json"))
    args = parser.parse_args()
    rules = json.loads(args.rules.read_text(encoding="utf-8"))
    cases = json.loads(args.cases.read_text(encoding="utf-8"))
    results = evaluate(rules, cases)
    scored = [r for r in results if r["predicted"] != "unknown"]
    correct = sum(r["predicted"] == r["expected"] for r in scored)
    critical_missed = [r for r in scored if r["critical"] and r["expected"] == "inbox" and r["predicted"] == "archive"]
    print("OFFLINE SCREENING ONLY — not verified Gmail performance")
    print(f"Scorable: {len(scored)}/{len(results)} | matches: {correct}/{len(scored)} | critical simulated misses: {len(critical_missed)}")
    for r in results:
        status = "UNVERIFIED" if r["predicted"] == "unknown" else "PASS" if r["predicted"] == r["expected"] else "FAIL"
        print(f"{status:<10} {r['id']:<27} expected={r['expected']:<7} predicted={r['predicted']:<7} rule={r['reason']}")
    if critical_missed:
        print("WARNING: hypothetical important messages archived:", ", ".join(r["id"] for r in critical_missed))
    if any(r["predicted"] == "unknown" for r in results):
        print("UNVERIFIED cases require Gmail-level checks; do not add them to pass-rate denominator.")
    # Nonzero means deliberately-defined protection gate failed.
    return 2 if critical_missed else 0


if __name__ == "__main__":
    raise SystemExit(main())
