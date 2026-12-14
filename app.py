"""Private local catalog. Browsers get a read-only snapshot of the database."""

import argparse
import csv
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from events import ROOT, catalog, events, ical, ingest
from planner import schedule
from source_feed import snapshot, sync


class Handler(BaseHTTPRequestHandler):
    timeout = 5

    def log_request(self, code="-", size="-"):
        # Query strings include the calendar selections. Leave them out of logs.
        self.log_message(
            "%s %s %s",
            getattr(self, "command", "-"),
            getattr(self, "path", "-").partition("?")[0],
            code,
        )

    def _json(self, obj, status=200):
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _local(self):
        port = self.server.server_port
        hosts = (f"localhost:{port}", f"127.0.0.1:{port}")
        return self.headers.get("Host") in hosts and self.headers.get("Origin") in (
            None,
            *("http://" + h for h in hosts),
        )

    def do_POST(self):
        if not self._local():
            return self.send_error(403)
        if self.path != "/projects" or self.server.index is None:
            return self.send_error(404)
        if self.headers.get_content_type() != "application/json":
            return self.send_error(415)
        try:
            n = int(self.headers.get("Content-Length", 0))
            if not 1 <= n <= 4096:
                raise ValueError()
            request = json.loads(self.rfile.read(n))
            if not isinstance(request, dict):
                return self._json({"error": "Expected search fields."}, 400)
            page = self.server.index.search(
                request.get("query", ""),
                request.get("event", ""),
                limit=10,
                mode=request.get("mode", "any"),
                offset=request.get("offset", 0),
            )
        except (ValueError, RecursionError):
            return self._json({"error": "Check your search and page."}, 400)
        self._json(page)

    def do_GET(self):
        if not self._local():
            return self.send_error(403)
        url = urlsplit(self.path)
        if url.path in ("/", "/main.js", "/main.css"):
            file, mime = {
                "/": ("index.html", "text/html"),
                "/main.js": ("main.js", "text/javascript"),
                "/main.css": ("main.css", "text/css"),
            }[url.path]
            body = (ROOT / "static" / file).read_bytes()
        elif url.path == "/features":
            return self._json({"search": self.server.index is not None})
        elif url.path == "/archive":
            body = json.dumps(snapshot(self.server.db)).encode()
            mime = "application/json"
        elif url.path == "/events":
            body = json.dumps(self.server.items).encode()
            mime = "application/json"
        elif url.path in ("/saved.ics", "/plan"):
            args = parse_qs(url.query)
            ids = set(args.get("id", []))
            rows = [e for e in self.server.items if e["id"] in ids]
            if not ids or len(ids) != len(rows):
                return self.send_error(400)
            if url.path == "/plan":
                try:
                    plan = schedule(
                        rows, args.get("pin", [""])[0], int(args.get("hours", [0])[0])
                    )
                except ValueError:
                    return self.send_error(400)
                body = json.dumps(plan).encode()
                mime = "application/json"
            else:
                body = ical(rows)
                mime = "text/calendar"
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; frame-ancestors 'none'; img-src 'self' data:",
        )
        self.send_header("Cache-Control", "no-store")
        if mime == "text/calendar":
            self.send_header("Content-Disposition", 'attachment; filename="haktwo.ics"')
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "action",
        choices=["import", "list", "serve", "sync"],
        nargs="?",
        default="serve",
    )
    cli.add_argument("source", type=Path, nargs="?")
    cli.add_argument("--db", default="events.sqlite")
    cli.add_argument("--port", type=int, default=8790)
    cli.add_argument(
        "--projects",
        type=Path,
        help="Local archive for the optional project_search module on PYTHONPATH",
    )
    args = cli.parse_args()
    index = None
    if args.projects is not None:
        try:
            from project_search import ProjectIndex

            index = ProjectIndex(args.projects)
        except (
            ImportError,
            OSError,
            ValueError,
            KeyError,
            TypeError,
            csv.Error,
        ) as exc:
            cli.error(
                "Cannot load project index. Check the private module and source file. "
                + str(exc)
            )
    db = catalog(args.db)
    try:
        if args.action == "sync":
            print(json.dumps(sync(db), indent=2))
        elif args.action == "import":
            if not args.source:
                cli.error("Provide a CSV or JSON path")
            with args.source.open("rb") as src:
                print(
                    ingest(
                        db,
                        src.read(500001).decode("utf-8-sig"),
                        as_json=args.source.suffix.lower() == ".json",
                    )
                )
        elif args.action == "list":
            print(json.dumps(events(db), indent=2))
        else:
            if not events(db):
                ingest(db, (ROOT / "events.csv").read_text())
            with HTTPServer(("127.0.0.1", args.port), Handler) as httpd:
                httpd.index = index
                httpd.db = db
                httpd.items = events(db)
                print(f"http://127.0.0.1:{args.port}", flush=True)
                httpd.serve_forever()
    except (ValueError, csv.Error, OSError, RecursionError) as exc:
        cli.error(str(exc))
    finally:
        if index is not None:
            index.close()
        db.close()
