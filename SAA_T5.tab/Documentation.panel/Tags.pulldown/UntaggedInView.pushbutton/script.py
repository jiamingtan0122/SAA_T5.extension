# -*- coding: utf-8 -*-
__title__ = "Untagged Elements In View"
__author__ = "JM"
__doc__ = """Version = 1.0
Date    = 04.12.2026
_____________________________________________________________________
Description:

Finds the elements in the active view that have no tag in this view,
selects them, and lists them with a link to each one.

You choose which categories to check (Rooms, Doors, Windows, Walls,
Ceilings, Floors, Areas).

Only elements of THIS model are checked. Elements inside links are
not included.
_____________________________________________________________________
How-to:

-> Open the plan / RCP / section to check
-> Click the button
-> Tick the categories to check
-> The untagged elements are selected and listed
_____________________________________________________________________
"""

from Autodesk.Revit.DB import (
    BuiltInCategory, ElementId, FilteredElementCollector, IndependentTag,
    SpatialElementTag, ViewSchedule, ViewSheet
)
from System.Collections.Generic import List
from pyrevit import revit, forms, script

doc = revit.doc
uidoc = revit.uidoc
view = doc.ActiveView
output = script.get_output()

TITLE = "Untagged Elements In View"
CATEGORIES = [
    ("Rooms", BuiltInCategory.OST_Rooms),
    ("Doors", BuiltInCategory.OST_Doors),
    ("Windows", BuiltInCategory.OST_Windows),
    ("Walls", BuiltInCategory.OST_Walls),
    ("Ceilings", BuiltInCategory.OST_Ceilings),
    ("Floors", BuiltInCategory.OST_Floors),
    ("Areas", BuiltInCategory.OST_Areas),
]


def id_int(eid):
    # ElementId.IntegerValue was removed in Revit 2026 -> use .Value there
    try:
        return eid.Value
    except AttributeError:
        return eid.IntegerValue


if isinstance(view, (ViewSheet, ViewSchedule)) or view.IsTemplate:
    forms.alert("Open a model view (plan, RCP, section, elevation) first.",
                title=TITLE, warn_icon=True)
    script.exit()

# ------------------------------------- ASK WHICH CATEGORIES
chosen = forms.SelectFromList.show(
    [name for name, _ in CATEGORIES],
    title="Categories to check in '{}'".format(view.Name),
    button_name="Check",
    multiselect=True)

if not chosen:
    script.exit()

# ------------------------------------- COLLECT WHAT IS TAGGED IN THIS VIEW
tagged = set()

for tag in FilteredElementCollector(doc, view.Id).OfClass(IndependentTag):
    try:
        # Revit 2022+: one tag can point at several elements
        ids = list(tag.GetTaggedLocalElementIds())
    except Exception:
        ids = [tag.TaggedLocalElementId]
    for eid in ids:
        tagged.add(id_int(eid))

for tag in FilteredElementCollector(doc, view.Id).OfClass(SpatialElementTag):
    # room / area / space tags
    for attr in ("Room", "Area", "Space"):
        host = getattr(tag, attr, None)
        if host is not None:
            tagged.add(id_int(host.Id))

# ------------------------------------- FIND THE UNTAGGED ELEMENTS
rows = []
untagged_ids = []
summary = []

for name, bic in CATEGORIES:
    if name not in chosen:
        continue
    total = 0
    missing = 0
    for el in FilteredElementCollector(doc, view.Id) \
            .OfCategory(bic).WhereElementIsNotElementType():
        if name in ("Rooms", "Areas") and el.Area <= 0:
            # unplaced / not enclosed -> nothing to tag
            continue
        total += 1
        if id_int(el.Id) in tagged:
            continue
        missing += 1
        untagged_ids.append(el.Id)
        el_type = doc.GetElement(el.GetTypeId())
        if name in ("Rooms", "Areas"):
            label = "{} {}".format(el.Number, revit.query.get_name(el))
        else:
            label = revit.query.get_name(el_type) if el_type else ""
        rows.append([name, label, output.linkify(el.Id)])
    summary.append("{}: {} untagged of {}".format(name, missing, total))

# ------------------------------------- REPORT
if not untagged_ids:
    forms.alert("Nothing untagged in '{}'.\n\n{}".format(
        view.Name, "\n".join(summary)), title=TITLE)
    script.exit()

uidoc.Selection.SetElementIds(List[ElementId](untagged_ids))

output.print_md("**{} untagged element(s) in '{}'** - now selected".format(
    len(untagged_ids), view.Name))
output.print_md(" | ".join(summary))

output.print_table(
    table_data=rows,
    title="Untagged ({})".format(len(rows)),
    columns=["Category", "Element", "Open"])
