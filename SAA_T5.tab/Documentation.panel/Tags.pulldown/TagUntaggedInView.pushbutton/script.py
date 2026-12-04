# -*- coding: utf-8 -*-
__title__ = "Tag Untagged In View"
__author__ = "JM"
__doc__ = """Version = 1.0
Date    = 04.12.2026
_____________________________________________________________________
Description:

Places a tag on every element in the active view that has no tag in
this view yet. Elements that are already tagged are left alone.

Categories: Rooms, Doors, Windows, Walls, Ceilings, Floors, Areas.

The tag used is the DEFAULT tag type of each category (the one Revit
uses for Tag by Category). Tags are placed at the element's centre
with no leader - move them afterwards if needed.

Only elements of THIS model are tagged. Elements inside links are
not included.
_____________________________________________________________________
How-to:

-> Open the plan / RCP / section to tag
-> (optional) select the elements to tag, e.g. straight after
   running "Untagged Elements In View"
-> Click the button
-> Nothing selected: tick the categories to tag
-> Done
_____________________________________________________________________
"""

from Autodesk.Revit.DB import (
    BuiltInCategory, ElementId, FilteredElementCollector, IndependentTag,
    LinkElementId, LocationCurve, LocationPoint, Reference,
    SpatialElementTag, TagMode, TagOrientation, Transaction, UV,
    ViewSchedule, ViewSheet, XYZ
)
from System.Collections.Generic import List
from pyrevit import revit, forms, script

doc = revit.doc
uidoc = revit.uidoc
view = doc.ActiveView
output = script.get_output()

TITLE = "Tag Untagged In View"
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


CAT_NAMES = dict((int(bic), name) for name, bic in CATEGORIES)


def category_name(el):
    """'Rooms', 'Doors'... or None if this tool does not tag it."""
    if el.Category is None:
        return None
    return CAT_NAMES.get(id_int(el.Category.Id))


if isinstance(view, (ViewSheet, ViewSchedule)) or view.IsTemplate:
    forms.alert("Open a model view (plan, RCP, section, elevation) first.",
                title=TITLE, warn_icon=True)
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

# ------------------------------------- GET ELEMENTS TO TAG
candidates = [el for el in revit.get_selection() if category_name(el)]
scope = "selected elements"

if not candidates:
    # nothing usable selected -> ask which categories
    chosen = forms.SelectFromList.show(
        [name for name, _ in CATEGORIES],
        title="Categories to tag in '{}'".format(view.Name),
        button_name="Tag",
        multiselect=True)
    if not chosen:
        script.exit()
    scope = ", ".join(chosen)
    for name, bic in CATEGORIES:
        if name in chosen:
            candidates.extend(
                FilteredElementCollector(doc, view.Id)
                .OfCategory(bic).WhereElementIsNotElementType())

to_tag = []
for el in candidates:
    name = category_name(el)
    if name in ("Rooms", "Areas") and el.Area <= 0:
        # unplaced / not enclosed -> nothing to tag
        continue
    if id_int(el.Id) in tagged:
        continue
    to_tag.append(el)

if not to_tag:
    forms.alert("Nothing to tag in '{}' - every element checked ({}) "
                "already has a tag.".format(view.Name, scope), title=TITLE)
    script.exit()

if not forms.alert("Tag {} untagged element(s) in '{}'?".format(
        len(to_tag), view.Name), title=TITLE, yes=True, no=True):
    script.exit()


# ------------------------------------- WHERE TO PUT THE TAG
def tag_point(el):
    """Centre of the element as seen in this view."""
    loc = el.Location
    if isinstance(loc, LocationPoint):
        return loc.Point
    if isinstance(loc, LocationCurve) and loc.Curve is not None:
        return loc.Curve.Evaluate(0.5, True)
    bb = el.get_BoundingBox(view)
    if bb is None:
        return None
    return XYZ((bb.Min.X + bb.Max.X) / 2.0,
               (bb.Min.Y + bb.Max.Y) / 2.0,
               (bb.Min.Z + bb.Max.Z) / 2.0)


def place_tag(el, name, point):
    if name == "Rooms":
        return doc.Create.NewRoomTag(
            LinkElementId(el.Id), UV(point.X, point.Y), view.Id)
    if name == "Areas":
        return doc.Create.NewAreaTag(view, el, UV(point.X, point.Y))
    return IndependentTag.Create(
        doc, view.Id, Reference(el), False,
        TagMode.TBM_ADD_BY_CATEGORY, TagOrientation.Horizontal, point)


# ------------------------------------- TAG
placed = {}     # category name -> count
failed = []
new_ids = []

t = Transaction(doc, TITLE)
t.Start()
for el in to_tag:
    name = category_name(el)
    try:
        point = tag_point(el)
        if point is None:
            raise Exception("No location found for this element")
        new_tag = place_tag(el, name, point)
        if new_tag is None:
            raise Exception("Revit did not create a tag")
        new_ids.append(new_tag.Id)
        placed[name] = placed.get(name, 0) + 1
    except Exception as e:
        # usually: no tag family loaded for the category, or this
        # category cannot be tagged in this type of view
        failed.append([name, output.linkify(el.Id), str(e)])
t.Commit()

# leave the new tags selected so they can be moved together
if new_ids:
    uidoc.Selection.SetElementIds(List[ElementId](new_ids))

# ------------------------------------- REPORT
output.print_md("**Done** - {} tag(s) placed in '{}' | {} failed".format(
    len(new_ids), view.Name, len(failed)))

if placed:
    output.print_md(" | ".join(
        "{}: {}".format(name, placed[name])
        for name, _ in CATEGORIES if name in placed))

if failed:
    output.print_table(
        table_data=failed,
        title="Not tagged ({})".format(len(failed)),
        columns=["Category", "Open", "Reason"])
