## ==========================================
## ZERO-G ADMIN HELPER - MISSION EDITOR
## A pop-up window opened from the PDA
## Editor page. It reuses PdaView (the chapter tree and the field form). SAVE on the PDA Editor page is still the only thing that writes to disk.
## ==========================================

# region Imports

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout

from features.pda_editor.pda_view import PdaView

# endregion


# region Constants

## Written into the Creator box when the window first opens. Never use a person's name here.
DEFAULT_CREATOR = "Zero-G Forge"

## Footer reminder. Nothing is written until SAVE is clicked on the page.
UNSAVED_NOTE = ("Unsaved changes, nothing is written until you click SAVE on the PDA Editor page")

# endregion


# region MissionEditor

class MissionEditor(QDialog):
    """Pop-up Mission Editor. It reuses PdaView and forwards field edits and key clicks. Nothing is written to disk here."""

    ## path, field, value. The page writes this into the CODE tab YAML.
    yaml_field_edited = pyqtSignal(list, str, str)

    ## path, field, key. The page opens this key in the CODE tab YAML.
    yaml_key_clicked = pyqtSignal(list, str, str)

    ## key, text. The page writes this English text into the CSV.
    csv_text_edited = pyqtSignal(str, str)

    ## path, steps, value. A value inside a block or a list; the page writes it into the CODE tab YAML.
    yaml_sub_edited = pyqtSignal(list, list, object)

    ## path, steps, action, value. A list item was added or removed.
    yaml_list_edited = pyqtSignal(list, list, str, object)

    def __init__(self, parent=None, names=None, chapters=None, scenario=""):
        super().__init__(parent)
        self.setObjectName("MissionEditor")
        self.setWindowTitle("Mission Editor")
        self.resize(1600, 900)
        self.setModal(False)
        self.setup_widgets()
        self.set_data(names or {}, chapters or [], scenario)

    def setup_widgets(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(12)

        ## Header: title, scenario or folder name, and the Creator box.
        header = QFrame()
        header.setObjectName("DashCard")
        header_row = QHBoxLayout(header)
        header_row.setContentsMargins(18, 10, 18, 10)
        header_row.setSpacing(12)
        self.lbl_title = QLabel("MISSION EDITOR")
        self.lbl_title.setObjectName("DashCardTitle")
        header_row.addWidget(self.lbl_title)
        self.lbl_scenario = QLabel("")
        self.lbl_scenario.setObjectName("MissionScenario")
        header_row.addWidget(self.lbl_scenario, stretch=1)
        lbl_creator = QLabel("Creator")
        lbl_creator.setObjectName("FieldName")
        header_row.addWidget(lbl_creator)
        self.txt_creator = QLineEdit(DEFAULT_CREATOR)
        self.txt_creator.setObjectName("CreatorBox")
        self.txt_creator.setMinimumWidth(160)
        header_row.addWidget(self.txt_creator)
        root.addWidget(header)

        ## Body: the same tree and form as the VIEW tab.
        self.pda_view = PdaView()
        self.pda_view.yaml_field_edited.connect(self.yaml_field_edited)
        self.pda_view.yaml_key_clicked.connect(self.yaml_key_clicked)
        self.pda_view.csv_text_edited.connect(self.csv_text_edited)
        self.pda_view.yaml_sub_edited.connect(self.yaml_sub_edited)
        self.pda_view.yaml_list_edited.connect(self.yaml_list_edited)
        root.addWidget(self.pda_view, stretch=1)

        ## Footer: unsaved-changes note and a Close button.
        footer = QFrame()
        footer.setObjectName("DashCard")
        footer_row = QHBoxLayout(footer)
        footer_row.setContentsMargins(18, 10, 18, 10)
        self.lbl_note = QLabel(UNSAVED_NOTE)
        self.lbl_note.setObjectName("EcfBackupLabel")
        self.lbl_note.setWordWrap(True)
        footer_row.addWidget(self.lbl_note, stretch=1)
        self.btn_close = QPushButton("Close")
        self.btn_close.setObjectName("DashActionButton")
        self.btn_close.setFixedHeight(36)
        self.btn_close.clicked.connect(self.close)
        footer_row.addWidget(self.btn_close)
        root.addWidget(footer)

    def set_data(self, names, chapters, scenario=""):
        """Load names and chapters into the tree and form, and show the scenario or folder name. The Creator box is left as it is."""
        self.pda_view.set_data(names, chapters)
        self.lbl_scenario.setText(scenario or "")

# endregion
