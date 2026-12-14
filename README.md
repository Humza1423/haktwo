# Haktwo

[Rayan Ali](https://github.com/rayanali2) · [Hamzah Ali](https://github.com/Humza1423)

Plan a season of hackathons around one event you’d hate to miss. Set time aside for travel, see why dates fall out and export the weekends that fit. The optional local project index lets you look up earlier submissions by idea.

![Two saved events share dates in January](docs/desktop-saved.png)

## Open the guide

Python 3.12 on macOS or Linux with system IANA time zone data. No runtime packages. From this directory run `python3 app.py` and visit http://127.0.0.1:8790. The first launch loads [events.csv](events.csv) if the SQLite catalog is empty.

Save Hack Canada, DeltaHacks and McHacks. In **Saved**, choose **DeltaHacks** as the event you must attend. Hack Canada falls out because the dates overlap. Select a seven-day break and McHacks falls out too. Set it to 48 hours and **Export 2 events**. The original three bookmarks, priority and gap stay in this browser across reloads. Removing the required event also clears its priority. **All saved** exports the unfiltered shortlist, including conflicts. The date filter controls whether past events are eligible. Search and week filters narrow the displayed rows only.

To inspect the source and date checked, select an event. Try `montreal` to find Montréal. **Filters** holds location, format, sorting and **Include past**. Reset keeps bookmarks.

[Phone view](docs/mobile.png) · [Details](docs/mobile-detail.png) · [Source notes](SOURCES.md)

## Optional sources

Use `python3 app.py sync` to refresh a separate snapshot from the public spreadsheet linked in [SOURCES.md](SOURCES.md). Reload the page to see it. If the upstream schema changes, the response is too large, the row count shrinks or dates cannot be parsed, the previous snapshot stays available. Month-only dates stay approximate. A shared site hostname links rows for inspection, without inferring the event is the same edition.

When the private project search module is available, run the following from this directory with the module on your Python import path. Substitute the authorized local checkout path.

```sh
PYTHONPATH=/path/to/checkout python3 app.py --projects /path/to/checkout/winners.json
```

**Past projects** appears only with a loaded index. Try `real time`, switch between **Any word** and **All words**, filter by event and inspect the matched words in context. Search stays on this machine. Following a Devpost link opens an external website. Missing results cannot establish originality. Keep private submissions out of public captures. This repository includes no copy of the search archive.

## Import an event list

```sh
python3 app.py import events.csv --db review.sqlite
python3 app.py import events.csv --db review.sqlite
python3 app.py list --db review.sqlite
python3 app.py serve --db review.sqlite --port 8791
```

The second import reports eight duplicates with no new rows. Stop and restart the viewer to see new imports. Use a separate database per collection and port for distinct bookmark sets. The read-only viewer serves the complete selected collection on loopback. Use public event information only. The app never fetches submitted URLs. Review sources before opening any links.

Accepts UTF-8 CSV with the supplied header or a .json array of objects with the same string fields, up to 500 rows and 500 KB per import. Use stable lowercase IDs with letters, digits or hyphens. Title, start, end, zone, city, region, mode, topic, URL and checked date are required. Supply empty strings for unknown venue, eligibility or deadline. Dates use YYYY-MM-DD. Ranges include the last event day. Use IANA zones and one of In person, Online or Hybrid. Deadlines are optional calendar dates. Verify exact times with the organizer.

## How the data moves

- events.py validates the full input in one SQLite transaction. The ID and a second key built from normalized title, start day and city must not conflict with prior records. A repeated row may advance its check date. Differences in other fields, even punctuation in an otherwise normalized match, stop the import for review. For a corrected collection, import a reviewed file into a new database.
- Each start and the day after each end are converted from local midnight to UTC. The browser checks half-open intervals for clashes. All-day iCalendar exports retain local dates and use an exclusive end date. Calendar identifiers remain stable across equivalent imports. The app doesn't know actual session times, application status or travel distances.
- The planner keeps an optional fixed event, removes conflicting candidates and picks the earliest finishing compatible event on either side. For equal-value intervals this maximizes attendance with the requested minimum elapsed hours between all-day blocks. It reports each exclusion and the selected event responsible.
- The weekly strip and filtering use local event dates. Bookmarks and filtering are client-side. The viewer is intended for small collections. No login, tracking, crawler or auto-refresh.

## Verify

Run `python3 -m unittest discover -s tests -v`. With Chrome, Playwright 1.66.0 and the default eight-event server running, use `python3 tests/browser.py` or add `--record` for the walkthrough. Only `--capture` replaces the documentation screenshots. The browser journey exercises four widths, including conflict detection, reload, calendar download, filtering and the mobile detail sheet.

Manual event facts were checked December 12, 2026. Recheck before travel or publication. The proposed MIT license covers original code and artwork. No organizer endorsement or rights to third-party brands or sites are implied.
