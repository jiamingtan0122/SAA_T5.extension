# -*- coding: utf-8 -*-
"""
Replace View on Sheet
Version: 1.0
Date: 2026-09-02
Description: Replaces the view in a selected viewport with a different view,
             keeping the viewport at the same location on the sheet. Revit
             has no native "swap view" command, so this captures the
             viewport's box center and type, deletes it, then creates a new
             viewport with the chosen view at the same point.
"""
__title__ = "Replace Viewport"
__author__ = "JM"

import traceback
from Autodesk.Revit.DB import Viewport, Transaction
from Autodesk.Revit.UI.Selection import ObjectType
from pyrevit import revit, script, forms

doc = revit.doc
uidoc = revit.uidoc
output = script.get_output()


def safe_str(s):
    try:
        return unicode(s)
    except:
        return str(s)


def replace_view_on_sheet():
    try:
        old_ref = uidoc.Selection.PickObject(ObjectType.Element, "Select the VIEWPORT to replace")
    except Exception:
        script.get_logger().warning("Selection cancelled.")
        return

    old_viewport = doc.GetElement(old_ref.ElementId)

    if not isinstance(old_viewport, Viewport):
        forms.alert("That's not a viewport. Try again.", exitscript=True)

    sheet_id = old_viewport.SheetId

    new_view = forms.select_views(title="Select the NEW view to place on sheet", multiple=False)
    if not new_view:
        script.get_logger().warning("No view selected.")
        return

    new_view_id = new_view.Id

    t = Transaction(doc, "Replace View on Sheet")
    t.Start()
    try:
        center = old_viewport.GetBoxCenter()
        vp_type_id = old_viewport.GetTypeId()

        doc.Delete(old_viewport.Id)

        new_viewport = Viewport.Create(doc, sheet_id, new_view_id, center)
        new_viewport.ChangeTypeId(vp_type_id)

        t.Commit()
    except Exception:
        t.RollBack()
        raise

    forms.alert("View replaced successfully.")


if __name__ == "__main__":
    try:
        replace_view_on_sheet()
    except Exception:
        print(safe_str(traceback.format_exc()))