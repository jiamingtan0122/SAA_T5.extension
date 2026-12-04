# -*- coding: utf-8 -*-
"""Hide all similar elements from a linked model in the active view.

Pick (or pre-select with Tab) one or more elements inside a link.
Every element in that same link that is "similar" gets hidden in
the active view, the same as Hide in View > Elements.

Similar means:
- lines: same line style and same kind (model line / detail line)
- anything else: same category and same type

Needs Revit 2023 or later.
"""
__title__ = "Hide Similar In Link"
__author__ = "JM"

from pyrevit import revit, DB, UI, forms, HOST_APP
from Autodesk.Revit.UI.Selection import ObjectType
from Autodesk.Revit.Exceptions import OperationCanceledException
from System.Collections.Generic import List

doc = revit.doc
uidoc = revit.uidoc
view = doc.ActiveView
INVALID = DB.ElementId.InvalidElementId

if int(HOST_APP.version) < 2023:
    forms.alert("This tool needs Revit 2023 or later.", exitscript=True)


def similarity_key(el):
    """What makes two linked elements 'similar'."""
    if isinstance(el, DB.CurveElement):
        style = el.LineStyle
        return ("line", str(el.CurveElementType),
                str(style.Id) if style else "")
    cat = el.Category
    return ("elem", str(cat.Id) if cat else "", str(el.GetTypeId()))


def describe(el, link_doc):
    if isinstance(el, DB.CurveElement):
        style = el.LineStyle
        return "Line style: {}".format(style.Name if style else "?")
    cat = el.Category
    etype = link_doc.GetElement(el.GetTypeId())
    tname = DB.Element.Name.GetValue(etype) if etype else "?"
    return "{}: {}".format(cat.Name if cat else "?", tname)


def candidates(link_inst, link_doc, seed):
    """Elements of the link to test, visible in this view if possible."""
    try:
        # Revit 2024+: only elements of the link visible in this view
        col = DB.FilteredElementCollector(doc, view.Id, link_inst.Id)
    except Exception:
        col = DB.FilteredElementCollector(link_doc)
    col = col.WhereElementIsNotElementType()
    if isinstance(seed, DB.CurveElement):
        return col.OfClass(DB.CurveElement)
    if seed.Category:
        return col.OfCategoryId(seed.Category.Id)
    return col


# 1. Get the seed elements: pre-selection first, otherwise pick one
seeds = []
try:
    seeds = [r for r in uidoc.Selection.GetReferences()
             if r.LinkedElementId != INVALID]
except Exception:
    seeds = []

if not seeds:
    try:
        seeds = [uidoc.Selection.PickObject(
            ObjectType.LinkedElement,
            "Pick an element in the link to hide all similar ones")]
    except OperationCanceledException:
        import sys
        sys.exit()

# 2. Find all similar elements in the same link(s)
to_hide = []
seen = set()
summary = []

for ref in seeds:
    link_inst = doc.GetElement(ref.ElementId)
    if not isinstance(link_inst, DB.RevitLinkInstance):
        continue
    link_doc = link_inst.GetLinkDocument()
    if link_doc is None:
        continue
    seed = link_doc.GetElement(ref.LinkedElementId)
    if seed is None:
        continue

    key = similarity_key(seed)
    count = 0
    for el in candidates(link_inst, link_doc, seed):
        if similarity_key(el) != key:
            continue
        uid = (str(link_inst.Id), str(el.Id))
        if uid in seen:
            continue
        try:
            link_ref = DB.Reference(el).CreateLinkReference(link_inst)
        except Exception:
            continue
        seen.add(uid)
        to_hide.append(link_ref)
        count += 1
    if count:
        summary.append("{}  ({})  -  {}".format(
            describe(seed, link_doc), count, link_inst.Name))

if not to_hide:
    forms.alert("No similar linked elements found in this view.",
                exitscript=True)

# 3. Confirm, select them, and run Revit's own Hide Elements command
msg = "Hide {} linked element(s) in view '{}'?\n\n{}".format(
    len(to_hide), view.Name, "\n".join(summary))
if not forms.alert(msg, yes=True, no=True):
    import sys
    sys.exit()

uidoc.Selection.SetReferences(List[DB.Reference](to_hide))
cmd_id = UI.RevitCommandId.LookupPostableCommandId(
    UI.PostableCommand.HideElements)
HOST_APP.uiapp.PostCommand(cmd_id)
