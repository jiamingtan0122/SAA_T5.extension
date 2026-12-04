# -*- coding: utf-8 -*-
"""List who last changed each view template (worksharing info).

Select views in the Project Browser first to check only the
templates assigned to them, or run with nothing selected to
check every view template in the model.
"""
__title__ = "Template Last Changed"
__author__ = "JM"

from pyrevit import revit, DB, script, forms

doc = revit.doc
uidoc = revit.uidoc
output = script.get_output()

if not doc.IsWorkshared:
    forms.alert("This model is not workshared, so there is no "
                "'last changed by' information.", exitscript=True)

all_views = list(DB.FilteredElementCollector(doc).OfClass(DB.View))
all_templates = [v for v in all_views if v.IsTemplate]

# Count how many views use each template
usage = {}
for v in all_views:
    if v.IsTemplate:
        continue
    tid = v.ViewTemplateId
    if tid and tid != DB.ElementId.InvalidElementId:
        key = str(tid)
        usage[key] = usage.get(key, 0) + 1

# Use templates of selected views if any, otherwise all templates
selected = [doc.GetElement(i) for i in uidoc.Selection.GetElementIds()]
selected_views = [e for e in selected if isinstance(e, DB.View)]

templates = []
scope = "all view templates"
if selected_views:
    scope = "templates of selected views"
    seen = set()
    for v in selected_views:
        t = v if v.IsTemplate else doc.GetElement(v.ViewTemplateId)
        if t is None or str(t.Id) in seen:
            continue
        seen.add(str(t.Id))
        templates.append(t)
    if not templates:
        forms.alert("The selected views have no view template assigned.",
                    exitscript=True)
else:
    templates = all_templates

rows = []
for t in templates:
    try:
        info = DB.WorksharingUtils.GetWorksharingTooltipInfo(doc, t.Id)
    except Exception:
        continue
    rows.append([
        t.Name,
        str(t.ViewType),
        usage.get(str(t.Id), 0),
        info.LastChangedBy,
        info.Creator,
        info.Owner,
        str(t.Id),
    ])

if not rows:
    forms.alert("No view templates found.", exitscript=True)

# Sort by last changed user, then template name
rows.sort(key=lambda r: (r[3].lower(), r[0].lower()))

output.print_table(
    table_data=rows,
    title="View Template Last Changed By ({}: {})".format(scope, len(rows)),
    columns=["Template Name", "View Type", "Views Using", "Last Changed By",
             "Created By", "Current Owner", "Element Id"],
)
