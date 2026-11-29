## ==========================================
## ZERO-G ADMIN HELPER - PDA FIELD FORM
## Right-hand form for the PDA VIEW tab.
## Shows one chapter, task, or action as
## labeled rows. A localisation key gets
## coloured text plus a small key box.
## Nested lists and dicts are skipped.
## Notify-style rows come in lesson 7.
## ==========================================

# region Imports

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QGridLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QWidget,
)

from features.pda_editor.pda_tags import (
    tags_to_html,
)

# endregion


# region Row widgets

def field_label(text):
    """The left column: the YAML field
    name, top-right aligned."""
    label = QLabel(text)
    label.setObjectName("FieldName")
    label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight)
    return label


def key_box(key):
    """The right column: the localisation
    key, in a small read-only box."""
    box = QLabel(key)
    box.setObjectName("KeyBox")
    box.setAlignment(Qt.AlignmentFlag.AlignTop)
    return box


def value_label(text, rich=False):
    """The middle column: coloured text
    or a plain value, wrapping so the
    key box stays on screen."""
    if rich:
        label = QLabel(tags_to_html(text))
        label.setTextFormat(Qt.TextFormat.RichText)
    else:
        label = QLabel(text)

    ## Ignored width makes the label wrap
    ## inside its column, instead of
    ## stretching the form sideways.
    label.setWordWrap(True)
    label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    label.setMinimumWidth(120)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return label

# endregion


# region NodeForm

class NodeForm(QScrollArea):
    """A scrollable list of field rows
    for one chapter, task, or action."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.holder = QWidget()
        self.setWidget(self.holder)
        self.grid = QGridLayout(self.holder)

        ## Column 1 (the value) stretches.
        ## The key box in column 2 keeps a
        ## fixed minimum width.
        self.grid.setColumnStretch(1, 1)
        self.grid.setColumnMinimumWidth(0, 170)
        self.grid.setColumnMinimumWidth(2, 120)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.row = 0

    def clear(self):
        """Remove every widget from the
        grid, ready for a new node."""
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item is None:
                break
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self.row = 0

    def add_row(self, name, widget, key=None):
        """One field: name, value, and an
        optional key box on the right."""
        self.grid.addWidget(field_label(name), self.row, 0)
        self.grid.addWidget(widget, self.row, 1)
        if key:
            self.grid.addWidget(key_box(key), self.row, 2, Qt.AlignmentFlag.AlignTop)
        self.row += 1

    def show_node(self, node, names):
        """Fill the form from a chapter,
        task, or action dict. Lists and
        dicts, such as Tasks, are skipped.
        A string that is a key in names
        gets coloured text and a key box."""
        self.clear()
        if not isinstance(node, dict):
            return
        for field, value in node.items():
            if isinstance(value, (list, dict)):
                continue
            if isinstance(value, str) and value in names:
                self.add_row(field, value_label(names[value], rich=True), key=value)
            else:
                self.add_row(field, value_label(str(value)))
        self.grid.setRowStretch(self.row, 1)

# endregion
