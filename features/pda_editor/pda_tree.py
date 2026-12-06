## ==========================================
## ZERO-G ADMIN HELPER - PDA CHAPTER TREE
## Left-hand tree for the PDA VIEW tab:
## category rows use in-game tab names and order, then one child row per chapter.
## Titles use tags_to_html so game colours show. Tasks and actions come later.
## ==========================================

# region Imports

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLabel, QTreeWidget, QTreeWidgetItem, QTreeWidgetItemIterator, QLineEdit

from features.pda_editor.pda_data import search_matches
from features.pda_editor.pda_tags import plain_text, tags_to_html

# endregion


# region Constants

## Hidden slot on each chapter row, used later to read the chapter dict.
NODE = int(Qt.ItemDataRole.UserRole)

## Set on a row that still has a dummy child. Cleared when it is expanded.
LAZY = NODE + 1

## Raw YAML category key on a category row, so the display name can change without losing the original key.
CATEGORY = NODE + 2

## In-game tab names, in the game's order. Unknown categories keep their raw name and come after.
CATEGORY_TABS = {"Tutorial": "Read First", "SoloMission": "Solo Missions", "FAQ": "Empyriopedia", "JourneyBook": "Journey Book"}

# endregion


# region ChapterTree

class ChapterTree(QTreeWidget):
    """Category headers with coloured chapter titles under them."""

    def __init__(self, names, parent=None):
        super().__init__(parent)
        self.names = names

        ## Chapter key -> the lowercase text to search.
        ## PdaView fills it.
        self.index = {}

        ## The tree shows our labels, not a column header.
        self.setHeaderHidden(True)
        self.itemExpanded.connect(self._on_expanded)

    def title_of(self, key):
        """English text for a key, or the key itself when it is not in the CSV."""
        return self.names.get(key, key)

    def category_title(self, cat):
        """The in-game tab name, or the raw key if we do not have a name for it."""
        return CATEGORY_TABS.get(cat, cat)

    def display_title(self, chapter):
        """English title, with (Group) in front when the chapter has a Group key that is in the CSV."""
        key = chapter.get("ChapterTitle") or ""
        title = self.title_of(key)
        gkey = chapter.get("Group")
        if not gkey or gkey not in self.names:
            return title
        group = plain_text(self.names[gkey])
        return "[ffffff](" + group + ") " + title

    def add_chapter(self, parent, chapter):
        """One chapter row under its category, with a coloured title."""
        title = self.display_title(chapter)
        item = QTreeWidgetItem(parent)
        item.setData(0, NODE, chapter)

        ## AccessibleTextRole holds the plain title so lesson 5 can filter on it.
        item.setData(0, Qt.ItemDataRole.AccessibleTextRole, plain_text(title))

        ## The label draws the colours; the item's own text stays empty.
        item.setText(0, "")
        label = QLabel(tags_to_html(title))
        label.setTextFormat(Qt.TextFormat.RichText)
        label.setStyleSheet("background: transparent;")
        self.setItemWidget(item, 0, label)
        if chapter.get("Tasks"):
            self._mark_lazy(item)
        return item

    def fill(self, chapters):
        """Rebuild the tree from a Chapters list, like the one load_yaml returns. Categories use in-game tab names, in the game's order."""
        self.clear()
        groups = {}
        for chapter in chapters:
            cat = chapter.get("Category") or "?"
            if cat not in groups:
                groups[cat] = []
            groups[cat].append(chapter)

        ## Known tabs first, in game order.
        ## Any other category keeps its raw name and is added after, A to Z.
        known = []
        for cat in CATEGORY_TABS:
            if cat in groups:
                known.append(cat)
        other = []
        for cat in groups:
            if cat not in CATEGORY_TABS:
                other.append(cat)
        other.sort()
        for cat in known + other:
            item = QTreeWidgetItem(self, [self.category_title(cat)])
            item.setData(0, CATEGORY, cat)
            for chapter in groups[cat]:
                self.add_chapter(item, chapter)
        self.open_default()

    def open_default(self):
        """Expand Read First and make it the current item, when that tab is in the tree."""
        for i in range(self.topLevelItemCount()):
            item = self.topLevelItem(i)
            if item is None:
                continue
            if item.data(0, CATEGORY) == "Tutorial":
                item.setExpanded(True)
                self.setCurrentItem(item)
                return

    def _mark_lazy(self, item):
        ## A dummy child makes the expand arrow show. Real children are added when the row is opened.
        item.setData(0, LAZY, True)
        QTreeWidgetItem(item)

    def add_row(self, parent, node, title, lazy=False):
        """A task or action row, with a coloured title like a chapter."""
        item = QTreeWidgetItem(parent)
        item.setData(0, NODE, node)
        item.setData(0, Qt.ItemDataRole.AccessibleTextRole, plain_text(title))
        item.setText(0, "")
        label = QLabel(tags_to_html(title))
        label.setTextFormat(Qt.TextFormat.RichText)
        label.setStyleSheet("background: transparent;")
        self.setItemWidget(item, 0, label)
        if lazy:
            self._mark_lazy(item)
        return item

    def _on_expanded(self, item):
        """Replace the dummy child with the real tasks or actions."""
        if not item.data(0, LAZY):
            return
        item.setData(0, LAZY, False)
        item.takeChildren()
        node = item.data(0, NODE)
        if not isinstance(node, dict):
            return
        if "ChapterTitle" in node:
            for task in node.get("Tasks") or []:
                title = self.title_of(task.get("TaskTitle") or "Task")
                self.add_row(item, task, title, lazy=bool(task.get("Actions")))
            return
        if "TaskTitle" in node:
            for action in node.get("Actions") or []:
                title = self.title_of(action.get("ActionTitle") or "Action")
                self.add_row(item, action, title)

    def retitle(self, key):
        """Redraw every row that shows this key, after its English text changed in self.names. A row that is not opened yet is built later from the new
        text."""
        found = QTreeWidgetItemIterator(self)
        while found.value() is not None:
            item = found.value()
            found += 1
            self._retitle_item(item, key)

    def _retitle_item(self, item, key):
        """Redraw one row if it uses this key."""
        node = item.data(0, NODE)
        if not isinstance(node, dict):
            return
        fields = ("ChapterTitle", "TaskTitle", "ActionTitle", "Group")
        if key not in [node.get(field) for field in fields]:
            return
        if "ChapterTitle" in node:
            title = self.display_title(node)
        elif "TaskTitle" in node:
            task = node.get("TaskTitle") or "Task"
            title = self.title_of(task)
        else:
            action = node.get("ActionTitle") or "Action"
            title = self.title_of(action)
        role = Qt.ItemDataRole.AccessibleTextRole
        item.setData(0, role, plain_text(title))
        label = self.itemWidget(item, 0)
        if isinstance(label, QLabel):
            label.setText(tags_to_html(title))

    def filter(self, text):
        """Show chapters whose plain title contains text, ignoring case. A category hides when none of its chapters match. A blank box shows every row."""

        ## needle is the search text, already lowercased. A blank needle means show every row.
        needle = (text or "").strip().lower()
        for i in range(self.topLevelItemCount()):
            cat = self.topLevelItem(i)
            if cat is None:
                continue
            any_shown = False
            for j in range(cat.childCount()):
                chapter = cat.child(j)
                if chapter is None:
                    continue
                title = chapter.data(0, Qt.ItemDataRole.AccessibleTextRole) or ""

                ## The title, the key and everything the chapter says, all in one text. Every word must be in it.
                node = chapter.data(0, NODE)
                key = ""
                if isinstance(node, dict):
                    key = str(node.get("ChapterTitle") or "")
                text = title + " " + key + " "
                text += self.index.get(key, "")
                show = search_matches(text, needle)
                chapter.setHidden(not show)
                if show:
                    any_shown = True
            cat.setHidden(bool(needle) and not any_shown)

    def make_filter_box(self, parent=None):
        """A search box already wired to filter(). Lesson 8 will place it above the tree."""
        box = QLineEdit(parent)
        box.setPlaceholderText("Filter chapters")
        box.setToolTip("Type words. A chapter shows when every word is in its title, its pda_ key or any text in it.")
        box.textChanged.connect(self.filter)
        return box

# endregion
