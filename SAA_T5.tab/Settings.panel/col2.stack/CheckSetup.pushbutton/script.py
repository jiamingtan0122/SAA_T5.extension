# -*- coding: utf-8 -*-
__title__ = "Check Setup"
__author__ = "JM"
__context__ = "zero-doc"
__doc__ = """Version = 1.0
Date    = 07.12.2026
_____________________________________________________________________
Description:

One-click health check of this PC's T5 tools. Shows:

- SAA_T5: version (date + ID), whether it is the latest, and whether
  auto-update and the team check-in are working.
- SJ Apps: installed or not, its version, and whether it can update.
- BIM Config: whether the OneDrive shortcut SJ Apps needs is there.
- BIMGuard: who runs the template protection, and how many view
  templates are protected in the open model.

Every line is marked OK, CHECK or PROBLEM, with what to do about it.
Nothing is changed by this button.

Not working? Run this and send the result to the BIM lead.
_____________________________________________________________________
How-to:

-> (optional) open the model you want checked
-> Click the button
-> Done
_____________________________________________________________________
"""

import io
import json
import os
import sys
import time

import clr
clr.AddReference("System")      # Process lives in System.dll
from System import DateTime
from System.Diagnostics import Process, ProcessStartInfo

from Autodesk.Revit.DB import FilteredElementCollector, View
from pyrevit import HOST_APP, forms, script

doc = HOST_APP.doc
output = script.get_output()

TITLE = "Check Setup"
OK, CHECK, PROBLEM = "OK", "CHECK", "PROBLEM"
BRANCH = "master"
LOCAL_APPDATA = os.environ.get("LOCALAPPDATA") or os.environ.get("TEMP", ".")


def find_ext_root():
    d = os.path.dirname(os.path.abspath(__file__))
    for _ in range(8):
        if os.path.isdir(os.path.join(d, "SAA_T5.tab")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return None


def find_git():
    for p in os.environ.get("PATH", "").split(os.pathsep):
        exe = os.path.join(p.strip('"'), "git.exe")
        if os.path.isfile(exe):
            return exe
    for base in (os.environ.get("ProgramFiles", ""),
                 os.environ.get("ProgramW6432", ""),
                 os.environ.get("ProgramFiles(x86)", ""),
                 os.path.join(LOCAL_APPDATA, "Programs")):
        exe = os.path.join(base, "Git", "cmd", "git.exe")
        if base and os.path.isfile(exe):
            return exe
    return None


def git(*args):
    """(exit code, output) of git run in the extension folder."""
    psi = ProcessStartInfo(
        GIT, " ".join('"{}"'.format(a) for a in ("-C", ROOT) + args))
    psi.UseShellExecute = False
    psi.CreateNoWindow = True
    psi.RedirectStandardOutput = True
    psi.RedirectStandardError = True
    p = Process.Start(psi)
    out = p.StandardOutput.ReadToEnd() + p.StandardError.ReadToEnd()
    p.WaitForExit()
    return p.ExitCode, out.strip()


def read_text(path):
    try:
        with io.open(path, "r", encoding="utf-8-sig") as f:
            return f.read().strip()
    except Exception:
        return ""


def read_json(path):
    try:
        data = json.loads(read_text(path))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def revit_started():
    """When this Revit was started, as seconds since 1970 (0 if unknown)."""
    try:
        start = Process.GetCurrentProcess().StartTime.ToUniversalTime()
        return (start - DateTime(1970, 1, 1)).TotalSeconds
    except Exception:
        return 0


def load_vt_lock():
    """BIMGuard's rules module, read only. It lives in the lib folder of the
    extension that runs the guard (SJ Apps, or SAA_T5's own copy)."""
    try:
        import vt_lock
        return vt_lock
    except ImportError:
        pass
    for lib in (os.path.join(SJ_DIR, "lib"), os.path.join(ROOT or "", "lib")):
        if not os.path.isfile(os.path.join(lib, "vt_lock.py")):
            continue
        sys.path.append(lib)
        try:
            import vt_lock
            try:
                # tell it the rules text is already known, so that reading
                # the rules here does not rewrite BIMGuard's local cache
                with open(vt_lock.RULES_PATH) as f:
                    vt_lock._rules_cache["raw"] = f.read()
            except Exception:
                pass
            return vt_lock
        finally:
            sys.path.remove(lib)
    return None


ROOT = find_ext_root()
GIT = find_git()
EXT_DIR = os.path.dirname(ROOT) if ROOT else ""
SJ_DIR = os.path.join(EXT_DIR, "SJ.extension")

rows = []       # [section, item, status, detail]


def add(section, item, status, detail):
    rows.append([section, item, status, detail])


# ------------------------------------- SAA_T5
if not ROOT:
    add("SAA_T5", "Folder", PROBLEM, "Extension folder not found.")
elif not GIT or not os.path.isdir(os.path.join(ROOT, ".git")):
    add("SAA_T5", "Version", CHECK,
        "Not installed from GitHub, so the version is unknown and Update "
        "SAA_T5 will not work. Run 'Install SAA_T5.bat' once.")
else:
    code, out = git("log", "-1", "--format=%cd|%h|%s", "--date=short")
    parts = out.split("|", 2) if code == 0 else []
    if len(parts) == 3:
        add("SAA_T5", "Version", OK,
            "{} (ID {}) - {}".format(parts[0], parts[1], parts[2]))
    else:
        add("SAA_T5", "Version", CHECK, "Could not read it: " + out[:120])

    code, out = git("fetch", "origin", BRANCH)
    if code != 0:
        add("SAA_T5", "Latest?", CHECK,
            "Could not reach GitHub to compare (offline / VPN?).")
    else:
        behind = git("rev-list", "--count",
                     "HEAD..origin/" + BRANCH)[1]
        if behind == "0":
            add("SAA_T5", "Latest?", OK, "Up to date.")
        else:
            add("SAA_T5", "Latest?", CHECK,
                "{} update(s) waiting. Click Update SAA_T5.".format(behind))

    changed = git("status", "--porcelain", "--untracked-files=no")[1]
    if changed:
        add("SAA_T5", "Local edits", CHECK,
            "{} file(s) changed on this PC. Update SAA_T5 will replace "
            "them.".format(len(changed.splitlines())))

# ------------------------------------- SAA_T5 UPDATES + CHECK-IN
auto_log = read_text(os.path.join(LOCAL_APPDATA, "SAA_T5", "auto_update.txt"))
if os.path.isfile(os.path.join(LOCAL_APPDATA, "SAA_T5", "no_auto_update.txt")):
    add("SAA_T5", "Auto-update", CHECK,
        "Switched off on this PC (no_auto_update.txt). Use Update SAA_T5.")
elif not auto_log:
    add("SAA_T5", "Auto-update", CHECK,
        "Has not run yet. It runs in the background after Revit is closed.")
elif ("could not" in auto_log or "not installed" in auto_log):
    add("SAA_T5", "Auto-update", CHECK, "Last run: " + auto_log[:200])
else:
    add("SAA_T5", "Auto-update", OK, "Last run: " + auto_log[:200])

try:
    import saa_team
    note = saa_team.last_status()
    if "checked in to" in note:
        add("SAA_T5", "Check-in", OK, note[:200])
    elif "skipped" in note:
        add("SAA_T5", "Check-in", OK,
            note[:200] + " (normal off the office network / VPN)")
    elif note:
        add("SAA_T5", "Check-in", CHECK, note[:200])
    else:
        add("SAA_T5", "Check-in", CHECK,
            "Not yet. It happens in the background after Revit starts.")
except Exception:
    pass

# ------------------------------------- SJ APPS
boot = read_json(os.path.join(EXT_DIR, "Bootstrap.extension",
                              "bootstrap.json"))
config_dir = boot.get("config_path") or ""
release = read_json(os.path.join(config_dir, "Release", "version.json")) \
    if config_dir else {}
latest_sj = str(release.get("version") or "")
sj_version = read_text(os.path.join(SJ_DIR, ".sjtools_managed"))
sj_installed = os.path.isdir(os.path.join(SJ_DIR, "SJ.tab"))

if sj_installed:
    add("SJ Apps", "Installed", OK,
        "Version {}".format(sj_version or "unknown (not installed by the "
                            "SJ Apps installer)"))
    if latest_sj and sj_version and sj_version != latest_sj:
        add("SJ Apps", "Latest?", CHECK,
            "Version {} is available. It installs by itself at the next "
            "Revit start.".format(latest_sj))
    elif latest_sj and sj_version:
        add("SJ Apps", "Latest?", OK, "Up to date.")
elif boot:
    add("SJ Apps", "Installed", CHECK,
        "The SJ Apps installer has been run, but the SJ tab is not "
        "downloaded yet. Restart Revit and click pyRevit > Reload when it "
        "asks.")
else:
    add("SJ Apps", "Installed", PROBLEM,
        "Not installed. Click Update SAA_T5 - it installs SJ Apps for you.")

# ------------------------------------- BIM CONFIG (ONEDRIVE SHORTCUT)
if not boot:
    add("BIM Config", "OneDrive shortcut", CHECK,
        "Not checked - SJ Apps is not installed yet.")
elif release:
    add("BIM Config", "OneDrive shortcut", OK, config_dir)
elif config_dir and os.path.isdir(config_dir):
    add("BIM Config", "OneDrive shortcut", CHECK,
        "Folder found but not fully synced yet (OneDrive still syncing?): "
        + config_dir)
else:
    add("BIM Config", "OneDrive shortcut", PROBLEM,
        "Missing, so SJ Apps cannot update on this PC. Click Update SAA_T5 "
        "and, when the browser opens the BIM Config folder, click 'Add "
        "shortcut to My files'. Expected at: " + (config_dir or "?"))

if not os.environ.get("OneDriveCommercial"):
    add("BIM Config", "OneDrive", PROBLEM,
        "OneDrive for work is not signed in on this PC.")

# ------------------------------------- BIMGUARD
mode = read_text(os.path.join(LOCAL_APPDATA, "vt_guard",
                              "saa_t5_guard_mode.txt"))
own_copy = os.path.isfile(os.path.join(ROOT or "", "lib",
                                       "vt_guard_main.py"))
if "BIMGuard is provided by" in mode:
    add("BIMGuard", "Runs from", OK, "SJ Apps (SJ tab > BIMGuard).")
elif "SAA_T5 runs its own BIMGuard copy" in mode and own_copy:
    add("BIMGuard", "Runs from", CHECK,
        "SAA_T5's own copy, until SJ Apps is loaded.")
elif sj_installed:
    add("BIMGuard", "Runs from", CHECK,
        "SJ Apps is installed. Restart Revit once so SAA_T5 hands over.")
else:
    add("BIMGuard", "Runs from", PROBLEM,
        "No BIMGuard found on this PC - templates are NOT protected. "
        "Install SJ Apps (click Update SAA_T5).")

status_path = os.path.join(LOCAL_APPDATA, "vt_guard", "guard_status.txt")
guard_status = read_text(status_path)
if guard_status:
    failed = ("fail" in guard_status.lower()
              or "missing" in guard_status.lower())
    started = revit_started()
    try:
        this_session = os.path.getmtime(status_path) >= started - 5
    except Exception:
        this_session = False
    if failed:
        add("BIMGuard", "Started", PROBLEM, guard_status[:200])
    elif not started:
        add("BIMGuard", "Started", CHECK,
            "Last recorded start: {} (could not tell if that was this "
            "Revit session).".format(guard_status[:120]))
    elif this_session:
        add("BIMGuard", "Started", OK,
            "Yes, in this Revit session ({}).".format(guard_status[:120]))
    else:
        add("BIMGuard", "Started", PROBLEM,
            "Not in this Revit session. Restart Revit; if it still says "
            "this, tell the BIM lead.")
else:
    add("BIMGuard", "Started", PROBLEM,
        "BIMGuard has never started on this PC.")

# protected templates in the open model, asked from BIMGuard's own rules
if doc is None or doc.IsFamilyDocument:
    add("BIMGuard", "Protected templates", CHECK,
        "Open a project model and run this again to count them.")
else:
    try:
        vt_lock = load_vt_lock()
        if vt_lock is None:
            raise ImportError()
        names = vt_lock.protected_names(doc)
        templates = [v for v in FilteredElementCollector(doc).OfClass(View)
                     if v.IsTemplate]
        protected = [v for v in templates
                     if vt_lock.name_matches(v.Name, names)]
        edit_on = vt_lock.feature("template_edit", doc)
        assign_on = vt_lock.feature("template_assign", doc)
        keys = [key for key, _value in vt_lock.matches(doc)]
        status = vt_lock.rules_status()

        add("BIMGuard", "Rules file",
            OK if status.get("source") == "server" else CHECK,
            "{} (changed {}, read from {})".format(
                vt_lock.RULES_PATH, status.get("modified") or "?",
                status.get("source")))
        add("BIMGuard", "Project in rules", OK if keys else CHECK,
            ", ".join(keys) if keys else
            "This model matches no project in the rules - the default "
            "list is used.")
        add("BIMGuard", "Protected names",
            OK if names else PROBLEM,
            ", ".join(sorted(names)) if names else "None listed.")

        detail = "{} of {} view template(s) in '{}'".format(
            len(protected), len(templates), doc.Title)
        if not protected:
            add("BIMGuard", "Protected templates", PROBLEM,
                detail + ". No template name matches the protected names.")
        elif not edit_on:
            add("BIMGuard", "Protected templates", PROBLEM,
                detail + " match, but 'Protect view templates from edits' "
                "is switched OFF in the rules, so they can still be changed.")
        else:
            add("BIMGuard", "Protected templates", OK, detail)
        add("BIMGuard", "Template edit lock", OK if edit_on else PROBLEM,
            "On" if edit_on else "Off in the rules.")
        add("BIMGuard", "Template assign lock", OK if assign_on else CHECK,
            "On" if assign_on else "Off in the rules.")
    except ImportError:
        add("BIMGuard", "Protected templates", PROBLEM,
            "BIMGuard's files were not found on this PC, so nothing is "
            "protected. Install SJ Apps (click Update SAA_T5).")
    except Exception as e:
        add("BIMGuard", "Protected templates", CHECK,
            "Could not read the BIMGuard rules: {}".format(e))

# ------------------------------------- REPORT
problems = len([r for r in rows if r[2] == PROBLEM])
checks = len([r for r in rows if r[2] == CHECK])

output.set_title(TITLE)
if problems:
    output.print_md("**{} problem(s), {} thing(s) to check**".format(
        problems, checks))
elif checks:
    output.print_md("**No problems, {} thing(s) to check**".format(checks))
else:
    output.print_md("**All OK**")

output.print_table(
    table_data=rows,
    title="{}  |  {}  |  {}  |  Revit {}".format(
        os.environ.get("USERNAME", "?"), os.environ.get("COMPUTERNAME", "?"),
        time.strftime("%Y-%m-%d %H:%M"), HOST_APP.version),
    columns=["", "Item", "Status", "Detail"])

output.print_md("Not working? Send a screenshot of this window to the "
                "BIM lead.")
