"""Checks on official documentation metadata, links, and copy permissions."""
from pathlib import Path
import sys
import unittest

BASE = Path(__file__).parents[1]
for part in ("core", "core/ai", "core/importer"):
    sys.path.insert(0, str(BASE / part))

import discover
import official


class OfficialDocs(unittest.TestCase):
    def test_docs_entries_are_well_formed(self):
        seen = set()
        for item in official.DOCS:
            with self.subTest(item["id"]):
                self.assertNotIn(item["id"], seen)
                seen.add(item["id"])
                self.assertTrue(item["url"].startswith("https://"))
                if item["copy"]:
                    self.assertTrue(item["licence"])
                    self.assertTrue(item["terms"].startswith("https://"))

    def test_places_and_source_consistency(self):
        docs_ids = {item["id"] for item in official.DOCS}
        self.assertEqual(official.REPOS, frozenset(official.SOURCE.values()))
        for ident, (es, en, url) in official.PLACES.items():
            with self.subTest(ident):
                self.assertTrue(es and en)
                self.assertTrue(url.startswith("https://"))
        for ident, ref in official.SOURCE.items():
            with self.subTest(ident):
                self.assertTrue(ident in docs_ids or ident in official.PLACES)
                self.assertTrue(discover._REF["github"].fullmatch(ref))
                if ident in official.PLACES:
                    self.assertIn(ident, official._LICENCE)
                    licence, terms = official._LICENCE[ident]
                    self.assertTrue(licence and terms.startswith("https://"))

    def test_of_resolves_copy_and_link_only(self):
        copy_rows = {r["id"]: r for r in official.of(["kubernetes", "rabbitmq", "typescript", "duckdb", "restic", "svelte"])}
        for ident in ("kubernetes", "rabbitmq", "typescript", "duckdb", "restic", "svelte"):
            with self.subTest(ident):
                row = copy_rows[ident]
                self.assertTrue(row["copy"])
                self.assertEqual(row["site"], "github")
                self.assertEqual(row["ref"], official.SOURCE[ident])
        link_rows = {r["id"]: r for r in official.of(["terraform", "freebsd", "nixos", "vault", "zabbix", "godot"])}
        for ident in ("terraform", "freebsd", "nixos", "vault", "zabbix", "godot"):
            with self.subTest(ident):
                row = link_rows[ident]
                self.assertFalse(row["copy"])
                self.assertNotIn("ref", row)
                self.assertTrue(row["url"].startswith("https://"))
        self.assertEqual(official.of(["nonexistent-doc-id"]), [])

    def test_of_respects_language(self):
        es_row = official.of(["freebsd"], lang="es")[0]
        en_row = official.of(["freebsd"], lang="en")[0]
        self.assertEqual(es_row["title"], "Manual de FreeBSD")
        self.assertEqual(en_row["title"], "FreeBSD Handbook")

    def test_match_finds_known_topics(self):
        self.assertEqual([r["id"] for r in official.match("Prometheus")], ["prometheus"])
        self.assertEqual([r["id"] for r in official.match("Red Hat")], ["redhat"])
        self.assertEqual(official.match(""), [])
        self.assertEqual(official.match("carpintería"), [])


if __name__ == "__main__":
    unittest.main()
