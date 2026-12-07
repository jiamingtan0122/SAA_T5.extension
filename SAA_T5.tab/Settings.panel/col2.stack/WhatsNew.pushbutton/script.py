# -*- coding: utf-8 -*-
__title__ = "What's New"
__author__ = "JM"
__context__ = "zero-doc"
__doc__ = """Version = 1.0
Date    = 07.12.2026
_____________________________________________________________________
Description:

Shows what changed in SAA_T5: new buttons, buttons that moved, and
fixes. Changes since your last look are listed first, the older ones
below.

The same list is shown by Update SAA_T5 after an update.
_____________________________________________________________________
How-to:

-> Click the button
-> Done
_____________________________________________________________________
"""

from pyrevit import forms, script

import saa_whatsnew

output = script.get_output()

TITLE = "What's New in SAA_T5"

entries = saa_whatsnew.read_entries()

if not entries:
    forms.alert("No change list found (WHATSNEW.md is missing).\n"
                "Click Update SAA_T5 to get it.", title=TITLE, warn_icon=True)
    script.exit()

seen = saa_whatsnew.get_seen()
new = saa_whatsnew.entries_after(seen, entries)
old = [e for e in entries if e not in new]


def print_entries(items):
    for date, body in items:
        output.print_md("### {}".format(date))
        # two trailing spaces keep the line breaks of the list
        output.print_md("\n".join(
            (line + "  ") if line.strip() else "" for line in body))


# ------------------------------------- REPORT
output.set_title(TITLE)

if new and old:
    output.print_md("## New since your last look")
    print_entries(new)
    output.print_md("---")
    output.print_md("## Earlier")
    print_entries(old)
elif new:
    output.print_md("## What's new")
    print_entries(new)
else:
    output.print_md("**Nothing new since your last look.**")
    output.print_md("---")
    print_entries(old)

saa_whatsnew.mark_seen(entries[0][0])
