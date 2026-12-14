import itertools
import random
from datetime import UTC, datetime, timedelta
from unittest import TestCase

from planner import schedule


class Schedule(TestCase):
    def test_pinned_optimum(self):
        rng = random.Random(29)
        for _ in range(120):
            ranges = [(i, i + rng.randint(1, 5)) for i in rng.choices(range(20), k=7)]
            pin = rng.choice(["", "1", "4"])
            days = rng.choice([0, 1, 2, 5, 7])

            def instant(day):
                return (
                    datetime(2027, 1, 1, tzinfo=UTC) + timedelta(days=day)
                ).isoformat()

            events = [
                {"id": str(i), "startUTC": instant(a), "endUTC": instant(b)}
                for i, (a, b) in enumerate(ranges)
            ]
            result = schedule(events, pin, days * 24)

            def valid(ids, pin=pin, ranges=ranges, days=days):
                return (not pin or pin in ids) and all(
                    ranges[int(a)][1] + days <= ranges[int(b)][0]
                    or ranges[int(b)][1] + days <= ranges[int(a)][0]
                    for a, b in itertools.combinations(ids, 2)
                )

            best = max(
                k
                for k in range(8)
                if any(valid(ids) for ids in itertools.combinations("0123456", k))
            )
            self.assertTrue(valid(result["keep"]))
            self.assertEqual(len(result["keep"]), best)
            self.assertEqual(len(result["excluded"]), 7 - best)
            self.assertTrue(all(result["excluded"].values()))

    def test_invalid(self):
        with self.assertRaises(ValueError):
            schedule([], hours=-24)
        with self.assertRaises(ValueError):
            schedule([], pin="missing")

    def test_touching(self):
        events = [
            {
                "id": str(i),
                "startUTC": f"2027-01-0{i}T00:00:00+00:00",
                "endUTC": f"2027-01-0{i + 1}T00:00:00+00:00",
            }
            for i in (1, 2)
        ]
        self.assertEqual(schedule(events)["keep"], ["1", "2"])
        self.assertEqual(
            schedule(events, "2", 24)["excluded"]["1"],
            [{"id": "2", "reason": "buffer"}],
        )
