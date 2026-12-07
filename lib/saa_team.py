# -*- coding: utf-8 -*-
"""SAA_T5 check-in: who has SAA_T5 installed, and which version.

At every Revit start startup.py calls write_local_record(). That only writes
one small file on THIS PC (no network access, so Revit never waits):

    %LOCALAPPDATA%\\SAA_T5\\checkin\\<user>_<pc>.json

The hidden helper lib\\background.bat then copies it to the shared folder
TEAM_DIRS - in the background, and only if that folder can be reached. Off
the office network / VPN it is simply skipped.

    user / pc        Windows login name and PC name
    revit_user       the Revit (Autodesk) username, as shown in Revit
    saa_t5_date      date of the SAA_T5 version on this PC
    saa_t5_id        its short ID (the same one Check Setup shows)
    sj_apps          SJ Apps version, or "" if SJ Apps is not installed
    revit / pyrevit  Revit year and pyRevit version
    time             when Revit was last started

Nothing about models or what anyone is working on is recorded.

To switch it off on one PC, create an empty file:
    %LOCALAPPDATA%\\SAA_T5\\no_checkin.txt

The "Team Status" button (Settings) reads the shared folder back.
"""
import io
import json
import os
import re
import time

# Shared folder every T5 user can write to. The network path is tried first
# (works without a mapped S: drive); the S: path is the fallback.
# The same two paths are in lib\background.bat.
TEAM_DIRS = [
    r"\\sjgroup.local\BUShared\SAA_Temp\SG_Projs3\S19003T5AB - Terminal 5AB"
    r"\06 BIM\07-RESOURCES\BIM Standards & Guidelines\SAA_T5 Users",
    r"S:\SAA_Temp\SG_Projs3\S19003T5AB - Terminal 5AB"
    r"\06 BIM\07-RESOURCES\BIM Standards & Guidelines\SAA_T5 Users",
]

EXT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCAL_DIR = os.path.join(
    os.environ.get("LOCALAPPDATA") or os.environ.get("TEMP", "."), "SAA_T5")
CHECKIN_DIR = os.path.join(LOCAL_DIR, "checkin")
OPT_OUT = os.path.join(LOCAL_DIR, "no_checkin.txt")
STATUS_PATH = os.path.join(LOCAL_DIR, "checkin_status.txt")


def _clean(text):
    """Safe for a file name."""
    return "".join(c if (c.isalnum() or c in "-._") else "_"
                   for c in (text or "unknown")).lower()


def _read(path):
    try:
        with io.open(path, "r", encoding="utf-8-sig") as f:
            return f.read().strip()
    except Exception:
        return ""


# ---------------------------------------------------------------------------
# SAA_T5 version, read straight from the .git folder (no git.exe, no network)
# ---------------------------------------------------------------------------
def _ref_commit(ref):
    """Commit id a git ref points at ('' if unknown)."""
    git_dir = os.path.join(EXT_DIR, ".git")
    commit = _read(os.path.join(git_dir, *ref.split("/")))
    if not commit:
        for line in _read(os.path.join(git_dir, "packed-refs")).splitlines():
            parts = line.split(" ")
            if len(parts) == 2 and parts[1].strip() == ref:
                commit = parts[0].strip()
    return commit


def head_commit():
    """Commit id of the SAA_T5 version on this PC ('' if this copy was not
    installed from GitHub)."""
    head = _read(os.path.join(EXT_DIR, ".git", "HEAD"))
    if head.startswith("ref:"):
        return _ref_commit(head[4:].strip())
    return head


def github_commit():
    """Commit id GitHub had when this PC last looked ('' if unknown)."""
    return _ref_commit("refs/remotes/origin/master")


def version_info():
    """(short id, date) of the SAA_T5 version on this PC."""
    date = ""
    try:
        # the newest "## YYYY-MM-DD" entry of WHATSNEW.md
        dates = re.findall(r"(?m)^##\s+(\d{4}-\d{2}-\d{2})\s*$",
                           _read(os.path.join(EXT_DIR, "WHATSNEW.md")))
        date = max(dates) if dates else ""
    except Exception:
        pass
    return head_commit()[:7], date


def sj_apps_version():
    """SJ Apps version on this PC, '' if it is not installed."""
    sj_dir = os.path.join(os.path.dirname(EXT_DIR), "SJ.extension")
    if not os.path.isdir(os.path.join(sj_dir, "SJ.tab")):
        return ""
    return _read(os.path.join(sj_dir, ".sjtools_managed")) or "installed"


def my_file_name():
    return "{}_{}.json".format(_clean(os.environ.get("USERNAME")),
                               _clean(os.environ.get("COMPUTERNAME")))


def last_status():
    """What the background helper last did with the check-in (for Check
    Setup)."""
    return _read(STATUS_PATH)


# ---------------------------------------------------------------------------
# Write this PC's record - LOCAL ONLY, never touches the network
# ---------------------------------------------------------------------------
def write_local_record(revit_version="", pyrevit_version="", revit_user=""):
    """Write this user's record to CHECKIN_DIR for the background helper to
    copy. Never raises. Returns True if a record was written."""
    try:
        if not os.path.isdir(CHECKIN_DIR):
            os.makedirs(CHECKIN_DIR)
        # only ever one record waiting
        for name in os.listdir(CHECKIN_DIR):
            try:
                os.remove(os.path.join(CHECKIN_DIR, name))
            except Exception:
                pass
        if os.path.isfile(OPT_OUT):
            with open(STATUS_PATH, "w") as f:
                f.write("switched off on this PC (no_checkin.txt)")
            return False
        commit, date = version_info()
        record = {
            "user": os.environ.get("USERNAME", ""),
            "pc": os.environ.get("COMPUTERNAME", ""),
            "revit_user": str(revit_user or ""),
            "saa_t5_date": date,
            "saa_t5_id": commit,
            "sj_apps": sj_apps_version(),
            "revit": str(revit_version or ""),
            "pyrevit": str(pyrevit_version or ""),
            "time": time.strftime("%Y-%m-%d %H:%M"),
        }
        with open(os.path.join(CHECKIN_DIR, my_file_name()), "w") as f:
            f.write(json.dumps(record, indent=2, sort_keys=True))
        return True
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Read everyone's check-ins (used by a button click, never at Revit start)
# ---------------------------------------------------------------------------
def _reachable(folder, timeout_ms=4000):
    """True if the folder exists. Gives up after timeout_ms, so a PC that is
    off the office network does not hang for a minute."""
    try:
        import clr
        clr.AddReference("System")
        from System.Diagnostics import Process, ProcessStartInfo
    except ImportError:
        return os.path.isdir(folder)        # not inside Revit
    try:
        psi = ProcessStartInfo(
            "cmd.exe",
            '/d /c if exist "{}" (exit 0) else (exit 1)'.format(folder))
        psi.UseShellExecute = False
        psi.CreateNoWindow = True
        proc = Process.Start(psi)
        if not proc.WaitForExit(timeout_ms):
            try:
                proc.Kill()
            except Exception:
                pass
            return False
        return proc.ExitCode == 0
    except Exception:
        return False


def team_dir():
    """The shared folder, or '' if it cannot be reached from this PC."""
    for folder in TEAM_DIRS:
        if _reachable(folder):
            return folder
    return ""


def read_all(folder=None):
    """[record dict] for every check-in file, newest first. Each record also
    gets 'file' (its file name)."""
    folder = folder or team_dir()
    records = []
    if not folder:
        return records
    try:
        names = os.listdir(folder)
    except Exception:
        return records
    for name in names:
        if not name.lower().endswith(".json"):
            continue
        try:
            data = json.loads(_read(os.path.join(folder, name)))
            if isinstance(data, dict):
                data["file"] = name
                records.append(data)
        except Exception:
            pass
    records.sort(key=lambda r: r.get("time", ""), reverse=True)
    return records
