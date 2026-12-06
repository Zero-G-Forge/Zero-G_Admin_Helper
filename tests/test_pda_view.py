## ==========================================
## TEST: tests/test_pda_view.py
## DESCRIPTION: Checks that PdaView puts the filter box and chapter tree on the left of a splitter, the field form on the right, and fills the form when a
## chapter is selected.
## A typed field is sent out with its YAML path.
## Clicking a key box is sent out with its YAML path and the key.
## A finished text edit updates the names and tree titles, and is sent out with its key.
## The tree filter finds words inside a chapter, its tasks and its actions, not only the title.
## Run from the app root:
##   QT_QPA_PLATFORM=offscreen
##   .venv/bin/python -m pytest
##   tests/test_pda_view.py -q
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
from PyQt6.QtWidgets import QApplication, QComboBox, QLabel, QLineEdit, QSpinBox, QSplitter

from features.pda_editor.pda_form import NodeForm, TextRow
from features.pda_editor.pda_view import PdaView
from features.shared.clickable_label import ClickableLabel

# endregion


# region Helpers

@pytest.fixture
def qapp():
    return QApplication.instance() or QApplication([])


def sample_view():
    """Two FAQ chapters, one already named."""
    return PdaView(
        {"pda_a": "Alpha", "pda_b": "Beta"}, [{"ChapterTitle": "pda_a", "Category": "FAQ", "PlayerLevel": 3}, {"ChapterTitle": "pda_b", "Category": "FAQ"}]
    )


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


def spin(form, row, col):
    """The number box at that grid cell."""
    item = form.grid.itemAtPosition(row, col)
    assert item is not None
    widget = item.widget()
    assert isinstance(widget, QSpinBox)
    return widget


def field_row(form, name):
    """The row whose field name matches."""
    for row in range(form.row):
        if cell(form, row, 0).text() == name:
            return row
    raise AssertionError("no field named " + name)

# endregion


# region Layout

def test_splitter_has_filter_tree_and_form(qapp):
    view = sample_view()
    assert isinstance(view.split, QSplitter)
    left = view.split.widget(0)
    assert left is not None
    assert view.filter_box.parent() is left
    assert view.tree.parent() is left
    assert view.split.widget(1) is view.form
    assert isinstance(view.form, NodeForm)
    assert view.filter_box.placeholderText() == "Filter chapters"
    assert view.filter_box.objectName() == "EcfSearchBox"
    assert view.tree.topLevelItemCount() == 1
    assert child_item(view.tree, 0, 0) is not None
    assert child_item(view.tree, 0, 1) is not None

# endregion


# region Filter and selection

def test_filter_box_is_wired(qapp):
    view = sample_view()
    view.filter_box.setText("alpha")
    assert not child_item(view.tree, 0, 0).isHidden()
    assert child_item(view.tree, 0, 1).isHidden()
    view.filter_box.setText("")
    assert not child_item(view.tree, 0, 1).isHidden()


def test_selecting_a_chapter_fills_the_form(qapp):
    view = sample_view()
    view.tree.setCurrentItem(child_item(view.tree, 0, 0))
    assert view.form.row == 3
    title = field_row(view.form, "ChapterTitle")
    assert "Alpha" in cell(view.form, title, 1).text()
    assert cell(view.form, title, 2).text() == "pda_a"
    cat = field_row(view.form, "Category")
    assert combo(view.form, cat, 1).currentText() == "FAQ"
    level = field_row(view.form, "PlayerLevel")
    assert spin(view.form, level, 1).value() == 3


def test_selecting_a_category_clears_the_form(qapp):
    view = sample_view()
    view.tree.setCurrentItem(child_item(view.tree, 0, 0))
    assert view.form.row == 3
    view.tree.setCurrentItem(top_item(view.tree, 0))
    assert view.form.row == 0
    assert view.form.grid.itemAtPosition(0, 0) is None


def test_set_data_reloads_the_tree_and_clears_the_form(qapp):
    view = sample_view()
    view.tree.setCurrentItem(child_item(view.tree, 0, 0))
    assert view.form.row == 3
    view.set_data({"pda_c": "Gamma"}, [{"ChapterTitle": "pda_c", "Category": "Tutorial"}])
    assert view.form.row == 0
    assert view.tree.topLevelItemCount() == 1
    assert top_item(view.tree, 0).text(0) == "Read First"
    view.tree.setCurrentItem(child_item(view.tree, 0, 0))
    title = field_row(view.form, "ChapterTitle")
    assert "Gamma" in cell(view.form, title, 1).text()
    assert cell(view.form, title, 2).text() == "pda_c"


def test_set_data_opens_read_first(qapp):
    view = PdaView()
    view.set_data({"pda_t": "T", "pda_a": "A"}, [{"ChapterTitle": "pda_t", "Category": "Tutorial"}, {"ChapterTitle": "pda_a", "Category": "FAQ"}])
    item = top_item(view.tree, 0)
    assert item.text(0) == "Read First"
    assert item.isExpanded()
    assert view.tree.currentItem() is item
    assert view.form.row == 0
    assert view.form.grid.itemAtPosition(0, 0) is None

# endregion


# region YAML path

def test_editing_emits_the_chapter_path(qapp):
    view = PdaView({"pda_a": "Alpha"}, [{"ChapterTitle": "pda_a", "Category": "FAQ"}])
    seen = []
    view.yaml_field_edited.connect(lambda path, field, value: seen.append((path, field, value)))
    view.tree.setCurrentItem(child_item(view.tree, 0, 0))
    cat = field_row(view.form, "Category")
    box = combo(view.form, cat, 1)
    box.setCurrentText("Tutorial")
    assert seen == [([("ChapterTitle", "pda_a")], "Category", "Tutorial")]


def test_editing_a_task_emits_the_task_path(qapp):
    view = PdaView(
        {"pda_a": "Alpha", "pda_t": "Task"}, [{"ChapterTitle": "pda_a", "Category": "FAQ", "Tasks": [{"TaskTitle": "pda_t", "PictureFile": "t.jpg"}]}]
    )
    seen = []
    view.yaml_field_edited.connect(lambda path, field, value: seen.append((path, field, value)))
    chapter = child_item(view.tree, 0, 0)
    chapter.setExpanded(True)
    task = chapter.child(0)
    assert task is not None
    view.tree.setCurrentItem(task)
    row = field_row(view.form, "PictureFile")
    box = cell(view.form, row, 1)
    assert isinstance(box, QLineEdit)
    box.setText("new.jpg")
    box.editingFinished.emit()
    assert seen == [([("ChapterTitle", "pda_a"), ("TaskTitle", "pda_t")], "PictureFile", "new.jpg")]


def test_clicking_a_key_emits_the_chapter_path(qapp):
    view = PdaView({"pda_a": "Alpha"}, [{"ChapterTitle": "pda_a", "Category": "FAQ"}])
    seen = []
    view.yaml_key_clicked.connect(lambda path, field, key: seen.append((path, field, key)))
    view.tree.setCurrentItem(child_item(view.tree, 0, 0))
    title = field_row(view.form, "ChapterTitle")
    box = cell(view.form, title, 2)
    assert isinstance(box, ClickableLabel)
    box.clicked.emit()
    assert seen == [([("ChapterTitle", "pda_a")], "ChapterTitle", "pda_a")]


def test_clicking_a_task_key_emits_the_task_path(qapp):
    view = PdaView(
        {"pda_a": "Alpha", "pda_t": "Task"}, [{"ChapterTitle": "pda_a", "Category": "FAQ", "Tasks": [{"TaskTitle": "pda_t", "PictureFile": "t.jpg"}]}]
    )
    seen = []
    view.yaml_key_clicked.connect(lambda path, field, key: seen.append((path, field, key)))
    chapter = child_item(view.tree, 0, 0)
    chapter.setExpanded(True)
    task = chapter.child(0)
    assert task is not None
    view.tree.setCurrentItem(task)
    row = field_row(view.form, "TaskTitle")
    box = cell(view.form, row, 2)
    assert isinstance(box, ClickableLabel)
    box.clicked.emit()
    assert seen == [([("ChapterTitle", "pda_a"), ("TaskTitle", "pda_t")], "TaskTitle", "pda_t")]

# endregion


# region Text edits

def text_box_of(view, field):
    """The edit box of a key row, such as ChapterTitle."""
    row = field_row(view.form, field)
    item = view.form.grid.itemAtPosition(row, 1)
    assert item is not None
    widget = item.widget()
    assert isinstance(widget, TextRow)
    return widget.box


def test_a_finished_text_updates_names_tree_and_signal(qapp):
    view = sample_view()
    got = []
    view.csv_text_edited.connect(lambda *a: got.append(a))
    first = child_item(view.tree, 0, 0)
    view.tree.setCurrentItem(first)
    box = text_box_of(view, "ChapterTitle")
    box.setPlainText("Alpha 2")
    box.finish()
    assert got == [("pda_a", "Alpha 2")]
    assert view.names["pda_a"] == "Alpha 2"
    role = Qt.ItemDataRole.AccessibleTextRole
    assert first.data(0, role) == "Alpha 2"


def test_an_emptied_text_falls_back_to_the_key(qapp):
    view = sample_view()
    got = []
    view.csv_text_edited.connect(lambda *a: got.append(a))
    first = child_item(view.tree, 0, 0)
    view.tree.setCurrentItem(first)
    box = text_box_of(view, "ChapterTitle")
    box.setPlainText("")
    box.finish()
    assert got == [("pda_a", "")]
    assert "pda_a" not in view.names
    role = Qt.ItemDataRole.AccessibleTextRole
    assert first.data(0, role) == "pda_a"


def test_set_text_updates_names_and_tree(qapp):
    view = sample_view()
    got = []
    view.csv_text_edited.connect(lambda *a: got.append(a))
    view.set_text("pda_b", "Beta 2")
    assert view.names["pda_b"] == "Beta 2"
    role = Qt.ItemDataRole.AccessibleTextRole
    second = child_item(view.tree, 0, 1)
    assert second.data(0, role) == "Beta 2"
    assert got == []

# endregion


# region Search

def search_view():
    """Alpha has a task with a message, Beta has nothing."""
    names = {"pda_a": "Alpha", "pda_b": "Beta", "pda_m": "Hello there"}
    notify = {"Notify": "high;5|pda_m"}
    chapters = [
        {"ChapterTitle": "pda_a", "Category": "FAQ",
         "Tasks": [{"TaskTitle": "pda_t", "Actions": [notify]}]},
        {"ChapterTitle": "pda_b", "Category": "FAQ"},
    ]
    return PdaView(names, chapters)


def test_the_filter_finds_text_inside_tasks_and_actions(qapp):
    view = search_view()
    view.filter_box.setText("hello there")
    assert not child_item(view.tree, 0, 0).isHidden()
    assert child_item(view.tree, 0, 1).isHidden()
    view.filter_box.setText("pda_m")
    assert child_item(view.tree, 0, 1).isHidden()


def test_set_text_makes_the_new_words_searchable(qapp):
    view = search_view()
    view.set_text("pda_b", "Zebra crossing")
    view.filter_box.setText("zebra")
    assert child_item(view.tree, 0, 0).isHidden()
    assert not child_item(view.tree, 0, 1).isHidden()


def test_set_data_keeps_the_typed_filter(qapp):
    view = search_view()
    view.filter_box.setText("beta")
    view.set_data(view.names, view.chapters)
    assert child_item(view.tree, 0, 0).isHidden()
    assert not child_item(view.tree, 0, 1).isHidden()

# endregion
