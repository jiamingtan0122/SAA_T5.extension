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
#                                folder). If Install_SJTools.bat was never run
#                                on this PC (no Bootstrap.extension), it starts
#                                lib\sjtools_waiter.bat, which runs that
#                                installer as soon as Revit is closed.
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
WAITER_BAT = os.path.join(LIB_DIR, "sjtools_waiter.bat")
WAITER_LOCK = os.path.join(LOCAL_APPDATA, "SAA_T5", "sjtools_wait.lock")   # same path as in the .bat
WAITER_LOCK_MAX_AGE = 12 * 3600      # a lock older than this was left by a killed waiter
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
# SJTools is not installed: install it when Revit is closed
# ---------------------------------------------------------------------------
def start_sjtools_waiter():
    """Start lib\\sjtools_waiter.bat hidden. Returns a short status text."""
    if not os.path.isfile(WAITER_BAT):
        return "lib\\sjtools_waiter.bat missing"
    try:
        if os.path.isdir(WAITER_LOCK):
            if time.time() - os.path.getmtime(WAITER_LOCK) < WAITER_LOCK_MAX_AGE:
                return "SJTools installer is already waiting for Revit to close"
            os.rmdir(WAITER_LOCK)
    except Exception:
        pass
    try:
        import clr
        clr.AddReference("System")
        from System.Diagnostics import Process, ProcessStartInfo
        psi = ProcessStartInfo("cmd.exe", '/c ""{}""'.format(WAITER_BAT))
        psi.UseShellExecute = False
        psi.CreateNoWindow = True
        Process.Start(psi)
    except ImportError:
        import subprocess
        subprocess.Popen('cmd.exe /c ""{}""'.format(WAITER_BAT),
                         creationflags=0x08000000)      # CREATE_NO_WINDOW
    return "SJTools will be installed when Revit is closed"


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
    elif bootstrap_installed():
        _note = ("The SJTools installer has been run (Bootstrap.extension found). "
                 "Waiting for it to download SJ.extension.")
    else:
        try:
            _note = "SJTools not found. " + start_sjtools_waiter()
        except Exception:
            _note = "could not start the SJTools installer: " + traceback.format_exc()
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
