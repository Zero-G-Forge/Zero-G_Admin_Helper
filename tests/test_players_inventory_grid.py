## ==========================================
## TEST: tests/test_players_inventory_grid.py
## DESCRIPTION: The Players page INVENTORY grid: PLAYER BELT, BACKPACK and VIRTUAL BACKPACK sections, each cell with the item picture, name and amount.
## The hidden table still holds the COUNT cells, so SAVE & APPLY and RESET behave as before.
## ==========================================

# region Imports

import json
import os

import pytest

from PyQt6.QtGui import QColor, QImage
from PyQt6.QtWidgets import QLabel, QLineEdit

from tests.page_helpers import get_qapp, host, install, settle
from features.players import inventory_catalog
from features.server_files import file_store
from features.settings import app_settings

# endregion


# region Fixtures

PLAYERS = {"type": "PLAYER_CACHE", "player_list": [
    {"name": "Amy", "entityId": "1001", "status": "Online", "faction": "BBB", "playfield": "Omicron", "ping": 40, "steamId": "s1"}]}
INVENTORY = {"type": "API_RESULT", "status": "ok", "data": {"playerId": 1001,
                                                             "toolbelt": [{"id": 8195, "count": 1, "slotIdx": 0}, {"id": 558, "count": 3, "slotIdx": 1},
                                                                           {"id": 8198, "count": 2, "slotIdx": 2}],
                                                             "bag": [{"id": 8200, "count": 5, "slotIdx": 0}]}}

ITEMS_ECF = """{ +Item Id: 3, Name: Pistol
  Category: Weapons/Items
}

{ +Item Id: 8, Name: Drill
  Category: Tools/Items
}

{ +Item Id: 558, Name: pulseLaserDrone
  ShowUser: No
}
"""

BLOCKS_ECF = """{ +Block Id: 558, Name: Core
  CustomIcon: Core
}

{ +Block Id: 3, Name: StoneGrass
}
"""


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def write_picture(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    image = QImage(16, 16, QImage.Format.Format_RGB32)
    image.fill(QColor(0, 200, 255))
    assert image.save(path)


@pytest.fixture
def qapp():
    return get_qapp()


@pytest.fixture(autouse=True)
def downloaded_files(tmp_path, monkeypatch):
    """A small downloaded scenario with items, blocks, English names and two pictures."""
    monkeypatch.setattr(file_store, "SERVER_FILES_DIR", str(tmp_path / "server_files"))
    monkeypatch.setattr(app_settings, "APP_SETTINGS_FILE", str(tmp_path / "app_settings.json"))
    folder = os.path.join(str(tmp_path / "server_files"), "TestScenario")
    write(os.path.join(folder, "_manifest.json"), json.dumps({"files": {}, "scenario": "TestScenario"}))
    write(os.path.join(folder, "scenario", "Content", "Configuration", "ItemsConfig.ecf"), ITEMS_ECF)
    write(os.path.join(folder, "scenario", "Content", "Configuration", "BlocksConfig.ecf"), BLOCKS_ECF)
    names_csv = "KEY,English\nPistol,[c][37D2FF]M-5 Pistol[-][/c]\nDrill,Mechanical Drill\nCore,Core\n"
    write(os.path.join(folder, "scenario", "Extras", "Localization.csv"), names_csv)
    icons = os.path.join(folder, "scenario", "SharedData", "Content", "Bundles", "ItemIcons")
    write_picture(os.path.join(icons, "Pistol.png"))
    write_picture(os.path.join(icons, "Core.png"))
    inventory_catalog._CACHE.update({"key": None, "catalog": None})
    yield folder
    inventory_catalog._CACHE.update({"key": None, "catalog": None})


def grid_page(qapp, monkeypatch, tmp_path, inventory=INVENTORY):
    from features.players.players_page import PlayersPage
    from features.shared import loadouts
    monkeypatch.setattr(loadouts, "TEMPLATES_FILE", str(tmp_path / "loadouts.json"))
    bridge = install(monkeypatch, tmp_path, {"plys": PLAYERS, "api:Request_Player_GetInventory": inventory})
    page = PlayersPage()
    host(page, "admin")
    settle(qapp)
    page.tbl_players.selectRow(0)
    settle(qapp)
    return page, bridge


def cell_texts(page, section_key):
    cells = page.inventory_sections[section_key][2]
    return [(cell.findChild(QLabel, "PlayerInventoryName").text(), cell.findChild(QLineEdit, "PlayerInventoryAmount").text()) for cell in cells]

# endregion


# region Tests

def test_catalog_names_pictures_and_item_block_overlap(downloaded_files):
    catalog = inventory_catalog.load_catalog()

    ## A visible item wins over a block with the same id; a hidden item gives way to the block.
    ## Inventory ids: items are the ItemsConfig Id + 8192 (Pistol 3 -> 8195, Drill 8 -> 8200), blocks keep their BlocksConfig Id.
    assert inventory_catalog.describe_item(8195, catalog)[0] == "M-5 Pistol"
    assert inventory_catalog.describe_item(3, catalog)[0] == "StoneGrass"
    name, picture = inventory_catalog.describe_item(558, catalog)
    assert name == "Core" and picture and picture.endswith("Core.png")
    assert inventory_catalog.describe_item(8200, catalog) == ("Mechanical Drill", None)
    assert inventory_catalog.describe_item(8198, catalog) == ("Item 8198", None)


def test_grid_splits_belt_backpack_and_virtual_backpack(qapp, monkeypatch, tmp_path):
    page, bridge = grid_page(qapp, monkeypatch, tmp_path)
    assert not page.tbl_inventory.isVisible() and page.inventory_scroll.isVisible()
    assert cell_texts(page, "toolbelt") == [("M-5 Pistol", "1"), ("Core", "3"), ("Item 8198", "2")]
    assert cell_texts(page, "bag") == [("Mechanical Drill", "5")]

    ## The server sends no virtual backpack, so that section is shown with a note instead of made-up items.
    assert cell_texts(page, "virtualBackpack") == []
    assert page.inventory_sections["virtualBackpack"][1].text().startswith("Not available")


def test_grid_amount_edit_reaches_save_and_reset_restores_it(qapp, monkeypatch, tmp_path):
    page, bridge = grid_page(qapp, monkeypatch, tmp_path)
    belt_cells = page.inventory_sections["toolbelt"][2]
    bag_cells = page.inventory_sections["bag"][2]
    belt_cells[1].findChild(QLineEdit, "PlayerInventoryAmount").setText("9")
    belt_cells[1].findChild(QLineEdit, "PlayerInventoryAmount").textEdited.emit("9")
    bag_cells[0].findChild(QLineEdit, "PlayerInventoryAmount").setText("0")
    bag_cells[0].findChild(QLineEdit, "PlayerInventoryAmount").textEdited.emit("0")
    assert page.edited_inventory() == {"playerId": 1001,
                                       "toolbelt": [{"id": 8195, "count": 1, "slotIdx": 0}, {"id": 558, "count": 9, "slotIdx": 1},
                                                    {"id": 8198, "count": 2, "slotIdx": 2}],
                                       "bag": []}
    page._on_inventory_reset()
    assert cell_texts(page, "toolbelt") == [("M-5 Pistol", "1"), ("Core", "3"), ("Item 8198", "2")]
    assert cell_texts(page, "bag") == [("Mechanical Drill", "5")]
    assert page.edited_inventory()["bag"] == [{"id": 8200, "count": 5, "slotIdx": 0}]


def test_grid_bad_amount_is_refused(qapp, monkeypatch, tmp_path):
    page, bridge = grid_page(qapp, monkeypatch, tmp_path)
    cell = page.inventory_sections["bag"][2][0]
    cell.findChild(QLineEdit, "PlayerInventoryAmount").textEdited.emit("x")
    assert page.edited_inventory() is None


def test_virtual_backpack_shows_when_a_reply_has_it(qapp, monkeypatch, tmp_path):
    inventory = {"type": "API_RESULT", "status": "ok", "data": dict(INVENTORY["data"], virtualBackpack=[{"id": 8200, "count": 7, "slotIdx": 0}])}
    page, bridge = grid_page(qapp, monkeypatch, tmp_path, inventory)
    assert cell_texts(page, "virtualBackpack") == [("Mechanical Drill", "7")]
    assert page.inventory_sections["virtualBackpack"][2][0].findChild(QLineEdit, "PlayerInventoryAmount").isReadOnly()

# endregion
