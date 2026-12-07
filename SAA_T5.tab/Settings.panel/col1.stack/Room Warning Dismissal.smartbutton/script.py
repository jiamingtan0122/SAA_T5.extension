# -*- coding: utf-8 -*-
__title__ = "Room Warning"
__author__ = "JK_Sim"
__doc__ = """Version = 1.3
Date    = 07.12.2026
_____________________________________________________________________
Description:
Dismiss Multiple Rooms Warning and Room Tag Warnings.
Handler auto-registers on startup (no alert shown).
Alert appears only when the button is clicked manually.

v1.3: the handler is registered ONCE. Before, every pyRevit reload
added another copy on top of the old ones.
_____________________________________________________________________
"""

from pyrevit import forms
from pyrevit.revit import HOST_APP
import clr

clr.AddReference("RevitAPI")
from Autodesk.Revit.DB import FailureProcessingResult
from Autodesk.Revit.DB.Events import FailuresProcessingEventArgs
from System import AppDomain, EventHandler

# Keep reference alive
event_handler = None

# The handler of the previous pyRevit load is remembered here. AppDomain data
# stays for the whole Revit session, also across pyRevit reloads.
HANDLER_KEY = "SAA_T5.RoomWarningDismissal.Handler"

def handle_failures(sender, args):
    try:
        fa = args.GetFailuresAccessor()
        failures = fa.GetFailureMessages()
        to_delete = []

        for fm in failures:
            msg = fm.GetDescriptionText()
            if "Multiple Rooms are in the same enclosed region" in msg:
                to_delete.append(fm)
            elif "Room Tag is outside of its Room" in msg:
                to_delete.append(fm)

        if not to_delete:
            # nothing of ours: leave the failure handling as it is
            return

        for fm in to_delete:
            fa.DeleteWarning(fm)

        args.SetProcessingResult(FailureProcessingResult.Continue)
    except Exception:
        # never let an error here reach Revit's failure processing
        pass

def register_handler():
    global event_handler
    app = HOST_APP.app

    if event_handler is not None:
        return

    # take off the handler that the previous pyRevit load put on
    domain = AppDomain.CurrentDomain
    try:
        old_handler = domain.GetData(HANDLER_KEY)
        if old_handler is not None:
            app.FailuresProcessing -= old_handler
    except Exception:
        pass

    event_handler = EventHandler[FailuresProcessingEventArgs](handle_failures)
    app.FailuresProcessing += event_handler
    try:
        domain.SetData(HANDLER_KEY, event_handler)
    except Exception:
        pass

# Runs automatically on Revit/pyRevit startup
def __selfinit__(script_cmp, ui_button_cmp, __rvt__):
    register_handler()

# Runs only when user clicks the button
if __name__ == "__main__":
    forms.alert("Room warning dismissal is ON", title="Dismiss Warning")
