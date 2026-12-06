## ==========================================
## ZERO-G ADMIN HELPER - PDA FIND BAR
## A Find box for a text editor, such as the CODE or CSV tab. Ctrl+F shows it, Enter or F3 goes to the next match, Shift+Enter or Shift+F3 goes to the
## previous one, and Esc hides it. The current match is selected in the editor. Nothing is written to disk.
## ==========================================

# region Imports

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QKeySequence, QShortcut, QTextCursor, QTextDocument
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QPushButton, QSizePolicy, QWidget

# endregion


# region Find box

class FindBox(QLineEdit):
    """The Find type-in box. Enter finds the next match, Shift+Enter the previous one, and Esc hides the bar."""

    find_next = pyqtSignal()
    find_prev = pyqtSignal()
    close_bar = pyqtSignal()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                self.find_prev.emit()
            else:
                self.find_next.emit()
            return
        if event.key() == Qt.Key.Key_Escape:
            self.close_bar.emit()
            return
        super().keyPressEvent(event)

# endregion


# region Find bar

class FindBar(QWidget):
    """A hidden row above an editor: the Find box, Previous, Next, a match count, and Close."""

    def __init__(self, editor, parent=None):
        super().__init__(parent)
        self.editor = editor
        self.setObjectName("PdaFindBar")
        self.setVisible(False)

        row = QHBoxLayout(self)
        row.setContentsMargins(0, 4, 0, 4)
        row.setSpacing(8)
        self.box = FindBox()
        self.box.setObjectName("EcfSearchBox")
        self.box.setPlaceholderText("Find")
        self.box.setClearButtonEnabled(True)
        self.box.setMinimumWidth(160)
        self.box.textChanged.connect(self._on_text)
        self.box.find_next.connect(self.find_next)
        self.box.find_prev.connect(self.find_prev)
        self.box.close_bar.connect(self.close_bar)
        row.addWidget(self.box, stretch=1)

        self.btn_prev = QPushButton("Previous")
        self.btn_next = QPushButton("Next")
        self.btn_close = QPushButton("Close")
        for button, slot in ((self.btn_prev, self.find_prev), (self.btn_next, self.find_next), (self.btn_close, self.close_bar)):
            button.setObjectName("PdaFindButton")
            button.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            button.clicked.connect(slot)
            row.addWidget(button)

        self.lbl_count = QLabel("")
        self.lbl_count.setObjectName("PdaFindCount")
        row.addWidget(self.lbl_count)

        ## Shortcuts on the editor, so F3 and Esc work while the text has focus. Ctrl+F is handled by the page, so it can pick the tab.
        self._shortcut(QKeySequence(Qt.Key.Key_F3), self.find_next, editor)
        self._shortcut(QKeySequence("Shift+F3"), self.find_prev, editor)
        self._shortcut(QKeySequence(Qt.Key.Key_Escape), self._on_escape, editor)

    def _shortcut(self, key, slot, widget):
        """A shortcut that only runs when that widget, or a child of it, has focus."""
        shortcut = QShortcut(key, widget)
        shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        shortcut.activated.connect(slot)
        return shortcut

    def open(self):
        """Show the bar and put the cursor in the Find box, ready to type."""
        self.setVisible(True)
        self.box.setFocus()
        self.box.selectAll()
        if self.box.text():
            self._move(False)

    def close_bar(self):
        """Hide the bar and put the cursor back in the editor."""
        self.setVisible(False)
        self.lbl_count.setText("")
        self.editor.setFocus()

    def _on_escape(self):
        """Esc on the editor only hides the bar when it is already open, so it does not steal Esc at other times."""
        if self.isVisible():
            self.close_bar()

    def find_next(self):
        """Select the next match, wrapping around to the start. An empty box does nothing."""
        self._move(False)

    def find_prev(self):
        """Select the previous match, wrapping around to the end. An empty box does nothing."""
        self._move(True)

    def _on_text(self):
        """A new Find string starts from the current match, so typing more can stay on the same word if it still matches."""
        cursor = self.editor.textCursor()
        cursor.setPosition(cursor.selectionStart())
        self.editor.setTextCursor(cursor)
        self._move(False)

    def _move(self, backward):
        """Run one search from the cursor, then from the other end if nothing was found, and update the count."""
        query = self.box.text()
        if not query:
            self.lbl_count.setText("")
            return
        if not self.isVisible():
            self.setVisible(True)
        flags = QTextDocument.FindFlag.FindBackward if backward else QTextDocument.FindFlag(0)
        found = self.editor.find(query, flags)
        if not found:
            cursor = self.editor.textCursor()
            end = QTextCursor.MoveOperation.End if backward else QTextCursor.MoveOperation.Start
            cursor.movePosition(end)
            self.editor.setTextCursor(cursor)
            found = self.editor.find(query, flags)
        if not found:
            self.lbl_count.setText("No matches")
            return
        self._update_count()

    def _update_count(self):
        """Set the label to 'N of M' for the match the cursor is on, or just 'M matches' if the cursor is not on one."""
        query = self.box.text()
        document = self.editor.document()
        cursor = document.find(query)
        starts = []
        while not cursor.isNull():
            starts.append(cursor.selectionStart())
            cursor = document.find(query, cursor)
        if not starts:
            self.lbl_count.setText("No matches")
            return
        here = self.editor.textCursor().selectionStart()
        if here in starts:
            self.lbl_count.setText(str(starts.index(here) + 1) + " of " + str(len(starts)))
        else:
            self.lbl_count.setText(str(len(starts)) + " matches")

# endregion
