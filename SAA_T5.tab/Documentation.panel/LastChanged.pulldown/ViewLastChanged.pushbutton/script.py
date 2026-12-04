# -*- coding: utf-8 -*-
"""List who last changed each view (worksharing info).

Select views in the Project Browser first to check only those,
or run with nothing selected to check every view and view template.
"""
__title__ = "View Last Changed"
__author__ = "JM"

from pyrevit import revit, DB, script, forms

doc = revit.doc
uidoc = revit.uidoc
output = script.get_output()

if not doc.IsWorkshared:
    forms.alert("This model is not workshared, so there is no "
                "'last changed by' information.", exitscript=True)

SKIP_TYPES = [
    DB.ViewType.ProjectBrowser,
    DB.ViewType.SystemBrowser,
    DB.ViewType.Internal,
    DB.ViewType.Undefined,
]

# Use selected views if any, otherwise all views
selected = [doc.GetElement(i) for i in uidoc.Selection.GetElementIds()]
views = [e for e in selected if isinstance(e, DB.View)]
scope = "selected views"
if not views:
    views = list(DB.FilteredElementCollector(doc).OfClass(DB.View))
    scope = "all views"

rows = []
for v in views:
    if v.ViewType in SKIP_TYPES:
        continue
    try:
        info = DB.WorksharingUtils.GetWorksharingTooltipInfo(doc, v.Id)
    except Exception:
        continue
    rows.append([
        v.Name,
        str(v.ViewType),
        "Yes" if v.IsTemplate else "",
        info.LastChangedBy,
        info.Creator,
        info.Owner,
        output.linkify(v.Id),
    ])

if not rows:
    forms.alert("No views found.", exitscript=True)

# Sort by last changed user, then view name
rows.sort(key=lambda r: (r[3].lower(), r[0].lower()))

output.print_table(
    table_data=rows,
    title="View Last Changed By ({}: {})".format(scope, len(rows)),
    columns=["View Name", "View Type", "Template", "Last Changed By",
             "Created By", "Current Owner", "Open"],
)