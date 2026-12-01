## ==========================================
## TEST: tests/test_pda_form.py
## DESCRIPTION: Checks that NodeForm shows
## coloured text and a key box for pda_
## keys, plain text for other values, and
## skips nested lists and dicts. A notify
## string such as high;12|pda_x splits
## into Display, Duration, and Message.
## Plain string fields can be typed in;
## the new text is written back into the
## node in memory and the form is marked
## dirty. No files are written.
## Clicking a key box sends the field
## name and the key out of the form.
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

from PyQt6.QtCore import Qt

from PyQt6.QtWidgets import (
    QApplication,
    QLabel,
    QLineEdit,
    QSizePolicy,
)

from features.pda_editor.pda_form import NodeForm
from features.shared.clickable_label import ClickableLabel

# endregion


# region Helpers

@pytest.fixture
def qapp():
    return QApplication.instance() or QApplication([])


def cell(form, row, col):
    """The widget at that grid cell, a
    QLabel or a QLineEdit."""
    item = form.grid.itemAtPosition(row, col)
    assert item is not None
    widget = item.widget()
    assert isinstance(widget, (QLabel, QLineEdit))
    return widget

# endregion


# region Show

def test_pda_key_shows_rich_text_and_key_box(qapp):
    form = NodeForm()
    form.show_node(
        {"ChapterTitle": "pda_a"},
        {"pda_a": "[c][ff0000]Alpha[-][/c]"},
    )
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
    form.show_node(
        {"Category": "FAQ", "PlayerLevel": 3, "NoSkip": False},
        {},
    )
    assert form.row == 3
    assert cell(form, 0, 0).text() == "Category"
    assert cell(form, 0, 1).text() == "FAQ"
    assert form.grid.itemAtPosition(0, 2) is None
    assert cell(form, 1, 0).text() == "PlayerLevel"
    assert cell(form, 1, 1).text() == "3"
    assert form.grid.itemAtPosition(1, 2) is None
    assert cell(form, 2, 0).text() == "NoSkip"
    assert cell(form, 2, 1).text() == "False"


def test_lists_and_dicts_are_skipped(qapp):
    form = NodeForm()
    form.show_node(
        {
            "ChapterTitle": "pda_a",
            "Tasks": [{"TaskTitle": "pda_t"}],
            "Rewards": [{"Item": "X"}],
            "RepeatConditions": {"NumRepeats": 1},
            "PlayerLevel": 3,
        },
        {"pda_a": "Alpha"},
    )
    assert form.row == 2
    assert cell(form, 0, 0).text() == "ChapterTitle"
    assert "Alpha" in cell(form, 0, 1).text()
    assert cell(form, 1, 0).text() == "PlayerLevel"
    assert cell(form, 1, 1).text() == "3"


def test_notify_style_splits_into_rows(qapp):
    form = NodeForm()
    form.show_node(
        {"StartMessage": "high;12|pda_a"},
        {"pda_a": "Hello"},
    )
    assert form.row == 4
    assert cell(form, 0, 0).text() == "StartMessage"
    assert cell(form, 0, 1).text() == ""
    assert form.grid.itemAtPosition(0, 2) is None
    assert cell(form, 1, 0).text() == "    Display"
    assert cell(form, 1, 1).text() == "Center Middle Prompt (high)"
    assert form.grid.itemAtPosition(1, 2) is None
    assert cell(form, 2, 0).text() == "    Duration"
    assert cell(form, 2, 1).text() == "12"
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
    form.show_node(
        {"StartMessage": "mbox;20|pda_a|pda_b"},
        {"pda_a": "Hello", "pda_b": "World"},
    )
    assert form.row == 5
    assert cell(form, 1, 1).text() == "Message Box (mbox)"
    assert cell(form, 2, 1).text() == "20"
    assert cell(form, 3, 0).text() == "    Message"
    assert cell(form, 3, 1).text() == "Hello"
    assert cell(form, 3, 2).text() == "pda_a"
    assert cell(form, 4, 0).text() == "    Message"
    assert cell(form, 4, 1).text() == "World"
    assert cell(form, 4, 2).text() == "pda_b"


def test_notify_skips_empty_message(qapp):
    form = NodeForm()
    form.show_node(
        {"StartMessage": "dlg;Class_System_Start|"},
        {},
    )
    assert form.row == 3
    assert cell(form, 1, 1).text() == "Dialogue (dlg)"
    assert cell(form, 2, 0).text() == "    Duration"
    assert cell(form, 2, 1).text() == "Class_System_Start"
    assert form.grid.itemAtPosition(3, 0) is None


def test_notify_unknown_kind_shows_the_code(qapp):
    form = NodeForm()
    form.show_node(
        {"StartMessage": "custom;5|pda_a"},
        {"pda_a": "Hello"},
    )
    assert cell(form, 1, 1).text() == "custom"
    assert cell(form, 2, 1).text() == "5"
    assert cell(form, 3, 1).text() == "Hello"
    assert cell(form, 3, 2).text() == "pda_a"


def test_notify_unknown_message_key_has_key_box(qapp):
    form = NodeForm()
    form.show_node(
        {"CompletedMessage": "norm;8|pda_x"},
        {},
    )
    assert cell(form, 1, 1).text() == "Normal Prompt (norm)"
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

# endregion


# region Edit

def test_plain_string_field_is_an_edit_box(qapp):
    form = NodeForm()
    form.show_node({"Category": "FAQ"}, {})
    box = cell(form, 0, 1)
    assert isinstance(box, QLineEdit)
    assert box.text() == "FAQ"
    assert box.objectName() == "FieldValue"
    assert form.dirty is False


def test_numbers_and_keys_stay_labels(qapp):
    form = NodeForm()
    form.show_node(
        {
            "ChapterTitle": "pda_a",
            "Category": "FAQ",
            "PlayerLevel": 3,
            "NoSkip": False,
        },
        {"pda_a": "Alpha"},
    )
    assert isinstance(cell(form, 0, 1), QLabel)
    assert isinstance(cell(form, 1, 1), QLineEdit)
    assert isinstance(cell(form, 2, 1), QLabel)
    assert isinstance(cell(form, 3, 1), QLabel)
    assert cell(form, 2, 1).text() == "3"
    assert cell(form, 3, 1).text() == "False"


def test_editing_a_string_updates_the_node(qapp):
    form = NodeForm()
    node = {"Category": "FAQ"}
    form.show_node(node, {})
    box = cell(form, 0, 1)
    assert isinstance(box, QLineEdit)
    box.setText("Tutorial")
    box.editingFinished.emit()
    assert node["Category"] == "Tutorial"
    assert form.dirty is True


def test_same_text_does_not_mark_dirty(qapp):
    form = NodeForm()
    node = {"Category": "FAQ"}
    form.show_node(node, {})
    box = cell(form, 0, 1)
    assert isinstance(box, QLineEdit)
    box.editingFinished.emit()
    assert node["Category"] == "FAQ"
    assert form.dirty is False


def test_show_node_clears_dirty(qapp):
    form = NodeForm()
    node = {"Category": "FAQ"}
    form.show_node(node, {})
    box = cell(form, 0, 1)
    assert isinstance(box, QLineEdit)
    box.setText("Tutorial")
    box.editingFinished.emit()
    assert form.dirty is True
    form.show_node({"Category": "FAQ"}, {})
    assert form.dirty is False


def test_notify_rows_stay_labels(qapp):
    form = NodeForm()
    form.show_node(
        {"StartMessage": "high;12|pda_a"},
        {"pda_a": "Hello"},
    )
    assert isinstance(cell(form, 0, 1), QLabel)
    assert isinstance(cell(form, 1, 1), QLabel)
    assert isinstance(cell(form, 2, 1), QLabel)
    assert isinstance(cell(form, 3, 1), QLabel)
    assert form.dirty is False


def test_editing_emits_field_edited(qapp):
    form = NodeForm()
    node = {"Category": "FAQ"}
    form.show_node(node, {})
    seen = []
    form.field_edited.connect(lambda n, f, t: seen.append((n, f, t)))
    box = cell(form, 0, 1)
    assert isinstance(box, QLineEdit)
    box.setText("Tutorial")
    box.editingFinished.emit()
    assert seen == [(node, "Category", "Tutorial")]
    assert node["Category"] == "Tutorial"
    assert form.dirty is True


def test_key_box_is_clickable(qapp):
    form = NodeForm()
    form.show_node(
        {"ChapterTitle": "pda_a"},
        {"pda_a": "Alpha"},
    )
    box = cell(form, 0, 2)
    assert isinstance(box, ClickableLabel)
    assert box.objectName() == "KeyBox"
    assert box.text() == "pda_a"
    shape = box.cursor().shape()
    assert shape == Qt.CursorShape.PointingHandCursor


def test_clicking_a_key_box_emits_key_clicked(qapp):
    form = NodeForm()
    form.show_node(
        {"ChapterTitle": "pda_a"},
        {"pda_a": "Alpha"},
    )
    seen = []
    form.key_clicked.connect(lambda field, key: seen.append((field, key)))
    box = cell(form, 0, 2)
    assert isinstance(box, ClickableLabel)
    box.clicked.emit()
    assert seen == [("ChapterTitle", "pda_a")]

# endregion
