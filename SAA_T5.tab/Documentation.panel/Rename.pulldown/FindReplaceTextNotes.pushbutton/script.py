# -*- coding: utf-8 -*-
__title__ = "Find and Replace in Text Notes"
__author__ = "JM"
__doc__ = """Version = 1.0
Date    = 07.12.2026
_____________________________________________________________________
Description:

Replaces a piece of text in the text notes of the views or sheets
you choose (leave the replacement empty to remove the text).

- Views selected: their text notes.
- Sheets selected: notes on the sheet AND in the views placed on it.
- Nothing selected: the active view or sheet.

Case-sensitive. A preview is shown first. Notes Revit will not let
you edit are skipped and listed.

NOTE: in a changed note, bold / underline on part of the text is
reset to plain.
_____________________________________________________________________
How-to:

-> Select views / sheets in the Project Browser (optional)
-> Click the button
-> Type the text to find, then the replacement
-> Check the preview and confirm
_____________________________________________________________________
"""

from Autodesk.Revit.DB import (
    FilteredElementCollector, TextNote, Transaction, TransactionStatus,
    View, ViewSheet
)
from pyrevit import revit, forms, script

doc = revit.doc
uidoc = revit.uidoc
output = script.get_output()

TITLE = "Find and Replace in Text Notes"
PREVIEW_ROWS = 8
PREVIEW_CHARS = 60


def id_int(eid):
    # ElementId.IntegerValue was removed in Revit 2026 -> use .Value there
    try:
        return eid.Value
    except AttributeError:
        return eid.IntegerValue


# ------------------------------------- GET VIEWS TO SEARCH
picked = [el for el in revit.get_selection()
          if isinstance(el, View) and not el.IsTemplate]

if not picked:
    # nothing pre-selected -> the active view / sheet
    picked = [doc.ActiveView]

views = []
seen_views = set()


def add_view(view):
    if view is not None and id_int(view.Id) not in seen_views:
        seen_views.add(id_int(view.Id))
        views.append(view)


for el in picked:
    add_view(el)
    if isinstance(el, ViewSheet):
        for view_id in el.GetAllPlacedViews():
            add_view(doc.GetElement(view_id))

# ------------------------------------- COLLECT TEXT NOTES
notes = []      # (note, view name)
seen_notes = set()
for view in views:
    for note in FilteredElementCollector(doc, view.Id).OfClass(TextNote):
        if id_int(note.Id) not in seen_notes:
            seen_notes.add(id_int(note.Id))
            notes.append((note, view.Name))

if not notes:
    forms.alert("No text notes in the {} view(s) / sheet(s) checked."
                .format(len(views)), title=TITLE, warn_icon=True)
    script.exit()

# ------------------------------------- ASK WHAT TO REPLACE
find = forms.ask_for_string(
    default="",
    prompt="Find (text to look for in {} text note(s), case-sensitive):"
    .format(len(notes)),
    title=TITLE)
if not find:
    script.exit()

replace = forms.ask_for_string(
    default="",
    prompt="Replace '{}' with (leave empty to remove it):".format(find),
    title=TITLE)
if replace is None:
    script.exit()

# ------------------------------------- WORK OUT THE NEW TEXT
changes = []    # (note, view name, old text, new text)
for note, view_name in notes:
    old_text = note.Text or ""
    if find in old_text:
        new_text = old_text.replace(find, replace)
        if new_text != old_text:
            changes.append((note, view_name, old_text, new_text))

if not changes:
    forms.alert("'{}' was not found in any of the {} text note(s)."
                .format(find, len(notes)), title=TITLE, warn_icon=True)
    script.exit()


def short(text):
    """One line, cut to a readable length."""
    text = " ".join(text.split())
    if len(text) > PREVIEW_CHARS:
        text = text[:PREVIEW_CHARS] + "..."
    return text


# ------------------------------------- PREVIEW + CONFIRM
preview = ["{}\n   ->  {}".format(short(old), short(new) or "(empty)")
           for _, _, old, new in changes[:PREVIEW_ROWS]]
if len(changes) > PREVIEW_ROWS:
    preview.append("... and {} more".format(len(changes) - PREVIEW_ROWS))

if not forms.alert("Change {} text note(s) in {} view(s) / sheet(s)?\n\n{}"
                   .format(len(changes), len(views), "\n".join(preview)),
                   title=TITLE, yes=True, no=True):
    script.exit()

# ------------------------------------- REPLACE
changed = []
failed = []

t = Transaction(doc, TITLE)
t.Start()
for note, view_name, old_text, new_text in changes:
    try:
        if not new_text.strip():
            raise Exception("The note would become empty - delete it instead")
        note.Text = new_text
        changed.append([view_name, short(old_text), short(new_text),
                        output.linkify(note.Id)])
    except Exception as e:
        # usually: the note is in a group or owned by another user
        failed.append([view_name, short(old_text), str(e),
                       output.linkify(note.Id)])
status = t.Commit()

if status != TransactionStatus.Committed:
    forms.alert("Revit did not accept the change - nothing was replaced.",
                title=TITLE, warn_icon=True)
    script.exit()

# ------------------------------------- REPORT
output.print_md("**Done** - '{}' -> '{}' | {} text note(s) changed | "
                "{} skipped".format(find, replace, len(changed), len(failed)))

if changed:
    output.print_table(
        table_data=changed,
        title="Changed ({})".format(len(changed)),
        columns=["View / Sheet", "Old Text", "New Text", "Open"])

if failed:
    output.print_table(
        table_data=failed,
        title="Skipped ({})".format(len(failed)),
        columns=["View / Sheet", "Text", "Reason", "Open"])
