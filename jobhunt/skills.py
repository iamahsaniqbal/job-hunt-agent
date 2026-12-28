"""Counts which skills recent postings asked for, and which of those you are missing."""
import json
from collections import Counter
from datetime import date, timedelta


def tally(db, start, end):
    """Postings judged with a found date in (start, end]: (how many, asked, missing, display names)."""
    asked, missing, names, postings = Counter(), Counter(), {}, 0
    for row in db.execute("SELECT skills_have, skills_missing FROM jobs WHERE found>? AND found<=? AND stage<>'New'",
                          (start.isoformat(), end.isoformat())):
        have, lacking = ({s.strip().lower(): s.strip() for s in json.loads(row[c])} for c in ("skills_have", "skills_missing"))
        if not have and not lacking:
            continue
        postings += 1
        names |= have | lacking
        asked.update(have.keys() | lacking.keys())
        missing.update(lacking.keys())
    return postings, asked, missing, names


def report(db, days, today=None):
    today = today or date.today()
    start = today - timedelta(days=days)
    postings, asked, missing, names = tally(db, start, today)
    if not postings:
        return f"No postings were judged in the last {days} days, so there is nothing to report yet."
    before = tally(db, start - timedelta(days=days), start)
    top = []
    for skill, count in asked.most_common(5):
        kind = "gap" if missing[skill] * 2 > count else "have"
        change = f", {count - before[1][skill]:+d}" if before[0] and count != before[1][skill] else ""
        top.append(f"{names[skill]} {count} ({kind}{change})")
    lines = [f"Skills asked for, {start + timedelta(days=1):%d %b} to {today:%d %b %Y}, {postings} postings",
             "Most wanted: " + "; ".join(top)]
    gaps = missing.most_common(2)
    if gaps:
        lines += ["Biggest gaps: " + ", ".join(f"{names[s]} ({n})" for s, n in gaps),
                  f"Learn next: {names[gaps[0][0]]}, wanted by {gaps[0][1]} of {postings} postings."]
    if postings < 10:
        lines.append("Small sample, so read this as a hint.")
    return "\n".join(lines)
