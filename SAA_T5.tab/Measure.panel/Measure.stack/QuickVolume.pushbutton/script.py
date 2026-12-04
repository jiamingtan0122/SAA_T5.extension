# -*- coding: utf-8 -*-
__title__ = "Quick Volume"
__author__ = "JM"
__doc__ = """Version = 1.0
Date    = 04.12.2026
_____________________________________________________________________
Description:

Adds up the volume of the selected elements and shows the total in
m3, with a subtotal per category.

Works on anything that has a volume: walls, floors, roofs, ceilings,
columns, beams, foundations, rooms, etc. Elements picked inside a
link (Tab-select) are counted too.

Room volumes are only available when "Areas and Volumes" is switched
on in Area and Volume Computations.
_____________________________________________________________________
How-to:

-> Select the elements (host or linked)
   (or run with nothing selected and pick them when prompted)
-> Click the button
-> Done
_____________________________________________________________________
"""

from Autodesk.Revit.DB import BuiltInParameter, ElementId, RevitLinkInstance
from Autodesk.Revit.UI.Selection import ObjectType
from pyrevit import revit, forms, script

doc = revit.doc
uidoc = revit.uidoc

TITLE = "Quick Volume"
CUFT_TO_CUM = 0.028316846592


# ------------------------------------- GET ELEMENTS (HOST + LINKED)
def elements_from_refs(refs):
    """Resolve picked references to elements, following links."""
    elements = []
    for ref in refs:
        if ref.LinkedElementId != ElementId.InvalidElementId:
            link_inst = doc.GetElement(ref.ElementId)
            if isinstance(link_inst, RevitLinkInstance):
                link_doc = link_inst.GetLinkDocument()
                if link_doc:
                    elements.append(link_doc.GetElement(ref.LinkedElementId))
        else:
            elements.append(doc.GetElement(ref.ElementId))
    return [el for el in elements if el is not None]


try:
    elements = elements_from_refs(uidoc.Selection.GetReferences())
except Exception:
    # older Revit without GetReferences -> host elements only
    elements = [doc.GetElement(i) for i in uidoc.Selection.GetElementIds()]

if not elements:
    # nothing pre-selected -> prompt to pick
    try:
        picked = uidoc.Selection.PickObjects(
            ObjectType.Element, "Select elements to measure, then Finish")
        elements = elements_from_refs(picked)
    except Exception:
        script.exit()

if not elements:
    forms.alert("No elements selected.", title=TITLE)
    script.exit()


# ------------------------------------- READ VOLUME
def get_volume(el):
    """Volume in internal units (cu ft), 0 if the element has none."""
    try:
        for bip in (BuiltInParameter.HOST_VOLUME_COMPUTED,
                    BuiltInParameter.ROOM_VOLUME):
            param = el.get_Parameter(bip)
            if param and param.HasValue and param.AsDouble() > 0:
                return param.AsDouble()
        param = el.LookupParameter("Volume")
        if param and param.HasValue and param.AsDouble() > 0:
            return param.AsDouble()
    except Exception:
        pass
    return 0.0


totals = {}     # category name -> [count, volume in cu ft]
skipped = 0

for el in elements:
    volume = get_volume(el)
    if volume <= 0:
        skipped += 1
        continue
    cat_name = el.Category.Name if el.Category else "Other"
    entry = totals.setdefault(cat_name, [0, 0.0])
    entry[0] += 1
    entry[1] += volume

if not totals:
    forms.alert("None of the {} selected element(s) has a volume."
                .format(len(elements)), title=TITLE, warn_icon=True)
    script.exit()

# ------------------------------------- REPORT
count = sum(entry[0] for entry in totals.values())
total_cum = sum(entry[1] for entry in totals.values()) * CUFT_TO_CUM

lines = [
    "Elements measured: {}".format(count),
]
if skipped:
    lines.append("Skipped (no volume): {}".format(skipped))
lines.append("---------------------------")
for cat_name, entry in sorted(totals.items(), key=lambda kv: -kv[1][1]):
    lines.append(u"{}: {:,.3f} m³  ({})".format(
        cat_name, entry[1] * CUFT_TO_CUM, entry[0]))
lines.append("---------------------------")
lines.append(u"TOTAL: {:,.3f} m³".format(total_cum))

forms.alert("\n".join(lines), title=TITLE)
