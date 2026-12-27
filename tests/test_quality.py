"""Simulated catalogues only."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from urllib import error

BASE = Path(__file__).parents[1]
for part in ("core", "core/ai", "core/importer"):
    sys.path.insert(0, str(BASE / part))

import community
import discover
import gather
import quality
import themed
import themes


def row(title, note="", site="archive", lang="en", **extra):
    return dict(title=title, note=note, site=site, lang=lang, url=title, kind="video", **extra)


class Quality(unittest.TestCase):
    def test_languages(self):
        for text, expected in (("The complete guide to networks", "en"), ("Introducción al curso de redes", "es"),
                               ("Guida per il corso", ""), ("Die Welt der Computer", ""), ("Un guide pour apprendre", "")):
            self.assertEqual(quality.language(text), expected)
        for text in ("中文", "Курс", "한국"):
            self.assertFalse(quality.useful(row("Linux guide", text)))

    def test_material(self):
        for title in ("Conference proceedings", "A doctoral thesis", "AMA", "Livestream", "Podcast S2E15",
                      "1970s advertising film", "Closing keynote", "Draft"):
            self.assertFalse(quality.useful(row(title)), title)
        self.assertTrue(quality.useful(row("Writing course", "How to draft a contract")))
        self.assertFalse(quality.useful(row("Docker", "This paper presents a study")))
        for text in ("Early draft", "Code examples for the book", "Udemy course", "A blog on learning", "Curated list of courses",
                     "Fixtures for labs", "App for learning French", "Awesome courses", "Companion code for the book"):
            self.assertFalse(quality.useful(row("Linux tutorial", text, "github", "")), text)
        self.assertTrue(quality.useful(row("Observability", "Labs and exercises to help you learn", "github", "")))

    def test_library(self):
        pages = [dict(title=x) for x in ("Latin/Docker", "Docker/Intro", "Docker/Setup")]
        with patch.object(discover, "_wikimedia", return_value={"query": {"search": pages}}):
            rows = themed._library("wikibooks", "en", [themes.THEMES["docker"]])
        self.assertEqual([x["title"] for x in rows], ["Docker"])

    def test_context_even_for_articles(self):
        for key, title, note in (("ansible", "Ansible", "A fictional device"), ("jenkins", "Pat Jenkins", "A biography"),
                                 ("terraform", "Terraform", "Land in a virtual world")):
            item = row(title, note, "wikipedia", theme_id=key)
            self.assertEqual(themed.score(item, themes.read(key).units[0]), 0)
        self.assertTrue(themed.score(row("Ansible playbooks", "Automate Linux servers"), themes.read("ansible").units[0]))

    def test_shortlist(self):
        unit = themes.read("docker").units[0]
        rows = [row("Docker conference " + str(i), value=1) for i in range(5)]
        self.assertEqual(len(themed.select(rows, unit, "es", [])), 2)
        self.assertFalse(quality.useful(row("FOSDEM 2016 Docker storage")))
        self.assertTrue(quality.talk(row("GopherCon concurrency patterns")))
        self.assertFalse(quality.useful(row("PyCon introduction to Python 2")))
        rows += [row("Docker lesson " + str(i), value=1) for i in range(10)]
        rows += [row("Docker guide", value=1), row("Docker course", value=1)]
        selected = themed.select(rows, unit, "es", [])
        self.assertEqual(len(selected), 8)
        self.assertEqual([x["title"] for x in selected[:2]], ["Docker course", "Docker guide"])

    def test_specific_requests(self):
        for query, match, generic in (("docker multi-stage", "Docker multi-stage builds", "Docker multi-cloud"),
                                      ("copias de postgresql", "PostgreSQL backup", "PostgreSQL"),
                                      ("pruebas de carga con k6 para apis rest", "k6 guide", "REST API")):
            unit = themes.read(query).units[0]
            rows = [row(generic + " course " + str(n), value=1) for n in range(9)]
            notices = []
            self.assertEqual(len(themed.select(rows, unit, "es", notices)), 3)
            self.assertTrue(notices)
            rows.append(row(match, value=.5))
            self.assertEqual(themed.select(rows, unit, "es", [])[0]["title"], match)

    def test_limits_are_visible(self):
        with patch.object(themed, "_archive", return_value=[row("Docker guide " + str(i)) for i in range(10)]), \
             patch.object(themed, "_github", side_effect=error.HTTPError("u", 429, "", {}, None)), \
             patch.object(themed, "_videos", return_value=[]), patch.object(themed, "_articles", return_value=[]), \
             patch.object(themed, "_library", return_value=[]):
            found = gather.seek("docker", kinds=["free"], learn=None)
        self.assertEqual(len(found["groups"]["free"]), 8)
        self.assertIn("GitHub", " ".join(found["notices"]))
        for reply in ((429, {}), (200, {"backoff": 20})):
            _, notices = community.tagged([themes.THEMES["docker"]], transport=lambda url: reply)
            self.assertIn("esperar", " ".join(notices))

    def test_empty_compound_search(self):
        def archive(unit):
            return [] if len(unit) > 1 else [row("Docker course " + str(i)) for i in range(10)]
        with patch.object(themed, "_archive", archive), patch.object(themed, "_github", return_value=[]), \
             patch.object(themed, "_videos", return_value=[]), patch.object(themed, "_articles", return_value=[]), \
             patch.object(themed, "_library", return_value=[]):
            found = gather.seek("docker multi-stage", kinds=["free"], learn=None)
        self.assertEqual(len(found["groups"]["free"]), 3)
        self.assertIn("específico", " ".join(found["notices"]))

    def test_main_subject(self):
        rows = [dict(row(title, site="wikibooks"), ref=title) for title in ("Classical mythology", "Classical guitar")]
        with patch.dict(discover.SEARCH, {"wikibooks": lambda *args: rows, "archive": lambda *args: []}, clear=True):
            result = discover.search("guitarra clásica", said=[["guitarra", "clásica"], ["classical", "guitar"]])
        self.assertEqual([x["title"] for x in result["results"]], ["Classical guitar"])

    def test_ordinary_words_and_symbols(self):
        for title in ("Abstract algebra", "Design of algorithms course", "Geometry with π", "Silicon and its uses"):
            self.assertTrue(quality.useful(row(title)))
            self.assertFalse(quality.talk(row(title)))

    def test_backoff_stops_next_tag(self):
        with patch.object(community, "_fetch", return_value=(429, {})) as fetch:
            found = themed.search(themes.read("docker, git").units, kinds=["community"])
        self.assertIn("Stack Exchange", " ".join(found["notices"]))
        self.assertEqual(fetch.call_count, 1)

    def test_specific_duplicate_wins(self):
        unit = themes.read("docker multi-stage").units[0]
        rows = [row("Docker course", value=1), row("Docker course", "Multi-stage builds", value=1)]
        self.assertEqual(themed.select(rows, unit, "es", []), rows[1:])

    def test_no_early_retry(self):
        problem = error.HTTPError("u", 429, "", {"Retry-After": "9"}, None)
        with patch.object(discover._opener, "open", side_effect=problem), patch.object(discover.time, "sleep") as sleep:
            with self.assertRaises(error.HTTPError):
                discover._get("https://archive.org/a")
            sleep.assert_not_called()

    def test_recovered_lessons(self):
        for item in (row("Git basics", "A PWA for Git and GitHub concepts", "github", ""),
                     row("Database management system lab", "A course on databases", "github"),
                     row("Top Shell Tips", "A tricky interview question"),
                     row("Shell Episode 000", "This episode covers redirection"),
                     row("Infrastructure with Terraform", "FOSDEM 2019 best practices"),
                     row("Elasticsearch for search", "FOSDEM 2018"),
                     row("When to use indexes", "FOSDEM 2019"),
                     row("Arduino motor control · Engineering Projects", site="wikiversity")):
            self.assertTrue(quality.useful(item), item)
        for title in ("Interview with a developer", "Episode 42", "FOSDEM 2018 upcoming features",
                      "FOSDEM 2018 introduction to new features"):
            self.assertFalse(quality.useful(row(title)), title)
        film = row("1965 computer science film", site="peertube")
        self.assertFalse(quality.useful(film))
        self.assertTrue(quality.useful(film, "history of computing"))

    def test_catalogue_noise(self):
        for title in ("Letters [typescript]", "Assembly lines #128", "Conference on Lanyrd",
                      "[EuroPython 2018] Workshop", "[Tech Days 2021] Python", "Conferenza 2020",
                      "Machine learning model for classification", "Risk assessment for SMEs using machine learning",
                      "Automation for factories using sensors", "A model for networks", "Results of a research project",
                      "Introdução ao Linux", "Einführung in Linux", "Cours de programmation", "Corso della scuola"):
            self.assertFalse(quality.useful(row(title)), title)
        for title in ("Comic Book Database", "Ansible MacBook", "DevOps README.md", "DevOps reading list"):
            self.assertFalse(quality.useful(row(title, "Learn with this guide", "github")), title)
        for lead in ("It is a retail company", "It is an American finance magazine",
                     "It is a non-profit education service", "Es una ONG"):
            self.assertFalse(quality.useful(row("Personal Finance", lead, "wikipedia")), lead)
        self.assertTrue(quality.useful(row("Finance", "It is a discipline. The publisher is a company.", "wikipedia")))

    def test_wiki_chapters(self):
        pages = [dict(title=name + "/Arduino motors") for name in
                 ("Scouting", "Student Projects", "Punjabi", "WikiJournal of Medicine", "Engineering Projects")]
        with patch.object(discover, "_wikimedia", return_value={"query": {"search": pages}}):
            for rows in (discover._wiki("wikibooks")(["Arduino"], "en"),
                         themed._library("wikibooks", "en", [themes.Theme("arduino", "Arduino", "Arduino", ("arduino",))])):
                self.assertEqual([x["title"] for x in rows], ["Arduino motors · Engineering Projects"])
                self.assertTrue(rows[0]["url"].endswith("Engineering_Projects/Arduino_motors"))

    def test_product_is_required(self):
        for query, product, noise in (("opentofu modules testing", "OpenTofu", "Software testing guide"),
                                      ("copias de seguridad de postgresql", "PostgreSQL", "VPS backup guide"),
                                      ("opnsense firewall", "OPNsense", "IPCop firewall guide")):
            def archive(unit):
                self.assertEqual(len(themed._themes(unit)), 1)
                self.assertIn(product.lower(), themed._query_names(themed._themes(unit)[0]))
                return [row(noise), row(product + " guide")]
            with patch.object(themed, "_archive", archive), patch.object(themed, "_github", return_value=[]), \
                 patch.object(themed, "_videos", return_value=[]), patch.object(themed, "_articles", return_value=[]), \
                 patch.object(themed, "_library", return_value=[]):
                found = themed.search(themes.read(query).units, kinds=["free"])
            self.assertEqual([x["title"] for x in found["free"]], [product + " guide"])

    def test_detail_and_alias_notices(self):
        unit = themes.read("devops linux ci cd platform engineer").units[-1]
        self.assertFalse(themed._specific(unit))
        notices = []
        themed.select([row("Platform Engineering handbook", value=1)], unit, "es", notices)
        self.assertEqual(notices, [])
        unit = themed._focus(themes.read("Prometheus alertas").units[0])
        themed.select([], unit, "es", notices)
        self.assertEqual(notices, [])
        rows = [row("Prometheus guide", value=1)]
        themed.select(rows, unit, "es", notices)
        self.assertIn(themes.said(unit, "es"), notices[0])
        self.assertIn("general", notices[0])
        for i in range(3):
            rows.append(row("Prometheus alerts tutorial " + str(i), value=1))
        self.assertEqual(themed.select(rows, unit, "es", []), rows[1:])

    def test_learning_before_project_reports(self):
        report = dict(row("DevOps for Trustworthy Smart IoT Systems", value=1), kind="book")
        guide = row("DevOps guide", value=1)
        self.assertEqual(themed.select([report, guide], themes.read("devops").units[0], "en", [])[0], guide)
        self.assertFalse(quality.useful(row("Simplification of operations using cloud and DevOps")))
        self.assertFalse(quality.useful(row("PDX DevOps 2017 - Failure: How to benefit from it")))

    def test_general_books_when_specific_results_are_scarce(self):
        for subject, words in (("Bash", ["scripting", "sysadmins"]), ("Watercolor", ["painting"])):
            def archive(terms, lang):
                titles = [subject + " guide " + str(i) for i in range(4)] + ["Other guide"] if len(terms)==1 else [" ".join(terms) + " course"]
                return [row(t, ref=t) for t in titles]
            with patch.dict(discover.SEARCH, {"archive": archive}, clear=True):
                found = discover.search(" ".join([subject, *words]), "en")
            self.assertEqual(len(found["results"]), 5)
            self.assertIn("course", found["results"][0]["title"])
        rows = [row("Linux guide " + str(i), value=1) for i in range(5)]
        self.assertEqual(themed.select(rows, themes.read("LPIC-1").units[0], "es", []), rows)
