## ==========================================
## TEST: tests/test_pda_data.py
## DESCRIPTION: Checks that load_csv and
## load_yaml read small fixture files,
## drop the BOM, and skip junk CSV rows.
## Run from the app root:
##   .venv/bin/python -m pytest
##   tests/test_pda_data.py -q
## No window is opened and no server
## files are touched.
## ==========================================

# region Imports

import os
import sys

import pytest

ROOT = os.path.dirname(
    os.path.dirname(
        os.path.abspath(__file__)
    )
)
sys.path.insert(0, ROOT)

from features.pda_editor.pda_data import (
    load_csv,
    load_yaml,
)

# endregion


# region Helpers

def write_bom(path, text):
    ## utf-8-sig writes the hidden BOM
    ## at the start, like the real files.
    path.write_text(text, encoding="utf-8-sig")

# endregion


# region CSV

def test_load_csv_reads_bom_and_english(tmp_path):
    path = tmp_path / "PDA.csv"
    write_bom(
        path,
        "KEY,English,Deutsch\n"
        "pda_1,First Steps,Erster\n"
        "pda_2,Second,\n",
    )
    names = load_csv(path)
    assert names["pda_1"] == "First Steps"
    assert names["pda_2"] == "Second"
    assert len(names) == 2


def test_load_csv_skips_junk_rows(tmp_path):
    path = tmp_path / "PDA.csv"
    write_bom(
        path,
        "KEY,English\n"
        "pda_1,First\n"
        "\n"
        "# a comment row\n"
        ",no key here\n"
        "pda_empty,\n",
    )
    names = load_csv(path)
    assert names == {"pda_1": "First"}


def test_load_csv_works_without_a_bom(tmp_path):
    path = tmp_path / "PDA.csv"
    path.write_text(
        "KEY,English\npda_1,First\n",
        encoding="utf-8",
    )
    assert load_csv(path) == {"pda_1": "First"}


def test_load_csv_keeps_colour_tags(tmp_path):
    path = tmp_path / "PDA.csv"
    write_bom(
        path,
        "KEY,English\n"
        "pda_1,[c][ff0000]Hi[-][/c]\n",
    )
    names = load_csv(path)
    assert names["pda_1"] == (
        "[c][ff0000]Hi[-][/c]"
    )


def test_load_csv_missing_file_raises(tmp_path):
    with pytest.raises(OSError):
        load_csv(tmp_path / "missing.csv")

# endregion


# region YAML

def test_load_yaml_reads_bom_and_chapters(tmp_path):
    path = tmp_path / "PDA.yaml"
    write_bom(
        path,
        "Creator: Test\n"
        "Chapters:\n"
        "  - ChapterTitle: pda_1\n"
        "    Category: Tutorial\n"
        "    Group: pda_g\n",
    )
    data = load_yaml(path)
    assert data["Creator"] == "Test"
    chapters = data["Chapters"]
    assert len(chapters) == 1
    assert chapters[0]["ChapterTitle"] == (
        "pda_1"
    )
    assert chapters[0]["Category"] == (
        "Tutorial"
    )
    assert chapters[0]["Group"] == "pda_g"


def test_load_yaml_missing_file_raises(tmp_path):
    with pytest.raises(OSError):
        load_yaml(tmp_path / "missing.yaml")

# endregion
