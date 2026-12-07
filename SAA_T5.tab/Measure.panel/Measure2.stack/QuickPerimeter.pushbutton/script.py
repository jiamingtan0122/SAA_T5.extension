# -*- coding: utf-8 -*-
__title__ = "Quick Perimeter"
__author__ = "JM"
__doc__ = """Version = 1.0
Date    = 07.12.2026
_____________________________________________________________________
Description:

Adds up the perimeter of the selected rooms, areas, floors, ceilings
and roofs, and shows the total in metres and millimetres, with a
subtotal per category.

Elements picked inside a link (Tab-select) are counted too.

Anything without a perimeter (walls, doors, lines...) is skipped and
counted separately - use Quick Length for those.
_____________________________________________________________________
How-to:

-> Select the rooms / areas / floors (host or linked)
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

TITLE = "Quick Perimeter"
FT_TO_M = 0.3048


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
            ObjectType.Element, "Select rooms / areas / floors, then Finish")
        elements = elements_from_refs(picked)
    except Exception:
        script.exit()

if not elements:
    forms.alert("No elements selected.", title=TITLE)
    script.exit()


# ------------------------------------- READ PERIMETER
def get_perimeter(el):
    """Perimeter in internal units (ft), 0 if the element has none."""
    try:
        for bip in (BuiltInParameter.ROOM_PERIMETER,
                    BuiltInParameter.HOST_PERIMETER_COMPUTED):
            param = el.get_Parameter(bip)
            if param and param.HasValue and param.AsDouble() > 0:
                return param.AsDouble()
        param = el.LookupParameter("Perimeter")
        if param and param.HasValue and param.AsDouble() > 0:
            return param.AsDouble()
    except Exception:
        pass
    return 0.0


totals = {}     # category name -> [count, perimeter in ft]
skipped = 0

for el in elements:
    perimeter = get_perimeter(el)
    if perimeter <= 0:
        skipped += 1
        continue
    cat_name = el.Category.Name if el.Category else "Other"
    entry = totals.setdefault(cat_name, [0, 0.0])
    entry[0] += 1
    entry[1] += perimeter

if not totals:
    forms.alert("None of the {} selected element(s) has a perimeter.\n"
                "Select rooms, areas, floors, ceilings or roofs."
                .format(len(elements)), title=TITLE, warn_icon=True)
    script.exit()

# ------------------------------------- REPORT
count = sum(entry[0] for entry in totals.values())
total_m = sum(entry[1] for entry in totals.values()) * FT_TO_M

lines = [
    "Elements measured: {}".format(count),
]
if skipped:
    lines.append("Skipped (no perimeter): {}".format(skipped))
lines.append("---------------------------")
for cat_name, entry in sorted(totals.items(), key=lambda kv: -kv[1][1]):
    lines.append("{}: {:,.3f} m  ({})".format(
        cat_name, entry[1] * FT_TO_M, entry[0]))
lines.append("---------------------------")
lines.append("TOTAL: {:,.3f} m".format(total_m))
lines.append("       {:,.0f} mm".format(total_m * 1000.0))

forms.alert("\n".join(lines), title=TITLE)
