"""Company careers pages: finding them (offline, with the network faked) and merging the shared list
into yours."""

import socket
import unittest
import urllib.error
from unittest import mock

from jobalert import net, profile
from jobalert.sources import discover


class Slugs(unittest.TestCase):
    def test_likely_ids(self):
        ids = discover.slugs("Brain Station 23 Ltd")
        for want in ("brainstation23", "brain-station-23", "brainstation-23", "brainstation23ltd"):
            self.assertIn(want, ids)

    def test_never_one_word_of_a_longer_name(self):
        self.assertNotIn("brain", discover.slugs("Brain Station 23"))

    def test_bracketed_text_ignored(self):
        self.assertEqual(discover.slugs("Cefalo (Bangladesh)")[0], "cefalo")


class Addresses(unittest.TestCase):
    def test_careers_pages(self):
        for url in ("https://career.cefalo.com", "https://example.com/careers/", "https://example.com/join-us",
                    "https://example.com/jobs"):
            self.assertTrue(discover._careers_page(url), url)
        for url in ("https://example.com/about", "https://example.com/blog/careers-advice-for-you"):
            self.assertFalse(discover._careers_page(url), url)

    def test_board_home_from_any_link(self):
        self.assertEqual(discover._ats_home("https://jobs.lever.co/acme/123-abc/apply", "lever"),
                         "https://jobs.lever.co/acme")
        self.assertEqual(discover._ats_home("https://acme.recruitee.com/o/qa-engineer", "recruitee"),
                         "https://acme.recruitee.com/")

    def test_name_from_website(self):
        self.assertEqual(discover.company_name("https://www.brainstation-23.com"), "Brainstation 23")
        self.assertEqual(discover.company_name("https://careers.acme.io/jobs"), "Acme")


class FromWebsite(unittest.TestCase):
    """The website's links are faked; a page "works" when it is in POSTINGS."""

    PAGES = {
        "https://acme.com": '<a href="/about">About</a> <a href="/careers">Careers</a>',
        "https://acme.com/careers": '<a href="https://jobs.lever.co/acme/123/apply">Open roles</a>',
    }
    POSTINGS = {"https://jobs.lever.co/acme": 3, "https://acme.com/careers": 1}

    def fake_get(self, url, **_):
        if url not in self.PAGES:
            raise urllib.error.HTTPError(url, 404, "Not Found", None, None)
        return self.PAGES[url]

    def fake_fetch(self, c):
        return [{"title": f"Job {i}"} for i in range(self.POSTINGS.get(c["url"].rstrip("/"), 0))]

    def find(self, query):
        with mock.patch.object(discover, "http_get", self.fake_get), \
             mock.patch.object(discover, "fetch_company", self.fake_fetch):
            return discover.find(query)

    def test_follows_careers_page_to_its_hiring_system(self):
        found = self.find("acme.com")
        self.assertEqual(found[0]["url"], "https://jobs.lever.co/acme")
        self.assertEqual(found[0]["type"], "lever")
        self.assertEqual(found[0]["jobs"], 3)
        self.assertEqual(found[0]["name"], "Acme")

    def test_plain_page_needs_postings(self):
        self.POSTINGS = {"https://jobs.lever.co/acme": 3}
        self.assertEqual([f["url"] for f in self.find("https://acme.com")], ["https://jobs.lever.co/acme"])

    def test_linked_board_counts_without_openings(self):
        self.POSTINGS = {}
        self.assertEqual([f["url"] for f in self.find("acme.com")], ["https://jobs.lever.co/acme"])

    def test_hiring_system_link_checked_directly(self):
        found = self.find("https://jobs.lever.co/acme/123/apply")
        self.assertEqual([f["url"] for f in found], ["https://jobs.lever.co/acme"])

    def test_nothing_found(self):
        self.assertEqual(self.find("https://nothing-here.com"), [])

    def test_empty_query(self):
        with self.assertRaises(ValueError):
            discover.find("  ")


class SharedList(unittest.TestCase):
    DIRECTORY = [
        {"name": "Acme Ltd", "url": "https://acme.com/careers", "type": "html"},
        {"name": "Bolt", "url": "https://jobs.lever.co/bolt", "type": "lever"},
        {"name": "Cosmos", "url": "https://cosmos.io/jobs", "type": "html"},
        {"name": "Global Co", "url": "https://jobs.ashbyhq.com/global", "type": "ashby", "board": "global"},
    ]

    def merge(self, current, removed=(), remote=True):
        with mock.patch.object(profile, "catalog", lambda: {"companies": self.DIRECTORY}):
            return profile.company_list(current, removed, remote)

    def names(self, companies):
        return [c["name"] for c in companies]

    def test_directory_added(self):
        merged = self.merge([])
        self.assertEqual(self.names(merged), ["Acme Ltd", "Bolt", "Cosmos", "Global Co"])
        self.assertTrue(all(c["directory"] and c["enabled"] for c in merged))

    def test_your_own_kept_and_not_duplicated(self):
        mine = [{"name": "ACME ltd", "url": "https://acme.com/jobs", "type": "html"},
                {"name": "Bolt Tech", "url": "https://www.jobs.lever.co/bolt/", "type": "lever"}]
        merged = self.merge(mine)
        self.assertEqual(self.names(merged), ["ACME ltd", "Bolt Tech", "Cosmos", "Global Co"])

    def test_removed_stay_out(self):
        self.assertNotIn("Cosmos", self.names(self.merge([], removed=["cosmos"])))

    def test_paused_stay_paused(self):
        before = self.merge([])
        before[1]["enabled"] = False
        after = {c["name"]: c["enabled"] for c in self.merge(before)}
        self.assertFalse(after["Bolt"])
        self.assertTrue(after["Acme Ltd"])

    def test_global_only_with_remote(self):
        self.assertNotIn("Global Co", self.names(self.merge([], remote=False)))

    def test_shared_list_is_valid(self):
        from jobalert.config import validate_company
        for c in profile.catalog()["companies"]:
            validate_company(c)


class PermanentErrors(unittest.TestCase):
    def http(self, code):
        return urllib.error.HTTPError("https://x", code, "", None, None)

    def test_not_retried(self):
        self.assertTrue(net._permanent(self.http(404)))
        self.assertTrue(net._permanent(self.http(403)))
        self.assertTrue(net._permanent(urllib.error.URLError(socket.gaierror(11001, "getaddrinfo failed"))))

    def test_retried(self):
        self.assertFalse(net._permanent(self.http(429)))
        self.assertFalse(net._permanent(self.http(503)))
        self.assertFalse(net._permanent(urllib.error.URLError(TimeoutError())))
        self.assertFalse(net._permanent(TimeoutError()))


if __name__ == "__main__":
    unittest.main()
