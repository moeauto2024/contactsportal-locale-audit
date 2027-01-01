# CONTACTSPORTAL Locale Audit

A dependency-free, offline command-line checker for multilingual website releases.
It helps maintainers catch broken language clusters before uploading HTML to
production: incorrect canonical URLs, missing locales, missing return links,
and mismatched alternate language targets.

This is a new, independently implemented open-source utility inspired by
multilingual publishing workflows. It does not contain CONTACTSPORTAL's
production source, provider integrations, configuration, customer data or secrets.
No network requests are made and no API keys are needed.

## Quick start

Requirements: Python 3.10+.

```sh
python3 locale_audit.py example/manifest.json
python3 locale_audit.py example/manifest.json --format json
python3 -m unittest discover -s tests -v
```

The example uses fictional URLs and local HTML snapshots. To audit your own
release, create a JSON manifest next to your HTML exports:

```json
{
  "required_languages": ["en", "es"],
  "pages": [
    {"url": "https://example.org/en/", "file": "pages/en.html"},
    {"url": "https://example.org/es/", "file": "pages/es.html"}
  ]
}
```

Each entry is the intended canonical URL and a UTF-8 HTML export. Include all
pages referenced by alternate links. The optional language list applies to
every cluster. Relative href values are resolved against the manifest URL.

## Checks

- One self-canonical URL per page, matching the manifest.
- A valid-looking HTML language declaration, one alternate per language, a
  self-referencing alternate, and presence of required locales.
- Alternate targets supplied in the manifest, target language matching (except
  x-default), reciprocal alternate links, and consistent cluster membership.

Findings are sorted and deduplicated. Exit codes: **0** clean, **1** findings,
**2** invalid input or files. JSON output can be integrated into CI systems.

## Scope and limitations

This is a static HTML release-quality check, not a web crawler or a search
engine simulator. It does not check live HTTP status, redirects, robots.txt,
sitemaps, JavaScript-rendered content, translation quality, or indexing.
Language-tag validation is syntactic, not a complete BCP 47 registry lookup.
It intentionally enforces self-canonical pages and exact locale matches;
intentional cross-canonical or incomplete snapshot sets may produce findings.
All input is local. Do not commit proprietary exports to a public repository.

## Contributing

Issues and contributions are welcome. Use synthetic HTML fixtures in bug
reports and tests; never submit production credentials, private URLs or data.
Run the test suite before opening a change.

## License

MIT. See LICENSE.
