## ==========================================
## TEST: tests/test_pda_form.py
## DESCRIPTION: Checks that NodeForm shows
## coloured text and a key box for pda_
## keys, plain text for other values, and
## skips nested lists and dicts.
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

from PyQt6.QtWidgets import (
    QApplication,
    QLabel,
    QSizePolicy,
)

from features.pda_editor.pda_form import NodeForm

# endregion


# region Helpers

@pytest.fixture
def qapp():
    return QApplication.instance() or QApplication([])


def cell(form, row, col):
    """The QLabel at that grid cell."""
    item = form.grid.itemAtPosition(row, col)
    assert item is not None
    widget = item.widget()
    assert isinstance(widget, QLabel)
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


def test_notify_style_stays_plain(qapp):
    form = NodeForm()
    form.show_node(
        {"StartMessage": "high;12|pda_a"},
        {"pda_a": "Hello"},
    )
    assert form.row == 1
    assert cell(form, 0, 0).text() == "StartMessage"
    assert cell(form, 0, 1).text() == "high;12|pda_a"
    assert form.grid.itemAtPosition(0, 2) is None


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
