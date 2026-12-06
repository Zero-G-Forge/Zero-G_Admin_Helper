## ==========================================
## TEST: tests/test_find_bar.py
## DESCRIPTION: Checks that the Find bar selects the next and previous matches in a text editor, wraps around, shows a count, and hides on Esc.
## No files are written.
## Run from the app root:
##   QT_QPA_PLATFORM=offscreen
##   .venv/bin/python -m pytest
##   tests/test_find_bar.py -q
## ==========================================

# region Imports

import os
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PyQt6.QtWidgets import QApplication, QPlainTextEdit

from features.pda_editor.find_bar import FindBar

# endregion


# region Helpers

@pytest.fixture
def qapp():
    return QApplication.instance() or QApplication([])


def bar(qapp, text="Alpha\nBeta\nAlpha\n"):
    """A Find bar on a small editor, already shown."""
    editor = QPlainTextEdit()
    editor.setPlainText(text)
    find = FindBar(editor)
    find.open()
    return find, editor

# endregion


# region Find

def test_typing_a_word_selects_the_first_match(qapp):
    find, editor = bar(qapp)
    find.box.setText("Alpha")
    cursor = editor.textCursor()
    assert cursor.selectedText() == "Alpha"
    assert cursor.selectionStart() == 0
    assert find.lbl_count.text() == "1 of 2"


def test_next_and_previous_wrap_around(qapp):
    find, editor = bar(qapp)
    find.box.setText("Alpha")
    find.find_next()
    assert editor.textCursor().selectionStart() == len("Alpha\nBeta\n")
    assert find.lbl_count.text() == "2 of 2"
    find.find_next()
    assert editor.textCursor().selectionStart() == 0
    assert find.lbl_count.text() == "1 of 2"
    find.find_prev()
    assert editor.textCursor().selectionStart() == len("Alpha\nBeta\n")
    assert find.lbl_count.text() == "2 of 2"


def test_no_matches_says_so(qapp):
    find, editor = bar(qapp)
    find.box.setText("Missing")
    assert editor.textCursor().selectedText() == ""
    assert find.lbl_count.text() == "No matches"


def test_esc_hides_the_bar(qapp):
    find, editor = bar(qapp)
    find.box.setText("Alpha")
    find.close_bar()
    assert find.isVisible() is False

    ## Esc does nothing once the bar is already hidden.
    find._on_escape()
    assert find.isVisible() is False


def test_an_empty_box_does_not_search(qapp):
    find, editor = bar(qapp)
    find.box.setText("")
    find.find_next()
    assert editor.textCursor().selectedText() == ""
    assert find.lbl_count.text() == ""

# endregion
