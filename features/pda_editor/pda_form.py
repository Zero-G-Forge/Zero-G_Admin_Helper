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
## Blocks such as RepeatConditions and OnCompleteSignal open up into indented rows. A change inside one says sub_edited with the steps to it, such as
## ["RepeatConditions", "NumRepeats"], so the page can change just that line in the CODE tab YAML.
## Rewards opens up too: each reward is a numbered row with its Type dropdown, Count and Meta spin boxes, Item box and Faction list.
## Ops lists, such as OnCompletePlayfieldOps, open up too. Each Ops string splits into its named parts; a change joins the string back together.
## ChapterActivation opens up into its Checks, and plain lists such as RewardedChapters, Names, and Types into one type-in box per item.
## Guiding is a dropdown, and StatChange splits into Stat, Sign, and Value rows. A Name under a Check such as WindowOpened suggests the known names.
## A list of plain values, such as Names, has a + button that copies the last item, and a - button on each item while more than one is left.
## ==========================================

# region Imports

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (QComboBox, QCompleter, QGridLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy, QSpinBox,
                             QVBoxLayout, QWidget)

from features.pda_editor.pda_choices import (BLOCK_FIELDS, CONTEXT_CHOICES, FIELD_CHOICES, KEY_LIST_FIELDS, NAME_SUGGESTIONS, NOTIFY_DURATION_RANGE,
                                             NUMBER_FIELDS, PLAYER_STATS, STAT_SIGNS, YES_NO, choice_text, int_value, spin_range)

from features.pda_editor.pda_ops import OPS_FIELDS, join_op, join_stat, op_choices, op_labels, parse_op, parse_stat, set_op_part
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

    ## node, steps, value. A value inside a block or a list changed, such as RepeatConditions > NumRepeats. The page copies it into the CODE tab YAML.
    sub_edited = pyqtSignal(object, list, object)

    ## node, steps, action, value. A plain list item was added ("add", after the item at steps) or removed ("remove", the item at steps).
    list_edited = pyqtSignal(object, list, str, object)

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

    def add_notify_rows(self, node, field, value, names, indent=0, steps=None):
        """Split a notify string into Display, Duration, and Message rows under the field name. indent and steps are for a notify string inside a block
        or a list, such as a ChapterActivation NotifyMessage; then a change is sent with sub_edited."""
        pos, rest = value.split("|", 1)
        kind, secs = pos.split(";", 1)
        self.add_row(field, value_label(""), indent=indent)

        ## parts holds the current pieces, so each box can rebuild the whole string.
        parts = {"kind": kind, "secs": secs, "rest": rest}
        display = value_display(kind)

        ## currentIndexChanged runs when the user picks a different Display.
        def apply_display(unused=0):
            parts["kind"] = display.currentData()
            self._apply_notify(node, field, parts, steps)

        display.currentIndexChanged.connect(apply_display)
        self.add_row("Display", display, indent=indent + 1)

        ## A dlg string keeps a dialogue name here instead of seconds, so only a number gets a spin box.
        if secs.isdigit():
            number = int(secs)
            low, high = NOTIFY_DURATION_RANGE
            duration = value_spin(low, max(high, number), number)

            ## editingFinished runs when the user presses Enter or leaves the box.
            def apply_duration():
                parts["secs"] = str(duration.value())
                self._apply_notify(node, field, parts, steps)

            duration.editingFinished.connect(apply_duration)
            self.add_row("Duration", duration, indent=indent + 1)
        else:
            self.add_row("Duration", value_label(secs), indent=indent + 1)
        for part in rest.split("|"):
            if not part:
                continue
            if part in names:
                widget = self.text_row(part, names[part])
            else:
                widget = value_label(part)
            self.add_row("Message", widget, key=part, indent=indent + 1)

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

    def add_block_rows(self, node, steps, label, value, names, indent, context=None):
        """A block or a list, such as RepeatConditions: a title row, then one indented row for each value inside. steps is the path from the node to
        this block, such as ["RepeatConditions"]."""

        ## context is the block name for CONTEXT_CHOICES. A list item such as Rewards #1 keeps the list's name, so its Type still gets REWARD_TYPES.
        context = context or label

        ## A list of plain values, such as Names, gets + on its title row and - on each item.
        plain = isinstance(value, list) and bool(value) and not any(isinstance(child, (dict, list)) for child in value)
        self.add_row(label, self.list_button("+", node, steps, names) if plain else value_label(""), indent=indent)
        if isinstance(value, dict):
            for key, child in value.items():
                self.add_value_rows(node, steps + [key], key, child, names, indent + 1, context)
        elif isinstance(value, list):
            for number, child in enumerate(value):
                first_row = self.row

                ## List items are numbered from 1 on screen. Their steps count from 0.
                self.add_value_rows(node, steps + [number], "#" + str(number + 1), child, names, indent + 1, context)
                if plain:
                    remove = self.list_button("-", node, steps + [number], names)

                    ## The last item cannot be removed, so the list never ends up empty.
                    remove.setEnabled(len(value) > 1)
                    self.grid.addWidget(remove, first_row, 3, Qt.AlignmentFlag.AlignTop)

    def list_button(self, text, node, steps, names):
        """A small + or - button. + copies the last item of the list at steps, and - removes the item at steps."""
        button = QPushButton(text)
        button.setObjectName("ListAdd" if text == "+" else "ListRemove")
        button.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        button.setToolTip("Add a copy of the last item" if text == "+" else "Remove this item")

        def on_click(unused=False):
            if text == "+":
                self._add_item(node, steps, names)
            else:
                self._remove_item(node, steps, names)

        button.clicked.connect(on_click)
        return button

    def _add_item(self, node, steps, names):
        """Copy the last item of the list at steps, say list_edited, and show the node again with the new row. Nothing is saved to disk."""
        items = node
        for step in steps:
            items = items[step]
        if not isinstance(items, list) or not items:
            return
        value = items[-1]
        items.append(value)
        self.list_edited.emit(node, list(steps) + [len(items) - 2], "add", value)
        self.show_node(node, names)
        self.dirty = True

    def _remove_item(self, node, steps, names):
        """Remove the list item at steps, unless it is the last one left, say list_edited, and show the node again. Nothing is saved to disk."""
        items = node
        for step in steps[:-1]:
            items = items[step]
        if not isinstance(items, list) or len(items) < 2:
            return
        value = items.pop(steps[-1])
        self.list_edited.emit(node, list(steps), "remove", value)
        self.show_node(node, names)
        self.dirty = True

    def add_value_rows(self, node, steps, label, value, names, indent, parent):
        """One value inside a block: a nested block or list opens up again, anything else gets one row."""
        if isinstance(value, dict) and isinstance(steps[-1], int):
            self.add_block_rows(node, steps, label, value, names, indent, parent)
        elif isinstance(value, (dict, list)):
            self.add_block_rows(node, steps, label, value, names, indent)
        else:
            self.add_sub_row(node, steps, label, value, names, indent, parent)

    def add_sub_row(self, node, steps, label, value, names, indent, parent):
        """One editable value inside a block, picked the same way as a top-level field: a dropdown, a spin box, a text row for a key, or a type-in box.
        parent is the block name, for CONTEXT_CHOICES."""

        ## One string in an Ops list, such as DevicePower: Relay; PirateWave1; true, opens up into its named parts.
        if parent in OPS_FIELDS and parse_op(value) is not None:
            self.add_op_rows(node, steps, label, value, indent)
            return

        ## A StatChange condition inside a block, such as a ChapterActivation Check, splits into its parts too.
        if label == "StatChange" and parse_stat(value) is not None:
            self.add_stat_rows(node, steps, label, value, indent)
            return

        ## A chapter or task key in a list such as RewardedChapters: the key itself is typed in, and the English title shows as a tooltip.
        if parent in KEY_LIST_FIELDS and isinstance(value, str):
            edit = value_edit(value)
            edit.setToolTip(names.get(value, ""))

            def apply_key(edit=edit):
                self._apply_sub(node, steps, edit.text())
                edit.setToolTip(names.get(edit.text(), ""))

            edit.editingFinished.connect(apply_key)
            self.add_row(label, edit, indent=indent)
            return
        field = label
        choices = CONTEXT_CHOICES.get((parent, field)) or FIELD_CHOICES.get(field)

        ## A yes/no stored as a real true or false also gets the yes/no dropdown.
        if choices is None and isinstance(value, bool):
            choices = YES_NO
        if is_notify(value):
            self.add_notify_rows(node, field, value, names, indent=indent, steps=steps)
        elif choices is not None:
            box = value_choice(choices, choice_text(value))

            def apply_choice(unused="", box=box):
                self._apply_sub(node, steps, box.currentText())

            box.currentTextChanged.connect(apply_choice)
            self.add_row(field, box, indent=indent)
        elif field in NUMBER_FIELDS and int_value(value) is not None:
            number = int_value(value) or 0
            low, high = spin_range(field, number)
            spin = value_spin(low, high, number)

            ## editingFinished runs when the user presses Enter or leaves the box, not on every tick.
            def apply_spin(spin=spin):
                self._apply_sub(node, steps, spin.value())

            spin.editingFinished.connect(apply_spin)
            self.add_row(field, spin, indent=indent)
        elif isinstance(value, str) and value in names:
            self.add_row(field, self.text_row(value, names[value]), key=value, indent=indent)
        elif isinstance(value, str):
            edit = value_edit(value)
            self._suggest_names(edit, node, steps, parent)

            def apply_edit(edit=edit):
                self._apply_sub(node, steps, edit.text())

            edit.editingFinished.connect(apply_edit)
            self.add_row(field, edit, indent=indent)
        else:
            self.add_row(field, value_label(str(value)), indent=indent)

    def add_op_rows(self, node, steps, label, value, indent):
        """An Ops string: a title row with its kind, then one indented row for each part. InventoryOp entries are numbered, such as #2 Count."""
        op = parse_op(value)
        assert op is not None
        self.add_row(label, value_label(op["kind"]), indent=indent)
        labels = op_labels(op)
        many = len(op["groups"]) > 1
        for group, parts in enumerate(op["groups"]):
            for index, raw in enumerate(parts):
                name = labels[index]
                text = raw.strip()
                choices = op_choices(op["kind"], name, text)
                if choices is not None:
                    widget = value_choice(choices, text)

                    def apply_choice(unused="", box=widget, group=group, index=index):
                        self._apply_op(node, steps, group, index, box.currentText())

                    widget.currentTextChanged.connect(apply_choice)
                else:
                    widget = value_edit(text)

                    def apply_edit(edit=widget, group=group, index=index):
                        self._apply_op(node, steps, group, index, edit.text())

                    widget.editingFinished.connect(apply_edit)
                self.add_row(("#" + str(group + 1) + " " if many else "") + name, widget, indent=indent + 1)

    def add_stat_rows(self, node, steps, label, value, indent):
        """A StatChange condition, such as Food < 100: a title row, then Stat and Sign dropdowns and a Value box. A change joins it back together."""
        stat, sign, number = parse_stat(value) or ("", "", "")
        self.add_row(label, value_label(""), indent=indent)
        stat_box = value_choice(PLAYER_STATS, stat)
        sign_box = value_choice(STAT_SIGNS, sign)
        number_box = value_edit(number)

        def apply(unused="", stat_box=stat_box, sign_box=sign_box, number_box=number_box):
            self._apply_sub(node, steps, join_stat(stat_box.currentText(), sign_box.currentText(), number_box.text().strip()))

        stat_box.currentTextChanged.connect(apply)
        sign_box.currentTextChanged.connect(apply)
        number_box.editingFinished.connect(apply)
        self.add_row("Stat", stat_box, indent=indent + 1)
        self.add_row("Sign", sign_box, indent=indent + 1)
        self.add_row("Value", number_box, indent=indent + 1)

    def _suggest_names(self, edit, node, steps, parent):
        """Offer the known names while typing a Name, when its Check has a built-in list, such as WindowOpened. Any name can still be typed."""
        if parent != "Names" or len(steps) < 2:
            return
        holder = node
        for step in steps[:-2]:
            holder = holder[step]
        check = holder.get("Check") if isinstance(holder, dict) else None
        names = NAME_SUGGESTIONS.get(str(check))
        if names:
            completer = QCompleter(list(names), edit)
            completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
            edit.setCompleter(completer)

    def _apply_op(self, node, steps, group, index, text):
        """Change one part of the Ops string now in the node, join it back, and pass it on like any value inside a block."""
        holder = node
        for step in steps:
            holder = holder[step]
        op = parse_op(holder)
        if op is None:
            return
        set_op_part(op, group, index, text)
        self._apply_sub(node, steps, join_op(op))

    def _apply_sub(self, node, steps, value):
        """Write a value inside a block or a list into the node if it changed, mark the form dirty, and say sub_edited. Nothing is saved to disk."""
        holder = node
        for step in steps[:-1]:
            holder = holder[step]
        last = steps[-1]
        old = holder[last]

        ## A real true or false stays a real one, so the YAML keeps it plain.
        if isinstance(old, bool) and value in YES_NO:
            value = value == "true"
        if old == value and type(old) is type(value):
            return
        if isinstance(value, str) and not isinstance(old, bool) and choice_text(old) == value:
            return
        holder[last] = value
        self.dirty = True
        self.sub_edited.emit(node, list(steps), value)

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

    def _apply_notify(self, node, field, parts, steps=None):
        """Join the notify parts and write the new string into the node if it changed. Nothing is saved to disk."""
        text = notify_string(parts["kind"], parts["secs"], parts["rest"])

        ## Inside a block or a list, the steps say where the string sits.
        if steps is not None:
            self._apply_sub(node, steps, text)
            return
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

                ## Blocks such as RepeatConditions open up into indented rows. Other blocks and lists, such as Tasks, are still skipped.
                if field in BLOCK_FIELDS or field in OPS_FIELDS:
                    self.add_block_rows(node, [field], field, value, names, 0)
                continue

            ## A StatChange condition splits into Stat, Sign, and Value rows. Its change goes out as sub_edited, like a value inside a block.
            if field == "StatChange" and parse_stat(value) is not None:
                self.add_stat_rows(node, [field], field, value, 0)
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
