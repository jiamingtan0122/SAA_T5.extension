# -*- coding: utf-8 -*-
__title__ = "Team Status"
__author__ = "JM"
__context__ = "zero-doc"
__doc__ = """Version = 1.0
Date    = 07.12.2026
_____________________________________________________________________
Description:

Shows the T5 team's plugin status: who has SAA_T5 installed (Windows
login and Revit username), on which PC, their SAA_T5 version and
whether it is the latest, their SJ Apps version, and when they last
started Revit.

How it works: after every Revit start, SAA_T5 copies one small file
per user and PC into the shared "SAA_T5 Users" folder (beside the
installer), in the background. Off the office network / VPN it is
skipped. This button reads that folder. People only appear after
they have the 07.12.2026 version or later and have started Revit
once on the office network.

Only the login name, Revit username, PC name and versions are
recorded - nothing about models. To switch it off on one PC, create
an empty file
%LOCALAPPDATA%\\SAA_T5\\no_checkin.txt
_____________________________________________________________________
How-to:

-> Click the button
-> Done
_____________________________________________________________________
"""

from pyrevit import forms, script

import saa_team

output = script.get_output()

TITLE = "Team Status"

folder = saa_team.team_dir()
if not folder:
    forms.alert("The shared 'SAA_T5 Users' folder cannot be reached from "
                "this PC.\nConnect to the office network or VPN and try "
                "again.", title=TITLE, warn_icon=True)
    script.exit()

records = saa_team.read_all()
if not records:
    forms.alert("Nobody has checked in yet.\n\nPeople appear here after "
                "they update SAA_T5 and start Revit once.\n\nFolder:\n"
                + folder, title=TITLE)
    script.exit()

my_id, my_date = saa_team.version_info()
# the version GitHub had when this PC last looked (after every Revit close
# and every Update SAA_T5); fall back to this PC's own version
latest_id = saa_team.github_commit()[:7] or my_id

rows = []
behind = 0
no_sj = 0
for r in records:
    date = r.get("saa_t5_date", "")
    their_id = r.get("saa_t5_id", "")
    if their_id and their_id == latest_id:
        state = "Latest"
    else:
        state = "OLDER"
        behind += 1
    sj = r.get("sj_apps", "")
    if not sj:
        no_sj += 1
    rows.append([
        r.get("user", ""),
        r.get("revit_user", "") or "-",
        r.get("pc", ""),
        "{} ({})".format(date or "?", their_id or "?"),
        state,
        sj or "NOT INSTALLED",
        r.get("revit", ""),
        r.get("time", ""),
    ])

# ------------------------------------- REPORT
output.set_title(TITLE)
output.print_md("**{} PC(s) checked in** | {} on an older SAA_T5 | "
                "{} without SJ Apps".format(len(rows), behind, no_sj))
output.print_md("Latest SAA_T5 version: ID {}. This PC: {} (ID {}). A PC shows "
                "its new version only after its next Revit start.".format(
                    latest_id or "?", my_date or "?", my_id or "?"))

output.print_table(
    table_data=rows,
    title="SAA_T5 users (last Revit start first)",
    columns=["User", "Revit username", "PC", "SAA_T5 version", "",
             "SJ Apps", "Revit", "Last Revit start"])

output.print_md("Someone missing? They have not updated SAA_T5 yet, or "
                "have not started Revit on the office network since.")
output.print_md("Folder: " + folder)
