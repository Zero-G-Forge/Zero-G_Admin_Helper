## ==========================================
## ZERO-G ADMIN HELPER - PDA FIELD FORM
## Right-hand form for the PDA VIEW tab. Shows one chapter, task, or action as labeled rows. A localisation key gets coloured text plus a small key box.
## Nested lists and dicts are skipped. A notify-style string, such as high;12|pda_x, splits into Display, Duration, and Message rows.
## Display is a dropdown, and a number Duration is a spin box. A change is joined back into the notify string.
## Plain string fields, such as Category, can be typed in. Changes stay in the node in memory; this form does not write any files.
## Fields with a short fixed list, such as Category or Activatable, use a dropdown instead of a type-in box.
## Integer fields, such as PlayerLevel, use a spin box with up and down arrows. If the YAML value is not an int, the form keeps a type-in box.
## Clicking a key box, such as pda_a, asks the page to show that key, in the CSV or in the YAML.
## A key row also has a small edit box under its coloured text. When you finish it, the form says text_edited with the key and the new English text, and
## the page copies it into the PDA.csv text.
## ==========================================

# region Imports

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QComboBox, QGridLayout, QLabel, QLineEdit, QPlainTextEdit, QScrollArea, QSizePolicy, QSpinBox, QVBoxLayout, QWidget

from features.pda_editor.pda_choices import FIELD_CHOICES, NOTIFY_DURATION_RANGE, NUMBER_FIELDS, choice_text, int_value, spin_range

from features.pda_editor.pda_tags import (tags_to_html)
from features.shared.clickable_label import (ClickableLabel)

# endregion


# region Notify strings

DISPLAYS = {"high": "Center Middle Prompt", "mbox": "Message Box", "norm": "Normal Prompt", "dlg": "Dialogue"}


def is_notify(value):
    """True for strings like high;12|pda_x, where the part before the first | has exactly one semicolon."""
    if not isinstance(value, str) or "|" not in value:
        return False
    return value.split("|", 1)[0].count(";") == 1


def display_text(kind):
    """Friendly display name plus the short code, or just the code if we do not have a name for it."""
    name = DISPLAYS.get(kind)
    if name:
        return "%s (%s)" % (name, kind)
    return kind


def notify_string(kind, secs, rest):
    """Join the parts back into one notify string, such as high;12|pda_x."""
    return "%s;%s|%s" % (kind, secs, rest)

# endregion


# region Row widgets

def field_label(text, indent=0):
    """The left column: the YAML field name, top-right aligned. An indent is used for Display, Duration, and Message rows under a notify field."""
    label = QLabel(("    " * indent) + text)
    label.setObjectName("FieldName")
    label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight)
    return label


def key_box(key):
    """The right column: the localisation key, in a small clickable box."""
    box = ClickableLabel(key)
    box.setObjectName("KeyBox")
    box.setAlignment(Qt.AlignmentFlag.AlignTop)
    return box


def value_label(text, rich=False):
    """The middle column: coloured text or a plain value, wrapping so the key box stays on screen."""
    if rich:
        label = QLabel(tags_to_html(text))
        label.setTextFormat(Qt.TextFormat.RichText)
    else:
        label = QLabel(text)

    ## Ignored width makes the label wrap inside its column, instead of stretching the form sideways.
    label.setWordWrap(True)
    label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    label.setMinimumWidth(120)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return label


def value_edit(text):
    """An editable box for a plain string field, such as Category."""
    box = QLineEdit(text)
    box.setObjectName("FieldValue")

    ## Same minimum width as the wrapping value labels, so the columns line up.
    box.setMinimumWidth(120)
    return box


def value_choice(choices, text):
    """A dropdown for a field with a short fixed list, such as Category."""
    box = QComboBox()
    box.setObjectName("FieldValue")
    box.setEditable(False)

    ## Only as wide as the longest item, not the whole form.
    box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
    box.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    ## A long list, such as the 50 Checks, scrolls after 15 rows instead of filling the screen.
    box.setMaxVisibleItems(15)

    ## Add the current value if it is not in the list, so nothing is lost.
    items = list(choices)
    if text not in items:
        items.append(text)
    box.blockSignals(True)
    box.addItems(items)
    box.setCurrentText(text)
    box.blockSignals(False)
    return box


def value_spin(low, high, value):
    """A number box with up and down arrows, such as PlayerLevel."""
    box = QSpinBox()
    box.setObjectName("FieldValue")

    ## Only as wide as the biggest number it allows, not the whole form.
    box.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
    box.setRange(low, high)
    box.setValue(value)
    return box


def value_display(kind):
    """A dropdown of the known Display codes. Each item shows the friendly name, and its data is the short code, such as high."""
    box = QComboBox()
    box.setObjectName("FieldValue")
    box.setEditable(False)

    ## Only as wide as the longest item, same as value_choice.
    box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
    box.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    ## Add the current code if we do not know it, so nothing is lost.
    codes = list(DISPLAYS)
    if kind not in codes:
        codes.append(kind)

    ## addItem(text, data) keeps the short code with each friendly name. blockSignals stops this from counting as a user edit.
    box.blockSignals(True)
    for code in codes:
        box.addItem(display_text(code), code)
    box.setCurrentIndex(codes.index(kind))
    box.blockSignals(False)
    return box


class TextBox(QPlainTextEdit):
    """A wrapping box to edit the English text of a key. It
    says text_edited when the user finishes: Enter, or
    clicking away. A real line break is never typed, because
    the game's text uses \\n for a new line."""

    ## The text, once the user has finished editing it.
    text_edited = pyqtSignal(str)

    def __init__(self, text):
        super().__init__(text)
        self.setObjectName("FieldValue")

        ## saved is the text the box had when it was loaded or last finished, so only a real change is announced.
        self.saved = text
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.setMinimumWidth(120)

        ## About three lines high. Longer text scrolls.
        lines = self.fontMetrics().lineSpacing() * 3
        self.setFixedHeight(lines + 14)

    def finish(self):
        """Say text_edited, but only if the text changed."""
        text = self.toPlainText()
        if text == self.saved:
            return
        self.saved = text
        self.text_edited.emit(text)

    def keyPressEvent(self, event):

        ## Enter finishes the edit instead of adding a line.
        enter = (Qt.Key.Key_Return, Qt.Key.Key_Enter)
        if event.key() in enter:
            self.finish()
            return
        super().keyPressEvent(event)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.finish()

    def insertFromMimeData(self, source):

        ## Pasted line breaks become spaces.
        if source is None:
            return
        text = source.text().replace("\r\n", "\n")
        self.insertPlainText(text.replace("\n", " "))


class TextRow(QWidget):
    """The middle cell of a key row: the coloured preview of the text, and under it the box to edit it."""

    def __init__(self, text):
        super().__init__()
        self.preview = value_label(text, rich=True)
        self.box = TextBox(text)

        ## The preview follows the box while the user types.
        self.box.textChanged.connect(self._refresh)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        layout.addWidget(self.preview)
        layout.addWidget(self.box)

    def _refresh(self):
        html = tags_to_html(self.box.toPlainText())
        self.preview.setText(html)

# endregion


# region NodeForm

class NodeForm(QScrollArea):
    """A scrollable list of field rows for one chapter, task, or action."""

    ## The page uses this to copy the new value into the CODE tab YAML.
    field_edited = pyqtSignal(object, str, str)

    ## field, key. The page opens this key in the CODE tab YAML.
    key_clicked = pyqtSignal(str, str)

    ## key, text. The page copies this English text into the CSV.
    text_edited = pyqtSignal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.holder = QWidget()
        self.setWidget(self.holder)
        self.grid = QGridLayout(self.holder)

        ## Column 1 (the value) stretches.
        ## The key box in column 2 keeps a fixed minimum width.
        self.grid.setColumnStretch(1, 1)
        self.grid.setColumnMinimumWidth(0, 170)
        self.grid.setColumnMinimumWidth(2, 120)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.row = 0

        ## dirty is True after a field value is written back into the node.
        self.dirty = False

    def clear(self):
        """Remove every widget from the grid, ready for a new node."""
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item is None:
                break
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self.row = 0
        self.dirty = False

    def add_row(self, name, widget, key=None, indent=0):
        """One field: name, value, and an optional key box on the right. indent=1 indents the name under a notify field."""
        self.grid.addWidget(field_label(name, indent), self.row, 0)
        self.grid.addWidget(widget, self.row, 1)
        if key:
            box = key_box(key)

            def on_click(field=name, key=key):
                self.key_clicked.emit(field, key)

            box.clicked.connect(on_click)
            self.grid.addWidget(box, self.row, 2, Qt.AlignmentFlag.AlignTop)
        self.row += 1

    def add_notify_rows(self, node, field, value, names):
        """Split a notify string into Display, Duration, and Message rows under the field name."""
        pos, rest = value.split("|", 1)
        kind, secs = pos.split(";", 1)
        self.add_row(field, value_label(""))

        ## parts holds the current pieces, so each box can rebuild the whole string.
        parts = {"kind": kind, "secs": secs, "rest": rest}
        display = value_display(kind)

        ## currentIndexChanged runs when the user picks a different Display.
        def apply_display(unused=0):
            parts["kind"] = display.currentData()
            self._apply_notify(node, field, parts)

        display.currentIndexChanged.connect(apply_display)
        self.add_row("Display", display, indent=1)

        ## A dlg string keeps a dialogue name here instead of seconds, so only a number gets a spin box.
        if secs.isdigit():
            number = int(secs)
            low, high = NOTIFY_DURATION_RANGE
            duration = value_spin(low, max(high, number), number)

            ## editingFinished runs when the user presses Enter or leaves the box.
            def apply_duration():
                parts["secs"] = str(duration.value())
                self._apply_notify(node, field, parts)

            duration.editingFinished.connect(apply_duration)
            self.add_row("Duration", duration, indent=1)
        else:
            self.add_row("Duration", value_label(secs), indent=1)
        for part in rest.split("|"):
            if not part:
                continue
            if part in names:
                widget = self.text_row(part, names[part])
            else:
                widget = value_label(part)
            self.add_row("Message", widget, key=part, indent=1)

    def add_edit_row(self, node, field, value):
        """A plain string field the user can type in. The change is written back into the node in memory."""
        box = value_edit(value)

        ## editingFinished runs when the user presses Enter or leaves the box.
        def apply():
            self._apply_edit(node, field, box)

        box.editingFinished.connect(apply)
        self.add_row(field, box)


    def add_choice_row(self, node, field, value, choices):
        """A dropdown field. The change is written back into the node in memory, same as a type-in box."""
        box = value_choice(choices, choice_text(value))

        ## currentTextChanged runs when the user picks a different item.
        def apply(unused=""):
            self._apply_edit(node, field, box)

        box.currentTextChanged.connect(apply)
        self.add_row(field, box)

    def add_spin_row(self, node, field, value, low, high):
        """A number field with up and down arrows. The change is written back when the user presses Enter or leaves the box, same as a type-in box, so the
        CODE tab is not updated on every arrow click."""
        box = value_spin(low, high, value)

        ## editingFinished runs when the user presses Enter or leaves the box, not on every tick.
        def apply():
            self._apply_edit(node, field, box)

        box.editingFinished.connect(apply)
        self.add_row(field, box)

    def text_row(self, key, text):
        """The preview and edit box for a key's English text. Finishing the box says text_edited for that key."""
        row = TextRow(text)

        def apply(new, key=key):
            self._apply_text(key, new)

        row.box.text_edited.connect(apply)
        return row

    def _apply_text(self, key, text):
        """Mark the form dirty and pass a finished text on. Nothing is saved to disk."""
        self.dirty = True
        self.text_edited.emit(key, text)

    def _apply_edit(self, node, field, box):
        """Write the box text into the node if it changed, and mark the form dirty. Nothing is saved to disk."""
        if isinstance(box, QSpinBox):
            number = box.value()
            if node.get(field) == number:
                return
            node[field] = number
            self.dirty = True
            self.field_edited.emit(node, field, str(number))
            return
        if isinstance(box, QComboBox):
            text = box.currentText()
        else:
            text = box.text()
        if choice_text(node.get(field)) == text:
            return
        node[field] = text
        self.dirty = True
        self.field_edited.emit(node, field, text)

    def _apply_notify(self, node, field, parts):
        """Join the notify parts and write the new string into the node if it changed. Nothing is saved to disk."""
        text = notify_string(parts["kind"], parts["secs"], parts["rest"])
        if node.get(field) == text:
            return
        node[field] = text
        self.dirty = True
        self.field_edited.emit(node, field, text)

    def show_node(self, node, names):
        """Fill the form from a chapter, task, or action dict. Lists and dicts, such as Tasks, are skipped. A string that is a key in names gets coloured
        text and a key box. A notify-style string splits into Display, Duration, and Message. A field in FIELD_CHOICES gets a dropdown. An int in
        NUMBER_FIELDS gets a spin box. A plain string can be typed in."""
        self.clear()
        if not isinstance(node, dict):
            return
        for field, value in node.items():
            if isinstance(value, (list, dict)):
                continue

            ## New: notify strings get their own Display/Duration/Message rows.
            if is_notify(value):
                self.add_notify_rows(node, field, value, names)
            elif field in FIELD_CHOICES:
                self.add_choice_row(node, field, value, FIELD_CHOICES[field])
            elif field in NUMBER_FIELDS:
                number = int_value(value)
                if number is not None:
                    low, high = spin_range(field, number)
                    self.add_spin_row(node, field, number, low, high)
                elif isinstance(value, str):
                    self.add_edit_row(node, field, value)
                else:
                    self.add_row(field, value_label(str(value)))
            elif isinstance(value, str) and value in names:
                text = self.text_row(value, names[value])
                self.add_row(field, text, key=value)
            elif isinstance(value, str):
                self.add_edit_row(node, field, value)
            else:
                self.add_row(field, value_label(str(value)))
        self.grid.setRowStretch(self.row, 1)

# endregion
