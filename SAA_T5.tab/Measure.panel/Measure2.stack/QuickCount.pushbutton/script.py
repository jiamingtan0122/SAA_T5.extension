# -*- coding: utf-8 -*-
__title__ = "Quick Count"
__author__ = "JM"
__doc__ = """Version = 1.0
Date    = 07.12.2026
_____________________________________________________________________
Description:

Counts the selected elements and shows the total, with a subtotal
per category and per type.

Works on anything you can select. Elements picked inside a link
(Tab-select) are counted too.
_____________________________________________________________________
How-to:

-> Select the elements (host or linked)
   (or run with nothing selected and pick them when prompted)
-> Click the button
-> Done
_____________________________________________________________________
"""

from Autodesk.Revit.DB import ElementId, RevitLinkInstance
from Autodesk.Revit.UI.Selection import ObjectType
from pyrevit import revit, forms, script

doc = revit.doc
uidoc = revit.uidoc
output = script.get_output()

TITLE = "Quick Count"
MAX_DIALOG_LINES = 22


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
            ObjectType.Element, "Select elements to count, then Finish")
        elements = elements_from_refs(picked)
    except Exception:
        script.exit()

if not elements:
    forms.alert("No elements selected.", title=TITLE)
    script.exit()


# ------------------------------------- COUNT
def type_name(el):
    """Name of the element's type, '-' if it has none (rooms, lines...)."""
    try:
        el_type = el.Document.GetElement(el.GetTypeId())
        if el_type is not None:
            return revit.query.get_name(el_type) or "-"
    except Exception:
        pass
    return "-"


counts = {}     # category name -> {type name: count}

for el in elements:
    cat_name = el.Category.Name if el.Category else "Other"
    types = counts.setdefault(cat_name, {})
    name = type_name(el)
    types[name] = types.get(name, 0) + 1

# ------------------------------------- REPORT
total = len(elements)
categories = sorted(counts.items(),
                    key=lambda kv: (-sum(kv[1].values()), kv[0]))

lines = []
rows = []
for cat_name, types in categories:
    subtotal = sum(types.values())
    lines.append("{}: {}".format(cat_name, subtotal))
    for name, count in sorted(types.items(), key=lambda kv: (-kv[1], kv[0])):
        rows.append([cat_name, name, count])
        if name != "-" or len(types) > 1:
            lines.append("      {}: {}".format(name, count))

if len(lines) <= MAX_DIALOG_LINES:
    forms.alert("\n".join(
        ["Elements selected: {}".format(total),
         "---------------------------"]
        + lines
        + ["---------------------------",
           "TOTAL: {}".format(total)]), title=TITLE)
else:
    # too long for a dialog -> list it in the output window
    output.print_md("**{} elements in {} categories**".format(
        total, len(categories)))
    output.print_table(
        table_data=[[c, sum(t.values())] for c, t in categories],
        title="By category",
        columns=["Category", "Count"])
    output.print_table(
        table_data=rows,
        title="By category and type",
        columns=["Category", "Type", "Count"])
