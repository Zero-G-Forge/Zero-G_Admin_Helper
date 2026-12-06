## ==========================================
## TEST: tests/test_pda_data.py
## DESCRIPTION: Checks that load_csv and load_yaml read small fixture files, drop the BOM, and skip junk CSV rows.
## write_yaml_field changes one plain field in YAML text and leaves the rest of the file as it is.
## yaml_key_line finds the line of a localisation key in that YAML text.
## chapter_index and search_matches build and use the text the chapter search looks in.
## write_yaml_sub changes one value inside a block or a list, such as RepeatConditions > NumRepeats, and nothing else.
## add_yaml_item and remove_yaml_item add or remove one plain list item line and leave the rest of the file as it is.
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

from features.pda_editor.pda_data import (chapter_index, chapter_search_text, csv_key_line, csv_names, load_csv, load_yaml, node_strings, search_matches,
                                          write_csv_field, write_yaml_field, write_yaml_sub, yaml_key_line, yaml_plain_value, yaml_scalar)
from features.pda_editor.pda_data import add_yaml_item, remove_yaml_item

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


# region CSV text

CSV_SAMPLE = (
    "\ufeffKEY,English,Deutsch\r\n"
    "# a comment row\r\n"
    'pda_a,Alpha,"Alpha, de"\r\n'
    'pda_b,"Beta, two",Beta\r\n'
    "pda_c,,Gamma\r\n"
    "pda_d,Delta\r\n"
    "pda_e\r\n"
)


def test_csv_names_reads_text_and_drops_the_bom():
    got = csv_names(CSV_SAMPLE)

    ## pda_c has no English, pda_e has no English column, and the # row is a comment, so none of them are listed.
    assert got == {"pda_a": "Alpha", "pda_b": "Beta, two", "pda_d": "Delta"}


def test_csv_names_matches_load_csv(tmp_path):
    path = tmp_path / "PDA.csv"
    text = 'KEY,English\npda_a,Alpha\npda_b,"B, b"\n'
    write_bom(path, text)
    assert csv_names(path.read_text(encoding="utf-8-sig")) == load_csv(str(path))


def test_write_csv_field_changes_only_that_cell():
    new = write_csv_field(CSV_SAMPLE, "pda_a", "Alpha 2")
    want = CSV_SAMPLE.replace("pda_a,Alpha", "pda_a,Alpha 2")

    ## The BOM, the CRLF line ends and the quoted German cell are all untouched.
    assert new == want


def test_write_csv_field_quotes_only_when_needed():
    new = write_csv_field(CSV_SAMPLE, "pda_a", 'Say "hi", ok')
    assert 'pda_a,"Say ""hi"", ok","Alpha, de"\r\n' in new
    assert csv_names(new)["pda_a"] == 'Say "hi", ok'

    ## A line break needs quotes too, and survives the trip.
    new = write_csv_field(CSV_SAMPLE, "pda_a", "one\ntwo")
    assert csv_names(new)["pda_a"] == "one\ntwo"

    ## A quoted cell that no longer needs quotes loses them.
    new = write_csv_field(CSV_SAMPLE, "pda_b", "Beta")
    assert "pda_b,Beta,Beta\r\n" in new

    ## Empty text empties the cell.
    new = write_csv_field(CSV_SAMPLE, "pda_a", "")
    assert 'pda_a,,"Alpha, de"\r\n' in new


def test_write_csv_field_handles_a_row_with_a_line_break():
    text = ("KEY,English\r\n" 'pda_a,"line one\nline two"\r\n' "pda_b,Beta\r\n")
    new = write_csv_field(text, "pda_b", "Bee")
    assert new == text.replace("pda_b,Beta", "pda_b,Bee")
    new = write_csv_field(text, "pda_a", "x")
    assert new == "KEY,English\r\npda_a,x\r\npda_b,Beta\r\n"


def test_write_csv_field_adds_a_missing_cell():
    new = write_csv_field(CSV_SAMPLE, "pda_e", "New")
    want = CSV_SAMPLE.replace("pda_e\r\n", "pda_e,New\r\n")
    assert new == want


def test_write_csv_field_unknown_key_is_unchanged():
    new = write_csv_field(CSV_SAMPLE, "pda_zzz", "x")
    assert new == CSV_SAMPLE

# endregion


# region Search

SEARCH_CHAPTER = {"ChapterTitle": "pda_a", "Category": "FAQ", "Tasks": [{"TaskTitle": "pda_t", "Actions": [{"Notify": "high;5|pda_m"}]}]}
SEARCH_NAMES = {"pda_a": "[ff0000]Alpha[-] Title", "pda_t": "Task", "pda_m": "Hello there"}


def test_node_strings_walks_tasks_and_actions():
    got = node_strings(SEARCH_CHAPTER)
    assert "pda_a" in got
    assert "FAQ" in got
    assert "pda_t" in got
    assert "high;5|pda_m" in got


def test_chapter_search_text_has_keys_and_english_text():
    text = chapter_search_text(SEARCH_CHAPTER, SEARCH_NAMES)
    assert text == text.lower()
    assert "pda_a" in text
    assert "alpha title" in text
    assert "faq" in text
    assert "task" in text

    ## A key in a notify string counts, and so does its text.
    assert "pda_m" in text
    assert "hello there" in text
    assert "[ff0000]" not in text


def test_chapter_index_is_keyed_by_chapter_title():
    other = {"ChapterTitle": "pda_b", "Category": "FAQ"}
    nameless = {"Category": "FAQ"}
    index = chapter_index([SEARCH_CHAPTER, other, nameless], SEARCH_NAMES)
    assert sorted(index) == ["pda_a", "pda_b"]
    assert "hello there" in index["pda_a"]
    assert "hello there" not in index["pda_b"]


def test_search_matches_needs_every_word():
    text = "Alpha Title hello there"
    assert search_matches(text, "alpha title")
    assert search_matches(text, "title alpha")
    assert search_matches(text, "HELLO")
    assert not search_matches(text, "alpha zzz")

    ## A blank query matches everything.
    assert search_matches(text, "")
    assert search_matches(text, "   ")

# endregion


# region CSV key line

def test_csv_key_line_finds_the_row():
    assert csv_key_line(CSV_SAMPLE, "KEY") == 0
    assert csv_key_line(CSV_SAMPLE, "pda_a") == 2
    assert csv_key_line(CSV_SAMPLE, "pda_e") == 6


def test_csv_key_line_counts_a_row_over_two_lines():
    text = ("KEY,English\r\n" 'pda_a,"line one\nline two"\r\n' "pda_b,Beta\r\n")
    assert csv_key_line(text, "pda_a") == 1
    assert csv_key_line(text, "pda_b") == 3


def test_csv_key_line_is_none_for_an_unknown_key():
    assert csv_key_line(CSV_SAMPLE, "pda_zzz") is None

# endregion


# region Values inside blocks and lists

## A chapter shaped like the real PDA.yaml: a RepeatConditions block, a task with a signal, Rewards, and a folded Ops line.
SUB_YAML = (
    "Chapters:\n"
    "  - ChapterTitle: pda_a\n"
    "    Category: FAQ\n"
    "    Tasks:\n"
    "      - TaskTitle: pda_t\n"
    "        OnCompleteSignal:\n"
    "          Type: 'On'\n"
    "          Name: SelfDestruct\n"
    "        OnActivatePlayfieldOps:\n"
    "          - >-\n"
    "            SpawnDrone: 10; SpaceDroneLaser; NearPlayer; dummy;\n"
    "            false;false;false\n"
    "          - 'DevicePower: Relay; Door; true'\n"
    "    Rewards:\n"
    "      - Item: ExplorerToken\n"
    "        Count: 1\n"
    "      - Type: Reputation\n"
    "        Faction:\n"
    "          - Talon\n"
    "        Count: 500\n"
    "    RepeatConditions:\n"
    "      NumRepeats: 1\n"
    "      NoReminder: 'true'\n"
    "  - ChapterTitle: pda_b\n"
    "    RepeatConditions:\n"
    "      NumRepeats: 7\n"
)
CHAPTER_A = [("ChapterTitle", "pda_a")]
TASK_T = [("ChapterTitle", "pda_a"), ("TaskTitle", "pda_t")]


def changed_lines(old, new):
    """The lines that differ, as (old line, new line) pairs. Both texts must have the same number of lines."""
    old_lines = old.splitlines()
    new_lines = new.splitlines()
    assert len(old_lines) == len(new_lines)
    return [(a, b) for a, b in zip(old_lines, new_lines) if a != b]


def test_write_yaml_sub_changes_a_block_field():
    new = write_yaml_sub(SUB_YAML, CHAPTER_A, ["RepeatConditions", "NumRepeats"], 3)
    assert changed_lines(SUB_YAML, new) == [("      NumRepeats: 1", "      NumRepeats: 3")]


def test_write_yaml_sub_keeps_quotes():
    new = write_yaml_sub(SUB_YAML, CHAPTER_A, ["RepeatConditions", "NoReminder"], "false")
    assert changed_lines(SUB_YAML, new) == [("      NoReminder: 'true'", "      NoReminder: 'false'")]
    new = write_yaml_sub(SUB_YAML, TASK_T, ["OnCompleteSignal", "Type"], "OnOff")
    assert changed_lines(SUB_YAML, new) == [("          Type: 'On'", "          Type: 'OnOff'")]


def test_write_yaml_sub_finds_the_right_chapter():
    new = write_yaml_sub(SUB_YAML, [("ChapterTitle", "pda_b")], ["RepeatConditions", "NumRepeats"], 8)
    assert changed_lines(SUB_YAML, new) == [("      NumRepeats: 7", "      NumRepeats: 8")]


def test_write_yaml_sub_changes_a_field_of_a_list_item():
    new = write_yaml_sub(SUB_YAML, CHAPTER_A, ["Rewards", 1, "Count"], 750)
    assert changed_lines(SUB_YAML, new) == [("        Count: 500", "        Count: 750")]

    ## The first field of an item shares the dash line.
    new = write_yaml_sub(SUB_YAML, CHAPTER_A, ["Rewards", 0, "Item"], "Token")
    assert changed_lines(SUB_YAML, new) == [("      - Item: ExplorerToken", "      - Item: Token")]


def test_write_yaml_sub_changes_a_list_in_a_list_item():
    new = write_yaml_sub(SUB_YAML, CHAPTER_A, ["Rewards", 1, "Faction", 0], "Zirax")
    assert changed_lines(SUB_YAML, new) == [("          - Talon", "          - Zirax")]


def test_write_yaml_sub_writes_a_folded_text_on_one_line():
    value = "SpawnDrone: 2; SpaceDroneLaser; NearPlayer; dummy; false;false;false"
    new = write_yaml_sub(SUB_YAML, TASK_T, ["OnActivatePlayfieldOps", 0], value)
    assert "          - 'SpawnDrone: 2; SpaceDroneLaser; NearPlayer; dummy; false;false;false'\n" in new
    assert len(new.splitlines()) == len(SUB_YAML.splitlines()) - 2
    assert "          - 'DevicePower: Relay; Door; true'\n" in new


def test_write_yaml_sub_leaves_blocks_and_unknown_places_alone():
    assert write_yaml_sub(SUB_YAML, CHAPTER_A, ["RepeatConditions"], 1) == SUB_YAML
    assert write_yaml_sub(SUB_YAML, CHAPTER_A, ["Rewards", 5, "Count"], 1) == SUB_YAML
    assert write_yaml_sub(SUB_YAML, CHAPTER_A, ["Nope", "NumRepeats"], 1) == SUB_YAML
    assert write_yaml_sub(SUB_YAML, [("ChapterTitle", "pda_zz")], ["RepeatConditions", "NumRepeats"], 1) == SUB_YAML


def test_write_yaml_sub_keeps_crlf():
    text = SUB_YAML.replace("\n", "\r\n")
    new = write_yaml_sub(text, CHAPTER_A, ["RepeatConditions", "NumRepeats"], 2)
    assert "      NumRepeats: 2\r\n" in new
    assert new.count("\r\n") == text.count("\r\n")


def test_yaml_scalar_quotes_only_when_needed():
    assert yaml_scalar(5) == "5"
    assert yaml_scalar(True) == "true"
    assert yaml_scalar("Talon") == "Talon"
    assert yaml_scalar("On") == "'On'"
    assert yaml_scalar("true") == "'true'"
    assert yaml_scalar("a: b") == "'a: b'"
    assert yaml_scalar("it's") == "it's"
    assert yaml_scalar("it's", "'x'") == "'it''s'"
    assert yaml_scalar("x", '"y"') == '"x"'
    assert yaml_scalar("") == "''"


def test_add_yaml_item_copies_the_quote_style_after_that_item():
    text = SUB_YAML
    path = [("ChapterTitle", "pda_a"), ("TaskTitle", "pda_t")]
    new = add_yaml_item(text, path, ["OnActivatePlayfieldOps", 1], "DevicePower: Relay; Door; false")
    assert new == text.replace("          - 'DevicePower: Relay; Door; true'\n",
                               "          - 'DevicePower: Relay; Door; true'\n          - 'DevicePower: Relay; Door; false'\n")


def test_add_and_remove_a_plain_item_round_trip():
    text = "Chapters:\n  - ChapterTitle: pda_a\n    Names:\n      - Alpha  # first\n\n      # note\n    Category: FAQ"
    path = [("ChapterTitle", "pda_a")]
    added = add_yaml_item(text, path, ["Names", 0], "Beta")
    assert added == text.replace("      - Alpha  # first\n", "      - Alpha  # first\n      - Beta\n")
    assert remove_yaml_item(added, path, ["Names", 1]) == text

    ## The last line of a file may have no newline; the new item still gets its own line.
    end = "Chapters:\n  - ChapterTitle: pda_a\n    Names:\n      - Alpha"
    assert add_yaml_item(end, path, ["Names", 0], "Beta") == end + "\n      - Beta"


def test_block_items_and_missing_items_are_left_alone():
    path = [("ChapterTitle", "pda_a")]
    assert add_yaml_item(SUB_YAML, path, ["Rewards", 0], "x") == SUB_YAML
    assert remove_yaml_item(SUB_YAML, path, ["Rewards", 0]) == SUB_YAML
    assert remove_yaml_item(SUB_YAML, path, ["Names", 5]) == SUB_YAML

# endregion


def test_write_yaml_sub_keeps_a_comment_after_the_value():
    text = "Chapters:\n  - ChapterTitle: pda_a\n    Names:\n      - Transponder   # also the Com-Link POI\n      - 'x' # quoted\n"
    new = write_yaml_sub(text, [("ChapterTitle", "pda_a")], ["Names", 0], "Beacon")
    assert "      - Beacon   # also the Com-Link POI\n" in new
    new = write_yaml_sub(text, [("ChapterTitle", "pda_a")], ["Names", 1], "y")
    assert "      - 'y' # quoted\n" in new
    assert write_yaml_sub(text, [("ChapterTitle", "pda_a")], ["Names", 0], "Transponder") == text
