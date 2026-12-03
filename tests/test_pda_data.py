## ==========================================
## TEST: tests/test_pda_data.py
## DESCRIPTION: Checks that load_csv and load_yaml read small fixture files, drop the BOM, and skip junk CSV rows.
## write_yaml_field changes one plain field in YAML text and leaves the rest of the file as it is.
## yaml_key_line finds the line of a localisation key in that YAML text.
## Run from the app root:
##   .venv/bin/python -m pytest
##   tests/test_pda_data.py -q
## No window is opened and no server files are touched.
## ==========================================

# region Imports

import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from features.pda_editor.pda_data import (load_csv, load_yaml, write_yaml_field, yaml_key_line, yaml_plain_value)

# endregion


# region Helpers

def write_bom(path, text):
    ## utf-8-sig writes the hidden BOM at the start, like the real files.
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
    path.write_text("KEY,English\npda_1,First\n", encoding="utf-8")
    assert load_csv(path) == {"pda_1": "First"}


def test_load_csv_keeps_colour_tags(tmp_path):
    path = tmp_path / "PDA.csv"
    write_bom(
        path,
        "KEY,English\n"
        "pda_1,[c][ff0000]Hi[-][/c]\n",
    )
    names = load_csv(path)
    assert names["pda_1"] == ("[c][ff0000]Hi[-][/c]")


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
    assert chapters[0]["ChapterTitle"] == ("pda_1")
    assert chapters[0]["Category"] == ("Tutorial")
    assert chapters[0]["Group"] == "pda_g"


def test_load_yaml_missing_file_raises(tmp_path):
    with pytest.raises(OSError):
        load_yaml(tmp_path / "missing.yaml")

# endregion


# region YAML field edits

SAMPLE = (
    "# header comment\n"
    "Creator: Test\n"
    "Chapters:\n"
    "  - ChapterTitle: pda_a\n"
    "    Category: FAQ\n"
    "    PictureFile: a.jpg\n"
    "    Tasks:\n"
    "      - TaskTitle: pda_t\n"
    "        PictureFile: t.jpg\n"
    "    NoSkip: false\n"
    "  - ChapterTitle: pda_b\n"
    "    Category: FAQ\n"
)


def test_write_yaml_field_changes_only_that_block():
    new = write_yaml_field(SAMPLE, [("ChapterTitle", "pda_a")], "Category", "Tutorial")
    assert "    Category: Tutorial\n" in new
    assert new.count("Category: Tutorial") == 1
    assert (
        "  - ChapterTitle: pda_b\n"
        "    Category: FAQ\n"
    ) in new
    assert new.startswith("# header comment\n")
    assert "Creator: Test\n" in new
    assert "    PictureFile: a.jpg\n" in new
    assert "        PictureFile: t.jpg\n" in new
    assert "    NoSkip: false\n" in new


def test_write_yaml_field_can_edit_a_task():
    new = write_yaml_field(SAMPLE, [("ChapterTitle", "pda_a"), ("TaskTitle", "pda_t")], "PictureFile", "new.jpg")
    assert "        PictureFile: new.jpg\n" in new
    assert "    PictureFile: a.jpg\n" in new


def test_write_yaml_field_unknown_path_is_unchanged():
    assert write_yaml_field(SAMPLE, [("ChapterTitle", "pda_x")], "Category", "Tutorial") == SAMPLE


def test_write_yaml_field_quotes_a_value_with_spaces():
    new = write_yaml_field(SAMPLE, [("ChapterTitle", "pda_a")], "Category", "Solo Missions")
    assert '    Category: "Solo Missions"\n' in new


def test_yaml_plain_value_quotes_when_needed():
    assert yaml_plain_value("Tutorial") == "Tutorial"
    assert yaml_plain_value("a.jpg") == "a.jpg"
    assert yaml_plain_value("Solo Missions") == '"Solo Missions"'
    assert yaml_plain_value('say "hi"') == '"say \\"hi\\""'




def test_yaml_plain_value_keeps_whole_numbers_unquoted():
    assert yaml_plain_value(3) == "3"
    assert yaml_plain_value("3") == "3"
    assert yaml_plain_value(-1) == "-1"
    assert yaml_plain_value("-1") == "-1"
    assert yaml_plain_value(0) == "0"


def test_write_yaml_field_keeps_an_int_unquoted():
    text = (
        "Chapters:\n"
        "  - ChapterTitle: pda_a\n"
        "    PlayerLevel: 1\n"
        "    GuidingDistance: -1\n"
        "    Category: FAQ\n"
    )
    new = write_yaml_field(text, [("ChapterTitle", "pda_a")], "PlayerLevel", "5")
    assert "    PlayerLevel: 5\n" in new
    assert 'PlayerLevel: "5"' not in new
    assert "    GuidingDistance: -1\n" in new
    assert "    Category: FAQ\n" in new
    new = write_yaml_field(text, [("ChapterTitle", "pda_a")], "GuidingDistance", "-1")
    assert new == text


def test_yaml_plain_value_keeps_notify_strings_unquoted():
    for text in ("norm;20|pda_x", "mbox;5|pda_a|pda_b", "dlg;Class_System_Start|"):
        assert yaml_plain_value(text) == text

    ## A space needs quotes, so it gets them.
    got = yaml_plain_value("norm;20|say hi")
    assert got == '"norm;20|say hi"'


def test_write_yaml_field_rewrites_a_notify_string():
    text = (
        "Chapters:\n"
        "  - ChapterTitle: pda_a\n"
        "    StartMessage: high;12|pda_m\n"
        "    Category: FAQ\n"
    )
    path = [("ChapterTitle", "pda_a")]
    new = write_yaml_field(text, path, "StartMessage", "norm;30|pda_m")

    ## Only that one value changes, and it stays unquoted.
    want = text.replace("high;12", "norm;30")
    assert new == want


def test_yaml_key_line_finds_the_field():
    assert yaml_key_line(SAMPLE, [("ChapterTitle", "pda_a")], "ChapterTitle", "pda_a") == 3
    assert yaml_key_line(SAMPLE, [("ChapterTitle", "pda_a")], "PictureFile", "a.jpg") == 5


def test_yaml_key_line_prefers_the_node():
    text = (
        "Chapters:\n"
        "  - ChapterTitle: pda_a\n"
        "    Description: pda_shared\n"
        "  - ChapterTitle: pda_b\n"
        "    Description: pda_shared\n"
    )
    assert yaml_key_line(text, [("ChapterTitle", "pda_b")], "Description", "pda_shared") == 4
    assert yaml_key_line(text, [("ChapterTitle", "pda_a")], "Description", "pda_shared") == 2


def test_yaml_key_line_falls_back_in_block():
    text = (
        "Chapters:\n"
        "  - ChapterTitle: pda_a\n"
        "    StartMessage: high;12|pda_m\n"
        "  - ChapterTitle: pda_b\n"
        "    StartMessage: high;12|pda_m\n"
    )
    assert yaml_key_line(text, [("ChapterTitle", "pda_b")], "Message", "pda_m") == 4


def test_yaml_key_line_falls_back_to_first():
    text = (
        "Chapters:\n"
        "  - ChapterTitle: pda_a\n"
        "    Description: pda_x\n"
    )
    assert yaml_key_line(text, [("ChapterTitle", "missing")], "Description", "pda_x") == 2
    assert yaml_key_line(text, [("ChapterTitle", "pda_a")], "Description", "pda_missing") is None

# endregion
