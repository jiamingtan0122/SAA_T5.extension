# -*- coding: utf-8 -*-
__title__ = "Viewport Title Align"
__author__ = "JM"
__doc__ = """Version = 1.0
Date    = 04.12.2026
_____________________________________________________________________
Description:

Copies the position of one viewport (the reference) or its title to
the viewports on other sheets, so the whole set lines up.

Three modes:

- Title - same position on sheet: the title lands on the same spot
  of the sheet as the reference title. Title line length is matched.
- Title - same offset from viewport: the title sits at the same
  distance from its own viewport as the reference title does.
  Title line length is matched.
- Viewport - same position on sheet: the viewport centre is moved to
  the same spot of the sheet as the reference viewport.

The two "same position on sheet" modes only touch sheets that have
exactly ONE viewport (otherwise everything would be stacked on one
spot). Those sheets are skipped and listed at the end.

Needs Revit 2022 or later.
_____________________________________________________________________
How-to:

-> Open the sheet that looks right
-> Click the button and pick the reference viewport
   (or select that one viewport first)
-> Pick the mode
-> Select the sheets to fix
-> Done
_____________________________________________________________________
"""

from Autodesk.Revit.DB import (
    FilteredElementCollector, Transaction, Viewport, ViewSheet, XYZ
)
from Autodesk.Revit.UI.Selection import ISelectionFilter, ObjectType
from pyrevit import revit, forms, script

doc = revit.doc
uidoc = revit.uidoc
output = script.get_output()

TITLE = "Viewport Title Align"
MODE_TITLE_SHEET = "Title - same position on sheet"
MODE_TITLE_OFFSET = "Title - same offset from viewport"
MODE_VIEWPORT = "Viewport - same position on sheet"


class ViewportFilter(ISelectionFilter):
    def AllowElement(self, element):
        return isinstance(element, Viewport)

    def AllowReference(self, reference, point):
        return False


# ------------------------------------- GET REFERENCE VIEWPORT
selection = revit.get_selection()
picked = [el for el in selection if isinstance(el, Viewport)]

ref_vp = None
if len(picked) == 1:
    ref_vp = picked[0]
else:
    if not isinstance(doc.ActiveView, ViewSheet):
        forms.alert("Open the sheet that has the reference viewport first.",
                    title=TITLE, warn_icon=True)
        script.exit()
    try:
        ref = uidoc.Selection.PickObject(
            ObjectType.Element, ViewportFilter(),
            "Pick the reference viewport (the one that looks right)")
        ref_vp = doc.GetElement(ref.ElementId)
    except Exception:
        script.exit()

if ref_vp is None:
    script.exit()

if not hasattr(ref_vp, "LabelOffset"):
    forms.alert("This tool needs Revit 2022 or later.", title=TITLE,
                warn_icon=True)
    script.exit()

# ------------------------------------- ASK WHAT TO MATCH
mode = forms.CommandSwitchWindow.show(
    [MODE_TITLE_SHEET, MODE_TITLE_OFFSET, MODE_VIEWPORT],
    message="Match to the reference viewport:")

if not mode:
    script.exit()

# ------------------------------------- GET TARGET SHEETS
sheets = [el for el in selection if isinstance(el, ViewSheet)]

if not sheets:
    # no sheets pre-selected -> choose from a list
    sheets = forms.select_sheets(title="Select Sheets to Align",
                                 button_name="Align")

if not sheets:
    script.exit()


# ------------------------------------- HELPERS
def box_min(vp):
    """Lower-left corner of the viewport box (without its title)."""
    return vp.GetBoxOutline().MinimumPoint


def title_position(vp):
    """Where the left end of the title line sits on the sheet."""
    corner = box_min(vp)
    offset = vp.LabelOffset
    return XYZ(corner.X + offset.X, corner.Y + offset.Y, 0)


ref_offset = ref_vp.LabelOffset
ref_title_pos = title_position(ref_vp)
ref_line_length = ref_vp.LabelLineLength
ref_center = ref_vp.GetBoxCenter()
single_only = mode in (MODE_TITLE_SHEET, MODE_VIEWPORT)


def align(vp):
    if mode == MODE_VIEWPORT:
        vp.SetBoxCenter(ref_center)
        return
    if mode == MODE_TITLE_OFFSET:
        vp.LabelOffset = ref_offset
    else:
        corner = box_min(vp)
        vp.LabelOffset = XYZ(ref_title_pos.X - corner.X,
                             ref_title_pos.Y - corner.Y, 0)
    vp.LabelLineLength = ref_line_length


# ------------------------------------- ALIGN
done = []
skipped = []

t = Transaction(doc, TITLE)
t.Start()
for sheet in sheets:
    viewports = [doc.GetElement(i) for i in sheet.GetAllViewports()]
    viewports = [vp for vp in viewports if vp.Id != ref_vp.Id]
    row = [sheet.SheetNumber, sheet.Name]

    if not viewports:
        if sheet.Id != ref_vp.SheetId:
            skipped.append(row + ["No viewport on this sheet"])
        continue

    if single_only and len(sheet.GetAllViewports()) != 1:
        skipped.append(row + ["{} viewports on this sheet (needs exactly 1)"
                              .format(len(sheet.GetAllViewports()))])
        continue

    changed = 0
    for vp in viewports:
        try:
            align(vp)
            changed += 1
        except Exception as e:
            skipped.append(row + [str(e)])
    if changed:
        done.append(row + [changed, output.linkify(sheet.Id)])
t.Commit()

# ------------------------------------- REPORT
output.print_md("**Done** - {} | {} sheet(s) aligned | {} skipped".format(
    mode, len(done), len(skipped)))

if done:
    output.print_table(
        table_data=done,
        title="Aligned ({})".format(len(done)),
        columns=["Sheet Number", "Sheet Name", "Viewports", "Open"])

if skipped:
    output.print_table(
        table_data=skipped,
        title="Skipped ({})".format(len(skipped)),
        columns=["Sheet Number", "Sheet Name", "Reason"])
