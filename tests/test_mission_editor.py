## ==========================================
## TEST: tests/test_mission_editor.py
## DESCRIPTION: Checks the Mission Editor pop-up: title, Creator default, PdaView body, footer note, and Close. Field edits and key clicks are forwarded.
## Nothing is written to disk.
## A finished text edit is forwarded with its key.
## Run from the app root:
##   QT_QPA_PLATFORM=offscreen
##   .venv/bin/python -m pytest
##   tests/test_mission_editor.py -q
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
from PyQt6.QtWidgets import QApplication, QComboBox, QLabel, QLineEdit

from features.pda_editor.mission_editor import DEFAULT_CREATOR, MissionEditor, UNSAVED_NOTE
from features.pda_editor.pda_form import TextRow
from features.pda_editor.pda_view import PdaView
from features.shared.clickable_label import ClickableLabel

# endregion


# region Helpers

@pytest.fixture
def qapp():
    return QApplication.instance() or QApplication([])


CHAPTERS = [{"ChapterTitle": "pda_a", "Category": "FAQ"}]
NAMES = {"pda_a": "Alpha"}


def top_item(tree, row):
    """The category item at that index."""
    item = tree.topLevelItem(row)
    assert item is not None
    return item


def child_item(tree, cat_row, ch_row):
    """The chapter item at those indexes."""
    cat = tree.topLevelItem(cat_row)
    assert cat is not None
    item = cat.child(ch_row)
    assert item is not None
    return item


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


def field_row(form, name):
    """The row whose field name matches."""
    for row in range(form.row):
        if cell(form, row, 0).text() == name:
            return row
    raise AssertionError("no field named " + name)

# endregion


# region Dialog

def test_dialog_shell_and_defaults(qapp):
    dialog = MissionEditor(names=NAMES, chapters=CHAPTERS, scenario="Ascension-Reborn")
    assert dialog.objectName() == "MissionEditor"
    assert dialog.windowTitle() == "Mission Editor"
    assert dialog.lbl_title.text() == "MISSION EDITOR"
    assert dialog.lbl_scenario.text() == "Ascension-Reborn"
    assert dialog.txt_creator.text() == DEFAULT_CREATOR
    assert dialog.txt_creator.text() == "Zero-G Forge"
    assert isinstance(dialog.pda_view, PdaView)
    assert dialog.lbl_note.text() == UNSAVED_NOTE
    assert dialog.btn_close.text() == "Close"
    assert not dialog.isModal()
    assert dialog.width() == 1600
    assert dialog.height() == 900
    tree = dialog.pda_view.tree
    title = child_item(tree, 0, 0).data(0, Qt.ItemDataRole.AccessibleTextRole)
    assert title == "Alpha"
    dialog.deleteLater()


def test_set_data_does_not_reset_creator(qapp):
    dialog = MissionEditor(names=NAMES, chapters=CHAPTERS, scenario="First")
    dialog.txt_creator.setText("A test studio")
    dialog.set_data(NAMES, CHAPTERS, "Second")
    assert dialog.txt_creator.text() == "A test studio"
    assert dialog.lbl_scenario.text() == "Second"
    dialog.deleteLater()


def test_close_hides_the_dialog(qapp):
    dialog = MissionEditor(names=NAMES, chapters=CHAPTERS)
    dialog.show()
    qapp.processEvents()
    assert dialog.isVisible()
    dialog.btn_close.click()
    qapp.processEvents()
    assert not dialog.isVisible()
    dialog.deleteLater()


def test_field_edit_is_forwarded(qapp):
    dialog = MissionEditor(names=NAMES, chapters=CHAPTERS)
    seen = []
    dialog.yaml_field_edited.connect(lambda path, field, value: seen.append((path, field, value)))
    tree = dialog.pda_view.tree
    tree.setCurrentItem(child_item(tree, 0, 0))
    form = dialog.pda_view.form
    cat = field_row(form, "Category")
    box = combo(form, cat, 1)
    box.setCurrentText("Tutorial")
    assert len(seen) == 1
    assert seen[0][0] == [("ChapterTitle", "pda_a")]
    assert seen[0][1] == "Category"
    assert seen[0][2] == "Tutorial"
    dialog.deleteLater()


def test_key_click_is_forwarded(qapp):
    dialog = MissionEditor(names=NAMES, chapters=CHAPTERS)
    seen = []
    dialog.yaml_key_clicked.connect(lambda path, field, key: seen.append((path, field, key)))
    tree = dialog.pda_view.tree
    tree.setCurrentItem(child_item(tree, 0, 0))
    form = dialog.pda_view.form
    title = field_row(form, "ChapterTitle")
    box = cell(form, title, 2)
    assert isinstance(box, ClickableLabel)
    box.clicked.emit()
    assert seen[0][0] == [("ChapterTitle", "pda_a")]
    assert seen[0][1] == "ChapterTitle"
    assert seen[0][2] == "pda_a"
    dialog.deleteLater()

# endregion


# region Text edits

def test_text_edit_is_forwarded(qapp):
    names = {"pda_a": "Alpha"}
    dialog = MissionEditor(names=names, chapters=CHAPTERS)
    seen = []
    dialog.csv_text_edited.connect(lambda *a: seen.append(a))
    tree = dialog.pda_view.tree
    tree.setCurrentItem(child_item(tree, 0, 0))
    form = dialog.pda_view.form
    title = field_row(form, "ChapterTitle")
    item = form.grid.itemAtPosition(title, 1)
    assert item is not None
    row = item.widget()
    assert isinstance(row, TextRow)
    row.box.setPlainText("Alpha 2")
    row.box.finish()
    assert seen == [("pda_a", "Alpha 2")]
    assert names["pda_a"] == "Alpha 2"
    dialog.deleteLater()

# endregion
