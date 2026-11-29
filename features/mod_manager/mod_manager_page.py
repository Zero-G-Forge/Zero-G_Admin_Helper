## ==========================================
## ZERO-G ADMIN HELPER - MOD MANAGER PAGE
## Layout follows the Mod Manager mock-up (Ray, Nov 29, 2026):
## a toolbar (target picker, RELOAD ALL, OPEN PLUGINS FOLDER, STAGE UPDATE) across the top,
## MY MODS (HOT-RELOAD) for Ray's own mods, OTHER MODS (LOAD AT STARTUP) for every other mod,
## and a status line along the bottom.
## The ZeroG hot-reload mod loader does not exist yet, so MY MODS stays empty and every button that
## would reload, stop, start or stage a mod is turned off with the reason in its tooltip.
## OTHER MODS only reads a Mods folder that is already on this PC (read-only). This page never talks to
## the bridge, the network or the server.
## ==========================================

# region Imports

import os

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (QWidget, QFrame, QLabel, QHBoxLayout, QGridLayout, QPushButton, QComboBox,
                             QTableWidget, QTableWidgetItem, QAbstractItemView, QCheckBox, QSizePolicy)

## The card and letter-spacing helpers are shared with the dashboard, so every page looks the same.
from features.dashboard.dashboard_page import make_card, spread_letters

## Guarded import: without these, the page still opens and just says no local Mods folder was found.
try:
    from features.server_files.local_files import current_scenario_folder
    from features.settings.app_settings import load_app_settings
except ImportError as e:
    print(f"[ERROR] ModManagerPage: Could not load local file helpers: {e}")
    current_scenario_folder = None
    load_app_settings = None

# endregion


# region Constants

## Columns of the two tables, left to right.
MY_MOD_COLUMNS = ["NAME", "VERSION", "STATUS", "LAST RELOAD", "ACTIONS"]
OTHER_MOD_COLUMNS = ["NAME", "VERSION", "ENABLED", "STATUS", "NOTE"]

## Who the page manages: the server's mods or a player's (client) mods.
TARGETS = ["Server: Zero-G Forge: Reborn", "Client"]

## Tooltips for the buttons that are turned off until their step is built.
LOADER_TIP = "Needs the ZeroG mod loader (coming later)."
RESTART_TIP = "Applies at next restart - coming later"
NO_FOLDER_TIP = "No local Mods folder found."

## Empty-state text for each table.
NO_LOADER_TEXT = "Hot-reload loader not installed yet."
NO_MODS_FOLDER_TEXT = "No local Mods folder found."

## Status line text. Every number is fixed until the loader exists.
STATUS_TEXT = "Loader: not installed     |     Pending restart changes: 0     |     Restart uses 3/2/1-min in-game warnings"

## Optional app_settings key: a Mods folder on this PC to list (read-only). Not set by any page yet.
LOCAL_MODS_SETTING = "local_mods_folder"

## Where a Mods folder could sit inside the downloaded server files, relative to the scenario folder.
DOWNLOADED_MODS_FOLDERS = (
    ("mods",),
    ("save", "Content", "Mods"),
    ("scenario", "Content", "Mods"),
)

# endregion


# region ModManagerPage Class

class ModManagerPage(QWidget):

    # region Setup

    def __init__(self, parent=None):
        super().__init__(parent)

        ## Name that ZAH_main.css can use to style the page.
        self.setObjectName("ModManagerPage")

        ## The Mods folder on this PC that OTHER MODS lists, or None when there is none.
        self.local_mods_folder = None
        self.setup_widgets()

        ## Fill OTHER MODS from the local Mods folder (or show the empty state).
        self.load_local_mods()

    def setup_widgets(self):

        ## Toolbar on row 0, MY MODS on row 1, OTHER MODS on row 2, the status line on row 3.
        page_grid = QGridLayout(self)
        page_grid.setContentsMargins(4, 4, 4, 4)
        page_grid.setVerticalSpacing(14)

        # region Toolbar

        ## A card with no title: the target picker and the 3 buttons in a row.
        toolbar_card = QFrame()
        toolbar_card.setObjectName("DashCard")
        toolbar_layout = QHBoxLayout(toolbar_card)
        toolbar_layout.setContentsMargins(14, 10, 14, 10)
        toolbar_layout.setSpacing(12)

        ## Same combo style as the editors (EcfFileCombo in ZAH_main.css).
        self.cmb_target = QComboBox()
        self.cmb_target.setObjectName("EcfFileCombo")
        self.cmb_target.setMinimumWidth(260)
        self.cmb_target.addItems(TARGETS)
        toolbar_layout.addWidget(self.cmb_target)
        toolbar_layout.addStretch(1)

        ## RELOAD ALL and STAGE UPDATE stay off; OPEN PLUGINS FOLDER turns on in load_local_mods if a folder exists.
        self.btn_reload_all = self._make_tool_button("RELOAD ALL (MY MODS)", LOADER_TIP)
        self.btn_open_folder = self._make_tool_button("OPEN PLUGINS FOLDER", NO_FOLDER_TIP)
        self.btn_stage_update = self._make_tool_button("STAGE UPDATE", RESTART_TIP)
        self.btn_open_folder.clicked.connect(self._open_local_folder)
        toolbar_layout.addWidget(self.btn_reload_all)
        toolbar_layout.addWidget(self.btn_open_folder)
        toolbar_layout.addWidget(self.btn_stage_update)
        page_grid.addWidget(toolbar_card, 0, 0)

        # endregion

        # region My Mods

        ## Ray's own mods, swapped live by the ZeroG mod loader. Empty until the loader exists.
        ## Each row will get RELOAD and STOP / START buttons (turned off with LOADER_TIP until then).
        my_card, my_layout = make_card("MY MODS (HOT-RELOAD)")
        self.tbl_my_mods = self._make_table(MY_MOD_COLUMNS, [240, 100, 130, 240])
        my_layout.addWidget(self.tbl_my_mods)
        self.lbl_my_mods_empty = QLabel(NO_LOADER_TEXT)
        self.lbl_my_mods_empty.setObjectName("DashEmptyLabel")
        self.lbl_my_mods_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        my_layout.addWidget(self.lbl_my_mods_empty)
        page_grid.addWidget(my_card, 1, 0)

        # endregion

        # region Other Mods

        ## Every other mod, loaded by the game at startup. Changes here apply at the next restart.
        other_card, other_layout = make_card("OTHER MODS (LOAD AT STARTUP)")
        self.tbl_other_mods = self._make_table(OTHER_MOD_COLUMNS, [240, 100, 130, 160])
        other_layout.addWidget(self.tbl_other_mods)
        self.lbl_other_mods_empty = QLabel(NO_MODS_FOLDER_TEXT)
        self.lbl_other_mods_empty.setObjectName("DashEmptyLabel")
        self.lbl_other_mods_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        other_layout.addWidget(self.lbl_other_mods_empty)
        page_grid.addWidget(other_card, 2, 0)

        # endregion

        # region Status Line

        ## Loader state, pending restart changes, and the restart warning rule.
        status_card = QFrame()
        status_card.setObjectName("DashCard")
        status_layout = QHBoxLayout(status_card)
        status_layout.setContentsMargins(18, 10, 18, 10)
        self.lbl_status = QLabel(STATUS_TEXT)
        self.lbl_status.setObjectName("EcfBackupLabel")
        status_layout.addWidget(self.lbl_status)
        status_layout.addStretch()
        page_grid.addWidget(status_card, 3, 0)

        # endregion

        ## The two tables share the spare height.
        page_grid.setRowStretch(1, 1)
        page_grid.setRowStretch(2, 1)

    # endregion

    # region Local Mods

    ## Lists the mod folders in the local Mods folder, read-only. Never reads the server.
    def load_local_mods(self):
        try:
            self.local_mods_folder = self._find_local_mods_folder()
            self.tbl_other_mods.setRowCount(0)
            mod_names = []
            if self.local_mods_folder:
                mod_names = sorted(name for name in os.listdir(self.local_mods_folder)
                                   if os.path.isdir(os.path.join(self.local_mods_folder, name)))
            for mod_name in mod_names:
                self._add_other_mod_row(mod_name, self._read_mod_version(os.path.join(self.local_mods_folder, mod_name)))

            ## Empty state when there is no folder or it holds no mods. The column names stay, like MY MODS.
            has_rows = bool(mod_names)
            self.lbl_other_mods_empty.setVisible(not has_rows)
            if self.local_mods_folder and not has_rows:
                self.lbl_other_mods_empty.setText(f"No mods in {self.local_mods_folder}")

            ## OPEN PLUGINS FOLDER only opens a folder on this PC.
            self.btn_open_folder.setEnabled(bool(self.local_mods_folder))
            self.btn_open_folder.setToolTip(self.local_mods_folder or NO_FOLDER_TIP)
            print(f"[INFO] ModManagerPage: {len(mod_names)} local mods from {self.local_mods_folder or 'no local Mods folder'}")
        except Exception as e:
            print(f"[ERROR] ModManagerPage: Could not list local mods: {e}")

    ## The first Mods folder found on this PC: the app_settings path, then the downloaded server files.
    def _find_local_mods_folder(self):
        if load_app_settings is not None:
            saved = load_app_settings().get(LOCAL_MODS_SETTING, "")
            if saved and os.path.isdir(saved):
                return saved
        scenario_folder = current_scenario_folder() if current_scenario_folder is not None else None
        if scenario_folder:
            for parts in DOWNLOADED_MODS_FOLDERS:
                folder = os.path.join(scenario_folder, *parts)
                if os.path.isdir(folder):
                    return folder
        return None

    ## Version from the mod's info yaml (e.g. ModInfo.yaml or <Name>_Info.yaml), or "--" when there is none.
    ## Reads plain "Version: 1.0" lines, so no yaml package is needed.
    def _read_mod_version(self, mod_folder):
        try:
            for file_name in os.listdir(mod_folder):
                if not (file_name.lower().endswith(".yaml") and "info" in file_name.lower()):
                    continue
                with open(os.path.join(mod_folder, file_name), "r", encoding="utf-8", errors="replace") as stream:
                    for line in stream:
                        key, _, value = line.partition(":")
                        if key.strip().lower() == "version" and value.strip():
                            return value.strip().strip("'\"")
        except Exception as e:
            print(f"[ERROR] ModManagerPage: Could not read version in {mod_folder}: {e}")
        return "--"

    ## One OTHER MODS row: name, version, an ENABLED box (turned off for now), status and note.
    def _add_other_mod_row(self, mod_name, mod_version):
        row = self.tbl_other_mods.rowCount()
        self.tbl_other_mods.insertRow(row)
        self.tbl_other_mods.setItem(row, 0, QTableWidgetItem(mod_name))
        self.tbl_other_mods.setItem(row, 1, QTableWidgetItem(mod_version))

        ## A mod folder in Mods loads at startup, so it shows as ON. Turning it off comes later.
        enabled_box = QWidget()
        enabled_layout = QHBoxLayout(enabled_box)
        enabled_layout.setContentsMargins(10, 0, 0, 0)
        chk_enabled = QCheckBox("ON")
        chk_enabled.setChecked(True)
        chk_enabled.setEnabled(False)
        chk_enabled.setToolTip(RESTART_TIP)
        enabled_layout.addWidget(chk_enabled)
        enabled_layout.addStretch()
        self.tbl_other_mods.setCellWidget(row, 2, enabled_box)
        self.tbl_other_mods.setCellWidget(row, 3, self._make_status_cell("LOCAL COPY"))
        lbl_note = QLabel("Applies at next restart")
        lbl_note.setObjectName("DashEmptyLabel")
        self.tbl_other_mods.setCellWidget(row, 4, lbl_note)

    def _open_local_folder(self):
        """Opens the local Mods folder in the file manager. Local only; never a server path."""
        try:
            if self.local_mods_folder and os.path.isdir(self.local_mods_folder):
                QDesktopServices.openUrl(QUrl.fromLocalFile(self.local_mods_folder))
        except Exception as e:
            print(f"[ERROR] ModManagerPage: Could not open {self.local_mods_folder}: {e}")

    # endregion

    # region Helpers

    def _make_tool_button(self, button_text, tool_tip, object_name="DashActionButton"):
        """Builds one toolbar button, greyed out with its reason until its step is wired up."""
        btn = QPushButton(button_text)
        btn.setObjectName(object_name)
        btn.setFixedHeight(36)
        btn.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        btn.setEnabled(False)
        btn.setToolTip(tool_tip)
        spread_letters(btn, 1.2)
        return btn

    def _make_table(self, columns, column_widths):
        """Builds one read-only table in the dashboard table style; the last column fills the rest."""
        table = QTableWidget(0, len(columns))
        table.setObjectName("DashTable")
        table.setHorizontalHeaderLabels(columns)
        table.verticalHeader().setVisible(False)
        table.verticalHeader().setDefaultSectionSize(42)
        table.setShowGrid(False)
        table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        for column, width in enumerate(column_widths):
            table.setColumnWidth(column, width)
        table.horizontalHeader().setStretchLastSection(True)
        return table

    def _make_status_cell(self, status_text):
        """A small coloured dot and the status word, e.g. LOCAL COPY. Colours come from ZAH_main.css."""
        cell = QWidget()
        cell_layout = QHBoxLayout(cell)
        cell_layout.setContentsMargins(8, 0, 4, 0)
        cell_layout.setSpacing(8)
        lbl_dot = QLabel()
        lbl_dot.setObjectName("ModStatusDot")
        lbl_dot.setFixedSize(10, 10)
        lbl_text = QLabel(status_text)
        lbl_text.setObjectName("ModStatusText")
        cell_layout.addWidget(lbl_dot)
        cell_layout.addWidget(lbl_text)
        cell_layout.addStretch()
        return cell

    # endregion

# endregion


# region Page Factory

## page_loader calls this to build the page.
def create_page():
    return ModManagerPage()

# endregion
