## ==========================================
## TEST: tests/test_pda_editor_page.py
## DESCRIPTION: Checks that PdaEditorPage has VIEW and CODE tabs, starts on VIEW,
## and loads the chapter tree when a PDA folder is opened.
## A VIEW edit of a plain field is copied into the CODE tab YAML, but
## not into an open CSV.
## Clicking a key box opens PDA.yaml in the CODE tab at that key line.
## The file dropdown keeps the chosen
## file name visible after you pick one.
## The MISSION EDITOR button opens a
## pop-up that reuses the VIEW tree and
## form. Nothing is written to disk
## until SAVE.
## Run from the app root:
##   QT_QPA_PLATFORM=offscreen
##   .venv/bin/python -m pytest
##   tests/test_pda_editor_page.py -q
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
    QComboBox,
    QLabel,
    QLineEdit,
)

from features.pda_editor.mission_editor import MissionEditor
from features.pda_editor.pda_editor_page import PdaEditorPage
from features.shared.clickable_label import ClickableLabel
from features.shared.qt_types import not_none
from features.pda_editor.pda_view import PdaView

# endregion


# region Helpers

@pytest.fixture
def qapp():
    return QApplication.instance() or QApplication([])


def write_pda_folder(tmp_path):
    """A tiny PDA.yaml and PDA.csv pair."""
    folder = tmp_path / "pda"
    folder.mkdir()
    (folder / "PDA.yaml").write_text(
        "Chapters:\n"
        "  - ChapterTitle: pda_a\n"
        "    Category: FAQ\n",
        encoding="utf-8",
    )
    (folder / "PDA.csv").write_text(
        "KEY,English\npda_a,Alpha\n",
        encoding="utf-8",
    )
    return str(folder)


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


def close_page(page, qapp):
    """Hide the Mission Editor, then drop
    the page, so Qt teardown stays safe."""
    dialog = getattr(page, "mission_editor", None)
    if dialog is not None:
        dialog.close()
        page.mission_editor = None
        dialog.deleteLater()
    page.deleteLater()
    qapp.processEvents()

# endregion


# region Tabs

def test_page_starts_on_the_view_tab(qapp):
    page = PdaEditorPage()
    assert page.objectName() == "PdaEditorPage"
    assert isinstance(page.pda_view, PdaView)
    assert page.view_stack.currentWidget() is page.pda_view
    assert page.view_stack.currentIndex() == 0
    assert page.view_buttons["view"].isChecked()
    assert not page.view_buttons["code"].isChecked()
    assert page.lbl_view_title is not None
    assert page.lbl_view_title.text() == "VIEW"
    page.deleteLater()


def test_code_tab_shows_the_editor(qapp):
    page = PdaEditorPage()
    page.view_buttons["code"].click()
    assert page.view_stack.currentIndex() == 1
    assert page.view_buttons["code"].isChecked()
    assert not page.view_buttons["view"].isChecked()
    assert page.lbl_view_title is not None
    assert page.lbl_view_title.text() == "CODE"
    page.view_buttons["view"].click()
    assert page.view_stack.currentIndex() == 0
    assert page.view_buttons["view"].isChecked()
    page.deleteLater()

# endregion


# region Load

def test_opening_a_pda_folder_fills_the_view(tmp_path, qapp):
    folder = write_pda_folder(tmp_path)
    page = PdaEditorPage()
    names = page.load_local_folder(folder)
    assert "PDA.yaml" in names
    page.cmb_file.setCurrentIndex(names.index("PDA.yaml"))
    tree = page.pda_view.tree
    assert tree.topLevelItemCount() == 1
    assert top_item(tree, 0).text(0) == "Empyriopedia"
    tree.setCurrentItem(child_item(tree, 0, 0))
    title = field_row(page.pda_view.form, "ChapterTitle")
    assert "Alpha" in cell(page.pda_view.form, title, 1).text()
    assert cell(page.pda_view.form, title, 2).text() == "pda_a"
    assert page.lst_chapters.count() == 1
    chapter = page.lst_chapters.item(0)
    assert chapter is not None
    assert chapter.text() == "Alpha"
    page.deleteLater()


def test_opening_the_csv_still_fills_the_view(tmp_path, qapp):
    folder = write_pda_folder(tmp_path)
    page = PdaEditorPage()
    names = page.load_local_folder(folder)
    assert "PDA.csv" in names
    page.cmb_file.setCurrentIndex(names.index("PDA.csv"))
    tree = page.pda_view.tree
    assert tree.topLevelItemCount() == 1
    assert top_item(tree, 0).text(0) == "Empyriopedia"
    tree.setCurrentItem(child_item(tree, 0, 0))
    title = field_row(page.pda_view.form, "ChapterTitle")
    assert "Alpha" in cell(page.pda_view.form, title, 1).text()
    page.deleteLater()

# endregion


# region VIEW to CODE

def write_two_chapter_folder(tmp_path):
    """Two FAQ chapters, so we can check
    that only the edited one changes."""
    folder = tmp_path / "pda2"
    folder.mkdir()
    (folder / "PDA.yaml").write_text(
        "# keep this comment\n"
        "Chapters:\n"
        "  - ChapterTitle: pda_a\n"
        "    Category: FAQ\n"
        "  - ChapterTitle: pda_b\n"
        "    Category: FAQ\n",
        encoding="utf-8",
    )
    (folder / "PDA.csv").write_text(
        "KEY,English\npda_a,Alpha\npda_b,Beta\n",
        encoding="utf-8",
    )
    return str(folder)


def test_editing_category_updates_the_code_tab(tmp_path, qapp):
    folder = write_two_chapter_folder(tmp_path)
    page = PdaEditorPage()
    names = page.load_local_folder(folder)
    page.cmb_file.setCurrentIndex(names.index("PDA.yaml"))
    tree = page.pda_view.tree
    tree.setCurrentItem(child_item(tree, 0, 0))
    form = page.pda_view.form
    cat = field_row(form, "Category")
    box = combo(form, cat, 1)
    box.setCurrentText("Tutorial")
    text = page.code_editor.toPlainText()
    assert "    Category: Tutorial\n" in text
    assert text.count("Category: Tutorial") == 1
    assert (
        "  - ChapterTitle: pda_b\n"
        "    Category: FAQ\n"
    ) in text
    assert text.startswith("# keep this comment\n")
    assert "Category: FAQ" in page.original_text
    assert "Category: Tutorial" not in page.original_text
    page.deleteLater()


def test_editing_does_not_change_an_open_csv(tmp_path, qapp):
    folder = write_two_chapter_folder(tmp_path)
    page = PdaEditorPage()
    names = page.load_local_folder(folder)
    page.cmb_file.setCurrentIndex(names.index("PDA.csv"))
    csv_text = page.code_editor.toPlainText()
    assert csv_text.startswith("KEY,English")
    tree = page.pda_view.tree
    tree.setCurrentItem(child_item(tree, 0, 0))
    form = page.pda_view.form
    cat = field_row(form, "Category")
    box = combo(form, cat, 1)
    box.setCurrentText("Tutorial")
    assert page.code_editor.toPlainText() == csv_text
    page.deleteLater()


def write_shared_key_folder(tmp_path):
    """Two chapters share one key, so a
    click must stay in the selected node."""
    folder = tmp_path / "pda_keys"
    folder.mkdir()
    (folder / "PDA.yaml").write_text(
        "# keep this comment\n"
        "Chapters:\n"
        "  - ChapterTitle: pda_a\n"
        "    Category: FAQ\n"
        "    Description: pda_shared\n"
        "  - ChapterTitle: pda_b\n"
        "    Category: FAQ\n"
        "    Description: pda_shared\n"
        "    StartMessage: high;12|pda_m\n",
        encoding="utf-8",
    )
    (folder / "PDA.csv").write_text(
        "KEY,English\n"
        "pda_a,Alpha\n"
        "pda_b,Beta\n"
        "pda_shared,Shared\n"
        "pda_m,Hello\n",
        encoding="utf-8",
    )
    return str(folder)


def test_clicking_a_key_opens_the_code_tab(tmp_path, qapp):
    folder = write_shared_key_folder(tmp_path)
    page = PdaEditorPage()
    names = page.load_local_folder(folder)
    page.cmb_file.setCurrentIndex(names.index("PDA.yaml"))
    tree = page.pda_view.tree
    tree.setCurrentItem(child_item(tree, 0, 0))
    form = page.pda_view.form
    title = field_row(form, "ChapterTitle")
    box = cell(form, title, 2)
    assert isinstance(box, ClickableLabel)
    before = page.code_editor.toPlainText()
    original = page.original_text
    box.clicked.emit()
    assert page.view_stack.currentIndex() == 1
    assert page.cmb_file.currentText() == "PDA.yaml"
    cursor = page.code_editor.textCursor()
    line = cursor.block().text()
    assert "ChapterTitle: pda_a" in line
    assert cursor.blockNumber() == 2
    assert page.code_editor.toPlainText() == before
    assert page.original_text == original
    page.deleteLater()


def test_clicking_a_shared_key_stays_in_node(tmp_path, qapp):
    folder = write_shared_key_folder(tmp_path)
    page = PdaEditorPage()
    names = page.load_local_folder(folder)
    page.cmb_file.setCurrentIndex(names.index("PDA.yaml"))
    tree = page.pda_view.tree

    ## Chapter b is the second child of FAQ
    tree.setCurrentItem(child_item(tree, 0, 1))
    form = page.pda_view.form
    row = field_row(form, "Description")
    box = cell(form, row, 2)
    assert isinstance(box, ClickableLabel)
    box.clicked.emit()
    cursor = page.code_editor.textCursor()
    line = cursor.block().text()
    assert "Description: pda_shared" in line
    assert cursor.blockNumber() == 7
    page.deleteLater()


def test_clicking_a_key_opens_yaml_from_csv(tmp_path, qapp):
    folder = write_shared_key_folder(tmp_path)
    page = PdaEditorPage()
    names = page.load_local_folder(folder)
    page.cmb_file.setCurrentIndex(names.index("PDA.csv"))
    tree = page.pda_view.tree
    tree.setCurrentItem(child_item(tree, 0, 0))
    form = page.pda_view.form
    title = field_row(form, "ChapterTitle")
    box = cell(form, title, 2)
    assert isinstance(box, ClickableLabel)
    box.clicked.emit()
    assert page.cmb_file.currentText() == "PDA.yaml"
    assert page.view_stack.currentIndex() == 1
    cursor = page.code_editor.textCursor()
    assert "ChapterTitle: pda_a" in cursor.block().text()
    page.deleteLater()

# endregion

# region File dropdown

def test_file_dropdown_keeps_the_chosen_name(tmp_path, qapp):
    folder = write_pda_folder(tmp_path)
    page = PdaEditorPage()
    names = page.load_local_folder(folder)
    assert page.cmb_file.currentIndex() == -1
    page.cmb_file.setCurrentIndex(names.index("PDA.yaml"))
    qapp.processEvents()
    assert page.cmb_file.currentText() == "PDA.yaml"
    assert page.cmb_file.currentIndex() == names.index("PDA.yaml")
    assert page.cmb_file.placeholderText() == ""
    page.cmb_file.setCurrentIndex(names.index("PDA.csv"))
    qapp.processEvents()
    assert page.cmb_file.currentText() == "PDA.csv"
    assert page.cmb_file.currentIndex() == names.index("PDA.csv")
    page.deleteLater()


def test_file_dropdown_is_tall_enough_for_the_name(qapp):
    page = PdaEditorPage()
    assert page.cmb_file.minimumWidth() == 280
    assert page.cmb_file.minimumHeight() == 36
    assert page.cmb_file.maximumHeight() == 36
    page.deleteLater()

# endregion


# region Mission Editor

def test_mission_button_starts_disabled(qapp):
    page = PdaEditorPage()
    assert page.btn_mission.text() == "MISSION EDITOR"
    assert not page.btn_mission.isEnabled()
    parent = not_none(page.btn_save.parentWidget())
    layout = not_none(parent.layout())
    widgets = []
    for i in range(layout.count()):
        item = layout.itemAt(i)
        widget = item.widget() if item is not None else None
        if widget is not None:
            widgets.append(widget)
    assert widgets.index(page.btn_save) < widgets.index(page.btn_mission)
    assert widgets.index(page.btn_mission) < widgets.index(page.btn_upload)
    close_page(page, qapp)


def test_opening_a_file_enables_the_mission_button(tmp_path, qapp):
    folder = write_pda_folder(tmp_path)
    page = PdaEditorPage()
    names = page.load_local_folder(folder)
    assert not page.btn_mission.isEnabled()
    page.cmb_file.setCurrentIndex(names.index("PDA.yaml"))
    assert page.btn_mission.isEnabled()
    close_page(page, qapp)


def test_mission_button_opens_the_editor(tmp_path, qapp):
    folder = write_pda_folder(tmp_path)
    page = PdaEditorPage()
    names = page.load_local_folder(folder)
    page.cmb_file.setCurrentIndex(names.index("PDA.yaml"))
    page.btn_mission.click()
    qapp.processEvents()
    dialog = not_none(page.mission_editor)
    assert isinstance(dialog, MissionEditor)
    assert dialog.isVisible()
    assert dialog.pda_view.names.get("pda_a") == "Alpha"
    assert dialog.pda_view.chapters[0]["ChapterTitle"] == "pda_a"
    assert dialog.lbl_scenario.text() == "pda"
    assert dialog.txt_creator.text() == "Zero-G Forge"
    close_page(page, qapp)


def test_mission_edit_updates_the_code_tab(tmp_path, qapp):
    folder = write_two_chapter_folder(tmp_path)
    page = PdaEditorPage()
    names = page.load_local_folder(folder)
    page.cmb_file.setCurrentIndex(names.index("PDA.yaml"))
    page.btn_mission.click()
    qapp.processEvents()
    dialog = not_none(page.mission_editor)
    tree = dialog.pda_view.tree
    tree.setCurrentItem(child_item(tree, 0, 0))
    form = dialog.pda_view.form
    cat = field_row(form, "Category")
    box = combo(form, cat, 1)
    box.setCurrentText("Tutorial")
    text = page.code_editor.toPlainText()
    assert "    Category: Tutorial\n" in text
    assert text.startswith("# keep this comment\n")
    assert "Category: FAQ" in page.original_text
    assert "Category: Tutorial" not in page.original_text
    close_page(page, qapp)


def test_mission_key_click_keeps_the_dialog_open(tmp_path, qapp):
    folder = write_pda_folder(tmp_path)
    page = PdaEditorPage()
    names = page.load_local_folder(folder)
    page.cmb_file.setCurrentIndex(names.index("PDA.yaml"))
    page.btn_mission.click()
    qapp.processEvents()
    dialog = not_none(page.mission_editor)
    tree = dialog.pda_view.tree
    tree.setCurrentItem(child_item(tree, 0, 0))
    form = dialog.pda_view.form
    title = field_row(form, "ChapterTitle")
    box = cell(form, title, 2)
    assert isinstance(box, ClickableLabel)
    box.clicked.emit()
    qapp.processEvents()
    assert dialog.isVisible()
    assert page.view_stack.currentIndex() == 1
    assert page.cmb_file.currentText() == "PDA.yaml"
    cursor = page.code_editor.textCursor()
    assert "ChapterTitle: pda_a" in cursor.block().text()
    close_page(page, qapp)


def test_close_hides_the_mission_editor(tmp_path, qapp):
    folder = write_pda_folder(tmp_path)
    page = PdaEditorPage()
    names = page.load_local_folder(folder)
    page.cmb_file.setCurrentIndex(names.index("PDA.yaml"))
    page.btn_mission.click()
    qapp.processEvents()
    dialog = not_none(page.mission_editor)
    dialog.btn_close.click()
    qapp.processEvents()
    assert not dialog.isVisible()
    page.btn_mission.click()
    qapp.processEvents()
    assert page.mission_editor is dialog
    assert dialog.isVisible()
    close_page(page, qapp)

# endregion
