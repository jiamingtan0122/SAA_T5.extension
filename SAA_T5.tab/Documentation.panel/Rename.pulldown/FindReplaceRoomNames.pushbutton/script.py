# -*- coding: utf-8 -*-
__title__ = "Find and Replace in Room Names"
__author__ = "JM"
__doc__ = """Version = 1.0
Date    = 07.12.2026
_____________________________________________________________________
Description:

Replaces a piece of text in the Name of many rooms in one go
(leave the replacement empty to remove the text).

- Rooms selected: only those rooms.
- Nothing selected: every room of this model.

Rooms inside links are not touched. Case-sensitive. A preview is
shown first. Rooms Revit will not let you edit are skipped and
listed.
_____________________________________________________________________
How-to:

-> Select rooms (optional)
-> Click the button
-> Type the text to find, then the replacement
-> Check the preview and confirm
_____________________________________________________________________
"""

from Autodesk.Revit.DB import (
    BuiltInCategory, BuiltInParameter, FilteredElementCollector,
    Transaction, TransactionStatus
)
from pyrevit import revit, forms, script

doc = revit.doc
uidoc = revit.uidoc
output = script.get_output()

TITLE = "Find and Replace in Room Names"
PREVIEW_ROWS = 12
ROOM_CAT = int(BuiltInCategory.OST_Rooms)


def id_int(eid):
    # ElementId.IntegerValue was removed in Revit 2026 -> use .Value there
    try:
        return eid.Value
    except AttributeError:
        return eid.IntegerValue


def room_name(room):
    param = room.get_Parameter(BuiltInParameter.ROOM_NAME)
    return (param.AsString() or "") if param else ""


def room_number(room):
    param = room.get_Parameter(BuiltInParameter.ROOM_NUMBER)
    return (param.AsString() or "") if param else ""


# ------------------------------------- GET ROOMS
rooms = [el for el in revit.get_selection()
         if el.Category and id_int(el.Category.Id) == ROOM_CAT]
scope = "selected rooms"

if not rooms:
    # nothing pre-selected -> every room of this model
    rooms = list(FilteredElementCollector(doc)
                 .OfCategory(BuiltInCategory.OST_Rooms)
                 .WhereElementIsNotElementType())
    scope = "all rooms in this model"

if not rooms:
    forms.alert("This model has no rooms.", title=TITLE, warn_icon=True)
    script.exit()

# ------------------------------------- ASK WHAT TO REPLACE
find = forms.ask_for_string(
    default="",
    prompt="Find (text to look for in the Name of {} room(s), "
    "case-sensitive):".format(len(rooms)),
    title=TITLE)
if not find:
    script.exit()

replace = forms.ask_for_string(
    default="",
    prompt="Replace '{}' with (leave empty to remove it):".format(find),
    title=TITLE)
if replace is None:
    script.exit()

# ------------------------------------- WORK OUT THE NEW NAMES
changes = []    # (room, number, old name, new name)
for room in rooms:
    old_name = room_name(room)
    if find in old_name:
        new_name = old_name.replace(find, replace)
        if new_name != old_name:
            changes.append((room, room_number(room), old_name, new_name))

if not changes:
    forms.alert("'{}' was not found in the Name of any of the {} room(s) "
                "({}).".format(find, len(rooms), scope),
                title=TITLE, warn_icon=True)
    script.exit()

changes.sort(key=lambda c: c[1])

# ------------------------------------- PREVIEW + CONFIRM
preview = ["{}:  {}  ->  {}".format(number, old, new or "(empty)")
           for _, number, old, new in changes[:PREVIEW_ROWS]]
if len(changes) > PREVIEW_ROWS:
    preview.append("... and {} more".format(len(changes) - PREVIEW_ROWS))

if not forms.alert("Rename {} room(s) ({})?\n\n{}".format(
        len(changes), scope, "\n".join(preview)),
        title=TITLE, yes=True, no=True):
    script.exit()

# ------------------------------------- RENAME
renamed = []
failed = []

t = Transaction(doc, TITLE)
t.Start()
for room, number, old_name, new_name in changes:
    try:
        room.get_Parameter(BuiltInParameter.ROOM_NAME).Set(new_name)
        renamed.append([number, old_name, new_name, output.linkify(room.Id)])
    except Exception as e:
        # usually: the room is owned by another user
        failed.append([number, old_name, str(e), output.linkify(room.Id)])
status = t.Commit()

if status != TransactionStatus.Committed:
    forms.alert("Revit did not accept the change - no room was renamed.",
                title=TITLE, warn_icon=True)
    script.exit()

# ------------------------------------- REPORT
output.print_md("**Done** - '{}' -> '{}' | {} room(s) renamed | {} skipped"
                .format(find, replace, len(renamed), len(failed)))

if renamed:
    output.print_table(
        table_data=renamed,
        title="Renamed ({})".format(len(renamed)),
        columns=["Number", "Old Name", "New Name", "Open"])

if failed:
    output.print_table(
        table_data=failed,
        title="Skipped ({})".format(len(failed)),
        columns=["Number", "Name", "Reason", "Open"])
