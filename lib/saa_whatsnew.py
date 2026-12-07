# -*- coding: utf-8 -*-
"""Reads WHATSNEW.md (in the extension folder) and remembers which entry a
user has already seen. Used by the Update SAA_T5 and What's New buttons.

WHATSNEW.md is a list of "## YYYY-MM-DD" headings, newest first, each
followed by the changes of that day.
"""
import io
import os
import re

EXT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOTES_PATH = os.path.join(EXT_DIR, "WHATSNEW.md")
SEEN_PATH = os.path.join(
    os.environ.get("LOCALAPPDATA") or os.environ.get("TEMP", "."),
    "SAA_T5", "whatsnew_seen.txt")

HEADING = re.compile(r"^##\s+(\d{4}-\d{2}-\d{2})\s*$")


def read_entries(path=None):
    """[(date text, [lines])], newest first. Empty list if the file is
    missing or has no dated headings."""
    entries = []
    try:
        with io.open(path or NOTES_PATH, "r", encoding="utf-8") as f:
            lines = f.read().replace("\r", "").split("\n")
    except Exception:
        return entries
    current = None
    for line in lines:
        m = HEADING.match(line)
        if m:
            current = (m.group(1), [])
            entries.append(current)
        elif current is not None:
            current[1].append(line.rstrip())
    out = []
    for date, body in entries:
        while body and not body[0].strip():
            body.pop(0)
        while body and not body[-1].strip():
            body.pop()
        out.append((date, body))
    out.sort(key=lambda e: e[0], reverse=True)
    return out


def latest_date(entries=None):
    entries = read_entries() if entries is None else entries
    return entries[0][0] if entries else ""


def get_seen():
    """Date of the newest entry this user has been shown, or ''."""
    try:
        with open(SEEN_PATH) as f:
            return f.read().strip()
    except Exception:
        return ""


def mark_seen(date=None):
    date = date or latest_date()
    if not date:
        return
    try:
        folder = os.path.dirname(SEEN_PATH)
        if not os.path.isdir(folder):
            os.makedirs(folder)
        with open(SEEN_PATH, "w") as f:
            f.write(date)
    except Exception:
        pass


def entries_after(date, entries=None):
    """Entries newer than 'date' (all of them when date is '')."""
    entries = read_entries() if entries is None else entries
    if not date:
        return entries
    return [e for e in entries if e[0] > date]


def as_text(entries, max_lines=None):
    """Plain text for a dialog. With max_lines, long text is cut and a note
    says where to read the rest."""
    lines = []
    for date, body in entries:
        if lines:
            lines.append("")
        lines.append(date)
        lines.extend(body)
    if max_lines and len(lines) > max_lines:
        lines = lines[:max_lines] + [
            "...", "(more in SAA_T5 tab > Settings > What's New)"]
    return "\n".join(lines)
