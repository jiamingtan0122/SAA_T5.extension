# -*- coding: utf-8 -*-
__title__ = "Copy Filters Between Views"
__author__ = "JM"
__doc__ = """Version = 1.0
Date    = 07.12.2026
_____________________________________________________________________
Description:

Copies view filters from one view or view template to others, with
their graphic overrides and their Visibility / Enable ticks.

- You pick which filters to copy. A filter the target already has
  is updated to match; the target's other filters are left alone.
- A target whose filters are set by its view template is skipped
  and listed. Pick the template itself as the target instead.
- A template protected by BIMGuard cannot be changed.
_____________________________________________________________________
How-to:

-> Open the source view (or pick the source from a list)
-> Click the button
-> Tick the filters to copy, then tick the targets
-> Done
_____________________________________________________________________
"""

from Autodesk.Revit.DB import (
    BuiltInParameter, FilteredElementCollector, Transaction,
    TransactionStatus, View, ViewType
)
from pyrevit import revit, forms, script

doc = revit.doc
uidoc = revit.uidoc
output = script.get_output()

TITLE = "Copy Filters Between Views"
ACTIVE_LABEL = "Active view"
NO_FILTER_TYPES = (
    ViewType.DrawingSheet, ViewType.Schedule, ViewType.Legend,
    ViewType.ProjectBrowser, ViewType.SystemBrowser, ViewType.Internal,
    ViewType.Undefined, ViewType.Report, ViewType.ColumnSchedule,
    ViewType.PanelSchedule,
)


def id_int(eid):
    # ElementId.IntegerValue was removed in Revit 2026 -> use .Value there
    try:
        return eid.Value
    except AttributeError:
        return eid.IntegerValue


def can_have_filters(view):
    try:
        return (view.ViewType not in NO_FILTER_TYPES
                and view.AreGraphicsOverridesAllowed())
    except Exception:
        return False


def filter_count(view):
    try:
        return view.GetFilters().Count
    except Exception:
        return 0


def label(view):
    kind = "TEMPLATE" if view.IsTemplate else str(view.ViewType)
    return "{}  [{}]".format(view.Name, kind)


all_views = sorted(
    [v for v in FilteredElementCollector(doc).OfClass(View)
     if can_have_filters(v)],
    key=lambda v: (not v.IsTemplate, v.Name.lower()))

by_label = {}
for v in all_views:
    text = label(v)
    if text in by_label:
        # same name and type twice -> tell them apart by Id
        text = "{}  (Id {})".format(text, id_int(v.Id))
    by_label[text] = v

# ------------------------------------- GET SOURCE
active = doc.ActiveView
source = None

if can_have_filters(active) and filter_count(active):
    choice = forms.CommandSwitchWindow.show(
        ["{}: {}".format(ACTIVE_LABEL, active.Name),
         "Pick another view / template"],
        message="Copy filters FROM:")
    if not choice:
        script.exit()
    if choice.startswith(ACTIVE_LABEL):
        source = active

if source is None:
    with_filters = [text for text, v in by_label.items() if filter_count(v)]
    if not with_filters:
        forms.alert("No view or view template in this model has filters.",
                    title=TITLE, warn_icon=True)
        script.exit()
    picked = forms.SelectFromList.show(
        sorted(with_filters, key=lambda s: ("[TEMPLATE]" not in s, s.lower())),
        title="Copy filters FROM (source)",
        button_name="Select",
        multiselect=False)
    if not picked:
        script.exit()
    source = by_label[picked]

# ------------------------------------- ASK WHICH FILTERS
filters = {}
for filter_id in source.GetFilters():
    element = doc.GetElement(filter_id)
    if element is not None:
        filters[element.Name] = filter_id

filter_names = forms.SelectFromList.show(
    sorted(filters.keys(), key=lambda s: s.lower()),
    title="Filters to copy from '{}'".format(source.Name),
    button_name="Copy",
    multiselect=True)

if not filter_names:
    script.exit()

# ------------------------------------- ASK TARGETS
target_labels = forms.SelectFromList.show(
    [text for text, v in sorted(
        by_label.items(),
        key=lambda kv: (not kv[1].IsTemplate, kv[0].lower()))
     if v.Id != source.Id],
    title="Copy {} filter(s) TO (targets)".format(len(filter_names)),
    button_name="Copy",
    multiselect=True)

if not target_labels:
    script.exit()

targets = [by_label[text] for text in target_labels]


def controlled_by_template(view):
    """True if this view's filters are set by its view template."""
    if view.IsTemplate:
        return False
    template = doc.GetElement(view.ViewTemplateId)
    if template is None:
        return False
    try:
        vis_filters = int(BuiltInParameter.VIS_GRAPHICS_FILTERS)
        not_controlled = [id_int(i)
                          for i in template.GetNonControlledTemplateParameterIds()]
        return vis_filters not in not_controlled
    except Exception:
        return True


# ------------------------------------- COPY
done = []
skipped = []

t = Transaction(doc, TITLE)
t.Start()
for target in targets:
    row = [target.Name, "Template" if target.IsTemplate else "View"]

    if controlled_by_template(target):
        template = doc.GetElement(target.ViewTemplateId)
        skipped.append(row + ["Filters are controlled by its view template "
                              "'{}'".format(template.Name)])
        continue

    added = 0
    updated = 0
    try:
        existing = set(id_int(i) for i in target.GetFilters())
        for name in filter_names:
            filter_id = filters[name]
            if id_int(filter_id) in existing:
                updated += 1
            else:
                target.AddFilter(filter_id)
                added += 1
            target.SetFilterOverrides(
                filter_id, source.GetFilterOverrides(filter_id))
            target.SetFilterVisibility(
                filter_id, source.GetFilterVisibility(filter_id))
            try:
                # Revit 2021+
                target.SetIsFilterEnabled(
                    filter_id, source.GetIsFilterEnabled(filter_id))
            except Exception:
                pass
        done.append(row + [added, updated, output.linkify(target.Id)])
    except Exception as e:
        skipped.append(row + [str(e)])
status = t.Commit()

if status != TransactionStatus.Committed:
    forms.alert("Revit did not accept the change - no filter was copied.\n"
                "(If a target is a protected template, BIMGuard blocks it.)",
                title=TITLE, warn_icon=True)
    script.exit()

# ------------------------------------- REPORT
output.print_md("**Done** - {} filter(s) from '{}' | {} target(s) changed | "
                "{} skipped".format(len(filter_names), source.Name,
                                    len(done), len(skipped)))
output.print_md("Filters: " + ", ".join(sorted(filter_names)))

if done:
    output.print_table(
        table_data=done,
        title="Changed ({})".format(len(done)),
        columns=["Target", "Kind", "Added", "Updated", "Open"])

if skipped:
    output.print_table(
        table_data=skipped,
        title="Skipped ({})".format(len(skipped)),
        columns=["Target", "Kind", "Reason"])
