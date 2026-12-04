# -*- coding: utf-8 -*-
__title__ = "Duplicate Selected Views"
__author__ = "JM"
__doc__ = """Version = 1.0
Date    = 04.12.2026
_____________________________________________________________________
Description:

Duplicates many views in one go, the same as right-click >
Duplicate View, with one of the three options:

- With Detailing
- Without Detailing
- As Dependent

Views that Revit cannot duplicate with the chosen option (for
example a 3D view as a dependent) are skipped and listed at the
end. The new views are left selected.
_____________________________________________________________________
How-to:

-> Select views in the Project Browser
   (or run with nothing selected and choose them from a list)
-> Click the button
-> Pick the duplicate option
-> Done
_____________________________________________________________________
"""

from Autodesk.Revit.DB import (
    ElementId, Transaction, View, ViewDuplicateOption, ViewSheet
)
from System.Collections.Generic import List
from pyrevit import revit, forms, script

doc = revit.doc
uidoc = revit.uidoc
output = script.get_output()

TITLE = "Duplicate Selected Views"
OPTIONS = [
    ("With Detailing", ViewDuplicateOption.WithDetailing),
    ("Without Detailing", ViewDuplicateOption.Duplicate),
    ("As Dependent", ViewDuplicateOption.AsDependent),
]

# ------------------------------------- GET VIEWS
views = [el for el in revit.get_selection()
         if isinstance(el, View)
         and not isinstance(el, ViewSheet)
         and not el.IsTemplate]

if not views:
    # nothing pre-selected -> choose from a list
    views = forms.select_views(title="Select Views to Duplicate",
                               button_name="Select")

if not views:
    script.exit()

# ------------------------------------- ASK HOW TO DUPLICATE
choice = forms.CommandSwitchWindow.show(
    [name for name, _ in OPTIONS],
    message="Duplicate {} view(s):".format(len(views)))

if not choice:
    script.exit()

option = dict(OPTIONS)[choice]

# ------------------------------------- DUPLICATE
created = []
skipped = []
new_ids = []

t = Transaction(doc, TITLE)
t.Start()
for view in views:
    if not view.CanViewBeDuplicated(option):
        skipped.append([view.Name, str(view.ViewType),
                        "Cannot be duplicated " + choice.lower()])
        continue
    try:
        new_id = view.Duplicate(option)
        new_ids.append(new_id)
        created.append([view.Name, doc.GetElement(new_id).Name,
                        output.linkify(new_id)])
    except Exception as e:
        skipped.append([view.Name, str(view.ViewType), str(e)])
t.Commit()

# leave the new views selected
if new_ids:
    uidoc.Selection.SetElementIds(List[ElementId](new_ids))

# ------------------------------------- REPORT
output.print_md("**Done** - {} view(s) duplicated ({}) | {} skipped".format(
    len(created), choice, len(skipped)))

if created:
    output.print_table(
        table_data=created,
        title="New views ({})".format(len(created)),
        columns=["Original", "New View", "Open"])

if skipped:
    output.print_table(
        table_data=skipped,
        title="Skipped ({})".format(len(skipped)),
        columns=["View", "View Type", "Reason"])
