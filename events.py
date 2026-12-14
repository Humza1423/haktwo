"""Date-only event catalog with transactional deduplication."""

import csv
import hashlib
import io
import json
import re
import sqlite3
import unicodedata
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

ROOT = Path(__file__).resolve().parent
FIELDS = [
    "id",
    "title",
    "start",
    "end",
    "zone",
    "city",
    "region",
    "mode",
    "topic",
    "venue",
    "url",
    "checked",
    "eligibility",
    "deadline",
]
MODES = {"In person", "Online", "Hybrid"}


def normalize(text):
    return "".join(
        c for c in unicodedata.normalize("NFKD", text.casefold()) if c.isalnum()
    )


def day(value):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("Use YYYY-MM-DD")
    d = date.fromisoformat(value)
    if not 1971 <= d.year <= 2099:
        raise ValueError("Only dates between 1971 and 2099 are supported")
    return d


def validate(event):
    if not isinstance(event, dict) or set(event) != set(FIELDS):
        raise ValueError("Expected the columns from events.csv")
    for name, v in event.items():
        if not isinstance(v, str) or len(v) > 350 or any(ord(c) < 32 for c in v):
            raise ValueError(f"Invalid {name}")
        if not v.strip() and name not in {"deadline", "eligibility", "venue"}:
            raise ValueError(f"Missing {name}")
    e = {k: v.strip() for k, v in event.items()}
    if not re.fullmatch(r"[a-z0-9-]{1,60}", e["id"]):
        raise ValueError("Use a lowercase ID with digits or dashes")
    if e["mode"] not in MODES or not normalize(e["title"]) or not normalize(e["city"]):
        raise ValueError("Invalid mode, title or city")
    url = urlsplit(e["url"])
    if (
        url.scheme != "https"
        or not url.hostname
        or url.username is not None
        or any(c.isspace() for c in e["url"])
        or chr(92) in e["url"]
    ):
        raise ValueError("Supply a public HTTPS event URL without credentials")
    try:
        zone = ZoneInfo(e["zone"])
    except (ValueError, ZoneInfoNotFoundError) as err:
        raise ValueError("Unknown time zone") from err
    first, last = day(e["start"]), day(e["end"])
    if not 0 <= (last - first).days <= 60:
        raise ValueError("Invalid event range")
    if e["deadline"] and day(e["deadline"]) > last:
        raise ValueError("Application date is after the event")
    if day(e["checked"]) > datetime.now(UTC).date() + timedelta(days=1):
        raise ValueError("Source check is in the future")
    e["key"] = "|".join([normalize(e["title"]), e["start"], normalize(e["city"])])
    for field, d in [("startUTC", first), ("endUTC", last + timedelta(days=1))]:
        e[field] = (
            datetime.combine(d, datetime.min.time(), tzinfo=zone)
            .astimezone(UTC)
            .isoformat()
        )
    return e


def catalog(path=":memory:"):
    db = sqlite3.connect(path)
    db.execute(
        "CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY, match_key TEXT UNIQUE, data TEXT NOT NULL)"
    )
    return db


def ingest(db, text, *, as_json=False):
    if len(text.encode()) > 500_000:
        raise ValueError("Maximum import is 500 KB")
    records = (
        json.loads(text)
        if as_json
        else list(csv.DictReader(io.StringIO(text), strict=True))
    )
    if not isinstance(records, list) or not 1 <= len(records) <= 500:
        raise ValueError("Import 1–500 events")
    added = duplicates = 0
    with db:
        for i, record in enumerate(records, 1):
            try:
                e = validate(record)
            except ValueError as err:
                raise ValueError(f"Record {i} · {err}") from err
            matches = db.execute(
                "SELECT data FROM events WHERE id=? OR match_key=?", (e["id"], e["key"])
            ).fetchall()
            if matches:
                old = json.loads(matches[0][0])
                if (
                    len(matches) != 1
                    or any(e[k] != old[k] for k in FIELDS if k not in {"id", "checked"})
                    or e["key"] != old["key"]
                ):
                    raise ValueError(
                        f"Record {i} conflicts with {old['id']}. No changes saved."
                    )
                if e["checked"] > old["checked"]:
                    old["checked"] = e["checked"]
                    db.execute(
                        "UPDATE events SET data=? WHERE id=?",
                        (json.dumps(old), old["id"]),
                    )
                duplicates += 1
            else:
                db.execute(
                    "INSERT INTO events VALUES (?,?,?)",
                    (e["id"], e["key"], json.dumps(e)),
                )
                added += 1
    return {"added": added, "duplicates": duplicates}


def events(db):
    return sorted(
        (json.loads(row[0]) for row in db.execute("SELECT data FROM events")),
        key=lambda e: (e["start"], e["title"]),
    )


def escape(text):
    return (
        text.replace(chr(92), chr(92) * 2)
        .replace(";", chr(92) + ";")
        .replace(",", chr(92) + ",")
    )


def fold(line):
    chunk = ""
    for char in line:
        if len((chunk + char).encode()) > 75:
            yield chunk
            chunk = " "
        chunk += char
    yield chunk


def ical(selected):
    if not selected:
        raise ValueError("Select an event first")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Haktwo//Schedule//EN",
        "CALSCALE:GREGORIAN",
    ]
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    for e in selected:
        uid = hashlib.sha256(e["key"].encode()).hexdigest()[:28]
        end = day(e["end"]) + timedelta(days=1)
        where = ", ".join(s for s in (e["venue"], e["city"], e["region"]) if s)
        lines += [
            "BEGIN:VEVENT",
            f"UID:{uid}@haktwo.local",
            "DTSTAMP:" + stamp,
            "DTSTART;VALUE=DATE:" + e["start"].replace("-", ""),
            "DTEND;VALUE=DATE:" + end.strftime("%Y%m%d"),
            "SUMMARY:" + escape(e["title"]),
            "LOCATION:" + escape(where),
            "URL:" + e["url"],
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "".join(part + "\r\n" for line in lines for part in fold(line)).encode()
