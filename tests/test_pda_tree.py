## ==========================================
## TEST: tests/test_pda_tree.py
## DESCRIPTION: Checks that ChapterTree groups chapters by Category, uses in-game tab names and order, colours titles, and adds a (Group) prefix.
## retitle redraws the rows that use a key whose English text changed.
## filter also looks at the chapter's search index and key, and needs every word.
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

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication, QLabel

from features.pda_editor.pda_tree import CATEGORY, NODE, ChapterTree

# endregion


# region Helpers

@pytest.fixture
def qapp():
    return QApplication.instance() or QApplication([])


def child_item(tree, cat_row, ch_row):
    """The chapter item at those indexes."""
    cat = tree.topLevelItem(cat_row)
    assert cat is not None
    item = cat.child(ch_row)
    assert item is not None
    return item


def top_item(tree, row):
    """The category item at that index."""
    item = tree.topLevelItem(row)
    assert item is not None
    return item


def title_label(tree, item):
    """The coloured QLabel on a chapter."""
    label = tree.itemWidget(item, 0)
    assert isinstance(label, QLabel)
    return label


def plain_of(item):
    """The filterable title stored on the row."""
    return item.data(0, Qt.ItemDataRole.AccessibleTextRole)

# endregion


# region Fill

def test_fill_groups_by_category(qapp):
    tree = ChapterTree({"pda_a": "Alpha", "pda_b": "Beta", "pda_c": "Gamma"})
    tree.fill(
        [{"ChapterTitle": "pda_a", "Category": "FAQ"}, {"ChapterTitle": "pda_b", "Category": "FAQ"}, {"ChapterTitle": "pda_c", "Category": "Tutorial"}]
    )
    assert tree.topLevelItemCount() == 2
    tut = tree.topLevelItem(0)
    faq = tree.topLevelItem(1)
    assert tut is not None
    assert faq is not None
    assert tut.text(0) == "Read First"
    assert tut.data(0, CATEGORY) == "Tutorial"
    assert faq.text(0) == "Empyriopedia"
    assert faq.data(0, CATEGORY) == "FAQ"
    assert tut.childCount() == 1
    assert faq.childCount() == 2


def test_title_uses_english_and_colours(qapp):
    tree = ChapterTree({"pda_a": "[c][ff0000]Alpha[-][/c]"})
    tree.fill([{"ChapterTitle": "pda_a", "Category": "FAQ"}])
    item = child_item(tree, 0, 0)
    assert plain_of(item) == "Alpha"
    html = title_label(tree, item).text()
    assert "color:#ff0000" in html
    assert "Alpha" in html
    assert item.data(0, NODE)["ChapterTitle"] == "pda_a"


def test_group_prefix_is_added(qapp):
    tree = ChapterTree({"pda_g": "[b]Ascension[/b]", "pda_t": "[c][0088ff]Welcome[-][/c]"})
    tree.fill([{"ChapterTitle": "pda_t", "Category": "Tutorial", "Group": "pda_g"}])
    item = child_item(tree, 0, 0)
    assert plain_of(item) == "(Ascension) Welcome"
    html = title_label(tree, item).text()
    assert "Ascension" in html
    assert "color:#0088ff" in html


def test_missing_key_falls_back_to_id(qapp):
    tree = ChapterTree({})
    tree.fill([{"ChapterTitle": "pda_x", "Category": "FAQ"}])
    item = child_item(tree, 0, 0)
    assert plain_of(item) == "pda_x"


def test_fill_clears_old_rows(qapp):
    tree = ChapterTree({"pda_a": "Alpha"})
    tree.fill([{"ChapterTitle": "pda_a", "Category": "FAQ"}])
    tree.fill([])
    assert tree.topLevelItemCount() == 0

# endregion


# region Expand

NAMES = {"pda_c": "[c][ff0000]Chap[-][/c]", "pda_t": "[c][00ff00]Task A[-][/c]", "pda_u": "Task B", "pda_a1": "[c][0088ff]Act 1[-][/c]", "pda_a2": "Act 2"}

CHAPTER = {
    "ChapterTitle": "pda_c",
    "Category": "FAQ",
    "Tasks": [
        {
            "TaskTitle": "pda_t",
            "Actions": [
                {"ActionTitle": "pda_a1"},
                {"ActionTitle": "pda_a2"},
            ],
        },
        {"TaskTitle": "pda_u", "Actions": []},
    ],
}


def filled_chapter(qapp):
    """A tree with one chapter that has two tasks. The first task has two actions."""
    tree = ChapterTree(NAMES)
    tree.fill([CHAPTER])
    return tree, child_item(tree, 0, 0)


def test_chapter_has_dummy_until_expand(qapp):
    tree, ch = filled_chapter(qapp)
    assert ch.childCount() == 1
    dummy = ch.child(0)
    assert dummy is not None
    assert dummy.data(0, NODE) is None
    assert tree.itemWidget(dummy, 0) is None


def test_expand_chapter_adds_tasks(qapp):
    tree, ch = filled_chapter(qapp)
    ch.setExpanded(True)
    assert ch.childCount() == 2
    task_a = ch.child(0)
    task_b = ch.child(1)
    assert task_a is not None
    assert task_b is not None
    assert plain_of(task_a) == "Task A"
    html = title_label(tree, task_a).text()
    assert "color:#00ff00" in html
    assert task_a.data(0, NODE)["TaskTitle"] == "pda_t"

    ## Task A has actions, so it keeps a dummy child until it is expanded.
    assert task_a.childCount() == 1
    assert plain_of(task_b) == "Task B"
    assert task_b.childCount() == 0


def test_expand_task_adds_actions(qapp):
    tree, ch = filled_chapter(qapp)
    ch.setExpanded(True)
    task_a = ch.child(0)
    assert task_a is not None
    task_a.setExpanded(True)
    assert task_a.childCount() == 2
    act1 = task_a.child(0)
    act2 = task_a.child(1)
    assert act1 is not None
    assert act2 is not None
    assert plain_of(act1) == "Act 1"
    html = title_label(tree, act1).text()
    assert "color:#0088ff" in html
    assert act1.data(0, NODE)["ActionTitle"] == "pda_a1"
    assert plain_of(act2) == "Act 2"


def test_expand_twice_does_not_duplicate(qapp):
    tree, ch = filled_chapter(qapp)
    ch.setExpanded(True)
    ch.setExpanded(False)
    ch.setExpanded(True)
    assert ch.childCount() == 2


def test_chapter_without_tasks_has_no_dummy(qapp):
    tree = ChapterTree({"pda_c": "Chap"})
    tree.fill([{"ChapterTitle": "pda_c", "Category": "FAQ"}])
    ch = child_item(tree, 0, 0)
    assert ch.childCount() == 0

# endregion


# region Filter

def filter_tree(qapp):
    """Two categories and three chapters, including one (Group) prefix."""
    tree = ChapterTree({"pda_g": "Ascension", "pda_w": "Welcome", "pda_a": "Alpha", "pda_b": "Beta"})
    tree.fill(
        [
            {"ChapterTitle": "pda_w", "Category": "Tutorial", "Group": "pda_g"},
            {"ChapterTitle": "pda_a", "Category": "FAQ"},
            {"ChapterTitle": "pda_b", "Category": "FAQ"},
        ]
    )
    return tree


def test_filter_hides_non_matching_chapters(qapp):
    tree = filter_tree(qapp)
    tree.filter("alpha")
    tut = tree.topLevelItem(0)
    faq = tree.topLevelItem(1)
    assert tut is not None
    assert faq is not None
    assert child_item(tree, 0, 0).isHidden()
    assert not child_item(tree, 1, 0).isHidden()
    assert child_item(tree, 1, 1).isHidden()
    assert tut.isHidden()
    assert not faq.isHidden()


def test_filter_is_case_insensitive(qapp):
    tree = filter_tree(qapp)
    tree.filter("AlPhA")
    assert not child_item(tree, 1, 0).isHidden()
    assert child_item(tree, 1, 1).isHidden()


def test_filter_matches_group_prefix(qapp):
    tree = filter_tree(qapp)
    tree.filter("ascension")
    tut = tree.topLevelItem(0)
    faq = tree.topLevelItem(1)
    assert tut is not None
    assert faq is not None
    assert not child_item(tree, 0, 0).isHidden()
    assert child_item(tree, 1, 0).isHidden()
    assert not tut.isHidden()
    assert faq.isHidden()


def test_blank_filter_shows_everything(qapp):
    tree = filter_tree(qapp)
    tree.filter("alpha")
    tree.filter("")
    assert not child_item(tree, 0, 0).isHidden()
    assert not child_item(tree, 1, 0).isHidden()
    assert not child_item(tree, 1, 1).isHidden()
    assert not top_item(tree, 0).isHidden()
    assert not top_item(tree, 1).isHidden()
    tree.filter("   ")
    assert not child_item(tree, 1, 1).isHidden()
    assert not top_item(tree, 0).isHidden()


def test_make_filter_box_is_wired(qapp):
    tree = filter_tree(qapp)
    box = tree.make_filter_box()
    box.setText("beta")
    assert child_item(tree, 1, 0).isHidden()
    assert not child_item(tree, 1, 1).isHidden()
    assert top_item(tree, 0).isHidden()
    assert box.placeholderText() == "Filter chapters"

# endregion


# region Category tabs

def test_categories_use_in_game_names_and_order(qapp):
    tree = ChapterTree({"pda_a": "A", "pda_b": "B", "pda_c": "C", "pda_d": "D"})
    tree.fill([
        {"ChapterTitle": "pda_d", "Category": "JourneyBook"},
        {"ChapterTitle": "pda_b", "Category": "SoloMission"},
        {"ChapterTitle": "pda_c", "Category": "Tutorial"},
        {"ChapterTitle": "pda_a", "Category": "FAQ"},
    ])
    assert tree.topLevelItemCount() == 4
    assert top_item(tree, 0).text(0) == "Read First"
    assert top_item(tree, 0).data(0, CATEGORY) == "Tutorial"
    assert top_item(tree, 1).text(0) == "Solo Missions"
    assert top_item(tree, 1).data(0, CATEGORY) == "SoloMission"
    assert top_item(tree, 2).text(0) == "Empyriopedia"
    assert top_item(tree, 2).data(0, CATEGORY) == "FAQ"
    assert top_item(tree, 3).text(0) == "Journey Book"
    assert top_item(tree, 3).data(0, CATEGORY) == "JourneyBook"


def test_unknown_category_keeps_raw_name_and_sorts_after(qapp):
    tree = ChapterTree({"pda_a": "A", "pda_z": "Z", "pda_m": "M"})
    tree.fill(
        [{"ChapterTitle": "pda_z", "Category": "Zebra"}, {"ChapterTitle": "pda_a", "Category": "FAQ"}, {"ChapterTitle": "pda_m", "Category": "AlphaMisc"}]
    )
    assert tree.topLevelItemCount() == 3
    assert top_item(tree, 0).text(0) == "Empyriopedia"
    assert top_item(tree, 0).data(0, CATEGORY) == "FAQ"
    assert top_item(tree, 1).text(0) == "AlphaMisc"
    assert top_item(tree, 1).data(0, CATEGORY) == "AlphaMisc"
    assert top_item(tree, 2).text(0) == "Zebra"
    assert top_item(tree, 2).data(0, CATEGORY) == "Zebra"


def test_fill_opens_read_first(qapp):
    tree = ChapterTree({"pda_t": "T", "pda_a": "A"})
    tree.fill([{"ChapterTitle": "pda_t", "Category": "Tutorial"}, {"ChapterTitle": "pda_a", "Category": "FAQ"}])
    item = top_item(tree, 0)
    assert item.text(0) == "Read First"
    assert item.isExpanded()
    assert tree.currentItem() is item
    assert not top_item(tree, 1).isExpanded()


def test_fill_without_read_first_does_not_force_a_tab(qapp):
    tree = ChapterTree({"pda_a": "A"})
    tree.fill([{"ChapterTitle": "pda_a", "Category": "FAQ"}])
    item = top_item(tree, 0)
    assert item.text(0) == "Empyriopedia"
    assert not item.isExpanded()
    assert tree.currentItem() is None

# endregion


# region Retitle

def test_retitle_redraws_a_chapter_title(qapp):
    tree = ChapterTree({"pda_a": "Alpha"})
    tree.fill([{"ChapterTitle": "pda_a", "Category": "FAQ"}])
    item = child_item(tree, 0, 0)
    tree.names["pda_a"] = "[ff0000]Beta[-]"
    tree.retitle("pda_a")
    role = Qt.ItemDataRole.AccessibleTextRole
    assert item.data(0, role) == "Beta"
    label = title_label(tree, item)
    assert "color:#ff0000" in label.text()
    assert "Beta" in label.text()


def test_retitle_redraws_an_open_task_row(qapp):
    names = {"pda_a": "Alpha", "pda_t": "Task"}
    chapter = {"ChapterTitle": "pda_a", "Category": "FAQ", "Tasks": [{"TaskTitle": "pda_t"}]}
    tree = ChapterTree(names)
    tree.fill([chapter])
    item = child_item(tree, 0, 0)
    item.setExpanded(True)
    task = item.child(0)
    assert task is not None
    names["pda_t"] = "Task 2"
    tree.retitle("pda_t")
    role = Qt.ItemDataRole.AccessibleTextRole
    assert task.data(0, role) == "Task 2"
    assert "Task 2" in title_label(tree, task).text()

    ## The chapter above it is not touched.
    assert item.data(0, role) == "Alpha"


def test_retitle_redraws_a_changed_group(qapp):
    names = {"pda_a": "Alpha", "pda_g": "Group"}
    chapter = {"ChapterTitle": "pda_a", "Category": "FAQ", "Group": "pda_g"}
    tree = ChapterTree(names)
    tree.fill([chapter])
    names["pda_g"] = "Team"
    tree.retitle("pda_g")
    item = child_item(tree, 0, 0)
    role = Qt.ItemDataRole.AccessibleTextRole
    assert item.data(0, role) == "(Team) Alpha"


def test_retitle_leaves_other_rows_alone(qapp):
    names = {"pda_a": "Alpha", "pda_b": "Beta"}
    tree = ChapterTree(names)
    tree.fill([{"ChapterTitle": "pda_a", "Category": "FAQ"}, {"ChapterTitle": "pda_b", "Category": "FAQ"}])
    names["pda_a"] = "Alpha 2"
    names["pda_b"] = "Beta 2"
    tree.retitle("pda_a")
    role = Qt.ItemDataRole.AccessibleTextRole
    assert child_item(tree, 0, 0).data(0, role) == "Alpha 2"
    assert child_item(tree, 0, 1).data(0, role) == "Beta"

# endregion


# region Filter text

def two_chapter_tree():
    """Alpha and Beta, with an index for each."""
    names = {"pda_a": "Alpha", "pda_b": "Beta"}
    tree = ChapterTree(names)
    tree.fill([{"ChapterTitle": "pda_a", "Category": "FAQ"}, {"ChapterTitle": "pda_b", "Category": "FAQ"}])
    tree.index = {"pda_a": "alpha hello world", "pda_b": "beta"}
    return tree


def test_filter_finds_text_from_the_index(qapp):
    tree = two_chapter_tree()
    tree.filter("hello")
    assert not child_item(tree, 0, 0).isHidden()
    assert child_item(tree, 0, 1).isHidden()


def test_filter_needs_every_word(qapp):
    tree = two_chapter_tree()
    tree.filter("world alpha")
    assert not child_item(tree, 0, 0).isHidden()
    tree.filter("alpha zzz")
    assert child_item(tree, 0, 0).isHidden()
    assert child_item(tree, 0, 1).isHidden()
    tree.filter("")
    assert not child_item(tree, 0, 1).isHidden()


def test_filter_finds_a_chapter_by_its_key(qapp):
    tree = two_chapter_tree()
    tree.filter("pda_b")
    assert child_item(tree, 0, 0).isHidden()
    assert not child_item(tree, 0, 1).isHidden()

# endregion
