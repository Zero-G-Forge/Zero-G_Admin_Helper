## ==========================================
## ZERO-G ADMIN HELPER - ZEROGBRIDGE CORE SETTINGS PAGE
## Opened from SETTINGS > ZEROGBRIDGE > ZEROGBRIDGE CORE SETTINGS (Ray's node map, Nov 29, 2026).
## The ZEROGBRIDGE CONTROL PANEL next to it is the existing ZeroGBridge page (connect, disconnect, portal).
## Starter page only for now: two cards, CORE and HOT RELOAD, showing "--" and "nothing yet".
## It never talks to the bridge; reading or changing core settings comes in a later step with Ray's OK.
## ==========================================

# region Imports

from PyQt6.QtWidgets import QWidget, QLabel, QGridLayout

## The card helper is shared with the dashboard, so every page looks the same.
from features.dashboard.dashboard_page import make_card

# endregion


# region Constants

## Lines shown in the CORE card, top to bottom. Each value stays "--" until the bridge is read in a later step.
CORE_LINES = ["CORE VERSION", "PROTOCOL", "PORT", "LOADER"]

## Text under the cards: why everything is empty.
LATER_TEXT = "Core settings come in a later step. Nothing on this page talks to the bridge yet."

# endregion


# region ZeroGBridgeSettingsPage Class

class ZeroGBridgeSettingsPage(QWidget):

    # region Setup

    def __init__(self, parent=None):
        super().__init__(parent)

        ## Name that ZAH_main.css can use to style the page.
        self.setObjectName("ZeroGBridgeSettingsPage")
        self.setup_widgets()

    def setup_widgets(self):

        ## 2 cards side by side on row 0, the note across both on row 1.
        page_grid = QGridLayout(self)
        page_grid.setContentsMargins(4, 4, 4, 4)
        page_grid.setHorizontalSpacing(14)
        page_grid.setVerticalSpacing(14)

        # region Core

        ## One "NAME:  --" line per core setting.
        core_card, core_layout = make_card("CORE")
        self.core_value_labels = {}
        for line_name in CORE_LINES:
            lbl_line = QLabel(f"{line_name}:  --")
            lbl_line.setObjectName("DashEventLabel")
            core_layout.addWidget(lbl_line)
            self.core_value_labels[line_name] = lbl_line
        core_layout.addStretch()
        page_grid.addWidget(core_card, 0, 0)

        # endregion

        # region Hot Reload

        ## Hot-reload options (auto-reload, watch folder) will show here.
        reload_card, reload_layout = make_card("HOT RELOAD")
        self.lbl_reload_empty = QLabel("No hot-reload settings yet.")
        self.lbl_reload_empty.setObjectName("DashEmptyLabel")
        reload_layout.addWidget(self.lbl_reload_empty)
        reload_layout.addStretch()
        page_grid.addWidget(reload_card, 0, 1)

        # endregion

        ## Why the page is empty, across both columns.
        self.lbl_later = QLabel(LATER_TEXT)
        self.lbl_later.setObjectName("DashEmptyLabel")
        page_grid.addWidget(self.lbl_later, 1, 0, 1, 2)

        page_grid.setColumnStretch(0, 1)
        page_grid.setColumnStretch(1, 1)
        page_grid.setRowStretch(0, 1)

    # endregion

# endregion


# region Page Factory

## page_loader calls this to build the page.
def create_page():
    return ZeroGBridgeSettingsPage()

# endregion
