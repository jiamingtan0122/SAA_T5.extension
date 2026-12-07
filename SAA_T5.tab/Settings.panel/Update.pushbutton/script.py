# -*- coding: utf-8 -*-
"""Update the SAA_T5 extension from GitHub, then reload pyRevit.
After an update it lists what is new since this PC's last update (taken
from WHATSNEW.md). If SJ Apps is missing it is installed as well."""
__title__ = "Update\nSAA_T5"
__context__ = "zero-doc"

import os
import clr
clr.AddReference("System")      # Process lives in System.dll
from System.Diagnostics import Process, ProcessStartInfo
from pyrevit import forms

REPO_URL = "https://github.com/jiamingtan0122/SAA_T5.extension.git"
BRANCH = "master"


def find_ext_root():
    d = os.path.dirname(os.path.abspath(__file__))
    for _ in range(6):
        if os.path.isdir(os.path.join(d, ".git")):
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
    for base in (os.environ.get("ProgramFiles", ""), os.environ.get("ProgramW6432", ""),
                 os.environ.get("ProgramFiles(x86)", ""),
                 os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs")):
        exe = os.path.join(base, "Git", "cmd", "git.exe")
        if base and os.path.isfile(exe):
            return exe
    return None


def git(*args):
    """(exit code, output) of git run in the extension folder."""
    psi = ProcessStartInfo(GIT, " ".join('"{}"'.format(a) for a in ("-C", ROOT) + args))
    psi.UseShellExecute = False
    psi.CreateNoWindow = True
    psi.RedirectStandardOutput = True
    psi.RedirectStandardError = True
    p = Process.Start(psi)
    out = p.StandardOutput.ReadToEnd() + p.StandardError.ReadToEnd()
    p.WaitForExit()
    return p.ExitCode, out.strip()


ROOT = find_ext_root()
GIT = find_git()
if not ROOT:
    forms.alert("This SAA_T5 folder was not installed from GitHub.\n"
                "Run 'Install SAA_T5.bat' from the SAA_T5 Installer folder once.",
                title="Update SAA_T5", exitscript=True)
if not GIT:
    forms.alert("Git is not installed on this PC.\n"
                "Run 'Install SAA_T5.bat' from the SAA_T5 Installer folder once.",
                title="Update SAA_T5", exitscript=True)

def sj_apps_missing():
    """True if SJ Apps (SJ.extension) is not on this PC and cannot arrive by
    itself: the company installer was never run, or its BIM Config OneDrive
    shortcut is missing."""
    ext_dir = os.path.dirname(ROOT)
    if os.path.isdir(os.path.join(ext_dir, "SJ.extension", "SJ.tab")):
        return False
    try:
        import json
        with open(os.path.join(ext_dir, "Bootstrap.extension",
                               "bootstrap.json")) as f:
            config_dir = json.load(f).get("config_path") or ""
        if config_dir and os.path.isfile(
                os.path.join(config_dir, "Release", "version.json")):
            # installer already run: SJ Apps downloads at the next Revit start
            return False
    except Exception:
        pass
    return True


def sj_apps_note():
    """Text to add to the message when SJ Apps is missing. Also starts the
    SJ Apps install straight away, in its own window (Revit stays open)."""
    try:
        if not sj_apps_missing():
            return ""
        guide = os.path.join(ROOT, "lib", "install_sjapps.bat")
        if not os.path.isfile(guide):
            return ""
        work = os.path.join(os.environ.get("LOCALAPPDATA")
                            or os.environ.get("TEMP", "."), "SAA_T5")
        try:
            import time
            import shutil
            lock = os.path.join(work, "sjapps_install.lock")
            if os.path.isdir(lock):
                if time.time() - os.path.getmtime(lock) < 30 * 60:
                    return ("\n\nSJ Apps (the company tools, SJ tab) is NOT "
                            "installed on this PC.\nIts installer window is "
                            "already open - check your taskbar.")
                os.rmdir(lock)      # left behind by a window that was closed
            if not os.path.isdir(work):
                os.makedirs(work)
            # startup.py opens the same window once a day: not again today
            with open(os.path.join(work, "sjapps_prompted.txt"), "w") as f:
                f.write(time.strftime("%Y-%m-%d"))
            # run a copy: the company installer may move this extension
            # folder away while the .bat inside it is still running
            copy = os.path.join(work, "install_sjapps.bat")
            shutil.copyfile(guide, copy)
            guide = copy
        except Exception:
            pass
        psi = ProcessStartInfo("cmd.exe", '/c ""{}""'.format(guide))
        psi.UseShellExecute = True      # its own console window
        Process.Start(psi)
        return ("\n\nSJ Apps (the company tools, SJ tab) is NOT installed on "
                "this PC.\nIt is being installed now in a separate window - "
                "Revit can stay open. If your browser opens the BIM Config "
                "folder, click 'Add shortcut to My files'.\nThe SJ tab "
                "appears the next time you start Revit.")
    except Exception:
        return ""


def whats_new_text():
    """What is new since this PC's last update, read from the WHATSNEW.md
    that the update just brought in. '' if there is nothing to show."""
    try:
        import io
        import re
        path = os.path.join(ROOT, "WHATSNEW.md")
        seen_path = os.path.join(os.environ.get("LOCALAPPDATA")
                                 or os.environ.get("TEMP", "."),
                                 "SAA_T5", "whatsnew_seen.txt")
        with io.open(path, "r", encoding="utf-8") as f:
            lines = f.read().replace("\r", "").split("\n")
        seen = ""
        if os.path.isfile(seen_path):
            with open(seen_path) as f:
                seen = f.read().strip()
        heading = re.compile(r"^##\s+(\d{4}-\d{2}-\d{2})\s*$")
        text = []
        newest = ""
        show = False
        for line in lines:
            m = heading.match(line)
            if m:
                date = m.group(1)
                newest = max(newest, date)
                # only the days this PC has not been shown yet
                show = date > seen
                if show:
                    if text:
                        text.append("")
                    text.append(date)
                continue
            if show:
                text.append(line.rstrip())
        while text and not text[-1].strip():
            text.pop()
        if not text:
            return ""
        if len(text) > 26:
            text = text[:26] + ["...",
                                "(the full list: Settings > What's New)"]
        if newest:
            folder = os.path.dirname(seen_path)
            if not os.path.isdir(folder):
                os.makedirs(folder)
            with open(seen_path, "w") as f:
                f.write(newest)
        return "\n".join(text)
    except Exception:
        return ""


git("remote", "set-url", "origin", REPO_URL)
UNPUSHED = git("rev-list", "HEAD", "--not", "--remotes")[1]
code, out = git("fetch", "origin", BRANCH)
if code != 0:
    forms.alert("Could not reach GitHub:\n\n" + out, title="Update SAA_T5", exitscript=True)

local = git("rev-parse", "HEAD")[1]
remote = git("rev-parse", "origin/" + BRANCH)[1]
if local == remote:
    forms.alert("SAA_T5 is already up to date." + sj_apps_note(),
                title="Update SAA_T5", exitscript=True)

# commits made on this PC and not on GitHub would be lost by the update
# (checked against what GitHub had before this fetch, so a history rewrite on
# GitHub does not count as local work)
if UNPUSHED:
    if not forms.alert("This PC has SAA_T5 commits that are not on GitHub. "
                       "Updating will discard them.\n\nUpdate anyway?",
                       title="Update SAA_T5", yes=True, no=True):
        forms.alert("Update cancelled. Nothing was changed.", title="Update SAA_T5",
                    exitscript=True)

# local edits to tracked files would be lost by the update
changed = git("status", "--porcelain", "--untracked-files=no")[1]
if changed:
    if not forms.alert("These files were changed on this PC and will be replaced "
                       "by the GitHub version:\n\n" + changed + "\n\nUpdate anyway?",
                       title="Update SAA_T5", yes=True, no=True):
        forms.alert("Update cancelled. Nothing was changed.", title="Update SAA_T5",
                    exitscript=True)

code, out = git("reset", "--hard", "origin/" + BRANCH)
if code != 0:
    forms.alert("Update failed:\n\n" + out, title="Update SAA_T5", exitscript=True)

# what is new for this user (falls back to the list of GitHub changes)
news = whats_new_text()
if news:
    msg = "SAA_T5 updated. What's new:\n\n" + news
else:
    log = git("log", "-n", "10", "--format=- %s",
              "{}..{}".format(local, remote))[1]
    msg = "SAA_T5 updated.\n\n" + (log or out)
msg += sj_apps_note()
if forms.alert(msg + "\n\nReload pyRevit now to use it?", title="Update SAA_T5",
               yes=True, no=True):
    from pyrevit.loader import sessionmgr
    sessionmgr.reload_pyrevit()
