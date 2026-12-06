## ==========================================
## TEST: tests/test_zah_backups.py
## DESCRIPTION: Checks Ray's backup rule in features/shared/zah_backups.py: backups go in backups/ at the ZAH root, mirroring the file's path, and only
## the newest 2 copies of each file are kept. Every test uses a temporary folder as the ZAH root, so the real backups/ folder is never touched.
## Run from the app root:
##   .venv/bin/python -m pytest tests/test_zah_backups.py -q
## ==========================================

# region Imports

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from features.shared.zah_backups import backup_copy, backup_names, mirror_folder, prune_backups

# endregion


# region Paths

def test_a_file_in_a_folder_mirrors_its_path(tmp_path):
    source = tmp_path / "data" / "server_files" / "scen" / "_edits" / "save" / "PDA.csv"
    want = tmp_path / "backups" / "data" / "server_files" / "scen" / "_edits" / "save"
    assert mirror_folder(str(source), str(tmp_path)) == str(want)


def test_a_file_in_the_root_goes_in_backups_root(tmp_path):
    assert mirror_folder(str(tmp_path / "ZAH.py"), str(tmp_path)) == str(tmp_path / "backups" / "root")


def test_a_file_outside_the_root_goes_in_backups_external(tmp_path):
    zah = tmp_path / "zah"
    other = tmp_path / "other" / "PDA.csv"
    folder = mirror_folder(str(other), str(zah))
    assert folder.startswith(str(zah / "backups" / "external"))
    assert folder.endswith(os.path.join("other"))

# endregion


# region Backups

def test_backup_copy_keeps_the_bytes_and_a_stamp(tmp_path):
    source = tmp_path / "data" / "PDA.csv"
    source.parent.mkdir(parents=True)
    source.write_bytes(b"\xef\xbb\xbfKEY,English\r\n")
    backup = backup_copy(str(source), str(tmp_path))
    assert os.path.dirname(backup) == str(tmp_path / "backups" / "data")
    assert os.path.basename(backup).startswith("PDA.csv.")
    assert backup.endswith(".bak")
    with open(backup, "rb") as handle:
        assert handle.read() == b"\xef\xbb\xbfKEY,English\r\n"

    ## The file itself is untouched, and nothing is written next to it.
    assert source.read_bytes() == b"\xef\xbb\xbfKEY,English\r\n"
    assert sorted(os.listdir(source.parent)) == ["PDA.csv"]


def test_only_the_newest_two_are_kept(tmp_path):
    source = tmp_path / "data" / "PDA.csv"
    source.parent.mkdir(parents=True)
    for number in range(5):
        source.write_text("copy " + str(number), encoding="utf-8")
        backup_copy(str(source), str(tmp_path))
    folder = tmp_path / "backups" / "data"
    names = backup_names(str(folder), "PDA.csv")
    assert len(names) == 2
    texts = [(folder / name).read_text(encoding="utf-8") for name in names]
    assert texts == ["copy 3", "copy 4"]


def test_prune_leaves_other_files_alone(tmp_path):
    folder = tmp_path / "backups" / "data"
    folder.mkdir(parents=True)
    for name in ("PDA.csv.20260101-000000.bak", "PDA.csv.20260102-000000.bak", "PDA.csv.20260103-000000.bak",
                 "PDA.yaml.20260101-000000.bak", "XPDA.csv.20260101-000000.bak", "PDA.csv.notes.txt"):
        (folder / name).write_text("x", encoding="utf-8")
    removed = prune_backups(str(folder), "PDA.csv", 2)
    assert removed == ["PDA.csv.20260101-000000.bak"]
    left = sorted(os.listdir(folder))
    assert left == ["PDA.csv.20260102-000000.bak", "PDA.csv.20260103-000000.bak", "PDA.csv.notes.txt", "PDA.yaml.20260101-000000.bak",
                    "XPDA.csv.20260101-000000.bak"]

# endregion
