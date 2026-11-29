## ==========================================
## ZERO-G ADMIN HELPER - PDA CHAPTER TREE
## Left-hand tree for the PDA VIEW tab:
## a category row (FAQ, Tutorial, and so
## on), then one child row per chapter.
## Titles use tags_to_html so game colours
## show. Tasks and actions come later.
## ==========================================

# region Imports

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QLabel,
    QTreeWidget,
    QTreeWidgetItem,
)

from features.pda_editor.pda_tags import (
    plain_text,
    tags_to_html,
)

# endregion


# region Constants

## Hidden slot on each chapter row, used
## later to read the chapter dict.
NODE = int(Qt.ItemDataRole.UserRole)

# endregion


# region ChapterTree

class ChapterTree(QTreeWidget):
    """Category headers with coloured
    chapter titles under them."""

    def __init__(self, names, parent=None):
        super().__init__(parent)
        self.names = names

        ## The tree shows our labels, not a
        ## column header.
        self.setHeaderHidden(True)

    def title_of(self, key):
        """English text for a key, or the
        key itself when it is not in the
        CSV."""
        return self.names.get(key, key)

    def display_title(self, chapter):
        """English title, with (Group) in
        front when the chapter has a Group
        key that is in the CSV."""
        key = chapter.get("ChapterTitle") or ""
        title = self.title_of(key)
        gkey = chapter.get("Group")
        if not gkey or gkey not in self.names:
            return title
        group = plain_text(self.names[gkey])
        return (
            "[ffffff](" + group + ") " + title
        )

    def add_chapter(self, parent, chapter):
        """One chapter row under its
        category, with a coloured title."""
        title = self.display_title(chapter)
        item = QTreeWidgetItem(parent)
        item.setData(0, NODE, chapter)

        ## AccessibleTextRole holds the plain
        ## title so lesson 5 can filter on it.
        item.setData(
            0,
            Qt.ItemDataRole.AccessibleTextRole,
            plain_text(title),
        )

        ## The label draws the colours; the
        ## item's own text stays empty.
        item.setText(0, "")
        label = QLabel(tags_to_html(title))
        label.setTextFormat(
            Qt.TextFormat.RichText
        )
        label.setStyleSheet(
            "background: transparent;"
        )
        self.setItemWidget(item, 0, label)
        return item

    def fill(self, chapters):
        """Rebuild the tree from a Chapters
        list, like the one load_yaml
        returns. Categories appear in the
        order they are first seen."""
        self.clear()
        cats = {}
        for chapter in chapters:
            cat = chapter.get("Category") or "?"
            if cat not in cats:
                cats[cat] = QTreeWidgetItem(
                    self, [cat]
                )
            self.add_chapter(
                cats[cat], chapter
            )

# endregion
