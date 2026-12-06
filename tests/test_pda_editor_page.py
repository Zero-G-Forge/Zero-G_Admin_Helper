## ==========================================
## TEST: tests/test_pda_editor_page.py
## DESCRIPTION: Checks that PdaEditorPage has VIEW and CODE tabs, starts on VIEW, and loads the chapter tree when a PDA folder is opened.
## A VIEW edit of a plain field is copied into the CODE tab YAML, but not into an open CSV.
## Clicking a key box asks where to show it: the CSV tab at that row, or PDA.yaml in the CODE tab at that key line.
## The file dropdown keeps the chosen file name visible after you pick one.
## The MISSION EDITOR button opens a pop-up that reuses the VIEW tree and form. Nothing is written to disk until SAVE.
## A CSV tab shows PDA.csv. SAVE writes a changed CSV tab as a local edited copy, with a backup.
## A finished text box in the form is copied into the CSV text.
## The chapter search finds words inside a chapter, in the CODE list and in the VIEW tree.
## SAVE keeps the open file's hidden BOM. Typing in the CSV tab updates the VIEW names. CHANGES PREVIEW lists PDA.csv changes too.
## A VIEW edit inside a block, such as RepeatConditions > NumRepeats, changes just that line in the CODE tab. VIEW is read from the CODE tab text.
## A reward Count edit changes just that line too, and so does an Ops part edit, which keeps the quotes.
## So does a Names item inside ChapterActivation.
## A StatChange Sign change rewrites just the StatChange line.
## The + and - list buttons add or remove one item line in the CODE tab.
## Ctrl+F opens a Find bar on the CODE and CSV tabs. On VIEW it focuses the chapter filter.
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

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication, QComboBox, QLabel, QLineEdit, QPushButton, QSpinBox

from features.pda_editor.mission_editor import MissionEditor
from features.pda_editor.pda_editor_page import PdaEditorPage
from features.pda_editor.pda_form import TextRow
from features.pda_editor.pda_yaml_highlighter import PdaCsvHighlighter
from features.shared.clickable_label import ClickableLabel
from features.shared import zah_backups
from features.shared.qt_types import not_none
from features.pda_editor.pda_view import PdaView

# endregion


# region Helpers

@pytest.fixture
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def yaml_key_choice(monkeypatch):
    """A clicked key box opens a menu, which waits for a mouse click. Unless a test says otherwise, the answer is Show in YAML, as a click always was."""
    monkeypatch.setattr(PdaEditorPage, "_ask_key_target", lambda self: "yaml")


@pytest.fixture(autouse=True)
def backups_in_tmp(tmp_path, monkeypatch):
    """PDA.csv backups go in backups/ at the ZAH root. Tests use a temporary root, so the real backups/ folder is never touched."""
    monkeypatch.setattr(zah_backups, "ZAH_ROOT", str(tmp_path))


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
    (folder / "PDA.csv").write_text("KEY,English\npda_a,Alpha\n", encoding="utf-8")
    return str(folder)


## The fake scenario: the raw PDA.csv (CRLF, no BOM), the same text with one edit, and the PDA.yaml next to it.
CSV_RAW = b"KEY,English\r\npda_a,Alpha\r\n"
NEW_TEXT = "KEY,English\npda_a,Alpha 2\n"
YAML_TEXT = ("Chapters:\n  - ChapterTitle: pda_a\n    Category: FAQ\n")


def saved(folder, where="_edits"):
    """A PDA.csv of the fake scenario: in _edits, in _backups, or the downloaded copy when where is empty."""
    path = folder / where / "scenario" / "Extras" / "PDA"
    return path / "PDA.csv"


def open_server_page(tmp_path, raw=CSV_RAW):
    """A page opened on a fake downloaded scenario folder, so SAVE has somewhere to write. Returns the page and the folder."""
    folder = tmp_path / "dl"
    pda = folder / "scenario" / "Extras" / "PDA"
    pda.mkdir(parents=True)
    yaml_file = pda / "PDA.yaml"
    yaml_file.write_text(YAML_TEXT, encoding="utf-8")
    (pda / "PDA.csv").write_bytes(raw)
    page = PdaEditorPage()
    page.server_folder = str(folder)
    page.cmb_file.blockSignals(True)
    page.cmb_file.clear()
    for name in ("PDA.yaml", "PDA.csv"):
        entry = {"root": "scenario", "label": name, "path": "Extras/PDA/" + name, "full": str(pda / name)}
        page.cmb_file.addItem(name, entry)
    page.cmb_file.setCurrentIndex(-1)
    page.cmb_file.blockSignals(False)
    page.cmb_file.setEnabled(True)
    page.cmb_file.setCurrentIndex(0)
    return page, folder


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


def close_page(page, qapp):
    """Hide the Mission Editor, then drop the page, so Qt teardown stays safe."""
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
    """Two FAQ chapters, so we can check that only the edited one changes."""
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
    (folder / "PDA.csv").write_text("KEY,English\npda_a,Alpha\npda_b,Beta\n", encoding="utf-8")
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
    """Two chapters share one key, so a click must stay in the selected node."""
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


# region CSV tab

def test_csv_tab_shows_the_csv_text(tmp_path, qapp):
    folder = write_pda_folder(tmp_path)
    page = PdaEditorPage()
    names = page.load_local_folder(folder)
    page.cmb_file.setCurrentIndex(names.index("PDA.yaml"))
    page.view_buttons["csv"].click()
    assert page.view_stack.currentIndex() == 2
    assert page.view_buttons["csv"].isChecked()
    assert page.lbl_view_title is not None
    assert page.lbl_view_title.text() == "CSV"
    text = page.csv_editor.toPlainText()
    assert text == "KEY,English\npda_a,Alpha\n"
    assert isinstance(page.csv_editor.highlighter, PdaCsvHighlighter)
    page.deleteLater()


def test_csv_tab_is_empty_without_a_csv(tmp_path, qapp):
    folder = tmp_path / "yaml_only"
    folder.mkdir()
    yaml_file = folder / "PDA.yaml"
    yaml_file.write_text(YAML_TEXT, encoding="utf-8")
    page = PdaEditorPage()
    names = page.load_local_folder(str(folder))
    page.cmb_file.setCurrentIndex(names.index("PDA.yaml"))
    assert page.csv_editor.toPlainText() == ""
    assert page.csv_entry is None
    page.deleteLater()


def test_csv_target_follows_the_open_file(tmp_path, qapp):
    folder = write_pda_folder(tmp_path)
    page = PdaEditorPage()
    names = page.load_local_folder(folder)
    page.cmb_file.setCurrentIndex(names.index("PDA.yaml"))
    assert page._csv_target() is page.csv_editor
    page.cmb_file.setCurrentIndex(names.index("PDA.csv"))
    assert page._csv_target() is page.code_editor
    page.deleteLater()


def test_the_view_names_come_from_the_csv(tmp_path, qapp):
    page, folder = open_server_page(tmp_path)
    assert page.pda_view.names == {"pda_a": "Alpha"}
    assert page.csv_entry is not None
    assert page.csv_entry["path"] == "Extras/PDA/PDA.csv"
    page.deleteLater()


def test_save_writes_a_changed_csv_tab(tmp_path, qapp):
    page, folder = open_server_page(tmp_path)
    page.csv_editor.setPlainText(NEW_TEXT)
    page.btn_save.click()
    assert saved(folder).read_bytes() == NEW_TEXT.replace("\n", "\r\n").encode()

    ## The downloaded copy is never changed.
    assert saved(folder, "").read_bytes() == CSV_RAW

    ## The backup is in backups/, mirroring the path of the downloaded copy inside the (test) ZAH root. Nothing goes in _backups.
    backups = tmp_path / "backups" / "dl" / "scenario" / "Extras" / "PDA"
    assert len(list(backups.glob("PDA.csv.*.bak"))) == 1
    assert not saved(folder, "_backups").exists()
    assert list(saved(folder, "_backups").parent.glob("PDA.csv*")) == []
    assert "Saved PDA.csv" in page.lbl_backup.text()
    assert page.csv_original == NEW_TEXT
    page.deleteLater()


def test_yaml_save_backups_go_in_backups_and_leave_old_backups_alone(tmp_path, qapp):
    page, folder = open_server_page(tmp_path)
    old = folder / "_backups" / "scenario" / "Extras" / "PDA" / "PDA.yaml.20200101-000000.bak"
    old.parent.mkdir(parents=True)
    old.write_text("keep me", encoding="utf-8")
    page.code_editor.setPlainText(YAML_TEXT.replace("FAQ", "Tutorial"))
    page.btn_save.click()
    first = tmp_path / "backups" / "dl" / "scenario" / "Extras" / "PDA"
    assert len(list(first.glob("PDA.yaml.*.bak"))) == 1
    assert old.read_text(encoding="utf-8") == "keep me"
    for word in ("SoloMission", "JourneyBook", "Tutorial"):
        page.code_editor.setPlainText(YAML_TEXT.replace("FAQ", word))
        page.btn_save.click()
    edits = tmp_path / "backups" / "dl" / "_edits" / "scenario" / "Extras" / "PDA"
    kept = sorted(edits.glob("PDA.yaml.*.bak"))
    assert len(kept) == 2
    assert list((folder / "_backups").rglob("PDA.yaml*.bak")) == [old]
    page.deleteLater()


def test_csv_saves_keep_only_the_newest_two_backups(tmp_path, qapp):
    page, folder = open_server_page(tmp_path)
    for word in ("Two", "Three", "Four", "Five"):
        page.csv_editor.setPlainText("KEY,English\npda_a," + word + "\n")
        page.btn_save.click()

    ## The later saves back up the edited copy, in the mirrored _edits folder.
    edits = tmp_path / "backups" / "dl" / "_edits" / "scenario" / "Extras" / "PDA"
    kept = sorted(edits.glob("PDA.csv.*.bak"))
    assert len(kept) == 2
    texts = [path.read_bytes() for path in kept]
    assert texts == [b"KEY,English\r\npda_a,Three\r\n", b"KEY,English\r\npda_a,Four\r\n"]
    page.deleteLater()


def test_save_leaves_an_unchanged_csv_alone(tmp_path, qapp):
    page, folder = open_server_page(tmp_path)
    page.btn_save.click()
    assert not saved(folder).exists()
    page.deleteLater()


def test_save_keeps_the_bom_and_line_ends(tmp_path, qapp):
    raw = b"\xef\xbb\xbfKEY,English\r\npda_a,Alpha\r\n"
    page, folder = open_server_page(tmp_path, raw)
    text = page.csv_editor.toPlainText()
    text = text.replace("Alpha", "Alpha 2")
    page.csv_editor.setPlainText(text)
    page.btn_save.click()
    want = raw.replace(b"Alpha", b"Alpha 2")
    assert saved(folder).read_bytes() == want
    page.deleteLater()


def test_a_saved_csv_edit_shows_when_reopened(tmp_path, qapp):
    page, folder = open_server_page(tmp_path)
    page.csv_editor.setPlainText(NEW_TEXT)
    page.btn_save.click()
    page.cmb_file.setCurrentIndex(-1)
    page.cmb_file.setCurrentIndex(0)
    assert page.csv_editor.toPlainText() == NEW_TEXT
    assert page.pda_view.names == {"pda_a": "Alpha 2"}
    page.deleteLater()

# endregion


# region Open notes (BOM, CSV typing, CHANGES PREVIEW)

def test_save_keeps_the_bom_of_the_open_yaml(tmp_path, qapp):
    page, folder = open_server_page(tmp_path)
    entry = page.current_entry
    assert entry is not None
    with open(entry["full"], "wb") as handle:
        handle.write(b"\xef\xbb\xbf" + YAML_TEXT.encode())

    ## Pick the file again, so the page reads the new bytes.
    page.cmb_file.setCurrentIndex(-1)
    page.cmb_file.setCurrentIndex(0)
    assert page.code_bom == "\ufeff"
    page.code_editor.setPlainText(page.code_editor.toPlainText().replace("FAQ", "Tutorial"))
    page.btn_save.click()
    path = folder / "_edits" / "scenario" / "Extras" / "PDA" / "PDA.yaml"
    data = path.read_bytes()
    assert data.startswith(b"\xef\xbb\xbf")
    assert data.count(b"\xef\xbb\xbf") == 1
    assert b"Category: Tutorial" in data
    page.deleteLater()


def test_a_file_without_a_bom_gets_none(tmp_path, qapp):
    page, folder = open_server_page(tmp_path)
    assert page.code_bom == ""
    assert page._disk_text("abc") == "abc"
    page.deleteLater()


def test_typing_in_the_csv_tab_updates_the_view(tmp_path, qapp):
    folder = write_pda_folder(tmp_path)
    page = PdaEditorPage()
    names = page.load_local_folder(folder)
    page.cmb_file.setCurrentIndex(names.index("PDA.yaml"))
    page.csv_editor.setPlainText("KEY,English\npda_a,Gamma\n")

    ## The names wait for a short pause in the typing.
    assert page.csv_names_timer.isActive()
    page._refresh_csv_names()
    assert page.pda_view.names["pda_a"] == "Gamma"
    chapter = page.lst_chapters.item(0)
    assert chapter is not None
    assert chapter.text() == "Gamma"
    item = child_item(page.pda_view.tree, 0, 0)
    assert item.data(0, Qt.ItemDataRole.AccessibleTextRole) == "Gamma"
    page.deleteLater()


def test_typing_in_the_yaml_does_not_read_the_csv(tmp_path, qapp):
    folder = write_pda_folder(tmp_path)
    page = PdaEditorPage()
    names = page.load_local_folder(folder)
    page.cmb_file.setCurrentIndex(names.index("PDA.yaml"))
    page.csv_names_timer.stop()
    page.code_editor.setPlainText(page.code_editor.toPlainText() + "\n")
    assert not page.csv_names_timer.isActive()
    page.deleteLater()


def test_changes_preview_lists_csv_changes(tmp_path, qapp):
    page, folder = open_server_page(tmp_path)
    page.csv_editor.setPlainText(NEW_TEXT)
    page._refresh_changes()
    shown = page.txt_changes.toPlainText()
    assert "PDA.csv: 1 line(s) added, 1 line(s) removed" in shown
    assert "+pda_a,Alpha 2" in shown
    page.deleteLater()


def test_changes_preview_without_csv_changes_is_as_before(tmp_path, qapp):
    page, folder = open_server_page(tmp_path)
    page._refresh_changes()
    assert page.txt_changes.toPlainText() == ""
    page.deleteLater()

# endregion


# region Blocks

REPEAT_YAML = ("Chapters:\n  - ChapterTitle: pda_a\n    Category: FAQ\n    RepeatConditions:\n      NumRepeats: 1\n      Delay: 720\n")


def test_a_block_edit_changes_one_yaml_line(tmp_path, qapp):
    folder = write_pda_folder(tmp_path)
    with open(os.path.join(folder, "PDA.yaml"), "w", encoding="utf-8") as handle:
        handle.write(REPEAT_YAML)
    page = PdaEditorPage()
    names = page.load_local_folder(folder)
    page.cmb_file.setCurrentIndex(names.index("PDA.yaml"))
    tree = page.pda_view.tree
    tree.setCurrentItem(child_item(tree, 0, 0))
    form = page.pda_view.form
    item = form.grid.itemAtPosition(field_row(form, "    NumRepeats"), 1)
    assert item is not None
    box = item.widget()
    assert isinstance(box, QSpinBox)
    box.setValue(4)
    box.editingFinished.emit()
    assert page.code_editor.toPlainText() == REPEAT_YAML.replace("NumRepeats: 1", "NumRepeats: 4")
    page.deleteLater()


REWARD_YAML = ("Chapters:\n  - ChapterTitle: pda_a\n    Category: FAQ\n    Rewards:\n      - Type: UP\n        Count: 1\n"
               "      - Item: ExplorerToken  # token\n        Count: 2\n")


def test_a_reward_count_edit_changes_one_yaml_line(tmp_path, qapp):
    folder = write_pda_folder(tmp_path)
    with open(os.path.join(folder, "PDA.yaml"), "w", encoding="utf-8") as handle:
        handle.write(REWARD_YAML)
    page = PdaEditorPage()
    names = page.load_local_folder(folder)
    page.cmb_file.setCurrentIndex(names.index("PDA.yaml"))
    tree = page.pda_view.tree
    tree.setCurrentItem(child_item(tree, 0, 0))
    form = page.pda_view.form

    ## The second reward's Count is the last Count row.
    rows = [row for row in range(form.row) if cell(form, row, 0).text() == "        Count"]
    item = form.grid.itemAtPosition(rows[-1], 1)
    assert item is not None
    box = item.widget()
    assert isinstance(box, QSpinBox)
    box.setValue(7)
    box.editingFinished.emit()
    assert page.code_editor.toPlainText() == REWARD_YAML.replace("Count: 2", "Count: 7")
    page.deleteLater()


OPS_YAML = ("Chapters:\n  - ChapterTitle: pda_a\n    Category: FAQ\n    OnActivatePlayfieldOps:\n      - 'SignalStructure: Medic Bay;MBoom;true'\n")


def test_an_ops_part_edit_changes_one_yaml_line(tmp_path, qapp):
    folder = write_pda_folder(tmp_path)
    with open(os.path.join(folder, "PDA.yaml"), "w", encoding="utf-8") as handle:
        handle.write(OPS_YAML)
    page = PdaEditorPage()
    names = page.load_local_folder(folder)
    page.cmb_file.setCurrentIndex(names.index("PDA.yaml"))
    tree = page.pda_view.tree
    tree.setCurrentItem(child_item(tree, 0, 0))
    form = page.pda_view.form
    item = form.grid.itemAtPosition(field_row(form, "        SignalName"), 1)
    assert item is not None
    box = item.widget()
    assert isinstance(box, QLineEdit)
    box.setText("MBoom2")
    box.editingFinished.emit()
    assert page.code_editor.toPlainText() == OPS_YAML.replace("MBoom", "MBoom2")
    page.deleteLater()


ACTIVATION_YAML = ("Chapters:\n  - ChapterTitle: pda_a\n    Category: FAQ\n    ChapterActivation:   # start here\n      - Check: StarClassEntered\n"
                   "        Names:\n          - ZiraxHomeSystem\n        NoSkip: 'true'\n")


def test_a_chapter_activation_name_edit_changes_one_yaml_line(tmp_path, qapp):
    folder = write_pda_folder(tmp_path)
    with open(os.path.join(folder, "PDA.yaml"), "w", encoding="utf-8") as handle:
        handle.write(ACTIVATION_YAML)
    page = PdaEditorPage()
    names = page.load_local_folder(folder)
    page.cmb_file.setCurrentIndex(names.index("PDA.yaml"))
    tree = page.pda_view.tree
    tree.setCurrentItem(child_item(tree, 0, 0))
    form = page.pda_view.form
    item = form.grid.itemAtPosition(field_row(form, "            #1"), 1)
    assert item is not None
    box = item.widget()
    assert isinstance(box, QLineEdit)
    box.setText("Sol")
    box.editingFinished.emit()
    item = form.grid.itemAtPosition(field_row(form, "        NoSkip"), 1)
    assert item is not None
    choice = item.widget()
    assert isinstance(choice, QComboBox)
    choice.setCurrentText("false")
    assert page.code_editor.toPlainText() == ACTIVATION_YAML.replace("ZiraxHomeSystem", "Sol").replace("'true'", "'false'")
    page.deleteLater()


STAT_YAML = ("Chapters:\n  - ChapterTitle: pda_a\n    Category: FAQ\n    StatChange: Food < 100\n    PlayerLevel: 1\n")


def test_a_stat_change_edit_changes_one_yaml_line(tmp_path, qapp):
    folder = write_pda_folder(tmp_path)
    with open(os.path.join(folder, "PDA.yaml"), "w", encoding="utf-8") as handle:
        handle.write(STAT_YAML)
    page = PdaEditorPage()
    names = page.load_local_folder(folder)
    page.cmb_file.setCurrentIndex(names.index("PDA.yaml"))
    tree = page.pda_view.tree
    tree.setCurrentItem(child_item(tree, 0, 0))
    form = page.pda_view.form
    item = form.grid.itemAtPosition(field_row(form, "    Sign"), 1)
    assert item is not None
    box = item.widget()
    assert isinstance(box, QComboBox)
    box.setCurrentText(">=")
    assert page.code_editor.toPlainText() == STAT_YAML.replace("Food < 100", "Food >= 100")
    page.deleteLater()


LIST_YAML = ("Chapters:\n  - ChapterTitle: pda_a\n    Category: FAQ\n    PlayfieldTypes:\n      - 'Planet'\n    PlayerLevel: 1\n")


def test_list_buttons_add_and_remove_yaml_lines(tmp_path, qapp):
    folder = write_pda_folder(tmp_path)
    with open(os.path.join(folder, "PDA.yaml"), "w", encoding="utf-8") as handle:
        handle.write(LIST_YAML)
    page = PdaEditorPage()
    names = page.load_local_folder(folder)
    page.cmb_file.setCurrentIndex(names.index("PDA.yaml"))
    tree = page.pda_view.tree
    tree.setCurrentItem(child_item(tree, 0, 0))
    form = page.pda_view.form
    item = form.grid.itemAtPosition(field_row(form, "PlayfieldTypes"), 1)
    assert item is not None
    plus = item.widget()
    assert isinstance(plus, QPushButton)
    plus.click()
    assert page.code_editor.toPlainText() == LIST_YAML.replace("      - 'Planet'\n", "      - 'Planet'\n      - 'Planet'\n")
    item = form.grid.itemAtPosition(field_row(form, "    #1"), 3)
    assert item is not None
    minus = item.widget()
    assert isinstance(minus, QPushButton)
    minus.click()
    assert page.code_editor.toPlainText() == LIST_YAML
    page.deleteLater()


def test_ctrl_f_opens_find_on_code_and_csv_and_focuses_the_view_filter(tmp_path, qapp):
    page, folder = open_server_page(tmp_path)

    ## isHidden is the bar's own flag. isVisible is also False when the page itself has not been shown.
    assert page.code_find.isHidden() is True
    page._on_view_clicked("code")
    page.find_shortcut.activated.emit()
    assert page.code_find.isHidden() is False
    page.code_find.box.setText("ChapterTitle")
    assert "ChapterTitle" in page.code_editor.textCursor().selectedText()
    page.code_find.close_bar()
    assert page.code_find.isHidden() is True

    page._on_view_clicked("csv")
    page.find_shortcut.activated.emit()
    assert page.csv_find.isHidden() is False
    page.csv_find.box.setText("English")
    assert page.csv_editor.textCursor().selectedText() == "English"
    page.csv_find.close_bar()

    page._on_view_clicked("view")
    page.pda_view.filter_box.setText("was selected")
    page.find_shortcut.activated.emit()
    assert page.code_find.isHidden() is True
    assert page.csv_find.isHidden() is True
    assert page.pda_view.filter_box.selectedText() == "was selected"
    close_page(page, qapp)


def test_view_is_read_from_the_code_tab(tmp_path, qapp):
    page, folder = open_server_page(tmp_path)
    edits = folder / "_edits" / "scenario" / "Extras" / "PDA"
    edits.mkdir(parents=True)
    (edits / "PDA.yaml").write_text(YAML_TEXT.replace("FAQ", "Tutorial"), encoding="utf-8")

    ## Pick the file again: CODE shows the saved edit, and VIEW follows it.
    page.cmb_file.setCurrentIndex(-1)
    page.cmb_file.setCurrentIndex(0)
    assert "Category: Tutorial" in page.code_editor.toPlainText()
    assert page.pda_view.chapters[0]["Category"] == "Tutorial"
    page.deleteLater()

# endregion


# region Text edits

BETA = "KEY,English\npda_a,Beta\n"


def text_box(form, field):
    """The edit box of a key row, such as ChapterTitle."""
    row = field_row(form, field)
    item = form.grid.itemAtPosition(row, 1)
    assert item is not None
    widget = item.widget()
    assert isinstance(widget, TextRow)
    return widget.box


def test_editing_a_text_row_changes_the_csv(tmp_path, qapp):
    folder = write_pda_folder(tmp_path)
    page = PdaEditorPage()
    names = page.load_local_folder(folder)
    page.cmb_file.setCurrentIndex(names.index("PDA.yaml"))
    tree = page.pda_view.tree
    tree.setCurrentItem(child_item(tree, 0, 0))
    box = text_box(page.pda_view.form, "ChapterTitle")
    box.setPlainText("Beta")
    box.finish()
    assert page.csv_editor.toPlainText() == BETA
    assert page.pda_view.names["pda_a"] == "Beta"
    chapter = page.lst_chapters.item(0)
    assert chapter is not None
    assert chapter.text() == "Beta"

    ## Nothing counts as saved yet.
    assert page.csv_original == "KEY,English\npda_a,Alpha\n"
    page.deleteLater()


def test_editing_an_open_csv_changes_code_tab(tmp_path, qapp):
    folder = write_pda_folder(tmp_path)
    page = PdaEditorPage()
    names = page.load_local_folder(folder)
    page.cmb_file.setCurrentIndex(names.index("PDA.csv"))
    tree = page.pda_view.tree
    tree.setCurrentItem(child_item(tree, 0, 0))
    box = text_box(page.pda_view.form, "ChapterTitle")
    box.setPlainText("Beta")
    box.finish()
    assert page.code_editor.toPlainText() == BETA
    page.deleteLater()


def test_a_text_edit_is_saved_with_save(tmp_path, qapp):
    page, folder = open_server_page(tmp_path)
    tree = page.pda_view.tree
    tree.setCurrentItem(child_item(tree, 0, 0))
    box = text_box(page.pda_view.form, "ChapterTitle")
    box.setPlainText("Beta")
    box.finish()
    page.btn_save.click()
    want = b"KEY,English\r\npda_a,Beta\r\n"
    assert saved(folder).read_bytes() == want
    assert saved(folder, "").read_bytes() == CSV_RAW
    page.deleteLater()


def test_a_mission_text_edit_reaches_the_csv(tmp_path, qapp):
    folder = write_pda_folder(tmp_path)
    page = PdaEditorPage()
    names = page.load_local_folder(folder)
    page.cmb_file.setCurrentIndex(names.index("PDA.yaml"))
    page.btn_mission.click()
    qapp.processEvents()
    dialog = not_none(page.mission_editor)
    tree = dialog.pda_view.tree
    tree.setCurrentItem(child_item(tree, 0, 0))
    box = text_box(dialog.pda_view.form, "ChapterTitle")
    box.setPlainText("Beta")
    box.finish()
    assert page.csv_editor.toPlainText() == BETA
    assert page.pda_view.names["pda_a"] == "Beta"
    close_page(page, qapp)

# endregion


# region Chapter search

def write_search_folder(tmp_path):
    """Chapter A has a description with its own text."""
    folder = tmp_path / "search"
    folder.mkdir()
    (folder / "PDA.yaml").write_text(
        "Chapters:\n"
        "  - ChapterTitle: pda_a\n"
        "    Category: FAQ\n"
        "    Description: pda_d\n"
        "  - ChapterTitle: pda_b\n"
        "    Category: FAQ\n",
        encoding="utf-8")
    (folder / "PDA.csv").write_text("KEY,English\npda_a,Alpha\npda_b,Beta\npda_d,Hidden words here\n", encoding="utf-8")
    return str(folder)


def open_search_page(tmp_path):
    page = PdaEditorPage()
    folder = write_search_folder(tmp_path)
    names = page.load_local_folder(folder)
    page.cmb_file.setCurrentIndex(names.index("PDA.yaml"))
    return page


def hidden_rows(page):
    """Which CODE tab list rows are hidden, in order."""
    rows = []
    for row in range(page.lst_chapters.count()):
        item = not_none(page.lst_chapters.item(row))
        rows.append(item.isHidden())
    return rows


def test_search_finds_text_inside_a_chapter(tmp_path, qapp):
    page = open_search_page(tmp_path)
    page.txt_chapter_search.setText("hidden words")
    assert hidden_rows(page) == [False, True]
    page.txt_chapter_search.setText("")
    assert hidden_rows(page) == [False, False]
    page.deleteLater()


def test_search_finds_the_chapter_of_a_key(tmp_path, qapp):
    page = open_search_page(tmp_path)
    page.txt_chapter_search.setText("pda_d")
    assert hidden_rows(page) == [False, True]
    page.deleteLater()


def test_search_needs_every_word(tmp_path, qapp):
    page = open_search_page(tmp_path)
    page.txt_chapter_search.setText("alpha hidden")
    assert hidden_rows(page) == [False, True]
    page.txt_chapter_search.setText("alpha zzz")
    assert hidden_rows(page) == [True, True]
    page.deleteLater()


def test_a_search_typed_first_still_applies(tmp_path, qapp):
    page = PdaEditorPage()
    page.txt_chapter_search.setText("hidden")
    folder = write_search_folder(tmp_path)
    names = page.load_local_folder(folder)
    page.cmb_file.setCurrentIndex(names.index("PDA.yaml"))
    assert hidden_rows(page) == [False, True]
    page.deleteLater()


def test_search_finds_words_after_a_text_edit(tmp_path, qapp):
    page = open_search_page(tmp_path)
    tree = page.pda_view.tree
    tree.setCurrentItem(child_item(tree, 0, 1))
    box = text_box(page.pda_view.form, "ChapterTitle")
    box.setPlainText("Zebra crossing")
    box.finish()
    page.txt_chapter_search.setText("zebra")
    assert hidden_rows(page) == [True, False]
    page.deleteLater()


def test_the_view_trees_search_the_text(tmp_path, qapp):
    page = open_search_page(tmp_path)
    page.pda_view.filter_box.setText("hidden words")
    tree = page.pda_view.tree
    assert not child_item(tree, 0, 0).isHidden()
    assert child_item(tree, 0, 1).isHidden()
    page.btn_mission.click()
    qapp.processEvents()
    dialog = not_none(page.mission_editor)
    dialog.pda_view.filter_box.setText("hidden words")
    mission_tree = dialog.pda_view.tree
    assert not child_item(mission_tree, 0, 0).isHidden()
    assert child_item(mission_tree, 0, 1).isHidden()
    close_page(page, qapp)

# endregion


# region Key menu

def answer_with(page, monkeypatch, choice):
    """Make the key menu of this page answer with that choice."""
    monkeypatch.setattr(page, "_ask_key_target", lambda: choice)


def click_key(form, field="ChapterTitle"):
    """Click the key box of a row, such as ChapterTitle."""
    box = cell(form, field_row(form, field), 2)
    assert isinstance(box, ClickableLabel)
    box.clicked.emit()


def open_two_chapter_page(tmp_path):
    folder = write_two_chapter_folder(tmp_path)
    page = PdaEditorPage()
    names = page.load_local_folder(folder)
    page.cmb_file.setCurrentIndex(names.index("PDA.yaml"))
    tree = page.pda_view.tree
    tree.setCurrentItem(child_item(tree, 0, 1))
    return page, names


def test_the_key_menu_has_two_choices(qapp):
    page = PdaEditorPage()
    menu, show_csv, show_yaml = page._key_menu()
    assert not_none(show_csv).text() == "Show in CSV"
    assert not_none(show_yaml).text() == "Show in YAML"
    assert menu.actions() == [show_csv, show_yaml]
    page.deleteLater()


def test_a_key_click_asks_where_to_show_the_key(tmp_path, qapp, monkeypatch):
    page, names = open_two_chapter_page(tmp_path)
    asked = []

    def ask():
        asked.append(1)
        return "yaml"

    monkeypatch.setattr(page, "_ask_key_target", ask)
    click_key(page.pda_view.form)
    assert asked == [1]
    assert page.view_stack.currentIndex() == 1
    assert page.code_editor.textCursor().blockNumber() == 4
    page.deleteLater()


def test_show_in_csv_selects_the_row_on_the_csv_tab(tmp_path, qapp, monkeypatch):
    page, names = open_two_chapter_page(tmp_path)
    answer_with(page, monkeypatch, "csv")
    click_key(page.pda_view.form)
    assert page.view_stack.currentIndex() == 2
    cursor = page.csv_editor.textCursor()
    assert cursor.blockNumber() == 2
    assert cursor.selectedText() == "pda_b,Beta"
    page.deleteLater()


def test_show_in_csv_uses_the_code_tab_when_the_csv_is_open(tmp_path, qapp, monkeypatch):
    page, names = open_two_chapter_page(tmp_path)
    page.cmb_file.setCurrentIndex(names.index("PDA.csv"))
    tree = page.pda_view.tree
    tree.setCurrentItem(child_item(tree, 0, 0))
    answer_with(page, monkeypatch, "csv")
    click_key(page.pda_view.form)
    assert page.view_stack.currentIndex() == 1
    cursor = page.code_editor.textCursor()
    assert cursor.blockNumber() == 1
    assert cursor.selectedText() == "pda_a,Alpha"
    page.deleteLater()


def test_a_closed_menu_does_nothing(tmp_path, qapp, monkeypatch):
    page, names = open_two_chapter_page(tmp_path)
    answer_with(page, monkeypatch, "")
    click_key(page.pda_view.form)
    assert page.view_stack.currentIndex() == 0
    assert page.csv_editor.textCursor().blockNumber() == 0
    assert page.code_editor.textCursor().blockNumber() == 0
    page.deleteLater()


def test_a_mission_editor_key_click_can_show_in_csv(tmp_path, qapp, monkeypatch):
    page, names = open_two_chapter_page(tmp_path)
    answer_with(page, monkeypatch, "csv")
    page.btn_mission.click()
    qapp.processEvents()
    dialog = not_none(page.mission_editor)
    tree = dialog.pda_view.tree
    tree.setCurrentItem(child_item(tree, 0, 0))
    click_key(dialog.pda_view.form)
    assert page.view_stack.currentIndex() == 2
    picked = page.csv_editor.textCursor().selectedText()
    assert picked == "pda_a,Alpha"
    assert dialog.isVisible()
    close_page(page, qapp)

# endregion
