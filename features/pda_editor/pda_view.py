## ==========================================
## ZERO-G ADMIN HELPER - PDA VIEW
## The VIEW tab: a splitter with the chapter tree and its filter box on the left, and the field form on the right. Clicking a chapter, task, or action
## fills the form.
## A typed field is sent out with its YAML path, so the page can update the CODE tab.
## A value inside a block, such as RepeatConditions > NumRepeats, is sent out with its YAML path and the steps to it.
## An added or removed list item, such as a second Name, is sent out the same way, with add or remove.
## Clicking a key box is sent out with its YAML path and the key, so the page can open that line in CODE.
## A finished English text edit is sent out with its key, so the page can write it into the CSV. The names map and the tree titles are updated here.
## update_names takes a whole new names map, such as after typing in the CSV tab, and redraws only what changed.
## ==========================================

# region Imports

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QSplitter, QVBoxLayout, QWidget

from features.pda_editor.pda_data import TITLE_KEYS, chapter_index
from features.pda_editor.pda_form import NodeForm
from features.pda_editor.pda_tree import NODE, ChapterTree

# endregion


# region PdaView

class PdaView(QWidget):
    """Filter and tree on the left, field form on the right, in a splitter."""

    ## path, field, value. The page writes this into the CODE tab YAML.
    yaml_field_edited = pyqtSignal(list, str, str)

    ## path, field, key. The page opens this key in the CODE tab YAML.
    yaml_key_clicked = pyqtSignal(list, str, str)

    ## key, text. The page writes this English text into the CSV.
    csv_text_edited = pyqtSignal(str, str)

    ## path, steps, value. A value inside a block or a list; the page writes it into the CODE tab YAML.
    yaml_sub_edited = pyqtSignal(list, list, object)

    ## path, steps, action, value. A list item was added or removed; the page adds or removes that line in the CODE tab YAML.
    yaml_list_edited = pyqtSignal(list, list, str, object)

    def __init__(self, names=None, chapters=None, parent=None):
        super().__init__(parent)
        self.names = names or {}
        self.tree = ChapterTree(self.names)
        self.form = NodeForm()
        self.filter_box = self.tree.make_filter_box()

        ## Same object name as the chapter search box on the CODE tab, so the existing stylesheet applies.
        self.filter_box.setObjectName("EcfSearchBox")

        left = QWidget()
        left_box = QVBoxLayout(left)
        left_box.setContentsMargins(0, 0, 0, 0)
        left_box.addWidget(self.filter_box)
        left_box.addWidget(self.tree)

        self.split = QSplitter(Qt.Orientation.Horizontal)
        self.split.addWidget(left)
        self.split.addWidget(self.form)
        self.split.setStretchFactor(0, 1)
        self.split.setStretchFactor(1, 2)
        self.split.setSizes([320, 680])

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.split)

        self.tree.currentItemChanged.connect(self._picked)
        self.form.field_edited.connect(self._on_field_edited)
        self.form.key_clicked.connect(self._on_key_clicked)
        self.form.text_edited.connect(self._on_text_edited)
        self.form.sub_edited.connect(self._on_sub_edited)
        self.form.list_edited.connect(self._on_list_edited)
        self.chapters = chapters or []
        if chapters:
            self.tree.fill(chapters)
        self.reindex()

    def set_data(self, names, chapters):
        """Load a new names map and chapter list, and clear the form."""
        self.names = names or {}
        self.chapters = chapters or []
        self.tree.names = self.names
        self.tree.fill(self.chapters)
        self.reindex()

        ## A search typed before the file opened still applies.
        self.tree.filter(self.filter_box.text())
        self.form.clear()

    def reindex(self):
        """Rebuild the text each chapter is searched by, after the names or the chapters changed."""
        names = self.names
        self.tree.index = chapter_index(self.chapters, names)

    def _picked(self, item, previous):
        """Show the selected chapter, task, or action. A category row, or no selection, clears the form."""
        node = None
        if item is not None:
            node = item.data(0, NODE)
        if isinstance(node, dict):
            self.form.show_node(node, self.names)
        else:
            self.form.clear()

    def node_path(self, item):
        """The (title key, value) steps from a chapter down to this item, for write_yaml_field."""
        parts = []
        while item is not None:
            node = item.data(0, NODE)
            if isinstance(node, dict):
                for key in TITLE_KEYS:
                    if key in node:
                        parts.append((key, node[key]))
                        break
            item = item.parent()
        parts.reverse()
        return parts

    def _on_field_edited(self, node, field, value):
        """Forward a form edit, with the path of the current tree item."""
        item = self.tree.currentItem()
        path = self.node_path(item)
        if not path:
            return
        self.yaml_field_edited.emit(path, field, value)

    def _on_sub_edited(self, node, steps, value):
        """Forward an edit inside a block or a list, with the path of the current tree item."""
        item = self.tree.currentItem()
        path = self.node_path(item)
        if not path:
            return
        self.yaml_sub_edited.emit(path, steps, value)

    def _on_list_edited(self, node, steps, action, value):
        """Forward an added or removed list item, with the path of the current tree item."""
        item = self.tree.currentItem()
        path = self.node_path(item)
        if not path:
            return
        self.yaml_list_edited.emit(path, steps, action, value)

    def _on_key_clicked(self, field, key):
        """Forward a key-box click, with the path of the current tree item."""
        item = self.tree.currentItem()
        path = self.node_path(item)
        if not path:
            return
        self.yaml_key_clicked.emit(path, field, key)

    def set_text(self, key, text):
        """Use a new English text for a key: update the names map and redraw the tree titles. An empty text drops the name, so the tree shows the key."""
        if text.strip():
            self.names[key] = text
        else:
            self.names.pop(key, None)
        self.tree.retitle(key)
        self.reindex()

    def update_names(self, names, changed=None):
        """Use a whole new names map, such as after typing in the CSV tab. changed is the keys whose text changed; the page works it out once, because the
        Mission Editor can share this same map. Only those rows are redrawn, and the form shows the new text."""
        if changed is None:
            changed = [key for key in set(self.names) | set(names) if self.names.get(key) != names.get(key)]
        if not changed:
            return

        ## Same dict object, so the tree and the form keep seeing it.
        if self.names is not names:
            self.names.clear()
            self.names.update(names)
        self.tree.names = self.names

        ## A few keys: redraw just those rows. Many keys, such as a pasted file: build the tree again.
        if len(changed) <= 50:
            for key in changed:
                self.tree.retitle(key)
        else:
            self.tree.fill(self.chapters)
        self.reindex()
        self.tree.filter(self.filter_box.text())
        self._picked(self.tree.currentItem(), None)

    def _on_text_edited(self, key, text):
        """A form box was finished: update here, then tell the page."""
        self.set_text(key, text)
        self.csv_text_edited.emit(key, text)

# endregion
