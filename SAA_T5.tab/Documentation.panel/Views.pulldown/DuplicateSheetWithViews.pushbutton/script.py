# -*- coding: utf-8 -*-
__title__ = "Duplicate Sheet With Views"
__author__ = "JM"
__doc__ = """Version = 1.0
Date    = 07.12.2026
_____________________________________________________________________
Description:

Makes a complete copy of each selected sheet:

- title block, sheet parameters, and text / lines on the sheet
- every view: DUPLICATED and placed at the same position
  (with detailing, without detailing, or as dependent)
- legends and schedules: the SAME one is placed again

The new sheet gets the old number plus a suffix (default "-COPY").
Revisions on the sheet are not copied.
_____________________________________________________________________
How-to:

-> Select sheets in the Project Browser
   (or run with nothing selected and choose them from a list)
-> Click the button
-> Pick how to duplicate the views, and the number suffix
-> Done
_____________________________________________________________________
"""

from Autodesk.Revit.DB import (
    BuiltInCategory, CopyPasteOptions, ElementId, ElementTransformUtils,
    FilteredElementCollector, ScheduleSheetInstance, StorageType,
    Transaction, TransactionStatus, Transform, ViewDuplicateOption,
    Viewport, ViewSheet, ViewType
)
from System.Collections.Generic import List
from pyrevit import revit, forms, script

doc = revit.doc
uidoc = revit.uidoc
output = script.get_output()

TITLE = "Duplicate Sheet With Views"
OPTIONS = [
    ("With Detailing", ViewDuplicateOption.WithDetailing),
    ("Without Detailing", ViewDuplicateOption.Duplicate),
    ("As Dependent", ViewDuplicateOption.AsDependent),
]
SKIP_PARAMS = ("Sheet Number", "Sheet Name")
# revisions are not carried over to the copy
NOT_COPIED_CATS = (int(BuiltInCategory.OST_RevisionClouds),
                   int(BuiltInCategory.OST_RevisionCloudTags))


def id_int(eid):
    # ElementId.IntegerValue was removed in Revit 2026 -> use .Value there
    try:
        return eid.Value
    except AttributeError:
        return eid.IntegerValue


# ------------------------------------- GET SHEETS
sheets = [el for el in revit.get_selection()
          if isinstance(el, ViewSheet) and not el.IsPlaceholder]

if not sheets:
    # nothing pre-selected -> choose from a list
    sheets = forms.select_sheets(title="Select Sheets to Duplicate",
                                 button_name="Duplicate",
                                 include_placeholder=False)

if not sheets:
    script.exit()

# ------------------------------------- ASK HOW
choice = forms.CommandSwitchWindow.show(
    [name for name, _ in OPTIONS],
    message="Duplicate the views on {} sheet(s):".format(len(sheets)))

if not choice:
    script.exit()

option = dict(OPTIONS)[choice]

suffix = forms.ask_for_string(
    default="-COPY",
    prompt="Text to add to the end of the new Sheet Number:",
    title=TITLE)
if not suffix:
    script.exit()

used_numbers = set(
    s.SheetNumber for s in FilteredElementCollector(doc).OfClass(ViewSheet))


def free_number(wanted):
    """'wanted', or 'wanted 2', 'wanted 3'... if it is already taken."""
    number = wanted
    n = 2
    while number in used_numbers:
        number = "{} {}".format(wanted, n)
        n += 1
    used_numbers.add(number)
    return number


# ------------------------------------- HELPERS
def copy_sheet_parameters(source, target):
    """Editable sheet parameters (drawn by, checked by, custom ones...)."""
    for param in source.Parameters:
        try:
            if param.IsReadOnly or param.Definition.Name in SKIP_PARAMS:
                continue
            other = target.LookupParameter(param.Definition.Name)
            if other is None or other.IsReadOnly:
                continue
            if param.StorageType == StorageType.String:
                other.Set(param.AsString() or "")
            elif param.StorageType == StorageType.Integer:
                other.Set(param.AsInteger())
            elif param.StorageType == StorageType.Double:
                other.Set(param.AsDouble())
            elif param.StorageType == StorageType.ElementId:
                other.Set(param.AsElementId())
        except Exception:
            pass


def sheet_only_elements(sheet):
    """Things drawn on the sheet itself: title blocks, text, lines, symbols.
    Viewports and schedules are placed separately."""
    ids = List[ElementId]()
    for el in FilteredElementCollector(doc, sheet.Id) \
            .WhereElementIsNotElementType():
        if isinstance(el, (Viewport, ScheduleSheetInstance)):
            continue
        if el.Category is None:
            continue
        if id_int(el.Category.Id) in NOT_COPIED_CATS:
            continue
        try:
            if id_int(el.OwnerViewId) != id_int(sheet.Id):
                continue
        except Exception:
            continue
        ids.Add(el.Id)
    return ids


def copy_viewport_look(old_vp, new_vp):
    """Viewport type, rotation and title position."""
    try:
        if new_vp.GetTypeId() != old_vp.GetTypeId():
            new_vp.ChangeTypeId(old_vp.GetTypeId())
    except Exception:
        pass
    try:
        new_vp.Rotation = old_vp.Rotation
    except Exception:
        pass
    try:
        # the box centre can shift after a type / rotation change
        new_vp.SetBoxCenter(old_vp.GetBoxCenter())
    except Exception:
        pass
    try:
        # Revit 2022+
        new_vp.LabelOffset = old_vp.LabelOffset
        new_vp.LabelLineLength = old_vp.LabelLineLength
    except Exception:
        pass


# ------------------------------------- DUPLICATE
done = []
problems = []
new_sheet_ids = []

t = Transaction(doc, TITLE)
t.Start()
for sheet in sheets:
    row_id = "{} - {}".format(sheet.SheetNumber, sheet.Name)
    try:
        # an empty sheet (no title block): the title blocks are copied over
        # below, with their own values
        new_sheet = ViewSheet.Create(doc, ElementId.InvalidElementId)
        new_sheet.SheetNumber = free_number(sheet.SheetNumber + suffix)
        new_sheet.Name = sheet.Name
    except Exception as e:
        problems.append([row_id, "Sheet", "Could not create the copy: {}"
                         .format(e)])
        continue

    copy_sheet_parameters(sheet, new_sheet)

    # title blocks, text, lines, symbols on the sheet
    try:
        ids = sheet_only_elements(sheet)
        if ids.Count:
            ElementTransformUtils.CopyElements(
                sheet, ids, new_sheet, Transform.Identity, CopyPasteOptions())
    except Exception as e:
        problems.append([row_id, "Title block / sheet annotation",
                         "Not copied: {}".format(e)])

    # views
    views_done = 0
    for vp_id in sheet.GetAllViewports():
        old_vp = doc.GetElement(vp_id)
        view = doc.GetElement(old_vp.ViewId)
        try:
            if view.ViewType == ViewType.Legend:
                # the same legend can be on many sheets
                new_view_id = view.Id
            elif view.CanViewBeDuplicated(option):
                new_view_id = view.Duplicate(option)
            else:
                problems.append([row_id, view.Name,
                                 "Cannot be duplicated " + choice.lower()
                                 + " - left out"])
                continue
            new_vp = Viewport.Create(doc, new_sheet.Id, new_view_id,
                                     old_vp.GetBoxCenter())
            copy_viewport_look(old_vp, new_vp)
            views_done += 1
        except Exception as e:
            problems.append([row_id, view.Name, "Not placed: {}".format(e)])

    # schedules (the same schedule is placed again)
    schedules_done = 0
    for inst in FilteredElementCollector(doc, sheet.Id) \
            .OfClass(ScheduleSheetInstance):
        try:
            if inst.IsTitleblockRevisionSchedule:
                # comes with the title block
                continue
            ScheduleSheetInstance.Create(doc, new_sheet.Id, inst.ScheduleId,
                                         inst.Point)
            schedules_done += 1
        except Exception as e:
            problems.append([row_id, "Schedule", "Not placed: {}".format(e)])

    new_sheet_ids.append(new_sheet.Id)
    done.append([sheet.SheetNumber, new_sheet.SheetNumber, new_sheet.Name,
                 views_done, schedules_done, output.linkify(new_sheet.Id)])
status = t.Commit()

if status != TransactionStatus.Committed:
    forms.alert("Revit did not accept the change - no sheet was duplicated.",
                title=TITLE, warn_icon=True)
    script.exit()

# leave the new sheets selected
if new_sheet_ids:
    uidoc.Selection.SetElementIds(List[ElementId](new_sheet_ids))

# ------------------------------------- REPORT
output.print_md("**Done** - {} sheet(s) duplicated ({}) | {} item(s) to "
                "check".format(len(done), choice, len(problems)))

if done:
    output.print_table(
        table_data=done,
        title="New sheets ({})".format(len(done)),
        columns=["Original", "New Number", "Name", "Views", "Schedules",
                 "Open"])

if problems:
    output.print_table(
        table_data=problems,
        title="To check ({})".format(len(problems)),
        columns=["Sheet", "Item", "What happened"])
