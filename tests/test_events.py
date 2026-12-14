import csv
import json
import unittest
from datetime import datetime

from events import ROOT, catalog, events, ical, ingest, normalize, validate


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.db = catalog()
        self.addCleanup(self.db.close)
        self.source = (ROOT / "events.csv").read_text()
        self.item = next(csv.DictReader(self.source.splitlines()))

    def push(self, *records):
        return ingest(self.db, json.dumps(records), as_json=True)

    def test_reimport(self):
        self.assertEqual(ingest(self.db, self.source)["added"], 8)
        self.assertEqual(ingest(self.db, self.source)["duplicates"], 8)
        self.assertEqual(self.push(dict(self.item, id="alias"))["duplicates"], 1)
        self.assertEqual(len(events(self.db)), 8)
        self.assertEqual(normalize("Montréal "), normalize("MONTREAL"))

    def test_rollback(self):
        self.push(self.item)
        with self.assertRaisesRegex(ValueError, "conflicts"):
            self.push(
                dict(self.item, id="new", city="London"),
                dict(self.item, end="2027-01-11"),
            )
        self.assertEqual(len(events(self.db)), 1)
        self.assertEqual(events(self.db)[0]["end"], "2027-01-10")

    def test_zone(self):
        for d, hours in [("2027-03-14", 23), ("2027-11-07", 25)]:
            e = validate(dict(self.item, start=d, end=d))
            elapsed = datetime.fromisoformat(e["endUTC"]) - datetime.fromisoformat(
                e["startUTC"]
            )
            self.assertEqual(elapsed.total_seconds(), hours * 3600)

    def test_bad(self):
        for invalid in [
            {"start": "2027-02-30"},
            {"end": "2027-01-07"},
            {"deadline": "2028-01-01"},
            {"checked": "2300-02-01"},
            {"zone": "Nonexistent"},
            {"title": "new\nline"},
            {"id": "two words"},
            {"url": "javascript:alert(1)"},
            {"mode": "Maybe"},
            {"url": "https://user:pass@example.com/"},
            {"city": 5},
        ]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.push(dict(self.item, **invalid))

    def test_calendar(self):
        self.push(dict(self.item, title="Météo," * 35, venue="A;B"))
        calendar = ical(events(self.db))
        self.assertTrue(all(len(line) <= 75 for line in calendar.split(b"\r\n")))
        text = calendar.decode().replace("\r\n ", "")
        self.assertIn("DTEND;VALUE=DATE:20270111\r\n", text)
        self.assertIn("SUMMARY:" + "Météo\\," * 35, text)
        self.assertIn("LOCATION:A\\;B", text)
        self.assertTrue(text.endswith("END:VCALENDAR\r\n"))

    def test_old_date_does_not_erase_newer_check(self):
        self.push(self.item)
        self.push(dict(self.item, checked="2026-01-01"))
        self.assertEqual(events(self.db)[0]["checked"], self.item["checked"])
