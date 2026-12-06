## ==========================================
## ZERO-G ADMIN HELPER - ZAH BACKUPS
## Ray's backup rule: a backup copy goes in backups/ at the ZAH root, never next to the file. The folders under backups/ mirror the file's own path.
## Example: data/server_files/<scenario>/_edits/save/PDA.csv is backed up as backups/data/server_files/<scenario>/_edits/save/PDA.csv.<yyyyMMdd-HHmmss>.bak
## A file sitting right in the ZAH root goes under backups/root/. A file outside the ZAH root goes under backups/external/ with its full path.
## Only the newest 2 copies of each file are kept. Older copies of that same file are removed after a new one is made. Nothing else is touched.
## ==========================================

# region Imports

import os
import re
from datetime import datetime

# endregion


# region Constants

## The ZAH root: three folders up from this file (features/shared/zah_backups.py). Tests point this at a temporary folder.
ZAH_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

## The folder in the ZAH root that holds every backup.
BACKUPS_FOLDER = "backups"

## How many copies of each file are kept.
KEEP_NEWEST = 2

## The end of a backup name: .<yyyyMMdd-HHmmss>.bak, or .<yyyyMMdd-HHmmss>_2.bak when two backups land in the same second.
STAMP_PATTERN = re.compile(r"\.(\d{8}-\d{6})(?:_(\d+))?\.bak$")

# endregion


# region Paths

def mirror_folder(source_path, zah_root=None):
    """The folder under backups/ for a file, mirroring the file's folders inside the ZAH root."""
    root = os.path.abspath(zah_root or ZAH_ROOT)
    full = os.path.abspath(source_path)
    try:
        relative = os.path.relpath(full, root)
    except ValueError:

        ## Windows: a file on another drive has no relative path.
        relative = os.pardir
    if relative == os.pardir or relative.startswith(os.pardir + os.sep):

        ## Outside the ZAH root: keep the whole path, without the drive letter or the first slash.
        drive, rest = os.path.splitdrive(full)
        parts = [part for part in rest.replace("\\", "/").split("/") if part]
        folder_parts = ["external"] + parts[:-1]
    else:
        parts = [part for part in relative.replace("\\", "/").split("/") if part]

        ## A file right in the ZAH root goes in backups/root/.
        folder_parts = parts[:-1] or ["root"]
    return os.path.join(root, BACKUPS_FOLDER, *folder_parts)


def backup_names(folder, file_name):
    """The backups of one file in its backups/ folder, oldest first."""
    return [name for stamp, number, name in _backup_list(folder, file_name)]


def _backup_list(folder, file_name):
    """(stamp, number, name) for each backup of one file, oldest first. A name without _N counts as number 1."""
    found = []
    try:
        names = os.listdir(folder)
    except OSError:
        return found
    for name in names:
        if not name.startswith(file_name + "."):
            continue
        match = STAMP_PATTERN.search(name)
        if match is None:
            continue

        ## Only this file's own backups: the part before the stamp has to be exactly the file name.
        if name[:match.start()] != file_name:
            continue
        number = int(match.group(2) or 1)
        found.append((match.group(1), number, name))
    found.sort()
    return found

# endregion


# region Backups

def backup_copy(source_path, zah_root=None, keep=KEEP_NEWEST):
    """Copy a file into its mirrored backups/ folder with a time stamp, then keep only the newest copies of that file. Returns the backup path."""
    folder = mirror_folder(source_path, zah_root)
    file_name = os.path.basename(source_path)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    base = os.path.join(folder, file_name + "." + stamp)
    backup = base + ".bak"

    ## Two backups in the same second get _2, _3 and so on, so none is overwritten. The number follows the highest one already there for this second, so
    ## a new copy always sorts as the newest, even after older ones were removed.
    numbers = [number for when, number, name in _backup_list(folder, file_name) if when == stamp]
    number = 2
    if numbers:
        number = max(numbers) + 1
        backup = base + "_" + str(number) + ".bak"
    while os.path.exists(backup):
        backup = base + "_" + str(number) + ".bak"
        number += 1
    os.makedirs(folder, exist_ok=True)
    with open(source_path, "rb") as source, open(backup, "xb") as copy:
        copy.write(source.read())
    prune_backups(folder, file_name, keep)
    return backup


def prune_backups(folder, file_name, keep=KEEP_NEWEST):
    """Remove the older backups of one file, so only the newest ones stay. Returns the names that were removed."""
    names = backup_names(folder, file_name)
    removed = []
    if keep < 1:
        return removed
    for name in names[:-keep]:
        os.remove(os.path.join(folder, name))
        removed.append(name)
    return removed

# endregion
