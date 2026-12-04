# -*- coding: utf-8 -*-
__title__ = "Find and Replace in Sheets"
__author__ = "JM"
__doc__ = """Version = 1.0
Date    = 04.12.2026
_____________________________________________________________________
Description:

Renames many sheets in one go. Works on either the Sheet Name or
the Sheet Number. Three modes:

- Find / Replace: replaces a piece of text
  (leave the replacement empty to remove the text).
- Add Prefix: puts text in front.
- Add Suffix: puts text at the end.

A preview of the old and new values is shown before anything is
changed. Sheets whose new number is already taken are skipped and
listed at the end.
_____________________________________________________________________
How-to:

-> Select sheets in the Project Browser
   (or run with nothing selected and choose them from a list)
-> Click the button
-> Pick Sheet Name or Sheet Number, then the mode, then type the text
-> Check the preview and confirm
-> Done
_____________________________________________________________________
"""

from Autodesk.Revit.DB import Transaction, ViewSheet
from pyrevit import revit, forms, script

doc = revit.doc
uidoc = revit.uidoc
output = script.get_output()

TITLE = "Find and Replace in Sheets"
FIELD_NAME = "Sheet Name"
FIELD_NUMBER = "Sheet Number"
MODE_REPLACE = "Find / Replace"
MODE_PREFIX = "Add Prefix"
MODE_SUFFIX = "Add Suffix"
PREVIEW_ROWS = 12

# ------------------------------------- GET SHEETS
sheets = [el for el in revit.get_selection() if isinstance(el, ViewSheet)]

if not sheets:
    # nothing pre-selected -> choose from a list
    sheets = forms.select_sheets(title="Select Sheets to Rename",
                                 button_name="Select")

if not sheets:
    script.exit()

# ------------------------------------- ASK WHAT TO DO
field = forms.CommandSwitchWindow.show(
    [FIELD_NAME, FIELD_NUMBER],
    message="Change which value on {} sheet(s)?".format(len(sheets)))

if not field:
    script.exit()

mode = forms.CommandSwitchWindow.show(
    [MODE_REPLACE, MODE_PREFIX, MODE_SUFFIX],
    message="{} - rename mode:".format(field))

if not mode:
    script.exit()

find = ""
text = ""

if mode == MODE_REPLACE:
    find = forms.ask_for_string(
        default="",
        prompt="Find (text to look for in the {}):".format(field),
        title=TITLE)
    if not find:
        script.exit()
    text = forms.ask_for_string(
        default="",
        prompt="Replace '{}' with (leave empty to remove it):".format(find),
        title=TITLE)
    if text is None:
        script.exit()
else:
    text = forms.ask_for_string(
        default="",
        prompt="Text to add as {} to the {}:".format(
            "prefix" if mode == MODE_PREFIX else "suffix", field),
        title=TITLE)
    if not text:
        script.exit()


def get_value(sheet):
    return sheet.SheetNumber if field == FIELD_NUMBER else sheet.Name


def set_value(sheet, value):
    if field == FIELD_NUMBER:
        sheet.SheetNumber = value
    else:
        sheet.Name = value


def new_value_for(old_value):
    if mode == MODE_REPLACE:
        return old_value.replace(find, text)
    if mode == MODE_PREFIX:
        return text + old_value
    return old_value + text


# ------------------------------------- WORK OUT THE NEW VALUES
changes = []    # (sheet, old value, new value)
for sheet in sheets:
    old_value = get_value(sheet)
    new_value = new_value_for(old_value)
    if new_value and new_value != old_value:
        changes.append((sheet, old_value, new_value))

if not changes:
    forms.alert("Nothing to rename - none of the {} sheet(s) "
                "would change.".format(len(sheets)),
                title=TITLE, warn_icon=True)
    script.exit()

# ------------------------------------- PREVIEW + CONFIRM
preview = ["{}  ->  {}".format(old, new)
           for _, old, new in changes[:PREVIEW_ROWS]]
if len(changes) > PREVIEW_ROWS:
    preview.append("... and {} more".format(len(changes) - PREVIEW_ROWS))

if not forms.alert("Change the {} of {} sheet(s)?\n\n{}".format(
        field, len(changes), "\n".join(preview)),
        title=TITLE, yes=True, no=True):
    script.exit()

# ------------------------------------- RENAME
renamed = []
failed = []

t = Transaction(doc, TITLE)
t.Start()
for sheet, old_value, new_value in changes:
    try:
        set_value(sheet, new_value)
        renamed.append([old_value, new_value, output.linkify(sheet.Id)])
    except Exception:
        # usually: the new sheet number is already used by another sheet
        failed.append([old_value, new_value, output.linkify(sheet.Id)])
t.Commit()

# ------------------------------------- REPORT
output.print_md("**Done** - {} changed on {} sheet(s) | {} skipped".format(
    field, len(renamed), len(failed)))

if renamed:
    output.print_table(
        table_data=renamed,
        title="Changed ({})".format(len(renamed)),
        columns=["Old " + field, "New " + field, "Open"])

if failed:
    output.print_table(
        table_data=failed,
        title="Skipped - new value already in use or not allowed ({})"
        .format(len(failed)),
        columns=[field, "Wanted " + field, "Open"])
