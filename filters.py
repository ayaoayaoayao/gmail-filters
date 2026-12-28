"""Build an offline, reproducible Gmail filter feed using Python 3.10+."""

import argparse
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
ATOM = "http://www.w3.org/2005/Atom"
APPS = "http://schemas.google.com/apps/2006"
FIELDS = {"id", "senders", "query", "subject", "exclude_notices", "archive", "label", "category"}
# Keep literal phrases narrow: newsletters also discuss security and payments.
NOTICE_PHRASES = (
    "security alert", "security notice", "login alert", "new login", "new sign-in", "new sign in",
    "verification code", "password reset", "reset your password", "your account",
    "payment receipt", "payment failed", "your receipt", "your invoice", "billing alert",
    "安全提醒", "安全通知", "登录提醒", "异常登录", "验证码", "重置密码", "账号异常",
    "账户异常", "付款成功", "付款失败", "支付成功", "扣款通知", "账单通知", "续费提醒",
)
ADDRESS = re.compile(r"[A-Za-z0-9_.+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
ET.register_namespace("", ATOM)
ET.register_namespace("apps", APPS)


def validate(rules):
    if not isinstance(rules, list) or not rules:
        raise ValueError("Expected a nonempty list of rules")
    seen = set()
    for i, rule in enumerate(rules, 1):
        if not isinstance(rule, dict) or set(rule) - FIELDS:
            raise ValueError(f"Rule {i}: invalid structure or unknown field")
        for key in rule.keys() - {"senders", "archive", "exclude_notices"}:
            value = rule[key]
            if not isinstance(value, str) or not value.isprintable() or not value.strip():
                raise ValueError(f"Rule {i}: invalid {key}")
        name = rule.get("id", "")
        if not re.fullmatch(r"[a-z][a-z0-9-]*", name) or name in seen:
            raise ValueError(f"Rule {i}: invalid or duplicate id")
        seen.add(name)
        senders = rule.get("senders")
        if not isinstance(senders, list) or not senders or not all(
            isinstance(s, str) and ADDRESS.fullmatch(s) for s in senders
        ):
            raise ValueError(f"{name}: use a nonempty list of sender addresses")
        if len({s.lower() for s in senders}) != len(senders):
            raise ValueError(f"{name}: duplicate sender")
        if type(rule.get("archive")) is not bool:
            raise ValueError(f"{name}: archive must be true or false")
        if type(rule.get("exclude_notices", False)) is not bool:
            raise ValueError(f"{name}: exclude_notices must be true or false")
        if rule.get("exclude_notices") and "query" in rule:
            raise ValueError(f"{name}: use either exclude_notices or query")
        if ("label" in rule) == ("category" in rule) or rule.get("category", "forums") != "forums":
            raise ValueError(f"{name}: specify a label or the forums category")


def conditions(rule):
    yield "from", " OR ".join(rule["senders"])
    if "subject" in rule:
        yield "subject", rule["subject"]
    if "query" in rule:
        yield "hasTheWord", rule["query"]
    elif rule.get("exclude_notices"):
        yield "hasTheWord", " ".join(f'-subject:"{phrase}"' for phrase in NOTICE_PHRASES)


def search(rule):
    return " ".join(f"({v})" if k == "hasTheWord" else f"{k}:({v})"
                    for k, v in conditions(rule))


def render(rules, keep_inbox=False):
    validate(rules)
    feed = ET.Element(f"{{{ATOM}}}feed")

    def child(parent, name, text=None, **attrs):
        node = ET.SubElement(parent, f"{{{ATOM}}}{name}", attrs)
        node.text = text
        return node

    child(feed, "title", "Mail Filters")
    child(feed, "id", "urn:gmail-filters:rules")
    child(feed, "updated", "2026-12-23T00:00:00Z")
    child(child(feed, "author"), "name", "gmail-filters")
    for rule in rules:
        entry = child(feed, "entry")
        child(entry, "category", term="filter")
        child(entry, "title", "Mail Filter")
        child(entry, "id", "urn:gmail-filters:" + rule["id"])
        child(entry, "updated", "2026-12-23T00:00:00Z")
        child(entry, "content")
        props = dict(conditions(rule))
        if "label" in rule:
            props["label"] = rule["label"]
        else:
            props["smartLabelToApply"] = "^smartlabel_group"
        if rule["archive"] and not keep_inbox:
            props["shouldArchive"] = "true"
        for key, value in props.items():
            ET.SubElement(entry, f"{{{APPS}}}property", name=key, value=value)
    ET.indent(feed, space="  ")
    return ET.tostring(feed, encoding="utf-8", xml_declaration=True) + b"\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "rules.json")
    parser.add_argument("--output", type=Path, help="Write an XML file")
    parser.add_argument("--keep-inbox", action="store_true", help="Disable all archive actions")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true", help="Check the generated file for drift")
    group.add_argument("--preview", action="store_true", help="Print searches without writing files")
    args = parser.parse_args()
    if args.output is None and (args.keep_inbox or args.config != ROOT / "rules.json") and not args.preview:
        parser.error("Use --output for a custom configuration or inbox mode")
    target = args.output or ROOT / "filters.xml"
    if target.suffix.lower() != ".xml" or target.resolve() == args.config.resolve():
        parser.error("Output must be a separate XML file")
    try:
        rules = json.loads(args.config.read_text(encoding="utf-8"))
        data = render(rules, args.keep_inbox)
        if args.preview:
            for rule in rules:
                print(f"[{rule['id']}] {search(rule)}")
            return
        if args.check:
            if target.read_bytes() != data:
                parser.error(f"Generated XML differs from {target}")
        else:
            target.write_bytes(data)
        print(f"{target.name}: {len(rules)} rules")
    except (ValueError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
