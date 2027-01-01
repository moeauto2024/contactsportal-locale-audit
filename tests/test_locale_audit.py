import json
import tempfile
import unittest
from pathlib import Path
from locale_audit import audit, main


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.manifest = self.root / "manifest.json"
        config = {"required_languages": ["en", "es"], "pages": [
            {"url": f"https://example.org/{lang}/", "file": f"{lang}.html"}
            for lang in ("en", "es")]}
        self.manifest.write_text(json.dumps(config), encoding="utf-8")
        for lang in ("en", "es"):
            (self.root / f"{lang}.html").write_text(
                f'<html lang="{lang}"><head>'
                f'<link rel="canonical" href="/{lang}/">'
                '<link rel="alternate" hreflang="en" href="/en/">'
                '<link rel="alternate" hreflang="es" href="/es/">'
                '</head></html>', encoding="utf-8")

    def codes(self):
        return {f.code for f in audit(self.manifest)}

    def replace(self, lang, old, new):
        path = self.root / f"{lang}.html"
        path.write_text(path.read_text().replace(old, new), encoding="utf-8")

    def test_clean(self):
        self.assertEqual(self.codes(), set())

    def test_missing_language_and_return_link(self):
        self.replace("es", '<link rel="alternate" hreflang="en" href="/en/">', "")
        self.assertTrue({"LANGUAGE_MISSING", "RETURN_LINK_MISSING", "GROUP_MISMATCH"} <= self.codes())

    def test_canonical_mismatch(self):
        self.replace("en", 'rel="canonical" href="/en/"', 'rel="canonical" href="/es/"')
        self.assertIn("CANONICAL_MISMATCH", self.codes())

    def test_duplicate(self):
        self.replace("en", "</head>", '<link rel="alternate" hreflang="en" href="/en/"></head>')
        self.assertIn("HREFLANG_DUPLICATE", self.codes())

    def test_missing_target(self):
        self.replace("en", 'hreflang="es" href="/es/"', 'hreflang="es" href="/unknown/"')
        self.assertIn("TARGET_NOT_IN_MANIFEST", self.codes())

    def test_language_mismatch(self):
        self.replace("es", 'lang="es"', 'lang="fr"')
        self.assertIn("LANGUAGE_MISMATCH", self.codes())

    def test_reject_outside_path(self):
        config = json.loads(self.manifest.read_text())
        config["pages"][0]["file"] = "../outside.html"
        self.manifest.write_text(json.dumps(config))
        with self.assertRaises(ValueError):
            audit(self.manifest)

    def test_x_default(self):
        for lang in ("en", "es"):
            self.replace(lang, "</head>", '<link rel="alternate" hreflang="x-default" href="/en/"></head>')
        self.assertEqual(self.codes(), set())

    def test_invalid_language(self):
        self.replace("en", 'lang="en"', 'lang="en_US"')
        self.assertIn("HTML_LANG_INVALID", self.codes())

    def test_cli_status(self):
        self.assertEqual(main([str(self.manifest), "--format", "json"]), 0)
        self.replace("en", 'rel="canonical" href="/en/"', 'rel="canonical" href="/es/"')
        self.assertEqual(main([str(self.manifest)]), 1)
        self.assertEqual(main([str(self.root / "missing.json")]), 2)


if __name__ == "__main__":
    unittest.main()
