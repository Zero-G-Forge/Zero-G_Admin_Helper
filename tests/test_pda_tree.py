## ==========================================
## TEST: tests/test_pda_tree.py
## DESCRIPTION: Checks that ChapterTree
## groups chapters by Category, colours
## titles, and adds a (Group) prefix.
## Run from the app root:
##   QT_QPA_PLATFORM=offscreen
##   .venv/bin/python -m pytest
##   tests/test_pda_tree.py -q
## No server files are touched.
## ==========================================

# region Imports

import os
import sys

import pytest

os.environ.setdefault(
    "QT_QPA_PLATFORM", "offscreen"
)

ROOT = os.path.dirname(
    os.path.dirname(
        os.path.abspath(__file__)
    )
)
sys.path.insert(0, ROOT)

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QApplication,
    QLabel,
)

from features.pda_editor.pda_tree import (
    NODE,
    ChapterTree,
)

# endregion


# region Helpers

@pytest.fixture
def qapp():
    return (
        QApplication.instance()
        or QApplication([])
    )


def child_item(tree, cat_row, ch_row):
    """The chapter item at those indexes."""
    cat = tree.topLevelItem(cat_row)
    assert cat is not None
    item = cat.child(ch_row)
    assert item is not None
    return item


def title_label(tree, item):
    """The coloured QLabel on a chapter."""
    label = tree.itemWidget(item, 0)
    assert isinstance(label, QLabel)
    return label


def plain_of(item):
    """The filterable title stored on the
    row."""
    return item.data(
        0, Qt.ItemDataRole.AccessibleTextRole
    )

# endregion


# region Fill

def test_fill_groups_by_category(qapp):
    tree = ChapterTree({
        "pda_a": "Alpha",
        "pda_b": "Beta",
        "pda_c": "Gamma",
    })
    tree.fill([
        {"ChapterTitle": "pda_a",
         "Category": "FAQ"},
        {"ChapterTitle": "pda_b",
         "Category": "FAQ"},
        {"ChapterTitle": "pda_c",
         "Category": "Tutorial"},
    ])
    assert tree.topLevelItemCount() == 2
    faq = tree.topLevelItem(0)
    tut = tree.topLevelItem(1)
    assert faq is not None
    assert tut is not None
    assert faq.text(0) == "FAQ"
    assert tut.text(0) == "Tutorial"
    assert faq.childCount() == 2
    assert tut.childCount() == 1


def test_title_uses_english_and_colours(qapp):
    tree = ChapterTree({
        "pda_a": "[c][ff0000]Alpha[-][/c]",
    })
    tree.fill([
        {"ChapterTitle": "pda_a",
         "Category": "FAQ"},
    ])
    item = child_item(tree, 0, 0)
    assert plain_of(item) == "Alpha"
    html = title_label(tree, item).text()
    assert "color:#ff0000" in html
    assert "Alpha" in html
    assert item.data(0, NODE)["ChapterTitle"] == (
        "pda_a"
    )


def test_group_prefix_is_added(qapp):
    tree = ChapterTree({
        "pda_g": "[b]Ascension[/b]",
        "pda_t": "[c][0088ff]Welcome[-][/c]",
    })
    tree.fill([
        {"ChapterTitle": "pda_t",
         "Category": "Tutorial",
         "Group": "pda_g"},
    ])
    item = child_item(tree, 0, 0)
    assert plain_of(item) == (
        "(Ascension) Welcome"
    )
    html = title_label(tree, item).text()
    assert "Ascension" in html
    assert "color:#0088ff" in html


def test_missing_key_falls_back_to_id(qapp):
    tree = ChapterTree({})
    tree.fill([
        {"ChapterTitle": "pda_x",
         "Category": "FAQ"},
    ])
    item = child_item(tree, 0, 0)
    assert plain_of(item) == "pda_x"


def test_fill_clears_old_rows(qapp):
    tree = ChapterTree({"pda_a": "Alpha"})
    tree.fill([
        {"ChapterTitle": "pda_a",
         "Category": "FAQ"},
    ])
    tree.fill([])
    assert tree.topLevelItemCount() == 0

# endregion
