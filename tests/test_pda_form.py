## ==========================================
## TEST: tests/test_pda_form.py
## DESCRIPTION: Checks that NodeForm shows coloured text and a key box for pda_ keys, plain text for other values, and skips nested lists and dicts. A
## notify string such as high;12|pda_x splits into Display, Duration, and Message.
## Display is a dropdown, and a number Duration is a spin box. A change is joined back into the notify string.
## Plain string fields can be typed in;
## the new text is written back into the node in memory and the form is marked dirty. Fields with a short fixed list use a dropdown instead of a type-in
## box. Integer fields use a spin box.
## No files are written.
## Clicking a key box sends the field name and the key out of the form.
## A key row has a preview and an edit box (TextRow). Finishing the box says text_edited with the key and the new text.
## Blocks such as RepeatConditions and OnCompleteSignal open up into indented rows; a change says sub_edited with the steps to the value.
## Rewards opens up into numbered rewards, each with a Type dropdown and Count spin box.
## Ops strings open up into named parts; a change joins the whole string back together.
## ChapterActivation opens up into its Checks; RewardedChapters items are key boxes with the English title as a tooltip.
## Guiding is a dropdown, StatChange splits into Stat, Sign, and Value, and a Name under WindowOpened suggests the known window names.
## A plain list has + and - buttons: + copies the last item and says list_edited add, - removes an item, but never the last one.
## Run from the app root:
##   QT_QPA_PLATFORM=offscreen
##   .venv/bin/python -m pytest
##   tests/test_pda_form.py -q
## No server files are touched.
## ==========================================

# region Imports

import os
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PyQt6.QtCore import QMimeData, Qt
from PyQt6.QtGui import QKeyEvent

from PyQt6.QtWidgets import QApplication, QComboBox, QLabel, QLineEdit, QPushButton, QSizePolicy, QSpinBox

from features.pda_editor.pda_choices import (ACTIVATABLE, CHECKS, GUIDING, NOTIFY_DURATION_RANGE, PLAYER_LEVEL_RANGE, REWARD_TYPES, SIGNAL_TYPES,
                                             STAT_SIGNS)
from features.pda_editor.pda_form import NodeForm, TextBox, TextRow
from features.shared.clickable_label import ClickableLabel

# endregion


# region Helpers

@pytest.fixture
def qapp():
    return QApplication.instance() or QApplication([])


def cell(form, row, col):
    """The widget at that grid cell, a QLabel or a QLineEdit."""
    item = form.grid.itemAtPosition(row, col)
    assert item is not None
    widget = item.widget()
    if isinstance(widget, TextRow):
        widget = widget.preview
    assert isinstance(widget, (QLabel, QLineEdit))
    return widget


def combo(form, row, col):
    """The dropdown at that grid cell."""
    item = form.grid.itemAtPosition(row, col)
    assert item is not None
    widget = item.widget()
    assert isinstance(widget, QComboBox)
    return widget


def spin(form, row, col):
    """The number box at that grid cell."""
    item = form.grid.itemAtPosition(row, col)
    assert item is not None
    widget = item.widget()
    assert isinstance(widget, QSpinBox)
    return widget

# endregion


# region Show

def test_pda_key_shows_rich_text_and_key_box(qapp):
    form = NodeForm()
    form.show_node({"ChapterTitle": "pda_a"}, {"pda_a": "[c][ff0000]Alpha[-][/c]"})
    assert form.row == 1
    name = cell(form, 0, 0)
    value = cell(form, 0, 1)
    key = cell(form, 0, 2)
    assert isinstance(name, QLabel)
    assert isinstance(value, QLabel)
    assert isinstance(key, QLabel)
    assert name.text() == "ChapterTitle"
    assert name.objectName() == "FieldName"
    assert "color:#ff0000" in value.text()
    assert "Alpha" in value.text()
    assert value.wordWrap() is True
    policy = value.sizePolicy()
    assert policy.horizontalPolicy() == QSizePolicy.Policy.Ignored
    assert key.text() == "pda_a"
    assert key.objectName() == "KeyBox"


def test_plain_values_have_no_key_box(qapp):
    form = NodeForm()
    form.show_node({"Category": "FAQ", "PlayerLevel": 3, "NoSkip": False}, {})
    assert form.row == 3
    assert cell(form, 0, 0).text() == "Category"
    assert combo(form, 0, 1).currentText() == "FAQ"
    assert form.grid.itemAtPosition(0, 2) is None
    assert cell(form, 1, 0).text() == "PlayerLevel"
    assert spin(form, 1, 1).value() == 3
    assert form.grid.itemAtPosition(1, 2) is None
    assert cell(form, 2, 0).text() == "NoSkip"
    assert combo(form, 2, 1).currentText() == "false"



def test_lists_and_dicts_are_skipped(qapp):
    form = NodeForm()
    form.show_node(
        {"ChapterTitle": "pda_a", "Tasks": [{"TaskTitle": "pda_t"}], "Unknown": [{"Item": "X"}], "Other": {"NumRepeats": 1}, "PlayerLevel": 3},
        {"pda_a": "Alpha"},
    )
    assert form.row == 2
    assert cell(form, 0, 0).text() == "ChapterTitle"
    assert "Alpha" in cell(form, 0, 1).text()
    assert cell(form, 1, 0).text() == "PlayerLevel"
    assert spin(form, 1, 1).value() == 3


def test_notify_style_splits_into_rows(qapp):
    form = NodeForm()
    form.show_node({"StartMessage": "high;12|pda_a"}, {"pda_a": "Hello"})
    assert form.row == 4
    assert cell(form, 0, 0).text() == "StartMessage"
    assert cell(form, 0, 1).text() == ""
    assert form.grid.itemAtPosition(0, 2) is None
    assert cell(form, 1, 0).text() == "    Display"
    got = combo(form, 1, 1).currentText()
    assert got == "Center Middle Prompt (high)"
    assert form.grid.itemAtPosition(1, 2) is None
    assert cell(form, 2, 0).text() == "    Duration"
    assert spin(form, 2, 1).value() == 12
    assert form.grid.itemAtPosition(2, 2) is None
    assert cell(form, 3, 0).text() == "    Message"
    assert cell(form, 3, 1).text() == "Hello"
    assert cell(form, 3, 2).text() == "pda_a"
    assert cell(form, 3, 2).objectName() == "KeyBox"


def test_unknown_key_shows_as_plain_text(qapp):
    form = NodeForm()
    form.show_node({"ChapterTitle": "pda_x"}, {})
    assert form.row == 1
    assert cell(form, 0, 1).text() == "pda_x"
    assert form.grid.itemAtPosition(0, 2) is None


def test_show_node_clears_old_rows(qapp):
    form = NodeForm()
    form.show_node({"Category": "FAQ"}, {})
    form.show_node({"ChapterTitle": "pda_a"}, {"pda_a": "Alpha"})
    assert form.row == 1
    assert cell(form, 0, 0).text() == "ChapterTitle"
    assert form.grid.itemAtPosition(1, 0) is None

# endregion


# region Notify

def test_notify_multiple_messages(qapp):
    form = NodeForm()
    form.show_node({"StartMessage": "mbox;20|pda_a|pda_b"}, {"pda_a": "Hello", "pda_b": "World"})
    assert form.row == 5
    got = combo(form, 1, 1).currentText()
    assert got == "Message Box (mbox)"
    assert spin(form, 2, 1).value() == 20
    assert cell(form, 3, 0).text() == "    Message"
    assert cell(form, 3, 1).text() == "Hello"
    assert cell(form, 3, 2).text() == "pda_a"
    assert cell(form, 4, 0).text() == "    Message"
    assert cell(form, 4, 1).text() == "World"
    assert cell(form, 4, 2).text() == "pda_b"


def test_notify_skips_empty_message(qapp):
    form = NodeForm()
    form.show_node({"StartMessage": "dlg;Class_System_Start|"}, {})
    assert form.row == 3
    got = combo(form, 1, 1).currentText()
    assert got == "Dialogue (dlg)"
    assert cell(form, 2, 0).text() == "    Duration"
    assert cell(form, 2, 1).text() == "Class_System_Start"
    assert form.grid.itemAtPosition(3, 0) is None


def test_notify_unknown_kind_shows_the_code(qapp):
    form = NodeForm()
    form.show_node({"StartMessage": "custom;5|pda_a"}, {"pda_a": "Hello"})
    assert combo(form, 1, 1).currentText() == "custom"
    assert spin(form, 2, 1).value() == 5
    assert cell(form, 3, 1).text() == "Hello"
    assert cell(form, 3, 2).text() == "pda_a"


def test_notify_unknown_message_key_has_key_box(qapp):
    form = NodeForm()
    form.show_node({"CompletedMessage": "norm;8|pda_x"}, {})
    got = combo(form, 1, 1).currentText()
    assert got == "Normal Prompt (norm)"
    assert cell(form, 3, 0).text() == "    Message"
    assert cell(form, 3, 1).text() == "pda_x"
    assert cell(form, 3, 2).text() == "pda_x"
    assert cell(form, 3, 2).objectName() == "KeyBox"


def test_three_part_dlg_stays_plain(qapp):
    form = NodeForm()
    raw = "dlg;Asc_VM_Intro;Asc_VM_Intro;0|"
    form.show_node({"CompletedMessage": raw}, {})
    assert form.row == 1
    assert cell(form, 0, 0).text() == "CompletedMessage"
    assert cell(form, 0, 1).text() == raw
    assert form.grid.itemAtPosition(0, 2) is None


def test_display_dropdown_lists_the_known_codes(qapp):
    form = NodeForm()
    form.show_node({"StartMessage": "custom;5|pda_a"}, {})
    box = combo(form, 1, 1)
    count = range(box.count())
    codes = [box.itemData(i) for i in count]
    assert codes == ["high", "mbox", "norm", "dlg", "custom"]
    assert box.currentData() == "custom"
    fixed = QSizePolicy.Policy.Fixed
    assert box.sizePolicy().horizontalPolicy() == fixed
    assert form.dirty is False


def test_picking_a_display_rewrites_the_notify_string(qapp):
    form = NodeForm()
    node = {"StartMessage": "high;12|pda_a"}
    form.show_node(node, {"pda_a": "Hello"})
    seen = []
    form.field_edited.connect(lambda n, f, t: seen.append((n, f, t)))
    box = combo(form, 1, 1)
    box.setCurrentIndex(box.findData("norm"))
    assert node["StartMessage"] == "norm;12|pda_a"
    assert form.dirty is True
    want = (node, "StartMessage", "norm;12|pda_a")
    assert seen == [want]


def test_editing_duration_rewrites_the_notify_string(qapp):
    form = NodeForm()
    node = {"CompletedMessage": "mbox;20|pda_a|pda_b"}
    form.show_node(node, {})
    seen = []
    form.field_edited.connect(lambda n, f, t: seen.append((n, f, t)))
    box = spin(form, 2, 1)
    low, high = NOTIFY_DURATION_RANGE
    assert box.minimum() == low
    assert box.maximum() == high

    ## setValue alone does not write. Enter, or leaving the box, does.
    box.setValue(45)
    assert node["CompletedMessage"] == "mbox;20|pda_a|pda_b"
    box.editingFinished.emit()
    assert node["CompletedMessage"] == "mbox;45|pda_a|pda_b"
    want = (node, "CompletedMessage", "mbox;45|pda_a|pda_b")
    assert seen == [want]


def test_same_notify_values_do_not_mark_dirty(qapp):
    form = NodeForm()
    node = {"StartMessage": "high;12|pda_a"}
    form.show_node(node, {})
    spin(form, 2, 1).editingFinished.emit()
    box = combo(form, 1, 1)
    box.setCurrentIndex(box.findData("high"))
    assert form.dirty is False
    assert node["StartMessage"] == "high;12|pda_a"

# endregion


# region Edit

def test_plain_string_field_is_an_edit_box(qapp):
    form = NodeForm()
    form.show_node({"Group": "Main"}, {})
    box = cell(form, 0, 1)
    assert isinstance(box, QLineEdit)
    assert box.text() == "Main"
    assert box.objectName() == "FieldValue"
    assert form.dirty is False


def test_numbers_and_keys_stay_labels(qapp):
    form = NodeForm()
    form.show_node({"ChapterTitle": "pda_a", "Category": "FAQ", "PlayerLevel": 3, "NoSkip": False}, {"pda_a": "Alpha"})
    assert isinstance(cell(form, 0, 1), QLabel)
    assert isinstance(combo(form, 1, 1), QComboBox)
    assert isinstance(spin(form, 2, 1), QSpinBox)
    assert isinstance(combo(form, 3, 1), QComboBox)
    assert spin(form, 2, 1).value() == 3
    assert combo(form, 3, 1).currentText() == "false"


def test_editing_a_string_updates_the_node(qapp):
    form = NodeForm()
    node = {"Group": "Main"}
    form.show_node(node, {})
    box = cell(form, 0, 1)
    assert isinstance(box, QLineEdit)
    box.setText("Side")
    box.editingFinished.emit()
    assert node["Group"] == "Side"
    assert form.dirty is True


def test_same_text_does_not_mark_dirty(qapp):
    form = NodeForm()
    node = {"Group": "Main"}
    form.show_node(node, {})
    box = cell(form, 0, 1)
    assert isinstance(box, QLineEdit)
    box.editingFinished.emit()
    assert node["Group"] == "Main"
    assert form.dirty is False


def test_show_node_clears_dirty(qapp):
    form = NodeForm()
    node = {"Group": "Main"}
    form.show_node(node, {})
    box = cell(form, 0, 1)
    assert isinstance(box, QLineEdit)
    box.setText("Side")
    box.editingFinished.emit()
    assert form.dirty is True
    form.show_node({"Group": "Main"}, {})
    assert form.dirty is False


def test_notify_rows_use_a_dropdown_and_a_spin_box(qapp):
    form = NodeForm()
    form.show_node({"StartMessage": "high;12|pda_a"}, {"pda_a": "Hello"})
    assert isinstance(cell(form, 0, 1), QLabel)
    assert isinstance(combo(form, 1, 1), QComboBox)
    assert isinstance(spin(form, 2, 1), QSpinBox)
    assert isinstance(cell(form, 3, 1), QLabel)
    assert form.dirty is False


def test_editing_emits_field_edited(qapp):
    form = NodeForm()
    node = {"Group": "Main"}
    form.show_node(node, {})
    seen = []
    form.field_edited.connect(lambda n, f, t: seen.append((n, f, t)))
    box = cell(form, 0, 1)
    assert isinstance(box, QLineEdit)
    box.setText("Side")
    box.editingFinished.emit()
    assert seen == [(node, "Group", "Side")]
    assert node["Group"] == "Side"
    assert form.dirty is True


def test_key_box_is_clickable(qapp):
    form = NodeForm()
    form.show_node({"ChapterTitle": "pda_a"}, {"pda_a": "Alpha"})
    box = cell(form, 0, 2)
    assert isinstance(box, ClickableLabel)
    assert box.objectName() == "KeyBox"
    assert box.text() == "pda_a"
    shape = box.cursor().shape()
    assert shape == Qt.CursorShape.PointingHandCursor


def test_clicking_a_key_box_emits_key_clicked(qapp):
    form = NodeForm()
    form.show_node({"ChapterTitle": "pda_a"}, {"pda_a": "Alpha"})
    seen = []
    form.key_clicked.connect(lambda field, key: seen.append((field, key)))
    box = cell(form, 0, 2)
    assert isinstance(box, ClickableLabel)
    box.clicked.emit()
    assert seen == [("ChapterTitle", "pda_a")]

# endregion



# region Choices

def test_choice_field_is_a_dropdown(qapp):
    form = NodeForm()
    form.show_node({"Activatable": "Always"}, {})
    box = combo(form, 0, 1)
    assert box.isEditable() is False
    assert box.objectName() == "FieldValue"
    assert box.currentText() == "Always"
    items = [box.itemText(i) for i in range(box.count())]
    assert items == list(ACTIVATABLE)
    assert form.dirty is False
    assert form.grid.itemAtPosition(0, 2) is None


def test_unknown_choice_is_kept(qapp):
    form = NodeForm()
    form.show_node({"Visibility": "MultiplayerOnly"}, {})
    box = combo(form, 0, 1)
    assert box.currentText() == "MultiplayerOnly"
    items = [box.itemText(i) for i in range(box.count())]
    assert "Always" in items
    assert items[-1] == "MultiplayerOnly"


def test_bool_field_is_a_true_false_dropdown(qapp):
    form = NodeForm()
    form.show_node({"NoSkip": False}, {})
    box = combo(form, 0, 1)
    assert box.currentText() == "false"
    items = [box.itemText(i) for i in range(box.count())]
    assert items == ["true", "false"]


def test_picking_a_choice_updates_the_node(qapp):
    form = NodeForm()
    node = {"Activatable": "Always"}
    form.show_node(node, {})
    seen = []
    form.field_edited.connect(lambda n, f, t: seen.append((n, f, t)))
    box = combo(form, 0, 1)
    box.setCurrentText("Never")
    assert node["Activatable"] == "Never"
    assert form.dirty is True
    assert seen == [(node, "Activatable", "Never")]


def test_same_choice_does_not_mark_dirty(qapp):
    form = NodeForm()
    node = {"NoSkip": False}
    form.show_node(node, {})
    box = combo(form, 0, 1)
    box.setCurrentText("false")
    assert form.dirty is False
    assert node["NoSkip"] is False


def test_free_text_fields_stay_edit_boxes(qapp):
    form = NodeForm()
    form.show_node({"Group": "Main", "Comment": "note"}, {})
    assert isinstance(cell(form, 0, 1), QLineEdit)
    assert cell(form, 0, 1).text() == "Main"
    assert isinstance(cell(form, 1, 1), QLineEdit)
    assert cell(form, 1, 1).text() == "note"


def test_check_is_a_dropdown_of_the_50_checks(qapp):
    form = NodeForm()
    node = {"ActionTitle": "pda_a", "Check": "NearPoi"}
    form.show_node(node, {"pda_a": "Alpha"})
    box = combo(form, 1, 1)
    items = [box.itemText(i) for i in range(box.count())]
    assert items == list(CHECKS)
    assert box.currentText() == "NearPoi"
    assert box.maxVisibleItems() == 15
    box.setCurrentText("WaitAction")
    assert node["Check"] == "WaitAction"
    assert form.dirty is True

# endregion


# region Spin boxes

def test_number_field_is_a_spin_box(qapp):
    form = NodeForm()
    form.show_node({"PlayerLevel": 3}, {})
    box = spin(form, 0, 1)
    assert box.objectName() == "FieldValue"
    assert box.value() == 3
    assert box.minimum() == PLAYER_LEVEL_RANGE[0]
    assert box.maximum() == PLAYER_LEVEL_RANGE[1]
    assert form.dirty is False
    assert form.grid.itemAtPosition(0, 2) is None


def test_non_int_number_field_stays_an_edit_box(qapp):
    form = NodeForm()
    form.show_node({"PlayerCredits": "3000000"}, {})
    box = cell(form, 0, 1)
    assert isinstance(box, QLineEdit)
    assert box.text() == "3000000"
    assert form.dirty is False


def test_out_of_range_int_is_kept(qapp):
    form = NodeForm()
    form.show_node({"PlayerLevel": 150}, {})
    box = spin(form, 0, 1)
    assert box.value() == 150
    assert box.minimum() == PLAYER_LEVEL_RANGE[0]
    assert box.maximum() == 150


def test_editing_a_spin_box_updates_the_node(qapp):
    form = NodeForm()
    node = {"PlayerLevel": 3}
    form.show_node(node, {})
    seen = []
    form.field_edited.connect(lambda n, f, t: seen.append((n, f, t)))
    box = spin(form, 0, 1)
    box.setValue(5)
    assert form.dirty is False
    assert node["PlayerLevel"] == 3
    assert seen == []
    box.editingFinished.emit()
    assert node["PlayerLevel"] == 5
    assert form.dirty is True
    assert seen == [(node, "PlayerLevel", "5")]


def test_same_spin_value_does_not_mark_dirty(qapp):
    form = NodeForm()
    node = {"PlayerLevel": 3}
    form.show_node(node, {})
    box = spin(form, 0, 1)
    box.editingFinished.emit()
    assert form.dirty is False
    assert node["PlayerLevel"] == 3


def test_dropdown_and_spin_box_do_not_stretch(qapp):
    form = NodeForm()
    form.show_node({"Activatable": "Always", "PlayerLevel": 3}, {})
    fixed = QSizePolicy.Policy.Fixed
    box = combo(form, 0, 1)
    assert box.sizePolicy().horizontalPolicy() == fixed
    num = spin(form, 1, 1)
    assert num.sizePolicy().horizontalPolicy() == fixed

# endregion


# region Text rows

TEXT_NODE = {"ChapterTitle": "pda_a"}
TEXT_NAMES = {"pda_a": "Alpha"}


def text_row(form, row):
    """The TextRow in the middle column of that row."""
    item = form.grid.itemAtPosition(row, 1)
    assert item is not None
    widget = item.widget()
    assert isinstance(widget, TextRow)
    return widget


def test_text_box_says_text_edited_once_per_change(qapp):
    box = TextBox("Hello")
    got = []
    box.text_edited.connect(got.append)
    box.setPlainText("Hello 2")

    ## Typing alone says nothing. Finishing does.
    assert got == []
    box.finish()
    assert got == ["Hello 2"]
    box.finish()
    assert got == ["Hello 2"]


def test_text_box_enter_finishes_without_a_line_break(qapp):
    box = TextBox("Hello")
    got = []
    box.text_edited.connect(got.append)
    box.setPlainText("Hello!")
    press = QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier)
    box.keyPressEvent(press)
    assert box.toPlainText() == "Hello!"
    assert got == ["Hello!"]


def test_text_box_paste_turns_line_breaks_into_spaces(qapp):
    box = TextBox("")
    mime = QMimeData()
    mime.setText("one\r\ntwo\nthree")
    box.insertFromMimeData(mime)
    assert box.toPlainText() == "one two three"


def test_key_row_has_a_preview_and_a_box(qapp):
    form = NodeForm()
    form.show_node(TEXT_NODE, TEXT_NAMES)
    row = text_row(form, 0)
    assert row.box.toPlainText() == "Alpha"
    assert "Alpha" in row.preview.text()
    assert cell(form, 0, 2).text() == "pda_a"


def test_typing_updates_the_coloured_preview(qapp):
    form = NodeForm()
    form.show_node(TEXT_NODE, TEXT_NAMES)
    row = text_row(form, 0)
    row.box.setPlainText("[ff0000]Red[-]")
    assert "color:#ff0000" in row.preview.text()
    assert "Red" in row.preview.text()
    assert "Alpha" not in row.preview.text()


def test_finishing_a_box_says_text_edited_with_the_key(qapp):
    form = NodeForm()
    got = []
    form.text_edited.connect(lambda k, t: got.append((k, t)))
    form.show_node(TEXT_NODE, TEXT_NAMES)
    row = text_row(form, 0)
    row.box.setPlainText("Beta")
    row.box.finish()
    assert got == [("pda_a", "Beta")]
    assert form.dirty is True


def test_each_notify_message_part_is_editable(qapp):
    form = NodeForm()
    got = []
    form.text_edited.connect(lambda k, t: got.append((k, t)))
    node = {"Notify": "high;5|pda_a|pda_b"}
    form.show_node(node, {"pda_a": "Alpha", "pda_b": "Beta"})
    first = text_row(form, 3)
    second = text_row(form, 4)
    assert first.box.toPlainText() == "Alpha"
    assert second.box.toPlainText() == "Beta"
    second.box.setPlainText("Beta 2")
    second.box.finish()
    assert got == [("pda_b", "Beta 2")]

    ## The notify string itself is not touched.
    assert node["Notify"] == "high;5|pda_a|pda_b"

# endregion


# region Blocks

def sub_edits(form):
    """Collect every sub_edited as (steps, value)."""
    got = []
    form.sub_edited.connect(lambda node, steps, value: got.append((steps, value)))
    return got


def test_repeat_conditions_open_into_rows(qapp):
    form = NodeForm()
    got = sub_edits(form)
    node = {"ChapterTitle": "pda_a", "RepeatConditions": {"NumRepeats": 1, "Delay": 720, "NoReminder": "true"}}
    form.show_node(node, {"pda_a": "Alpha"})
    assert form.row == 5
    assert cell(form, 1, 0).text() == "RepeatConditions"

    ## The rows inside the block are indented under it.
    assert cell(form, 2, 0).text() == "    NumRepeats"
    assert spin(form, 2, 1).value() == 1
    assert spin(form, 3, 1).value() == 720
    assert combo(form, 4, 1).currentText() == "true"
    box = spin(form, 2, 1)
    box.setValue(3)
    box.editingFinished.emit()
    assert node["RepeatConditions"]["NumRepeats"] == 3
    assert got == [(["RepeatConditions", "NumRepeats"], 3)]
    assert form.dirty is True


def test_signal_type_is_a_dropdown_and_name_a_type_in_box(qapp):
    form = NodeForm()
    got = sub_edits(form)
    node = {"TaskTitle": "pda_t", "OnCompleteSignal": {"Type": "On", "Name": "SelfDestruct"}}
    form.show_node(node, {})
    box = combo(form, 2, 1)
    assert [box.itemText(i) for i in range(box.count())] == list(SIGNAL_TYPES)
    box.setCurrentText("OnOff")
    edit = cell(form, 3, 1)
    assert isinstance(edit, QLineEdit)
    edit.setText("Door")
    edit.editingFinished.emit()
    assert node["OnCompleteSignal"] == {"Type": "OnOff", "Name": "Door"}
    assert got == [(["OnCompleteSignal", "Type"], "OnOff"), (["OnCompleteSignal", "Name"], "Door")]


def test_a_real_yes_no_in_a_block_stays_a_real_one(qapp):
    form = NodeForm()
    got = sub_edits(form)
    node = {"RepeatConditions": {"NoReminder": True}}
    form.show_node(node, {})
    combo(form, 1, 1).setCurrentText("false")
    assert node["RepeatConditions"]["NoReminder"] is False
    assert got == [(["RepeatConditions", "NoReminder"], False)]


def test_an_unchanged_block_value_says_nothing(qapp):
    form = NodeForm()
    got = sub_edits(form)
    node = {"RepeatConditions": {"NumRepeats": 1}}
    form.show_node(node, {})
    spin(form, 1, 1).editingFinished.emit()
    assert got == []
    assert form.dirty is False


def test_rewards_open_into_numbered_rewards(qapp):
    form = NodeForm()
    got = sub_edits(form)
    node = {"Rewards": [{"Type": "Reputation", "Count": 10, "Faction": ["Zirax"]}, {"Item": "ExplorerToken", "Count": 1, "Meta": 5}]}
    form.show_node(node, {})
    assert cell(form, 0, 0).text() == "Rewards"
    assert cell(form, 1, 0).text() == "    #1"
    box = combo(form, 2, 1)
    assert [box.itemText(i) for i in range(box.count())] == list(REWARD_TYPES)
    assert box.currentText() == "Reputation"
    assert spin(form, 3, 1).value() == 10
    assert cell(form, 4, 0).text() == "        Faction"
    assert cell(form, 5, 1).text() == "Zirax"
    assert cell(form, 6, 0).text() == "    #2"
    assert cell(form, 7, 1).text() == "ExplorerToken"
    assert spin(form, 9, 1).value() == 5
    box.setCurrentText("ReputationTarget")
    count = spin(form, 8, 1)
    count.setValue(3)
    count.editingFinished.emit()
    assert got == [(["Rewards", 0, "Type"], "ReputationTarget"), (["Rewards", 1, "Count"], 3)]
    assert node["Rewards"][1]["Count"] == 3


def test_an_ops_string_opens_into_its_parts(qapp):
    form = NodeForm()
    got = sub_edits(form)
    node = {"OnCompletePlayfieldOps": ["DevicePower: Relay 451; PirateWave1; true"], "OnCompletePlayerOps": ["InventoryOp: Salmon#3#0#9|fish#1#0#9"]}
    form.show_node(node, {})
    assert cell(form, 1, 1).text() == "DevicePower"
    assert cell(form, 2, 0).text() == "        StructureName"
    assert cell(form, 3, 1).text() == "PirateWave1"
    combo(form, 4, 1).setCurrentText("false")
    assert cell(form, 12, 0).text() == "        #2 Count"
    edit = cell(form, 12, 1)
    assert isinstance(edit, QLineEdit)
    edit.setText("4")
    edit.editingFinished.emit()
    assert node["OnCompletePlayfieldOps"] == ["DevicePower: Relay 451; PirateWave1; false"]
    assert got == [(["OnCompletePlayfieldOps", 0], "DevicePower: Relay 451; PirateWave1; false"),
                   (["OnCompletePlayerOps", 0], "InventoryOp: Salmon#3#0#9|fish#4#0#9")]


def test_chapter_activation_opens_into_its_checks(qapp):
    form = NodeForm()
    got = sub_edits(form)
    node = {"ChapterActivation": [{"Check": "StarClassEntered", "Names": ["ZiraxHomeSystem"], "NoSkip": "true", "NotifyMessage": "high;5|pda_m",
                                   "Amount": 3}]}
    form.show_node(node, {"pda_m": "Msg"})
    assert combo(form, 2, 1).currentText() == "StarClassEntered"
    assert cell(form, 3, 0).text() == "        Names"
    assert cell(form, 4, 1).text() == "ZiraxHomeSystem"
    assert cell(form, 6, 0).text() == "        NotifyMessage"
    assert spin(form, 8, 1).value() == 5
    assert spin(form, 10, 1).value() == 3
    combo(form, 5, 1).setCurrentText("false")
    edit = cell(form, 4, 1)
    assert isinstance(edit, QLineEdit)
    edit.setText("Sol")
    edit.editingFinished.emit()

    ## NoSkip was the string 'true', so it stays a string.
    assert node["ChapterActivation"][0]["NoSkip"] == "false"
    assert got == [(["ChapterActivation", 0, "NoSkip"], "false"), (["ChapterActivation", 0, "Names", 0], "Sol")]


def test_rewarded_chapters_are_key_boxes_with_the_title_as_tooltip(qapp):
    form = NodeForm()
    got = sub_edits(form)
    node = {"RewardedChapters": ["pda_b"], "PlayfieldTypes": ["Planet"]}
    form.show_node(node, {"pda_b": "Bee", "pda_c": "Sea"})
    edit = cell(form, 1, 1)
    assert isinstance(edit, QLineEdit)
    assert edit.text() == "pda_b"
    assert edit.toolTip() == "Bee"
    edit.setText("pda_c")
    edit.editingFinished.emit()
    assert edit.toolTip() == "Sea"
    assert cell(form, 3, 1).text() == "Planet"
    assert got == [(["RewardedChapters", 0], "pda_c")]


def test_guiding_and_need_all_are_dropdowns(qapp):
    form = NodeForm()
    form.show_node({"Guiding": "WaypointDiscard", "NeedAllNames": "true", "NeedAllTypes": False}, {})
    box = combo(form, 0, 1)
    assert [box.itemText(i) for i in range(box.count())] == list(GUIDING)
    assert box.currentText() == "WaypointDiscard"
    assert combo(form, 1, 1).currentText() == "true"
    assert combo(form, 2, 1).currentText() == "false"


def test_stat_change_splits_into_stat_sign_and_value(qapp):
    form = NodeForm()
    got = sub_edits(form)
    node = {"StatChange": "Food < 100", "ChapterActivation": [{"Check": "PlayerStatChanged", "StatChange": "Health>=5"}]}
    form.show_node(node, {})
    assert cell(form, 1, 0).text() == "    Stat"
    assert combo(form, 1, 1).currentText() == "Food"
    sign = combo(form, 2, 1)
    assert [sign.itemText(i) for i in range(sign.count())] == list(STAT_SIGNS)
    sign.setCurrentText("<=")
    edit = cell(form, 10, 1)
    assert isinstance(edit, QLineEdit)
    assert edit.text() == "5"
    edit.setText("10")
    edit.editingFinished.emit()
    assert node["StatChange"] == "Food <= 100"
    assert got == [(["StatChange"], "Food <= 100"), (["ChapterActivation", 0, "StatChange"], "Health >= 10")]


def test_names_under_window_opened_suggest_window_names(qapp):
    form = NodeForm()
    form.show_node({"Check": "WindowOpened", "Names": ["Map"], "ChapterActivation": [{"Check": "NearPoi", "Names": ["Base"]}]}, {})
    edit = cell(form, 2, 1)
    assert isinstance(edit, QLineEdit)
    completer = edit.completer()
    assert completer is not None
    model = completer.model()
    assert model is not None
    assert "GalaxyMap" in [model.index(row, 0).data() for row in range(model.rowCount())]

    ## NearPoi has no built-in list, so its Name has no suggestions.
    other = cell(form, 7, 1)
    assert isinstance(other, QLineEdit)
    assert other.text() == "Base"
    assert other.completer() is None


def button(form, row, col):
    """The + or - button at that grid cell."""
    item = form.grid.itemAtPosition(row, col)
    assert item is not None
    widget = item.widget()
    assert isinstance(widget, QPushButton)
    return widget


def test_plus_copies_the_last_item_and_minus_removes_one(qapp):
    form = NodeForm()
    got = []
    form.list_edited.connect(lambda node, steps, action, value: got.append((steps, action, value)))
    node = {"Names": ["Alpha", "Beta"]}
    form.show_node(node, {})
    assert button(form, 0, 1).text() == "+"
    button(form, 0, 1).click()
    assert node["Names"] == ["Alpha", "Beta", "Beta"]
    assert form.row == 4
    assert form.dirty is True
    button(form, 1, 3).click()
    assert node["Names"] == ["Beta", "Beta"]
    assert got == [(["Names", 1], "add", "Beta"), (["Names", 0], "remove", "Alpha")]


def test_the_last_item_cannot_be_removed(qapp):
    form = NodeForm()
    got = []
    form.list_edited.connect(lambda node, steps, action, value: got.append(action))
    node = {"RewardedChapters": ["pda_b"], "Rewards": [{"Type": "XP", "Count": 5}]}
    form.show_node(node, {})
    minus = button(form, 1, 3)
    assert minus.isEnabled() is False
    minus.click()
    assert node["RewardedChapters"] == ["pda_b"]
    assert got == []

    ## Rewards items are blocks, not plain values, so Rewards has no + button.
    assert form.grid.itemAtPosition(2, 3) is None
    assert isinstance(cell(form, 2, 1), QLabel)


def test_an_ops_string_without_a_kind_is_a_type_in_box(qapp):
    form = NodeForm()
    form.show_node({"OnCompleteUIOps": ["just words"]}, {})
    assert cell(form, 1, 1).text() == "just words"

# endregion
