# -*- coding: utf-8 -*-
__title__ = "Find and Replace in Views"
__author__ = "JM"
__doc__ = """Version = 1.0
Date    = 04.12.2026
_____________________________________________________________________
Description:

Renames many views in one go. Three modes:

- Find / Replace: replaces a piece of text in every view name
  (leave the replacement empty to remove the text).
- Add Prefix: puts text in front of every view name.
- Add Suffix: puts text at the end of every view name.

A preview of the old and new names is shown before anything is
changed. Views whose new name is already taken are skipped and
listed at the end.
_____________________________________________________________________
How-to:

-> Select views in the Project Browser
   (or run with nothing selected and choose them from a list)
-> Click the button
-> Pick the mode and type the text
-> Check the preview and confirm
-> Done
_____________________________________________________________________
"""

from Autodesk.Revit.DB import Transaction, View, ViewSheet
from pyrevit import revit, forms, script

doc = revit.doc
uidoc = revit.uidoc
output = script.get_output()

TITLE = "Find and Replace in Views"
MODE_REPLACE = "Find / Replace"
MODE_PREFIX = "Add Prefix"
MODE_SUFFIX = "Add Suffix"
PREVIEW_ROWS = 12

# ------------------------------------- GET VIEWS
views = [el for el in revit.get_selection()
         if isinstance(el, View)
         and not isinstance(el, ViewSheet)
         and not el.IsTemplate]

if not views:
    # nothing pre-selected -> choose from a list
    views = forms.select_views(title="Select Views to Rename",
                               button_name="Select")

if not views:
    script.exit()

# ------------------------------------- ASK WHAT TO DO
mode = forms.CommandSwitchWindow.show(
    [MODE_REPLACE, MODE_PREFIX, MODE_SUFFIX],
    message="Rename {} view(s):".format(len(views)))

if not mode:
    script.exit()

find = ""
text = ""

if mode == MODE_REPLACE:
    find = forms.ask_for_string(
        default="",
        prompt="Find (text to look for in the view names):",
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
        prompt="Text to add as {}:".format(
            "prefix" if mode == MODE_PREFIX else "suffix"),
        title=TITLE)
    if not text:
        script.exit()


def new_name_for(old_name):
    if mode == MODE_REPLACE:
        return old_name.replace(find, text)
    if mode == MODE_PREFIX:
        return text + old_name
    return old_name + text


# ------------------------------------- WORK OUT THE NEW NAMES
changes = []    # (view, old name, new name)
for view in views:
    old_name = view.Name
    new_name = new_name_for(old_name)
    if new_name and new_name != old_name:
        changes.append((view, old_name, new_name))

if not changes:
    forms.alert("Nothing to rename - none of the {} view name(s) "
                "would change.".format(len(views)),
                title=TITLE, warn_icon=True)
    script.exit()

# ------------------------------------- PREVIEW + CONFIRM
preview = ["{}  ->  {}".format(old, new)
           for _, old, new in changes[:PREVIEW_ROWS]]
if len(changes) > PREVIEW_ROWS:
    preview.append("... and {} more".format(len(changes) - PREVIEW_ROWS))

if not forms.alert("Rename {} view(s)?\n\n{}".format(
        len(changes), "\n".join(preview)),
        title=TITLE, yes=True, no=True):
    script.exit()

# ------------------------------------- RENAME
renamed = []
failed = []

t = Transaction(doc, TITLE)
t.Start()
for view, old_name, new_name in changes:
    try:
        view.Name = new_name
        renamed.append([old_name, new_name, output.linkify(view.Id)])
    except Exception:
        # usually: the new name is already used by another view
        failed.append([old_name, new_name, output.linkify(view.Id)])
t.Commit()

# ------------------------------------- REPORT
output.print_md("**Done** - {} view(s) renamed | {} skipped".format(
    len(renamed), len(failed)))

if renamed:
    output.print_table(
        table_data=renamed,
        title="Renamed ({})".format(len(renamed)),
        columns=["Old Name", "New Name", "Open"])

if failed:
    output.print_table(
        table_data=failed,
        title="Skipped - new name already in use or not allowed ({})"
        .format(len(failed)),
        columns=["Name", "Wanted Name", "Open"])
