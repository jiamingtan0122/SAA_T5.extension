# -*- coding: utf-8 -*-
# BIMGuard (the template protection, the old "Template" panel) is moving out of
# SAA_T5 and into the company SJTools extension. This file makes sure a PC is
# never left without the guard, and never runs it twice:
#
#   SJ.extension is loaded    -> SAA_T5 does not run the guard, and deletes its
#                                own old copies (SAA_T5.tab\Template.panel,
#                                lib\vt_*.py, lib\vt_features).
#   SJ.extension is missing   -> SAA_T5 keeps running the guard exactly as
#                                before (synced from the BIM Config release
#                                folder). If SJ Apps cannot arrive by itself
#                                (Install_SJTools.bat never run, or its BIM
#                                Config OneDrive shortcut is missing), it
#                                opens lib\install_sjapps.bat straight away:
#                                a window that installs SJ Apps while Revit
#                                stays open (SJ Apps then shows at the next
#                                Revit start). Once per day at most.
#
# SJTools arrives in two steps: Install_SJTools.bat puts Bootstrap.extension in
# the pyRevit Extensions folder, and Bootstrap downloads SJ.extension (which
# holds lib\vt_guard_main.py and SJ.tab\BIMGuard.panel) at the next Revit start.
#
# What happened at the last Revit start is written to
# %LOCALAPPDATA%\vt_guard\saa_t5_guard_mode.txt
import os, json, time, shutil, traceback

LOG_ENABLED = False          # True writes %LOCALAPPDATA%\vt_guard\vt_guard_log.txt

EXT_DIR = os.path.dirname(os.path.abspath(__file__))
LIB_DIR = os.path.join(EXT_DIR, "lib")
LOCAL_APPDATA = os.environ.get("LOCALAPPDATA") or os.environ.get("TEMP", ".")
STATE_DIR = os.path.join(LOCAL_APPDATA, "vt_guard")
GUIDE_BAT = os.path.join(LIB_DIR, "install_sjapps.bat")
GUIDE_STAMP = os.path.join(LOCAL_APPDATA, "SAA_T5", "sjapps_prompted.txt")
GUIDE_COPY = os.path.join(LOCAL_APPDATA, "SAA_T5", "install_sjapps.bat")
GUIDE_LOCK = os.path.join(LOCAL_APPDATA, "SAA_T5", "sjapps_install.lock")   # same path as in the .bat
GUIDE_LOCK_MAX_AGE = 30 * 60        # an older lock was left by a window that was closed
# release paths -> paths in this extension (first match wins)
PATH_MAP = [
    ("SJ.tab/BIMGuard.panel/", "SAA_T5.tab/Template.panel/"),
    ("SJ.tab/", "SAA_T5.tab/"),
]
# release folders copied in full, on top of the manifest list
SCAN_DIRS = ["SJ.tab/BIMGuard.panel"]
SP_LIBRARY = "A&D AR BIM Management - Documents"
SP_FOLDER = "BIM Config"
SP_SHORTCUT = "A&D AR BIM Management - BIM Config"
SHARED_CONFIG_DIR = r"S:\SAA_Temp\Library\33 BIM Library\10 BIM Config"


def _state(name, text):
    try:
        if not os.path.isdir(STATE_DIR):
            os.makedirs(STATE_DIR)
        with open(os.path.join(STATE_DIR, name), "w") as f:
            f.write(text)
    except Exception:
        pass


def _read_state(name):
    try:
        with open(os.path.join(STATE_DIR, name)) as f:
            return f.read().strip()
    except Exception:
        return ""


# ---------------------------------------------------------------------------
# Is the guard installed by another extension (SJTools)?
# ---------------------------------------------------------------------------
def _extension_roots():
    roots = []
    try:
        from pyrevit.userconfig import user_config
        roots += [r for r in user_config.get_ext_root_dirs()]
    except Exception:
        pass
    for var in ("APPDATA", "PROGRAMDATA"):
        base = os.environ.get(var, "")
        if base:
            roots.append(os.path.join(base, "pyRevit", "Extensions"))
    roots.append(os.path.dirname(EXT_DIR))
    seen, out = set(), []
    for r in roots:
        try:
            key = os.path.normcase(os.path.abspath(r))
        except Exception:
            continue
        if key not in seen and os.path.isdir(r):
            seen.add(key)
            out.append(r)
    return out


def bootstrap_installed():
    """Install_SJTools.bat has been run on this PC: it puts Bootstrap.extension
    here, and that one downloads SJ.extension at the next Revit start."""
    for root in _extension_roots():
        if os.path.isfile(os.path.join(root, "Bootstrap.extension", "bootstrap.json")):
            return True
    return False


def sj_source_ready():
    """True if the SJTools bootstrap on this PC can reach the folder it
    installs and updates SJ.extension from: the "BIM Config" OneDrive shortcut
    named in bootstrap.json. False when the installer was never run, or the
    shortcut is missing (then SJ.extension never arrives)."""
    for root in _extension_roots():
        path = os.path.join(root, "Bootstrap.extension", "bootstrap.json")
        if not os.path.isfile(path):
            continue
        try:
            with open(path) as f:
                config_dir = json.load(f).get("config_path") or ""
        except Exception:
            config_dir = ""
        if config_dir and os.path.isfile(
                os.path.join(config_dir, "Release", "version.json")):
            return True
    return False


def loaded_in_this_session(folder):
    """True if the folder was already there when this Revit was started, so
    pyRevit has loaded it. SJ.extension that the bootstrap dropped in during
    this session is not running yet. Unknown counts as not loaded (SAA_T5 then
    keeps its own guard, which is the safe side)."""
    try:
        import clr
        clr.AddReference("System")
        from System import DateTime
        from System.Diagnostics import Process
        started = (Process.GetCurrentProcess().StartTime.ToUniversalTime()
                   - DateTime(1970, 1, 1)).TotalSeconds
        return os.path.getctime(folder) < started
    except Exception:
        return False


def find_other_guard():
    """Folder of another pyRevit extension that carries BIMGuard, or ''.
    SJTools installs it as SJ.extension, with lib\\vt_guard_main.py and
    SJ.tab\\BIMGuard.panel."""
    me = os.path.normcase(os.path.abspath(EXT_DIR))
    for root in _extension_roots():
        try:
            names = sorted(os.listdir(root))
        except Exception:
            continue
        for name in names:
            if not name.lower().endswith(".extension"):
                continue
            p = os.path.join(root, name)
            if os.path.normcase(os.path.abspath(p)) == me or not os.path.isdir(p):
                continue
            if os.path.isfile(os.path.join(p, "lib", "vt_guard_main.py")):
                return p
            try:
                for t in os.listdir(p):
                    if t.lower().endswith(".tab") and os.path.isdir(
                            os.path.join(p, t, "BIMGuard.panel")):
                        return p
            except Exception:
                pass
    return ""


# ---------------------------------------------------------------------------
# SJTools is installed: remove SAA_T5's own copies of the guard
# ---------------------------------------------------------------------------
def cleanup_old_guard():
    removed = []
    for d in (os.path.join(EXT_DIR, "SAA_T5.tab", "Template.panel"),
              os.path.join(LIB_DIR, "vt_features")):
        try:
            if os.path.isdir(d):
                shutil.rmtree(d)
                removed.append(os.path.relpath(d, EXT_DIR))
        except Exception:
            pass        # file in use: tried again at the next Revit start
    try:
        for n in os.listdir(LIB_DIR):
            low = n.lower()
            if low.startswith("vt_") and low.endswith((".py", ".pyc", ".py.new")):
                try:
                    os.remove(os.path.join(LIB_DIR, n))
                    removed.append("lib\\" + n)
                except Exception:
                    pass
    except Exception:
        pass
    return removed


# ---------------------------------------------------------------------------
# SJ Apps is not installed: install it now, in its own window
# ---------------------------------------------------------------------------
def open_sjapps_installer():
    """Open lib\\install_sjapps.bat in its own window. Returns a short status
    text. Not while Revit runs unattended (nobody there to answer it), and at
    most once per day, so a user who is off the network is not nagged at every
    reload."""
    if not os.path.isfile(GUIDE_BAT):
        return "lib\\install_sjapps.bat missing"
    if os.environ.get("SJ_UNATTENDED_JOB"):
        return "Unattended Revit run - the SJ Apps installer was not opened"
    try:
        if os.path.isdir(GUIDE_LOCK):
            if time.time() - os.path.getmtime(GUIDE_LOCK) < GUIDE_LOCK_MAX_AGE:
                return "An SJ Apps installer window is already open"
            os.rmdir(GUIDE_LOCK)
    except Exception:
        pass
    today = time.strftime("%Y-%m-%d")
    try:
        with open(GUIDE_STAMP) as f:
            if f.read().strip() == today:
                return "The SJ Apps installer was already opened today"
    except Exception:
        pass
    try:
        folder = os.path.dirname(GUIDE_STAMP)
        if not os.path.isdir(folder):
            os.makedirs(folder)
        with open(GUIDE_STAMP, "w") as f:
            f.write(today)
    except Exception:
        pass
    # run a copy: the company installer may move this extension folder away
    # while the .bat inside it is still running
    bat = GUIDE_BAT
    try:
        shutil.copyfile(GUIDE_BAT, GUIDE_COPY)
        bat = GUIDE_COPY
    except Exception:
        pass
    try:
        import clr
        clr.AddReference("System")
        from System.Diagnostics import Process, ProcessStartInfo
        psi = ProcessStartInfo("cmd.exe", '/c ""{}""'.format(bat))
        psi.UseShellExecute = True      # its own console window
        Process.Start(psi)
    except ImportError:
        import subprocess
        subprocess.Popen('cmd.exe /c ""{}""'.format(bat),
                         creationflags=0x00000010)      # CREATE_NEW_CONSOLE
    return "The SJ Apps installer window was opened (installs with Revit open)"


# ---------------------------------------------------------------------------
# The old loader: bring the guard up to date from the BIM Config release folder
# ---------------------------------------------------------------------------
def find_config_dir():
    """The BIM Config folder that has release\\manifest.json. The SharePoint
    folder (through OneDrive) comes before the S: drive, which can be stale."""
    cands = [os.environ.get("VT_CONFIG_DIR", "")]
    roots = []
    for name in ("OneDriveCommercial", "OneDrive"):
        r = os.environ.get(name, "")
        if r and r not in roots:
            roots.append(r)
    prof = os.environ.get("USERPROFILE", "")
    try:
        for n in sorted(os.listdir(prof)):
            p = os.path.join(prof, n)
            if n.lower().startswith("onedrive - ") and p not in roots:
                roots.append(p)
    except Exception:
        pass
    for r in roots:
        cands.append(os.path.join(r, "Shortcuts", SP_SHORTCUT))
        cands.append(os.path.join(r, "Shortcuts", SP_LIBRARY, SP_FOLDER))
        cands.append(os.path.join(r, SP_LIBRARY, SP_FOLDER))
    cands.append(SHARED_CONFIG_DIR)
    for c in cands:
        if c and os.path.isfile(os.path.join(c, "release", "manifest.json")):
            return c
    for c in cands:
        if c and os.path.isfile(os.path.join(c, "vt_rules.json")):
            return c
    return ""


def local_path(rel):
    rel = rel.replace("\\", "/").lstrip("/")
    for src, dst in PATH_MAP:
        if rel.startswith(src):
            rel = dst + rel[len(src):]
            break
    return os.path.join(EXT_DIR, *rel.split("/"))


def _same(a, b):
    if not os.path.isfile(b) or os.path.getsize(a) != os.path.getsize(b):
        return False
    with open(a, "rb") as fa:
        with open(b, "rb") as fb:
            return fa.read() == fb.read()


def sync_release(config_dir):
    """Copy every changed manifest file. Returns (version, copied, failed)."""
    rel_dir = os.path.join(config_dir, "release")
    with open(os.path.join(rel_dir, "manifest.json")) as f:
        manifest = json.load(f)
    version = manifest.get("version", "?")
    files = list(manifest.get("files", []))
    # also everything in the release button folders, in case a new button was
    # dropped in without being added to the manifest
    seen = set(r.replace("\\", "/").lower() for r in files)
    for top in SCAN_DIRS:
        for root, dirs, names in os.walk(os.path.join(rel_dir, *top.split("/"))):
            for n in names:
                if n.lower().endswith((".pyc", ".new", ".tmp")):
                    continue
                rel = os.path.relpath(os.path.join(root, n), rel_dir).replace("\\", "/")
                if rel.lower() not in seen:
                    seen.add(rel.lower())
                    files.append(rel)
    copied, failed = [], []
    for rel in files:
        src = os.path.join(rel_dir, *rel.replace("\\", "/").split("/"))
        dst = local_path(rel)
        try:
            if not os.path.isfile(src):
                failed.append(rel + " (missing in release - still syncing?)")
                continue
            if _same(src, dst):
                continue
            folder = os.path.dirname(dst)
            if not os.path.isdir(folder):
                os.makedirs(folder)
            tmp = dst + ".new"
            with open(src, "rb") as fs:
                data = fs.read()
            with open(tmp, "wb") as ft:
                ft.write(data)
            if os.path.exists(dst):
                os.remove(dst)
            os.rename(tmp, dst)
            copied.append(rel)
        except Exception as e:
            failed.append("{} ({})".format(rel, e))
    return version, copied, failed


def sync_guard_from_release():
    config_dir = find_config_dir()
    if config_dir and not os.environ.get("VT_CONFIG_DIR"):
        # lib\vt_lock.py does not know the "shortcut made on the folder itself"
        # layout and would fall back to the S: drive copy of the rules.
        os.environ["VT_CONFIG_DIR"] = config_dir
    if not config_dir:
        _state("sync_status.txt", "{} - BIM Config folder not found, using the files "
                                  "already in this extension".format(stamp))
        return
    try:
        version, copied, failed = sync_release(config_dir)
        msg = "{} - release {} from {}: {} file(s) updated".format(
            stamp, version, config_dir, len(copied))
        if failed:
            msg += ", {} FAILED: {}".format(len(failed), "; ".join(failed))
        _state("sync_status.txt", msg)
        if not failed:
            _state("release_version.txt", version)
        if copied:
            _state("sync_last_copied.txt", "\n".join(copied))
    except Exception:
        _state("sync_status.txt", "{} - update failed: {}".format(
            stamp, traceback.format_exc()))


# ---------------------------------------------------------------------------
# After an update: one small Windows notification that there is something new
# (once per WHATSNEW.md entry; never a dialog, never in unattended runs)
# ---------------------------------------------------------------------------
def notify_whats_new():
    if os.environ.get("SJ_UNATTENDED_JOB"):
        return
    try:
        import re
        with open(os.path.join(EXT_DIR, "WHATSNEW.md")) as f:
            dates = re.findall(r"(?m)^##\s+(\d{4}-\d{2}-\d{2})\s*$", f.read())
        if not dates:
            return
        newest = max(dates)
        folder = os.path.join(LOCAL_APPDATA, "SAA_T5")
        seen = ""
        for name in ("whatsnew_seen.txt", "whatsnew_notified.txt"):
            try:
                with open(os.path.join(folder, name)) as f:
                    seen = max(seen, f.read().strip())
            except Exception:
                pass
        if newest <= seen:
            return
        if not os.path.isdir(folder):
            os.makedirs(folder)
        with open(os.path.join(folder, "whatsnew_notified.txt"), "w") as f:
            f.write(newest)
        from pyrevit import forms
        forms.toast("New buttons, and some buttons have moved. "
                    "See SAA_T5 tab > Settings > What's New.",
                    title="SAA_T5 was updated")
    except Exception:
        pass


try:
    notify_whats_new()
except Exception:
    pass


# ---------------------------------------------------------------------------
# Two hidden helpers. Revit never waits for them, and nothing here uses the
# network from inside Revit.
#   lib\checkin.bat     at every pyRevit load: copies this PC's small record
#                       to the shared "SAA_T5 Users" folder, only if the
#                       office network can be reached (see lib\saa_team.py).
#                       Off the network / VPN it is skipped.
#   lib\background.bat  once per Revit session: when Revit is closed it
#                       brings this folder up to date from GitHub, so the
#                       next Revit start loads the new version.
# ---------------------------------------------------------------------------
def _run_hidden(bat_name, argument=None):
    """Copy a helper from lib\\ to %LOCALAPPDATA%\\SAA_T5 and start the copy
    hidden (so that updating this folder never rewrites a running file)."""
    import clr
    clr.AddReference("System")
    from System.Diagnostics import Process, ProcessStartInfo
    source = os.path.join(LIB_DIR, bat_name)
    if not os.path.isfile(source):
        return
    work = os.path.join(LOCAL_APPDATA, "SAA_T5")
    if not os.path.isdir(work):
        os.makedirs(work)
    copy = os.path.join(work, bat_name)
    try:
        # never rewrite a copy that is already identical: a helper may be
        # running from it, and cmd reads a .bat from disk as it goes
        with open(source, "rb") as f:
            wanted = f.read()
        current = None
        if os.path.isfile(copy):
            with open(copy, "rb") as f:
                current = f.read()
        if current != wanted:
            with open(copy, "wb") as f:
                f.write(wanted)
    except Exception:
        if not os.path.isfile(copy):
            return
    if argument:
        args = '/c ""{}" "{}""'.format(copy, argument)
    else:
        args = '/c ""{}""'.format(copy)
    psi = ProcessStartInfo("cmd.exe", args)
    psi.UseShellExecute = False
    psi.CreateNoWindow = True
    Process.Start(psi)


def team_check_in():
    """Write this PC's record (on this PC only) and let the helper copy it."""
    import sys
    if LIB_DIR not in sys.path:
        sys.path.append(LIB_DIR)
    import saa_team
    revit_version = pyrevit_version = revit_user = ""
    try:
        from pyrevit import HOST_APP
        revit_version = HOST_APP.version
        # the Revit (Autodesk) username, as shown in Revit's options
        revit_user = HOST_APP.username or ""
    except Exception:
        pass
    try:
        from pyrevit.versionmgr import get_pyrevit_version
        pyrevit_version = get_pyrevit_version().get_formatted()
    except Exception:
        pass
    if saa_team.write_local_record(revit_version, pyrevit_version, revit_user):
        _run_hidden("checkin.bat")


def start_auto_update():
    """Once per Revit session (not again on a pyRevit reload)."""
    import clr
    clr.AddReference("System")
    from System import AppDomain
    key = "SAA_T5.AutoUpdate.Started"
    if AppDomain.CurrentDomain.GetData(key):
        return
    AppDomain.CurrentDomain.SetData(key, True)
    # a lock not touched for 5 minutes was left by a helper that was killed
    # (PC switched off); a running helper touches it every few seconds
    lock = os.path.join(LOCAL_APPDATA, "SAA_T5", "background.lock")
    try:
        if os.path.isdir(lock):
            newest = os.path.getmtime(lock)
            alive = os.path.join(lock, "alive.txt")
            if os.path.isfile(alive):
                newest = max(newest, os.path.getmtime(alive))
            if time.time() - newest > 300:
                shutil.rmtree(lock, True)
    except Exception:
        pass
    if os.path.isdir(lock):
        # a helper from another Revit window is already waiting; it updates
        # once every Revit is closed. Do not touch the file it runs from.
        return
    _run_hidden("background.bat", EXT_DIR)


if not os.environ.get("SJ_UNATTENDED_JOB"):
    try:
        team_check_in()
    except Exception:
        pass
    try:
        start_auto_update()
    except Exception:
        pass

# ---------------------------------------------------------------------------
stamp = time.strftime("%Y-%m-%d %H:%M:%S")
_main = os.path.join(LIB_DIR, "vt_guard_main.py")
try:
    OTHER_GUARD = find_other_guard()
except Exception:
    OTHER_GUARD = ""
# Hand over to SJTools only when its guard really runs in this Revit session.
# (Once SAA_T5's own copy is gone there is nothing left to fall back on.)
HAND_OVER = bool(OTHER_GUARD) and (not os.path.isfile(_main)
                                   or loaded_in_this_session(OTHER_GUARD))

if HAND_OVER:
    _removed = cleanup_old_guard()
    _state("saa_t5_guard_mode.txt",
           "{} - BIMGuard is provided by {}. SAA_T5 did not start its own copy. "
           "Old files removed now: {}".format(stamp, OTHER_GUARD,
                                              ", ".join(_removed) or "none"))
else:
    if OTHER_GUARD:
        _note = ("SJTools was installed during this Revit session ({}) and is not "
                 "loaded yet. SAA_T5 hands over at the next Revit start.".format(OTHER_GUARD))
    elif sj_source_ready():
        _note = ("The SJTools installer has been run and its BIM Config folder "
                 "is on this PC. Waiting for it to download SJ.extension.")
    else:
        if bootstrap_installed():
            _why = ("SJ Apps bootstrap found, but its BIM Config OneDrive "
                    "shortcut is missing. ")
        else:
            _why = "SJ Apps not installed. "
        try:
            _note = _why + open_sjapps_installer()
        except Exception:
            _note = _why + "Could not open the installer: " + traceback.format_exc()
    _state("saa_t5_guard_mode.txt",
           "{} - SAA_T5 runs its own BIMGuard copy. {}".format(stamp, _note))

    sync_guard_from_release()

    if os.path.isfile(_main):
        _g = dict(globals())
        _g["__file__"] = _main
        _g["LOG_ENABLED"] = LOG_ENABLED
        with open(_main) as _f:
            _code = compile(_f.read(), _main, "exec")
        try:
            exec(_code, _g)
            _state("guard_status.txt", "{} - started, release {}".format(
                stamp, _read_state("release_version.txt") or "?"))
        except Exception:
            _state("guard_status.txt", "{} - FAILED: {}".format(
                stamp, traceback.format_exc()))
            raise
    else:
        _state("guard_status.txt", "{} - lib\\vt_guard_main.py missing".format(stamp))
