# -*- coding: utf-8 -*-
__title__ = "Quick Length"
__author__ = "JM"
__doc__ = """Version = 1.0
Date    = 04.12.2026
_____________________________________________________________________
Description:

Adds up the length of the selected elements and shows the total in
metres and millimetres, with a subtotal per category.

Works on walls, model lines, detail lines, beams, railings and other
line-based elements. Elements picked inside a link (Tab-select) are
counted too.
_____________________________________________________________________
How-to:

-> Select the elements (host or linked)
   (or run with nothing selected and pick them when prompted)
-> Click the button
-> Done
_____________________________________________________________________
"""

from Autodesk.Revit.DB import (
    BuiltInParameter, ElementId, LocationCurve, RevitLinkInstance
)
from Autodesk.Revit.UI.Selection import ObjectType
from pyrevit import revit, forms, script

doc = revit.doc
uidoc = revit.uidoc

TITLE = "Quick Length"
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
            ObjectType.Element, "Select elements to measure, then Finish")
        elements = elements_from_refs(picked)
    except Exception:
        script.exit()

if not elements:
    forms.alert("No elements selected.", title=TITLE)
    script.exit()


# ------------------------------------- READ LENGTH
def get_length(el):
    """Length in internal units (ft), 0 if the element has none."""
    try:
        # the element's own curve first (walls, lines, beams...)
        loc = el.Location
        if isinstance(loc, LocationCurve) and loc.Curve is not None:
            if loc.Curve.Length > 0:
                return loc.Curve.Length
        param = el.get_Parameter(BuiltInParameter.CURVE_ELEM_LENGTH)
        if param and param.HasValue and param.AsDouble() > 0:
            return param.AsDouble()
        param = el.LookupParameter("Length")
        if param and param.HasValue and param.AsDouble() > 0:
            return param.AsDouble()
    except Exception:
        pass
    return 0.0


totals = {}     # category name -> [count, length in ft]
skipped = 0

for el in elements:
    length = get_length(el)
    if length <= 0:
        skipped += 1
        continue
    cat_name = el.Category.Name if el.Category else "Other"
    entry = totals.setdefault(cat_name, [0, 0.0])
    entry[0] += 1
    entry[1] += length

if not totals:
    forms.alert("None of the {} selected element(s) has a length."
                .format(len(elements)), title=TITLE, warn_icon=True)
    script.exit()

# ------------------------------------- REPORT
count = sum(entry[0] for entry in totals.values())
total_m = sum(entry[1] for entry in totals.values()) * FT_TO_M

lines = [
    "Elements measured: {}".format(count),
]
if skipped:
    lines.append("Skipped (no length): {}".format(skipped))
lines.append("---------------------------")
for cat_name, entry in sorted(totals.items(), key=lambda kv: -kv[1][1]):
    lines.append("{}: {:,.3f} m  ({})".format(
        cat_name, entry[1] * FT_TO_M, entry[0]))
lines.append("---------------------------")
lines.append("TOTAL: {:,.3f} m".format(total_m))
lines.append("       {:,.0f} mm".format(total_m * 1000.0))

forms.alert("\n".join(lines), title=TITLE)
