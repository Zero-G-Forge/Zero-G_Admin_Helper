## ==========================================
## ZERO-G ADMIN HELPER - PDA EDITOR PAGE
## Same layout as the ECF Editor (Ray, Nov 22, 2026):
## a toolbar (file picker, DOWNLOAD FOLDER, VALIDATE, CHANGES PREVIEW, SAVE, UPLOAD) across the top, VIEW / CODE tabs under it, and a backup line along the
## bottom.
## VIEW shows the chapter tree and field form; CODE shows the chapter list and the text editor.
## PDA files live on the server in Content/Scenarios/<scenario>/Extras/PDA (PDA.yaml plus its PDA.csv text).
## Download, edit, upload: edits only change the local copy until UPLOAD, which stays locked until Ray OKs that step.
## (Nov 22, 2026: the file dropdown now lists the .yaml and .csv files in the downloaded PDA folders, through load_server_files. With nothing downloaded it
## says how to download them.)
## The MISSION EDITOR button opens a pop-up that reuses the VIEW tree and form.
## Clicking a key box opens a small menu: Show in CSV, or Show in YAML.
## A CSV tab shows the PDA.csv text next to the open file.
## SAVE writes a changed CSV too, on this PC only.
## A finished English text box in the form is copied into the CSV text, in memory, until SAVE.
## The chapter search finds words in a chapter's text, not only its title, and needs every word.
## The file dropdown keeps the chosen file name visible after you pick one.
## Typing in the CSV tab updates the VIEW names a moment after you stop. CHANGES PREVIEW lists PDA.csv changes too. SAVE keeps the hidden BOM of the open
## file.
## The + and - buttons on a list in VIEW add or remove that item's line in the CODE tab YAML.
## Ctrl+F opens a Find bar on the CODE and CSV tabs (next, previous, Esc). On VIEW it focuses the chapter filter.
## ==========================================

# region Imports

import csv
import os
import re

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QCursor, QKeySequence, QShortcut, QTextCursor
from PyQt6.QtWidgets import (QWidget, QFrame, QLabel, QVBoxLayout, QHBoxLayout, QGridLayout,
                             QPushButton, QComboBox, QLineEdit, QListWidget, QListWidgetItem,
                             QPlainTextEdit, QSizePolicy, QDialog, QStackedWidget, QButtonGroup, QMessageBox, QMenu)

## The card and letter-spacing helpers are shared with the dashboard, so every page looks the same.
from features.dashboard.dashboard_page import make_card, spread_letters

## The same edited-copy and backup store that SAVE uses.
from features.server_files import edit_store

## PDA.csv backups go in backups/ at the ZAH root (Ray's rule), mirroring the file's path, newest 2 kept.
from features.shared.zah_backups import backup_copy

## The downloaded server files on this PC (never the local base game).
from features.server_files.local_files import NO_FILES_TEXT, current_scenario_folder, list_files

## VALIDATE, the real Changes Preview and SAVE (backup first), shared by both editors.
from features.shared.edit_tools import diff_counts, format_problems, has_errors, make_diff, validate_text
from features.shared.editor_actions import EditorActions, LOCAL_ONLY_TEXT

## The same code editor as the ECF Editor (line numbers, current line, brace matching), with YAML colours.
from features.ecf_editor.ecf_code_editor import EcfCodeEditor
from features.pda_editor.pda_yaml_highlighter import PdaCsvHighlighter, PdaYamlHighlighter

## VIEW tab: the splitter with the chapter tree and the field form.
from features.pda_editor.mission_editor import MissionEditor
from features.pda_editor.pda_data import (csv_key_line, csv_names, load_csv, load_yaml, search_matches, write_csv_field, write_yaml_field, yaml_key_line)
from features.pda_editor.pda_data import add_yaml_item, parse_yaml, remove_yaml_item, write_yaml_sub
from features.pda_editor.find_bar import FindBar
from features.pda_editor.pda_view import PdaView

## Qt calls that may return None, wrapped once.
from features.shared.qt_types import not_none

# endregion


# region Constants

## Tooltip for every button that isn't wired up yet.
LATER_TIP = "Coming in a later step."

## File types the dropdown lists from the downloaded PDA folder.
PDA_FILE_TYPES = (".yaml", ".csv")

## Where the PDA files sit inside a downloaded root (the game uses SharedData; older scenarios use Content).
PDA_FOLDERS = ("SharedData/Content/Extras/PDA", "Content/Extras/PDA", "Extras/PDA")

## Finds chapter lines like '  - ChapterTitle: pda_uW0W4W4' and keeps the title.
CHAPTER_PATTERN = re.compile(r"^\s*-\s*ChapterTitle:\s*(.+?)\s*$")

## The text file next to PDA.yaml: one row per text id (KEY) with a column per language.
PDA_TEXT_FILE = "PDA.csv"

## Game colour and style tags inside PDA text, e.g. [c][ff0000][b]READ FIRST[/b][-][/c] -> READ FIRST
STYLE_TAG_PATTERN = re.compile(r"\[/?[a-z]\]|\[[0-9a-fA-F]{6}\]|\[-\]")

## The two ways to look at the file: (key, tab text, card title).
VIEW_TABS = [("view", "VIEW", "VIEW"), ("code", "CODE", "CODE"), ("csv", "CSV", "CSV")]

# endregion


# region PdaEditorPage Class

## EditorActions comes first so its methods are found before QWidget's.
class PdaEditorPage(EditorActions, QWidget):

    # region Setup

    def __init__(self, parent=None):
        super().__init__(parent)

        ## Name that ZAH_main.css can use to style the page.
        self.setObjectName("PdaEditorPage")
        self.setup_widgets()

        ## The picked file: its server entry ({"root", "path", "full", "label"}) and the text it had when opened.
        self.current_entry = None
        self.original_text = ""

        ## PDA.csv next to the open file: its server entry (or None), and the text it had when it was opened or last saved. The text itself lives in
        ## csv_editor. Qt drops the hidden BOM from an editor, so csv_bom keeps it aside for SAVE.
        self.csv_entry = None
        self.csv_original = ""
        self.csv_bom = ""

        ## The downloaded PDA.csv text (no BOM), so CHANGES PREVIEW can show what the CSV tab changed.
        self.csv_download_text = ""

        ## The hidden BOM at the start of the open file, if it had one. utf-8-sig and Qt both drop it, so SAVE and UPLOAD put it back (EditorActions).
        self.code_bom = ""

        ## The Mission Editor pop-up, created the first time the button is used.
        self.mission_editor = None

        ## Fill the file dropdown from the downloaded server files (or say how to download them).
        self.load_server_files()

        ## VALIDATE and SAVE follow the open file (EditorActions).
        self._setup_edit_buttons()

    def setup_widgets(self):

        ## Toolbar on row 0 across both columns, the list and editor on row 1, the backup line on row 2.
        page_grid = QGridLayout(self)
        page_grid.setContentsMargins(4, 4, 4, 4)
        page_grid.setHorizontalSpacing(14)
        page_grid.setVerticalSpacing(14)

        # region Toolbar

        ## A card with no title: just the file picker and the buttons in a row.
        toolbar_card = QFrame()
        toolbar_card.setObjectName("DashCard")
        toolbar_layout = QHBoxLayout(toolbar_card)
        toolbar_layout.setContentsMargins(14, 10, 14, 10)
        toolbar_layout.setSpacing(12)

        ## Which PDA file to edit (PDA.yaml or PDA.csv). Empty until the folder is downloaded.
        self.cmb_file = QComboBox()
        self.cmb_file.setObjectName("EcfFileCombo")
        self.cmb_file.setPlaceholderText("No files downloaded")
        self.cmb_file.setMinimumWidth(280)
        self.cmb_file.setFixedHeight(36)
        self.cmb_file.setEnabled(False)
        self.cmb_file.setToolTip("Use DOWNLOAD FOLDER or Settings > DOWNLOAD SERVER FILES first.")
        toolbar_layout.addWidget(self.cmb_file)

        ## Picking a file in the dropdown opens it in the editor.
        self.cmb_file.currentIndexChanged.connect(self._on_file_picked)

        ## Folder on this computer that holds the downloaded copies. None until a download has happened.
        self.local_folder = None

        ## The downloaded scenario folder (data/server_files/<scenario>), set by load_server_files.
        self.server_folder = None
        toolbar_layout.addStretch(1)

        ## DOWNLOAD only reads from the server; VALIDATE and SAVE work on the local copy.
        self.btn_download = self._make_tool_button("FROM SERVER", "DashActionButton")
        self.btn_validate = self._make_tool_button("VALIDATE", "DashActionButton")

        ## CHANGES PREVIEW only shows the local edits, so it works now (it opens its own window).
        self.btn_changes = self._make_tool_button("CHANGES PREVIEW", "DashActionButton")
        self.btn_changes.setEnabled(True)
        self.btn_changes.setToolTip("See what you changed compared to the downloaded file.")
        self.btn_changes.clicked.connect(self._show_changes_preview)
        self.btn_save = self._make_tool_button("SAVE (BACKUP FIRST)", "DashActionButton")

        ## Opens the Mission Editor pop-up.
        ## It is greyed out until a PDA file is open.
        self.btn_mission = self._make_tool_button("MISSION EDITOR", "DashActionButton")
        self.btn_mission.setToolTip("Open the Mission Editor window.")
        self.btn_mission.clicked.connect(self._open_mission_editor)

        ## UPLOAD changes the live server, so it's amber with a lock, like the other server-changing buttons.
        self.btn_upload = self._make_tool_button("🔒  UPLOAD TO SERVER", "AlertBanButton")
        for tool_button in (self.btn_download, self.btn_validate, self.btn_changes, self.btn_save, self.btn_mission, self.btn_upload):
            toolbar_layout.addWidget(tool_button)
        page_grid.addWidget(toolbar_card, 0, 0, 1, 2)

        # endregion

        # region Chapters

        ## Every chapter found in PDA.yaml. Clicking one jumps the editor to it.
        chapters_card, chapters_layout = make_card("CHAPTERS")
        self.txt_chapter_search = QLineEdit()
        self.txt_chapter_search.setObjectName("EcfSearchBox")
        self.txt_chapter_search.setPlaceholderText("Search chapters")
        self.txt_chapter_search.setClearButtonEnabled(True)
        self.txt_chapter_search.setToolTip("Type words. A chapter shows when every word is in its title, its pda_ key or any text in it.")
        self.txt_chapter_search.textChanged.connect(self._filter_chapters)
        chapters_layout.addWidget(self.txt_chapter_search)
        self.lst_chapters = QListWidget()
        self.lst_chapters.setObjectName("EcfTraderList")
        self.lst_chapters.itemClicked.connect(self._on_chapter_clicked)
        chapters_layout.addWidget(self.lst_chapters, stretch=1)
        self.lbl_chapters_empty = QLabel("No chapters yet.")
        self.lbl_chapters_empty.setObjectName("DashEmptyLabel")
        chapters_layout.addWidget(self.lbl_chapters_empty)

        # endregion

        # region Code

        ## The whole PDA file, editable, coloured like code. It stays a local copy until SAVE.
        code_card, code_layout = make_card("CODE")
        self.code_editor = EcfCodeEditor(highlighter_class=PdaYamlHighlighter)
        self.code_editor.show_line_outline = False
        self.code_find = FindBar(self.code_editor)
        code_layout.addWidget(self.code_find)
        code_layout.addWidget(self.code_editor, stretch=1)

        ## The PDA.csv text, editable like the YAML. It stays a local copy until SAVE.
        csv_card, csv_layout = make_card("CSV")
        self.csv_editor = EcfCodeEditor(highlighter_class=PdaCsvHighlighter)
        self.csv_editor.show_line_outline = False
        self.csv_editor.setPlaceholderText("Pick a file to see its PDA.csv.")
        self.csv_find = FindBar(self.csv_editor)
        csv_layout.addWidget(self.csv_find)
        csv_layout.addWidget(self.csv_editor, stretch=1)

        ## Typing in the CSV text updates the VIEW names, but only once the typing stops for a moment, so a 4.5 MB file is not read on every key.
        self.csv_names_timer = QTimer(self)
        self.csv_names_timer.setSingleShot(True)
        self.csv_names_timer.setInterval(700)
        self.csv_names_timer.timeout.connect(self._refresh_csv_names)
        self.csv_editor.textChanged.connect(lambda: self._on_csv_typed(self.csv_editor))
        self.code_editor.textChanged.connect(lambda: self._on_csv_typed(self.code_editor))

        # endregion

        # region Views

        ## VIEW / CODE tabs, like the TABLE / CODE tabs on the ECF editor.
        view_card, view_layout = make_card("VIEW")
        title = view_card.findChild(QLabel, "DashCardTitle")
        self.lbl_view_title = title if isinstance(title, QLabel) else None
        view_row = QHBoxLayout()
        view_row.setSpacing(4)
        self.view_group = QButtonGroup(self)
        self.view_group.setExclusive(True)
        self.view_buttons = {}
        for view_key, view_text, view_title in VIEW_TABS:
            btn_view = QPushButton(view_text)
            btn_view.setObjectName("ChatTabButton")
            btn_view.setCheckable(True)
            btn_view.setMinimumHeight(30)
            spread_letters(btn_view, 1.5)

            ## The lambda passes this tab's key to _on_view_clicked.
            btn_view.clicked.connect(lambda checked, key=view_key: self._on_view_clicked(key))
            self.view_group.addButton(btn_view)
            self.view_buttons[view_key] = btn_view
            view_row.addWidget(btn_view)
        view_row.addStretch()
        view_layout.addLayout(view_row)

        ## The stack shows one view at a time: page 0 is VIEW, page 1 is CODE.
        self.view_stack = QStackedWidget()
        self.pda_view = PdaView()
        self.pda_view.yaml_field_edited.connect(self._on_yaml_field_edited)
        self.pda_view.yaml_key_clicked.connect(self._on_key_link_clicked)
        self.pda_view.csv_text_edited.connect(self._on_csv_text_edited)
        self.pda_view.yaml_sub_edited.connect(self._on_yaml_sub_edited)
        self.pda_view.yaml_list_edited.connect(self._on_yaml_list_edited)
        self.view_stack.addWidget(self.pda_view)

        code_page = QWidget()
        code_row = QHBoxLayout(code_page)
        code_row.setContentsMargins(0, 0, 0, 0)
        code_row.setSpacing(14)
        code_row.addWidget(chapters_card, 3)
        code_row.addWidget(code_card, 10)
        self.view_stack.addWidget(code_page)

        ## Page 2 is CSV, in the same order as VIEW_TABS.
        self.view_stack.addWidget(csv_card)

        view_layout.addWidget(self.view_stack, stretch=1)
        page_grid.addWidget(view_card, 1, 0, 1, 2)
        self._on_view_clicked("view")


        ## Ctrl+F opens Find on the CODE or CSV tab. On VIEW it focuses the chapter filter, which is already the search for that tab.
        self.find_shortcut = QShortcut(QKeySequence.StandardKey.Find, self)
        self.find_shortcut.activated.connect(self._open_find)

        # endregion

        # region Changes Preview

        ## Lines added (+, green) and removed (-, red) compared to the downloaded file. Read-only.
        ## It lives in its own window (opened by the CHANGES PREVIEW button) instead of on the page.
        self.changes_dialog = QDialog(self)
        self.changes_dialog.setObjectName("EcfChangesDialog")
        self.changes_dialog.setWindowTitle("Changes Preview")
        self.changes_dialog.resize(700, 480)
        changes_dialog_layout = QVBoxLayout(self.changes_dialog)
        changes_dialog_layout.setContentsMargins(0, 0, 0, 0)
        changes_card, changes_layout = make_card("CHANGES PREVIEW")
        self.txt_changes = QPlainTextEdit()
        self.txt_changes.setObjectName("EcfChangesBox")
        self.txt_changes.setReadOnly(True)
        self.txt_changes.setPlaceholderText("No changes yet.")
        changes_layout.addWidget(self.txt_changes, stretch=1)
        changes_dialog_layout.addWidget(changes_card)

        # endregion

        # region Backup Line

        ## Which backup SAVE made, and a reminder that only the local copy changes until UPLOAD.
        backup_card = QFrame()
        backup_card.setObjectName("DashCard")
        backup_layout = QHBoxLayout(backup_card)
        backup_layout.setContentsMargins(18, 10, 18, 10)
        self.lbl_backup = QLabel("Backup:  --     |     Local copy only - server unchanged")
        self.lbl_backup.setObjectName("EcfBackupLabel")
        backup_layout.addWidget(self.lbl_backup)
        backup_layout.addStretch()
        page_grid.addWidget(backup_card, 2, 0, 1, 2)

        # endregion

        ## Two columns: the list (narrow) and the editor (wide), 3 : 10. The editor row takes the spare height.
        page_grid.setColumnStretch(0, 3)
        page_grid.setColumnStretch(1, 10)
        page_grid.setRowStretch(1, 1)

    # endregion

    # region Server Files

    def load_server_files(self, folder=None):
        """Fills the file dropdown from the downloaded server files. folder=None uses the last download."""
        try:
            if folder is None:
                folder = current_scenario_folder()
            self.server_folder = folder
            entries = list_files(folder, PDA_FILE_TYPES, under=PDA_FOLDERS)

            ## blockSignals stops _on_file_picked firing for every name while the list is being filled.
            self.cmb_file.blockSignals(True)
            self.cmb_file.clear()
            for entry in entries:

                ## The whole entry rides along with each row, so picking it knows the exact local file.
                self.cmb_file.addItem(entry["label"], entry)
                self.cmb_file.setItemData(self.cmb_file.count() - 1, entry["root"] + "/" + entry["path"], Qt.ItemDataRole.ToolTipRole)
            self.cmb_file.setCurrentIndex(-1)
            self.cmb_file.blockSignals(False)
            self.cmb_file.setEnabled(bool(entries))
            if entries:
                self.cmb_file.setPlaceholderText("Pick a file")
                self.cmb_file.setToolTip("Pick a downloaded server file to edit.")
                self.code_editor.setPlaceholderText("Pick a file to edit.")
            else:
                self.cmb_file.setPlaceholderText("No files downloaded")
                self.cmb_file.setToolTip(NO_FILES_TEXT)
                self.code_editor.setPlaceholderText(NO_FILES_TEXT if folder is None else "The downloaded server files have no PDA files.")
            return entries
        except Exception as e:
            print(f"[ERROR] PdaEditorPage: Could not list the downloaded server files: {e}")
            return []

    # endregion

    # region Local Files

    def load_local_folder(self, folder_path):
        """Fills the file dropdown with the PDA files in a downloaded folder. Only reads this computer."""
        self.local_folder = folder_path
        try:
            file_names = sorted(name for name in os.listdir(folder_path) if name.lower().endswith(PDA_FILE_TYPES))

        ## Folder missing or unreadable: show an empty, greyed dropdown instead of crashing.
        except OSError:
            file_names = []

        ## blockSignals stops _on_file_picked firing for every name while the list is being filled.
        self.cmb_file.blockSignals(True)
        self.cmb_file.clear()
        self.cmb_file.addItems(file_names)
        self.cmb_file.setCurrentIndex(-1)
        self.cmb_file.blockSignals(False)
        self.cmb_file.setEnabled(bool(file_names))
        self.cmb_file.setToolTip("Pick a file to edit." if file_names else "No files in that folder.")
        return file_names

    def _on_file_picked(self, index):
        """Opens the picked file from the local folder in the editor and lists its chapters."""
        if index < 0:
            self.btn_mission.setEnabled(False)
            return

        ## A row from load_server_files carries its full local path; a row from load_local_folder is a plain name.
        ## For a server row, local_folder becomes the file's own folder, so PDA.csv names are found next to it.
        entry = self.cmb_file.itemData(index)
        if isinstance(entry, dict):
            file_path = entry["full"]
            self.local_folder = os.path.dirname(file_path)
        elif self.local_folder is None:
            return
        else:
            file_path = os.path.join(self.local_folder, self.cmb_file.itemText(index))
        self.current_entry = entry if isinstance(entry, dict) else {"root": "", "path": self.cmb_file.itemText(index), "full": file_path, "label": self.cmb_file.itemText(index)}
        try:

            ## errors="replace" keeps odd characters from stopping the file opening.
            with open(file_path, encoding="utf-8-sig", errors="replace") as pda_file:
                file_text = pda_file.read()
        except OSError:
            self.code_editor.load_text("")
            self.code_editor.setPlaceholderText("Could not open " + self.cmb_file.itemText(index) + ".")
            file_text = ""
        else:
            self.code_editor.load_text(file_text)
        self.original_text = file_text

        ## Remember the hidden BOM of the downloaded file, so SAVE writes it back.
        self.code_bom = file_bom(file_path)

        ## Shows the saved edit instead, if there is one (EditorActions); chapters follow the shown text.
        file_text = self._after_file_opened()
        self._fill_chapters(file_text)

        ## The CSV tab follows the open file's folder. It has to be ready before the VIEW reads its names.
        self._load_csv_tab(os.path.dirname(file_path))
        self._fill_view(file_path)
        self.btn_mission.setEnabled(True)

        ## Clear the placeholder so the chosen file name stays visible.
        self.cmb_file.setPlaceholderText("")

    # endregion

    # region Chapters

    def _fill_chapters(self, file_text):
        """Lists every '- ChapterTitle:' line. Each list row remembers its line number for jumping."""
        self.lst_chapters.clear()

        ## English names from PDA.csv, so the list says "SEND US YOUR FEEDBACK!" instead of pda_m88uV8C.
        chapter_names = self._read_pda_names()
        for line_number, line_text in enumerate(file_text.splitlines()):
            chapter_match = CHAPTER_PATTERN.match(line_text)
            if chapter_match:
                chapter_id = chapter_match.group(1)

                ## No name found: fall back to the id. Hovering a row always shows its id.
                chapter_item = QListWidgetItem(chapter_names.get(chapter_id) or chapter_id)
                chapter_item.setToolTip(chapter_id)

                ## UserRole is a hidden slot on the row, used here to store the line number.
                chapter_item.setData(Qt.ItemDataRole.UserRole, line_number)
                self.lst_chapters.addItem(chapter_item)
        self.lbl_chapters_empty.setVisible(self.lst_chapters.count() == 0)
        self._filter_chapters(self.txt_chapter_search.text())

    def _filter_chapters(self, search_text):
        """Hides chapters that don't contain the search text (upper/lower case doesn't matter)."""
        search_text = search_text.strip().lower()
        index = self.pda_view.tree.index
        for row in range(self.lst_chapters.count()):
            chapter_item = not_none(self.lst_chapters.item(row))

            ## Search finds a chapter by its name, its pda_ id, or any text in it, its tasks and its actions.
            key = chapter_item.toolTip()
            searchable_text = chapter_item.text() + " " + key
            searchable_text += " " + index.get(key, "")
            found = search_matches(searchable_text, search_text)
            chapter_item.setHidden(not found)

    def _read_pda_names(self):
        """Reads PDA.csv from the local folder into {text id: English name}. Empty if it's missing."""
        chapter_names = {}
        if self.local_folder is None:
            return chapter_names
        try:

            ## newline="" lets the csv module handle line breaks inside quoted text.
            with open(os.path.join(self.local_folder, PDA_TEXT_FILE), encoding="utf-8-sig", errors="replace", newline="") as text_file:
                for row in csv.DictReader(text_file):
                    english_text = STYLE_TAG_PATTERN.sub("", row.get("English") or "").strip()
                    if row.get("KEY") and english_text:
                        chapter_names[row["KEY"]] = english_text

        ## No PDA.csv (or unreadable): the list just shows the ids.
        except (OSError, csv.Error):
            pass
        return chapter_names

    def _fill_view(self, file_path):
        """Load CSV names and YAML chapters into the VIEW tab. If the picked file is not YAML, PDA.yaml in the same folder is used."""
        folder = os.path.dirname(file_path)
        names = {}
        csv_path = os.path.join(folder, PDA_TEXT_FILE)
        if os.path.isfile(csv_path):
            try:
                target = self._csv_target()
                names = csv_names(target.toPlainText())
            except OSError:
                names = {}
        yaml_path = file_path
        if not yaml_path.lower().endswith((".yaml", ".yml")):
            yaml_path = os.path.join(folder, "PDA.yaml")
        chapters = []
        if os.path.isfile(yaml_path) and yaml_path.lower().endswith((".yaml", ".yml")):
            try:

                ## The open YAML is read from the CODE tab, so VIEW shows a saved edit too, and a VIEW edit lands on the lines VIEW was built from.
                if os.path.normpath(yaml_path) == os.path.normpath(file_path):
                    data = parse_yaml(self.code_editor.toPlainText())
                else:
                    data = load_yaml(yaml_path)
            except Exception:
                data = {}
            if isinstance(data, dict):
                chapters = data.get("Chapters") or []
        self.pda_view.set_data(names, chapters)

        ## The list was filled before the VIEW built its search text, so apply the typed search again.
        self._filter_chapters(self.txt_chapter_search.text())

    def _on_yaml_field_edited(self, path, field, value):
        """Copy a VIEW edit into the CODE tab YAML. CSV and other files are left alone. Nothing is saved to disk here; SAVE still uses the existing
        local-edit path."""
        entry = self.current_entry or {}
        name = str(entry.get("path") or "")
        if not name.lower().endswith((".yaml", ".yml")):
            return
        text = self.code_editor.toPlainText()
        new_text = write_yaml_field(text, path, field, value)
        if new_text != text:
            self.code_editor.setPlainText(new_text)

    def _on_yaml_sub_edited(self, path, steps, value):
        """Copy a VIEW edit inside a block or a list, such as RepeatConditions > NumRepeats, into the CODE tab YAML. Only that line changes. Nothing is
        saved to disk here."""
        entry = self.current_entry or {}
        name = str(entry.get("path") or "")
        if not name.lower().endswith((".yaml", ".yml")):
            return
        text = self.code_editor.toPlainText()
        new_text = write_yaml_sub(text, path, steps, value)
        if new_text != text:
            self.code_editor.setPlainText(new_text)

    def _on_yaml_list_edited(self, path, steps, action, value):
        """Copy an added or removed VIEW list item into the CODE tab YAML. Only that item's line changes. Nothing is saved to disk here."""
        entry = self.current_entry or {}
        name = str(entry.get("path") or "")
        if not name.lower().endswith((".yaml", ".yml")):
            return
        text = self.code_editor.toPlainText()
        if action == "add":
            new_text = add_yaml_item(text, path, steps, value)
        else:
            new_text = remove_yaml_item(text, path, steps)
        if new_text != text:
            self.code_editor.setPlainText(new_text)

    def _select_pda_yaml(self):
        """Open PDA.yaml in the editor if it is not already the current file. Returns False if it is not listed."""
        entry = self.current_entry or {}
        name = str(entry.get("path") or "")
        lowered = name.replace("\\", "/").lower()
        if lowered.endswith("pda.yaml"):
            return True
        if lowered.endswith("pda.yml"):
            return True
        for i in range(self.cmb_file.count()):
            text = self.cmb_file.itemText(i)
            data = self.cmb_file.itemData(i)
            path = ""
            if isinstance(data, dict):
                path = str(data.get("path") or "")
            label = path or text
            low = label.replace("\\", "/").lower()
            if low.endswith("pda.yaml"):
                self.cmb_file.setCurrentIndex(i)
                return True
            if low.endswith("pda.yml"):
                self.cmb_file.setCurrentIndex(i)
                return True
        return False

    def _goto_editor_line(self, line_number, editor=None):
        """Put the cursor on that line and scroll it near the top. The editor is the CODE editor, unless another one, such as the CSV tab, is given."""
        if editor is None:
            editor = self.code_editor
        document = not_none(editor.document())
        block = document.findBlockByNumber(line_number)
        if not block.isValid():
            return
        cursor = editor.textCursor()
        cursor.setPosition(block.position())
        editor.setTextCursor(cursor)
        scroll = not_none(editor.verticalScrollBar())
        scroll.setValue(max(0, line_number - 2))
        editor.setFocus()

    def _on_yaml_key_clicked(self, path, field, key):
        """Switch to the CODE tab, open PDA.yaml, and put the cursor on the line for that key. Nothing is written to disk."""
        if not self._select_pda_yaml():
            return
        text = self.code_editor.toPlainText()
        line = yaml_key_line(text, path, field, key)
        if line is None:
            return
        self._on_view_clicked("code")
        self._goto_editor_line(line)

    def _key_menu(self):
        """The small menu for a clicked key, and its two actions."""
        menu = QMenu(self)
        show_csv = menu.addAction("Show in CSV")
        show_yaml = menu.addAction("Show in YAML")
        return menu, show_csv, show_yaml

    def _ask_key_target(self):
        """Ask where to show a clicked key, with a small menu at the mouse. Gives "csv" or "yaml", or "" when the menu is closed without a choice. Tests
        replace this method, because a menu waits for a mouse click."""
        menu, show_csv, show_yaml = self._key_menu()
        chosen = menu.exec(QCursor.pos())
        if chosen is None:
            return ""
        if chosen is show_csv:
            return "csv"
        if chosen is show_yaml:
            return "yaml"
        return ""

    def _on_key_link_clicked(self, path, field, key):
        """A key box was clicked. Ask where to show it: in the CSV text, or in the YAML. A closed menu does nothing."""
        choice = self._ask_key_target()
        if choice == "csv":
            self._on_csv_key_clicked(key)
        elif choice == "yaml":
            self._on_yaml_key_clicked(path, field, key)

    def _on_csv_key_clicked(self, key):
        """Show the row of a key in the PDA.csv text and select it. The CSV tab shows it, or the CODE tab when PDA.csv is the open file. Nothing is
        written."""
        target = self._csv_target()
        line = csv_key_line(target.toPlainText(), key)
        if line is None:
            return
        if target is self.code_editor:
            self._on_view_clicked("code")
        else:
            self._on_view_clicked("csv")
        self._goto_editor_line(line, target)

        ## Select the whole row, so it is easy to see.
        cursor = target.textCursor()
        whole_line = QTextCursor.SelectionType.LineUnderCursor
        cursor.select(whole_line)
        target.setTextCursor(cursor)

    def _on_chapter_clicked(self, chapter_item):
        """Moves the editor's cursor to the chapter's line and scrolls it near the top."""
        line_number = chapter_item.data(Qt.ItemDataRole.UserRole)
        block = not_none(self.code_editor.document()).findBlockByNumber(line_number)
        if not block.isValid():
            return
        cursor = self.code_editor.textCursor()
        cursor.setPosition(block.position())
        self.code_editor.setTextCursor(cursor)
        not_none(self.code_editor.verticalScrollBar()).setValue(max(0, line_number - 2))
        self.code_editor.setFocus()

    # endregion

    # region CSV

    def _csv_target(self):
        """The editor that holds the PDA.csv text. It is the CODE editor when PDA.csv itself is the open file, otherwise the CSV tab."""
        entry = self.current_entry or {}
        name = str(entry.get("path") or "").replace("\\", "/")
        name = name.split("/")[-1].lower()
        if name == PDA_TEXT_FILE.lower():
            return self.code_editor
        return self.csv_editor

    def _find_entry(self, full_path):
        """The file dropdown entry for a local path, or None. A local folder has no entries."""
        want = os.path.normpath(full_path)
        for index in range(self.cmb_file.count()):
            data = self.cmb_file.itemData(index)
            if not isinstance(data, dict):
                continue
            have = str(data.get("full") or "")
            if os.path.normpath(have) == want:
                return data
        return None

    def _load_csv_tab(self, folder):
        """Fill the CSV tab with the PDA.csv in that folder. A saved edit is shown instead of the downloaded copy, the same as the CODE tab. Nothing is
        written."""
        csv_path = os.path.join(folder, PDA_TEXT_FILE)
        self.csv_entry = self._find_entry(csv_path)
        text = ""
        try:
            if self.csv_entry and self.server_folder:
                text, unused = edit_store.load_editor_text(self.server_folder, self.csv_entry)
            elif os.path.isfile(csv_path):
                text = edit_store.read_text(csv_path)
        except OSError:
            text = ""

        ## Keep the BOM aside, and show the text without it.
        if text.startswith("\ufeff"):
            self.csv_bom = "\ufeff"
        else:
            self.csv_bom = ""
        text = text[len(self.csv_bom):]
        self.csv_editor.load_text(text)
        self.csv_original = text

        ## The downloaded copy, for CHANGES PREVIEW. A local folder has no edited copy, so it is the same file.
        download_path = csv_path
        if self.csv_entry:
            download_path = str(self.csv_entry.get("full") or csv_path)
        try:
            download = edit_store.read_text(download_path) if os.path.isfile(download_path) else ""
        except OSError:
            download = ""
        if download.startswith("\ufeff"):
            download = download[1:]
        self.csv_download_text = download
        self.csv_editor.setPlaceholderText("No PDA.csv next to this file.")

    def _on_csv_text_edited(self, key, text):
        """An English text was edited in a form row. Write it into the PDA.csv text, then refresh everything that shows it. Nothing is saved to disk until
        SAVE."""
        target = self._csv_target()
        old = target.toPlainText()
        new = write_csv_field(old, key, text)
        if new != old:
            target.setPlainText(new)

        ## The other tree and form, and the CODE tab chapter list, still show the old text until they are told.
        views = [self.pda_view]
        if self.mission_editor is not None:
            views.append(self.mission_editor.pda_view)
        for view in views:
            view.set_text(key, text)
        for row in range(self.lst_chapters.count()):
            item = not_none(self.lst_chapters.item(row))
            if item.toolTip() == key:
                plain = STYLE_TAG_PATTERN.sub("", text)
                item.setText(plain.strip() or key)

    def _on_csv_typed(self, editor):
        """The CSV text changed in an editor. If that editor holds the PDA.csv text, update the VIEW names after a short pause."""

        ## getattr: an editor can say textChanged while the page is still being built, before current_entry exists.
        if getattr(self, "current_entry", None) is None:
            return
        if editor is not self._csv_target():
            return
        self.csv_names_timer.start()

    def _refresh_csv_names(self):
        """Read the names again from the PDA.csv text, and redraw what changed: the VIEW tree, the Mission Editor tree and the CODE chapter list."""
        try:
            names = csv_names(self._csv_target().toPlainText())
        except csv.Error:
            return
        old = self.pda_view.names
        changed = [key for key in set(old) | set(names) if old.get(key) != names.get(key)]
        if not changed:
            return
        views = [self.pda_view]
        if self.mission_editor is not None:
            views.append(self.mission_editor.pda_view)
        for view in views:
            view.update_names(names, changed)
        for row in range(self.lst_chapters.count()):
            item = not_none(self.lst_chapters.item(row))
            key = item.toolTip()
            if key in changed:
                plain = STYLE_TAG_PATTERN.sub("", names.get(key, ""))
                item.setText(plain.strip() or key)
        self._filter_chapters(self.txt_chapter_search.text())

    def _csv_changes(self):
        """Diff lines from the downloaded PDA.csv to the CSV tab, or [] when nothing changed. When PDA.csv is the open file, the normal preview has it."""
        if self._csv_target() is not self.csv_editor:
            return []
        return make_diff(self.csv_download_text, self.csv_editor.toPlainText(), PDA_TEXT_FILE)

    def _refresh_changes(self):
        """CHANGES PREVIEW for the open file, as before, with the PDA.csv changes from the CSV tab added under it. Returns the open file's diff only, as
        before."""
        diff_lines = super()._refresh_changes()
        csv_lines = self._csv_changes()
        if csv_lines:
            added, removed = diff_counts(csv_lines)
            head = PDA_TEXT_FILE + ": " + str(added) + " line(s) added, " + str(removed) + " line(s) removed"
            parts = []
            shown = self.txt_changes.toPlainText()
            if shown:
                parts.append(shown)
            parts.append(head + "\n\n" + "\n".join(csv_lines))
            self.txt_changes.setPlainText("\n\n".join(parts))
        return diff_lines

    def _on_save_clicked(self):
        """SAVE as before for the open file, then the CSV tab too when it has changes."""
        super()._on_save_clicked()
        self._save_csv_tab()

    def _save_csv_tab(self):
        """Write a changed CSV tab as the local edited copy, with a backup of the last one in backups/ (newest 2 kept). The server is not touched."""
        try:
            entry = self.csv_entry
            if entry is None or not self.server_folder:
                return
            if not entry.get("root"):
                return

            ## When PDA.csv is the open file, SAVE already wrote the CODE editor. Nothing more to do.
            if self._csv_target() is self.code_editor:
                return
            text = self.csv_editor.toPlainText()
            if text == self.csv_original:
                return
            problems = validate_text(PDA_TEXT_FILE, text)
            if has_errors(problems):
                first = format_problems(problems[:1])[0]
                answer = QMessageBox.question(
                    self, "Save PDA.csv with errors?",
                    "VALIDATE found errors in PDA.csv.\n"
                    "First: " + first + "\n\n"
                    "Save the local copy anyway?",
                    QMessageBox.StandardButton.Yes
                    | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No)
                if answer != QMessageBox.StandardButton.Yes:
                    return

            ## The backup of the last copy goes in backups/, not _backups, and only the newest 2 are kept.
            result = edit_store.save_edit(self.server_folder, entry, self.csv_bom + text, backup_with=backup_copy)
            backup = result["backup"]
            name = "-- (first save)"
            if backup:
                name = os.path.basename(backup)
            gap = "     |     "
            self.lbl_backup.setText("Backup:  " + name + gap + "Saved " + PDA_TEXT_FILE + gap + LOCAL_ONLY_TEXT)
            print("[SUCCESS] PdaEditorPage: Saved edit of " + entry["root"] + "/" + entry["path"])
            self.csv_original = text
            self.csv_editor.set_baseline(text)
        except Exception as e:
            print("[ERROR] PdaEditorPage: CSV save failed: " + str(e))
            QMessageBox.warning(self, "Save failed", "PDA.csv could not be saved. Details are in the terminal.")

    # endregion

    # region Helpers

    def _scenario_name(self):
        """Scenario or folder name for the Mission Editor header."""
        entry = self.current_entry or {}
        if entry.get("root") and self.server_folder:
            return os.path.basename(os.path.normpath(self.server_folder))
        folder = self.local_folder or ""
        if folder:
            return os.path.basename(os.path.normpath(folder))
        return ""

    def _open_mission_editor(self):
        """Open the Mission Editor pop-up with the current VIEW data, or bring it to the front if it is already open."""
        names = self.pda_view.names
        chapters = self.pda_view.chapters
        scenario = self._scenario_name()
        if self.mission_editor is None:
            self.mission_editor = MissionEditor(self, names, chapters, scenario)
            self.mission_editor.yaml_field_edited.connect(self._on_yaml_field_edited)
            self.mission_editor.yaml_key_clicked.connect(self._on_mission_key_clicked)
            self.mission_editor.csv_text_edited.connect(self._on_csv_text_edited)
            self.mission_editor.yaml_sub_edited.connect(self._on_yaml_sub_edited)
            self.mission_editor.yaml_list_edited.connect(self._on_yaml_list_edited)
        else:
            self.mission_editor.set_data(names, chapters, scenario)
        self.mission_editor.show()
        self.mission_editor.raise_()
        self.mission_editor.activateWindow()

    def _on_mission_key_clicked(self, path, field, key):
        """Ask where to show the key, then raise the main window. The Mission Editor stays open."""
        self._on_key_link_clicked(path, field, key)
        window = self.window()
        if window is not None:
            window.raise_()
            window.activateWindow()

    def _show_changes_preview(self):
        """Opens the Changes Preview window (or brings it to the front if it's already open)."""

        ## Fill it with the real diff (downloaded copy against the editor) every time it opens.
        self._refresh_changes()
        self.changes_dialog.show()
        self.changes_dialog.raise_()
        self.changes_dialog.activateWindow()

    def _open_find(self):
        """Show the Find bar for the CODE or CSV tab, or focus the chapter filter when VIEW is open."""
        index = self.view_stack.currentIndex()
        if index == 1:
            self.code_find.open()
        elif index == 2:
            self.csv_find.open()
        else:
            self.pda_view.filter_box.setFocus()
            self.pda_view.filter_box.selectAll()

    def _on_view_clicked(self, view_key):
        """Switches the middle card between the VIEW and CODE tabs and updates its title."""
        for index, (tab_key, tab_text, tab_title) in enumerate(VIEW_TABS):
            if tab_key == view_key:
                self.view_buttons[tab_key].setChecked(True)
                self.view_stack.setCurrentIndex(index)
                if self.lbl_view_title is not None:
                    self.lbl_view_title.setText(tab_title)

    def _make_tool_button(self, button_text, object_name):
        """Builds one toolbar button, greyed out until its step is wired up."""
        btn = QPushButton(button_text)
        btn.setObjectName(object_name)
        btn.setFixedHeight(36)
        btn.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        btn.setEnabled(False)
        btn.setToolTip(LATER_TIP)
        return btn

    # endregion

# endregion


# region Helpers

def file_bom(path):
    """The hidden UTF-8 BOM if this file starts with one, otherwise an empty string."""
    try:
        with open(path, "rb") as handle:
            start = handle.read(3)
    except OSError:
        return ""
    if start == b"\xef\xbb\xbf":
        return "\ufeff"
    return ""

# endregion


# region Page Factory

## page_loader calls this to build the page.
def create_page():
    return PdaEditorPage()

# endregion
