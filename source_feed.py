"""Opt-in reader for Nathan Yan and Adam Issa's public event-date sheet."""

import csv
import hashlib
import io
import json
import re
from datetime import UTC, date, datetime
from urllib.parse import urlsplit
from urllib.request import urlopen

SHEET = "https://docs.google.com/spreadsheets/d/1tTwaqPNF0rjaEaJx6FrzE-N5zAY_2_nv8soSo785nDs"
GID = "1190787516"
FEED = SHEET + "/gviz/tq?tqx=out:csv&gid=" + GID + "&range=A1:C502"
FIELDS = ["username", "refilter_date_text", "hackathon_website"]
MONTHS = [
    "jan",
    "feb",
    "mar",
    "apr",
    "may",
    "jun",
    "jul",
    "aug",
    "sep",
    "oct",
    "nov",
    "dec",
]
MONTH = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"


def dates(raw):
    """Accept explicit English ranges. Leave month-only entries unexpanded."""
    s = re.sub(
        r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
        "",
        raw.lower(),
    )
    s = re.sub(r"(?<=\d)(?:st|nd|rd|th)\b", "", s)
    s = " ".join(s.replace(",", " ").split())
    s = re.sub(r"\s*(?:[–—&-]|\b(?:to|and)\b)\s*", "-", s)
    if re.fullmatch(rf"{MONTH}(?:/{MONTH})? 20\d\d", s):
        return None, None
    if m := re.fullmatch(rf"(\d{{1,2}})-(\d{{1,2}}) ({MONTH}) (20\d\d)", s):
        a, b, month, year = m.groups()
        s = f"{month} {a}-{b} {year}"
    if m := re.fullmatch(
        rf"(\d{{1,2}}) ({MONTH}) (20\d\d)-(\d{{1,2}}) ({MONTH}) (20\d\d)", s
    ):
        a, ma, ya, b, mb, yb = m.groups()
        s = f"{ma} {a} {ya}-{mb} {b} {yb}"
    m = re.fullmatch(
        rf"({MONTH}) (\d{{1,2}})(?:(?: (20\d\d))?-(?:({MONTH}) )?(\d{{1,2}}))? (20\d\d)",
        s,
    )
    if not m:
        raise ValueError("Unrecognized source date")
    ma, a, ya, mb, b, yb = m.groups()
    start = date(int(ya or yb), MONTHS.index(ma[:3]) + 1, int(a))
    end = date(int(yb), MONTHS.index((mb or ma)[:3]) + 1, int(b or a))
    if start > end:
        raise ValueError("Reversed source range")
    return start.isoformat(), end.isoformat()


def website(value):
    """Only retain a public-looking HTTPS hostname. Never follow event links."""
    try:
        u = urlsplit(value)
        if (
            u.scheme == "https"
            and u.username is None
            and u.port in (443, None)
            and re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z]{2,63}", u.hostname or "")
        ):
            return u.hostname.removeprefix("www.")
    except ValueError:
        pass
    return ""


def download():
    with urlopen(FEED, timeout=12) as response:
        if response.headers.get_content_type() != "text/csv":
            raise ValueError("Expected CSV")
        return response.read(500001)


def ensure(db):
    db.execute(
        "CREATE TABLE IF NOT EXISTS source_snapshot(id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL)"
    )


def snapshot(db):
    ensure(db)
    row = db.execute("SELECT body FROM source_snapshot WHERE id=1").fetchone()
    data = json.loads(row[0]) if row else {"rows": [], "fetched": None}
    return dict(data, source=SHEET + "/edit#gid=" + GID)


def sync(db, fetch=download):
    raw = fetch()
    if len(raw) > 500000:
        raise ValueError("Source response too large")
    lines = csv.reader(io.StringIO(raw.decode("utf-8-sig")), strict=True)
    if next(lines, None) != FIELDS:
        raise ValueError("Source columns changed")
    rows = {}
    for i, line in enumerate(lines, 2):
        if not any(line):
            continue
        if i > 501 or len(line) != 3:
            raise ValueError("Source shape changed")
        org, label, url = [s.strip() for s in line]
        if not re.fullmatch(r"[a-zA-Z0-9_.]{1,64}", org) or len(label) > 96:
            raise ValueError(f"Unexpected source row {i}")
        try:
            start, end = dates(label)
        except ValueError as err:
            raise ValueError(f"Check dates in row {i}") from err
        row = {
            "org": org,
            "label": label,
            "start": start,
            "end": end,
            "host": website(url),
        }
        key = (org.lower(), start or label.lower())
        if key in rows and rows[key][0] != row:
            raise ValueError(f"Conflicting source row {i}")
        rows.setdefault(key, (row, i))
    if not rows:
        raise ValueError("Empty source")
    old = snapshot(db)
    if len(rows) < len(old["rows"]):
        raise ValueError("Source shrank. Review in a separate database.")
    digest = hashlib.sha256(raw).hexdigest()
    data = {
        "fetched": datetime.now(UTC).isoformat(timespec="seconds"),
        "digest": digest,
        "rows": [dict(row, line=i) for row, i in rows.values()],
    }
    with db:
        db.execute(
            "INSERT OR REPLACE INTO source_snapshot VALUES (1,?)", (json.dumps(data),)
        )
    return {
        "fetched": data["fetched"],
        "sha256": digest,
        "changed": old.get("digest") != digest,
        "listings": len(rows),
        "precise": sum(bool(r["start"]) for r in data["rows"]),
        "sites": sum(bool(r["host"]) for r in data["rows"]),
    }
