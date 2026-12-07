SAA_T5 - what's new
===================
Newest first. The Update button and the What's New button show this list.
Keep the "## YYYY-MM-DD" headings: they are how the two buttons find what
changed since a user's last update.

## 2026-12-07

Settings
- NEW Auto-update: SAA_T5 now updates by itself in the background each time
  you close Revit, so the next Revit start has the latest version. Nothing
  to click. Update SAA_T5 still works if you want an update straight away.
- NEW Team Status: lists everyone with SAA_T5, their version and their
  SJ Apps version. After Revit starts, SAA_T5 copies one small file per user
  and PC (login name, Revit username, PC name, versions - nothing about
  models) to the shared "SAA_T5 Users" folder beside the installer. It
  runs in the background and is skipped when you are off the office
  network / VPN.
- NEW Check Setup: one click shows the SAA_T5 version, whether SJ Apps is
  installed, whether the BIM Config OneDrive shortcut is there, and how many
  view templates BIMGuard protects in the open model. Send this to the BIM
  lead when something is not working.
- NEW What's New: this list.
- Update SAA_T5 now shows what changed since your last update.
- Room Warning: fixed, it no longer registers itself again on every pyRevit
  reload (a likely cause of crashes on reload).

Quick Measure
- NEW Quick Count: counts the selected elements by category and type.
- NEW Quick Perimeter: total perimeter of the selected rooms, areas or floors.

Documentation > Rename
- NEW Find and Replace in Text Notes: in the selected views or sheets.
- NEW Find and Replace in Room Names: rooms of this model.

Documentation > Views
- NEW Duplicate Sheet With Views: copies a sheet with its title block,
  legends and schedules, and duplicated views at the same positions.
- NEW Views By Room: one cropped plan per selected room.
- NEW Copy Filters Between Views: copies view filters and their overrides
  from one view or template to others.

Fixes
- Update SAA_T5 no longer stops with a red error window ("Could not find a
  part of the path ...SJ.extension") when SJ Apps has an update waiting. It
  now asks you to restart Revit instead.

Other
- Long button descriptions (hover text) were shortened, e.g. the IN1 IN3
  buttons. The full notes are still in each button's script.

## 2026-12-04

The ribbon was reorganised. Every old button is still there, in a new place:
- Settings: Update SAA_T5, Room Warning, Autosave, Set Interval
- Quick Measure (new): Quick Area, Quick Length, Quick Volume
- Documentation: Revision, Tags, Views, Rename, Last Changed drop-downs
- Model: Walls drop-down, Recreate Shaft, Transfer Single
- Rooms & Doors: Room Number, Door Mark, Room Tools and Parameters drop-downs
- Room Finishes: Pick Type and IN1 IN3 drop-downs

Where the old buttons went
- Revision Clouds, Merge Clouds -> Documentation > Revision
- Align Tags, Disable Tag Leader -> Documentation > Tags
- Zoom To Selection, Callout To Fix, Create Print Set -> Documentation > Views
- Straighten Wall, Split Wall At Column, Check Wall Gap -> Model > Walls
- Change Level, Total Area -> Rooms & Doors > Room Tools
- Room / Door Parameter Update -> Rooms & Doors > Parameters
- Room To Floor, Room To Ceiling -> Room Finishes > Pick Type
- The three IN1 IN3 buttons -> Room Finishes > IN1 IN3

New buttons
- Documentation > Tags: Untagged Elements In View, Tag Untagged In View
- Documentation > Views: Duplicate Selected Views, Hide Similar In Link,
  Viewport Title Align, Replace Viewport
- Documentation > Rename: Find and Replace in Views, in Sheets
- Documentation > Last Changed: View Last Changed, Template Last Changed
- Rooms & Doors > Room Tools: Fix Area Boundary

Template protection (BIMGuard)
- The Template panel is gone from SAA_T5. It is now in SJ Apps: SJ tab >
  BIMGuard. If SJ Apps is not on your PC, SAA_T5 installs it for you (a
  window opens; Revit can stay open). The SJ tab shows at the next Revit
  start.

All icons were redrawn in one style, with dark-theme versions.
