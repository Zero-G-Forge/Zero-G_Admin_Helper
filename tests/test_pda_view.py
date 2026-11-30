## ==========================================
## TEST: tests/test_pda_view.py
## DESCRIPTION: Checks that PdaView puts
## the filter box and chapter tree on the
## left of a splitter, the field form on
## the right, and fills the form when a
## chapter is selected.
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

from PyQt6.QtWidgets import (
    QApplication,
    QLabel,
    QLineEdit,
    QSplitter,
)

from features.pda_editor.pda_form import NodeForm
from features.pda_editor.pda_view import PdaView

# endregion


# region Helpers

@pytest.fixture
def qapp():
    return QApplication.instance() or QApplication([])


def sample_view():
    """Two FAQ chapters, one already named."""
    return PdaView(
        {"pda_a": "Alpha", "pda_b": "Beta"},
        [
            {"ChapterTitle": "pda_a", "Category": "FAQ", "PlayerLevel": 3},
            {"ChapterTitle": "pda_b", "Category": "FAQ"},
        ],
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
    """The widget at that grid cell, a
    QLabel or a QLineEdit."""
    item = form.grid.itemAtPosition(row, col)
    assert item is not None
    widget = item.widget()
    assert isinstance(widget, (QLabel, QLineEdit))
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
    assert cell(view.form, cat, 1).text() == "FAQ"
    level = field_row(view.form, "PlayerLevel")
    assert cell(view.form, level, 1).text() == "3"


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
    view.set_data(
        {"pda_c": "Gamma"},
        [{"ChapterTitle": "pda_c", "Category": "Tutorial"}],
    )
    assert view.form.row == 0
    assert view.tree.topLevelItemCount() == 1
    assert top_item(view.tree, 0).text(0) == "Read First"
    view.tree.setCurrentItem(child_item(view.tree, 0, 0))
    title = field_row(view.form, "ChapterTitle")
    assert "Gamma" in cell(view.form, title, 1).text()
    assert cell(view.form, title, 2).text() == "pda_c"


def test_set_data_opens_read_first(qapp):
    view = PdaView()
    view.set_data(
        {"pda_t": "T", "pda_a": "A"},
        [
            {"ChapterTitle": "pda_t", "Category": "Tutorial"},
            {"ChapterTitle": "pda_a", "Category": "FAQ"},
        ],
    )
    item = top_item(view.tree, 0)
    assert item.text(0) == "Read First"
    assert item.isExpanded()
    assert view.tree.currentItem() is item
    assert view.form.row == 0
    assert view.form.grid.itemAtPosition(0, 0) is None

# endregion
