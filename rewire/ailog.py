"""AI_LOG.md as data, for the app's AI-transparency timeline.

Contract:
    parse_ai_log(text) -> list[dict(start, end, who, ask, files, subagent)]
        one entry per log row; who is "Planning (claude.ai)", "Agent A" or "Agent B"

Rows look like "| Dec 5, 7:04–7:40 PM | Claude Code (Opus 5.5), Agent B | what was asked | files |". A single time
("~12:50 PM") becomes a 5-minute entry; entries shorter than 3 minutes are drawn as 3 so they stay visible.
"""
from __future__ import annotations

import datetime as dt
import re

_WHEN = re.compile(r"Dec (\d+),\s*~?(\d{1,2}):(\d{2})\s*(AM|PM)?(?:\s*[–-]\s*~?(\d{1,2}):(\d{2}))?\s*(AM|PM)?")


def _t(day: str, h: str, mi: str, ap: str | None) -> dt.datetime:
    hour = int(h) % 12 + (12 if ap == "PM" else 0)
    return dt.datetime(2026, 12, int(day), hour, int(mi))


def parse_ai_log(text: str) -> list[dict]:
    rows = []
    for line in text.splitlines():
        if not line.startswith("| Dec"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 3:
            continue
        m = _WHEN.match(cells[0])
        if not m:
            continue
        day, h1, m1, ap1, h2, m2, ap2 = m.groups()
        ap2 = ap2 or ap1
        ap1 = ap1 or ap2
        if h2 and ap1 == ap2 and int(h1) % 12 > int(h2) % 12:     # "11:50–12:10 AM": the start is the PM side
            ap1 = "PM" if ap2 == "AM" else "AM"
        start = _t(day, h1, m1, ap1)
        end = _t(day, h2, m2, ap2) if h2 else start + dt.timedelta(minutes=5)
        if end < start:                                              # crossed midnight
            end += dt.timedelta(days=1)
        end = max(end, start + dt.timedelta(minutes=3))
        tool = cells[1]
        who = "Planning (claude.ai)" if "claude.ai" in tool else "Agent B" if "Agent B" in tool else "Agent A"
        rows.append({"start": start, "end": end, "who": who, "ask": cells[2],
                     "files": cells[3] if len(cells) > 3 else "", "subagent": "subagent" in tool})
    return rows
