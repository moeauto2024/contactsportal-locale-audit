"""Offline multilingual HTML link auditor. Python 3.10+; no dependencies."""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

# A deliberately conservative syntax check, not a complete BCP 47 registry.
LANG = re.compile(r"^[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*$")


@dataclass(frozen=True)
class Finding:
    url: str
    code: str
    detail: str


@dataclass
class Page(HTMLParser):
    url: str
    lang: str = ""
    canonical: list[str] = field(default_factory=list)
    alternatives: dict[str, list[str]] = field(default_factory=dict)
    problems: list[Finding] = field(default_factory=list)

    def __post_init__(self):
        HTMLParser.__init__(self, convert_charrefs=True)

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "html":
            self.lang = (values.get("lang") or "").strip().lower()
        if tag != "link":
            return
        rel = set((values.get("rel") or "").lower().split())
        href = (values.get("href") or "").strip()
        if "canonical" in rel:
            self.canonical.append(urljoin(self.url, href) if href else "")
        if "alternate" in rel and "hreflang" in values:
            language = (values.get("hreflang") or "").strip().lower()
            self.alternatives.setdefault(language, []).append(
                urljoin(self.url, href) if href else ""
            )


def web_url(value):
    parsed = urlsplit(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc) and not parsed.fragment


def audit(manifest: Path) -> list[Finding]:
    config = json.loads(manifest.read_text(encoding="utf-8"))
    required = config.get("required_languages", [])
    entries = config.get("pages")
    if not isinstance(required, list) or not all(
        isinstance(x, str) and LANG.fullmatch(x) and x.lower() != "x-default"
        for x in required
    ):
        raise ValueError("required_languages must contain language tags")
    required = {x.lower() for x in required}
    if not isinstance(entries, list) or not entries:
        raise ValueError("pages must be a non-empty list")
    root = manifest.parent.resolve()
    pages: dict[str, Page] = {}
    findings: list[Finding] = []

    for entry in entries:
        url = entry["url"]
        if not isinstance(url, str) or not web_url(url) or url in pages:
            raise ValueError("Each page needs a distinct HTTP(S) URL without a fragment")
        path = (root / entry["file"]).resolve()
        if not path.is_relative_to(root):
            raise ValueError("HTML files must stay within the manifest directory")
        if not path.is_file():
            raise ValueError(f"Missing HTML for {url}")
        page = Page(url)
        page.feed(path.read_text(encoding="utf-8"))
        page.close()
        pages[url] = page

    def add(url, code, detail):
        findings.append(Finding(url, code, detail))

    for url, page in sorted(pages.items()):
        if not page.lang or not LANG.fullmatch(page.lang):
            add(url, "HTML_LANG_INVALID", "Missing or invalid html lang")
        if len(page.canonical) != 1:
            add(url, "CANONICAL_COUNT", f"Expected one canonical link, found {len(page.canonical)}")
        elif page.canonical[0] != url:
            add(url, "CANONICAL_MISMATCH", "Canonical does not match the manifest URL")
        for code in sorted(required - page.alternatives.keys()):
            add(url, "LANGUAGE_MISSING", f"Missing alternate for {code}")
        if page.lang and page.alternatives.get(page.lang) != [url]:
            add(url, "SELF_REFERENCE", f"Expected exactly one self-alternate for {page.lang}")
        for language, targets in sorted(page.alternatives.items()):
            if language != "x-default" and not LANG.fullmatch(language):
                add(url, "HREFLANG_INVALID", f"Invalid hreflang: {language!r}")
            if len(targets) != 1:
                add(url, "HREFLANG_DUPLICATE", f"Multiple alternates for {language}")
            for target in targets:
                if not web_url(target):
                    add(url, "TARGET_INVALID", f"Invalid alternate URL for {language}")
                    continue
                other = pages.get(target)
                if other is None:
                    add(url, "TARGET_NOT_IN_MANIFEST", f"Alternate not supplied: {language} -> {target}")
                    continue
                if language != "x-default" and other.lang != language:
                    add(url, "LANGUAGE_MISMATCH", f"{language} points to a page with html lang {other.lang!r}")
                if page.lang and other.alternatives.get(page.lang) != [url]:
                    add(url, "RETURN_LINK_MISSING", f"{target} does not link back as {page.lang}")
                for group_language, group_targets in page.alternatives.items():
                    if other.alternatives.get(group_language) != group_targets:
                        add(url, "GROUP_MISMATCH", f"Alternate set differs at {target} for {group_language}")
    return sorted(set(findings), key=lambda x: (x.url, x.code, x.detail))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="JSON file listing URLs and local HTML exports")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args(argv)
    try:
        findings = audit(args.manifest)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"Input error: {exc}", file=sys.stderr)
        return 2
    if args.format == "json":
        print(json.dumps({"findings": [asdict(x) for x in findings],
                          "count": len(findings)}, indent=2, ensure_ascii=False))
    else:
        for item in findings:
            print(f"{item.code}: {item.url} | {item.detail}")
        print(f"{len(findings)} finding(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
