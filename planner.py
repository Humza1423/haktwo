"""Interval scheduling over all-day blocks with one optional fixed choice."""

from datetime import datetime, timedelta


def schedule(events, pin="", hours=0):
    if hours not in (0, 24, 48, 120, 168):
        raise ValueError("Invalid travel buffer")
    if pin and not any(e["id"] == pin for e in events):
        raise ValueError("Unknown priority")
    gap = timedelta(hours=hours)
    spans = {
        e["id"]: (
            datetime.fromisoformat(e["startUTC"]),
            datetime.fromisoformat(e["endUTC"]),
        )
        for e in events
    }

    def collides(a, b, buffer):
        x, y = spans[a]
        z, w = spans[b]
        return x < w + buffer and z < y + buffer

    # A required interval splits all compatible candidates into independent
    # left and right sets. Earliest finish maximizes cardinality on each side.
    ordered = sorted(spans, key=lambda i: (spans[i][1], spans[i][0], i))
    picks = []
    for key in ordered:
        if key != pin and pin and collides(key, pin, gap):
            continue
        if not picks or not collides(picks[-1], key, gap):
            picks.append(key)
    excluded = {}
    for key in ordered:
        if key not in picks:
            excluded[key] = [
                {
                    "id": k,
                    "reason": "dates" if collides(k, key, timedelta()) else "buffer",
                }
                for k in picks
                if collides(k, key, gap)
            ]
    return {"keep": picks, "excluded": excluded}
