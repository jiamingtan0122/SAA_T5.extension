# -*- coding: utf-8 -*-
__title__ = "Views By Room"
__author__ = "JM"
__doc__ = """Version = 1.0
Date    = 07.12.2026
_____________________________________________________________________
Description:

Creates one cropped floor plan per selected room, named
"<Number> - <Name>".

- Crop = the room's extent plus a margin (default 500 mm).
- You pick the Floor Plan type for the new views.
- Linked rooms (Tab-select) work too: the plan is made on the host
  level at the same elevation.
- A room whose view name already exists is skipped.

Apply your own view template afterwards if needed.
_____________________________________________________________________
How-to:

-> Select the rooms (host or linked)
   (or run with nothing selected and pick them when prompted)
-> Click the button
-> Pick the Floor Plan type, type the margin
-> Done
_____________________________________________________________________
"""

from Autodesk.Revit.DB import (
    BoundingBoxXYZ, BuiltInCategory, BuiltInParameter, ElementId,
    FilteredElementCollector, Level, RevitLinkInstance, Transaction,
    TransactionStatus, View, ViewFamily, ViewFamilyType, ViewPlan, XYZ
)
from Autodesk.Revit.UI.Selection import ISelectionFilter, ObjectType
from System.Collections.Generic import List
from pyrevit import revit, forms, script

doc = revit.doc
uidoc = revit.uidoc
output = script.get_output()

TITLE = "Views By Room"
MM_TO_FT = 1.0 / 304.8
LEVEL_TOLERANCE = 1.0 * MM_TO_FT
ROOM_CAT = int(BuiltInCategory.OST_Rooms)


def id_int(eid):
    # ElementId.IntegerValue was removed in Revit 2026 -> use .Value there
    try:
        return eid.Value
    except AttributeError:
        return eid.IntegerValue


def is_room(el):
    return (el is not None and el.Category is not None
            and id_int(el.Category.Id) == ROOM_CAT)


class RoomFilter(ISelectionFilter):
    def AllowElement(self, element):
        return is_room(element)

    def AllowReference(self, reference, point):
        return False


# ------------------------------------- GET ROOMS (HOST + LINKED)
def rooms_from_refs(refs):
    """[(room, link instance or None)] from picked references."""
    found = []
    for ref in refs:
        if ref.LinkedElementId != ElementId.InvalidElementId:
            link_inst = doc.GetElement(ref.ElementId)
            if isinstance(link_inst, RevitLinkInstance):
                link_doc = link_inst.GetLinkDocument()
                if link_doc:
                    room = link_doc.GetElement(ref.LinkedElementId)
                    if is_room(room):
                        found.append((room, link_inst))
        else:
            room = doc.GetElement(ref.ElementId)
            if is_room(room):
                found.append((room, None))
    return found


try:
    rooms = rooms_from_refs(uidoc.Selection.GetReferences())
except Exception:
    # older Revit without GetReferences -> host rooms only
    rooms = [(doc.GetElement(i), None)
             for i in uidoc.Selection.GetElementIds()
             if is_room(doc.GetElement(i))]

if not rooms:
    # nothing usable selected -> prompt to pick host rooms
    try:
        picked = uidoc.Selection.PickObjects(
            ObjectType.Element, RoomFilter(), "Select rooms, then Finish")
        rooms = rooms_from_refs(picked)
    except Exception:
        script.exit()

rooms = [(room, link) for room, link in rooms if room.Area > 0]

if not rooms:
    forms.alert("No placed rooms selected.", title=TITLE, warn_icon=True)
    script.exit()

# ------------------------------------- ASK TYPE + MARGIN
plan_types = dict(
    (revit.query.get_name(vft), vft)
    for vft in FilteredElementCollector(doc).OfClass(ViewFamilyType)
    if vft.ViewFamily == ViewFamily.FloorPlan)

if not plan_types:
    forms.alert("This model has no Floor Plan view type.", title=TITLE,
                warn_icon=True)
    script.exit()

type_names = sorted(plan_types.keys())
active_type = doc.GetElement(doc.ActiveView.GetTypeId())
if active_type is not None:
    active_name = revit.query.get_name(active_type)
    if active_name in plan_types:
        # the active view's type first
        type_names.remove(active_name)
        type_names.insert(0, active_name)

type_name = forms.SelectFromList.show(
    type_names,
    title="Floor Plan type for {} new view(s)".format(len(rooms)),
    button_name="Select",
    multiselect=False)

if not type_name:
    script.exit()

plan_type = plan_types[type_name]

margin_str = forms.ask_for_string(
    default="500",
    prompt="Margin around each room (mm):",
    title=TITLE)
if margin_str is None:
    script.exit()

try:
    margin = float(margin_str) * MM_TO_FT
    if margin < 0:
        raise ValueError()
except ValueError:
    forms.alert("'{}' is not a valid margin.".format(margin_str),
                title=TITLE, warn_icon=True)
    script.exit()

# ------------------------------------- HELPERS
host_levels = list(FilteredElementCollector(doc).OfClass(Level))
used_names = set(v.Name for v in FilteredElementCollector(doc).OfClass(View))


def host_level_for(room, link_inst):
    """The host level the plan is made on, or None."""
    if link_inst is None:
        return doc.GetElement(room.LevelId)
    link_level = room.Document.GetElement(room.LevelId)
    if link_level is None:
        return None
    elevation = link_level.Elevation + link_inst.GetTotalTransform().Origin.Z
    best = None
    for level in host_levels:
        gap = abs(level.Elevation - elevation)
        if gap <= LEVEL_TOLERANCE and (best is None or gap < best[0]):
            best = (gap, level)
    return best[1] if best else None


def room_extent(room, link_inst):
    """(min x, min y, max x, max y) of the room in host coordinates."""
    bb = room.get_BoundingBox(None)
    if bb is None:
        return None
    corners = [XYZ(x, y, bb.Min.Z)
               for x in (bb.Min.X, bb.Max.X) for y in (bb.Min.Y, bb.Max.Y)]
    if link_inst is not None:
        transform = link_inst.GetTotalTransform()
        corners = [transform.OfPoint(p) for p in corners]
    xs = [p.X for p in corners]
    ys = [p.Y for p in corners]
    return min(xs), min(ys), max(xs), max(ys)


def text_of(room, bip):
    param = room.get_Parameter(bip)
    return (param.AsString() or "") if param else ""


def clean(name):
    """Characters Revit does not allow in a view name."""
    for ch in "\\:{}[]|;<>?`~":
        name = name.replace(ch, "-")
    return name.strip()


# ------------------------------------- CREATE THE VIEWS
created = []
skipped = []
new_ids = []

t = Transaction(doc, TITLE)
t.Start()
for room, link_inst in rooms:
    number = text_of(room, BuiltInParameter.ROOM_NUMBER)
    name = text_of(room, BuiltInParameter.ROOM_NAME)
    view_name = clean("{} - {}".format(number, name))
    row = [number, name]

    if view_name in used_names:
        skipped.append(row + ["A view named '{}' already exists"
                              .format(view_name)])
        continue

    level = host_level_for(room, link_inst)
    if level is None:
        skipped.append(row + ["No level in this model at the linked room's "
                              "level elevation"])
        continue

    extent = room_extent(room, link_inst)
    if extent is None:
        skipped.append(row + ["Room extent could not be read"])
        continue

    try:
        view = ViewPlan.Create(doc, plan_type.Id, level.Id)
        view.Name = view_name

        # the crop box is in the view's own coordinates (plans: X/Y = model
        # X/Y unless the view is rotated; a new plan is not)
        inverse = view.CropBox.Transform.Inverse
        points = [inverse.OfPoint(XYZ(x, y, 0))
                  for x in (extent[0], extent[2])
                  for y in (extent[1], extent[3])]
        crop = BoundingBoxXYZ()
        crop.Transform = view.CropBox.Transform
        crop.Min = XYZ(min(p.X for p in points) - margin,
                       min(p.Y for p in points) - margin,
                       view.CropBox.Min.Z)
        crop.Max = XYZ(max(p.X for p in points) + margin,
                       max(p.Y for p in points) + margin,
                       view.CropBox.Max.Z)
        view.CropBox = crop
        view.CropBoxActive = True
        view.CropBoxVisible = True

        used_names.add(view_name)
        new_ids.append(view.Id)
        created.append([number, name, level.Name, view_name,
                        output.linkify(view.Id)])
    except Exception as e:
        skipped.append(row + [str(e)])
status = t.Commit()

if status != TransactionStatus.Committed:
    forms.alert("Revit did not accept the change - no view was created.",
                title=TITLE, warn_icon=True)
    script.exit()

# leave the new views selected
if new_ids:
    uidoc.Selection.SetElementIds(List[ElementId](new_ids))

# ------------------------------------- REPORT
output.print_md("**Done** - {} view(s) created ({}) | {} skipped".format(
    len(created), type_name, len(skipped)))

if created:
    output.print_table(
        table_data=created,
        title="New views ({})".format(len(created)),
        columns=["Room Number", "Room Name", "Level", "View Name", "Open"])

if skipped:
    output.print_table(
        table_data=skipped,
        title="Skipped ({})".format(len(skipped)),
        columns=["Room Number", "Room Name", "Reason"])
