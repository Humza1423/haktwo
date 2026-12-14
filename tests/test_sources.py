from unittest import TestCase

from events import catalog, events
from source_feed import dates, snapshot, sync, website


class SourceTests(TestCase):
    def setUp(self):
        self.db = catalog()
        self.addCleanup(self.db.close)
        self.csv = b"username,refilter_date_text,hackathon_website\nclub,May 2026,https://example.org/path\n"

    def test_windows(self):
        for raw, a, b in [
            ("May/June 2026", None, None),
            ("Friday, March 13 - Sunday, March 15, 2026", "2026-03-13", "2026-03-15"),
            ("March 7th and 8th, 2026", "2026-03-07", "2026-03-08"),
            ("18-19 April 2026", "2026-04-18", "2026-04-19"),
            ("02 Mar 2026 - 24 May 2026", "2026-03-02", "2026-05-24"),
            ("February 27 – March 1, 2026", "2026-02-27", "2026-03-01"),
            ("February 29, 2028", "2028-02-29", "2028-02-29"),
            ("March 7, 2026 - March 8, 2026", "2026-03-07", "2026-03-08"),
            ("25th & 26th September 2026", "2026-09-25", "2026-09-26"),
        ]:
            self.assertEqual(dates(raw), (a, b))
        for value in ("Feb 29, 2026", "TBA", "June 1 - May 31, 2026", "March 0, 2026"):
            with self.assertRaises(ValueError):
                dates(value)

    def test_separation(self):
        self.assertFalse(snapshot(self.db)["rows"])
        result = sync(self.db, lambda: self.csv)
        self.assertEqual((result["listings"], result["precise"]), (1, 0))
        self.assertFalse(sync(self.db, lambda: self.csv)["changed"])
        self.assertEqual(events(self.db), [])
        self.assertEqual(snapshot(self.db)["rows"][0]["host"], "example.org")

    def test_reject_bad_sync(self):
        sync(self.db, lambda: self.csv + b"camp,Jul 2026,\n")
        before = snapshot(self.db)
        for data in (
            self.csv,
            b"<html>",
            self.csv + b"club,May 2026,https://different.org",
            self.csv + b"camp,February 32 2026,",
            b"X" * 500001,
        ):
            with self.assertRaises(ValueError):
                sync(self.db, lambda data=data: data)
            self.assertEqual(before, snapshot(self.db))

    def test_domain(self):
        for s in (
            "javascript:alert(1)",
            "https://user:pw@example.com",
            "http://site.example",
            "https://[oops",
            "https://127.0.0.1/",
        ):
            self.assertEqual(website(s), "")
