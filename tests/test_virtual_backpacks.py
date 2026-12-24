## ==========================================
## TEST: tests/test_virtual_backpacks.py
## DESCRIPTION: Read-only EmpyrionBackpackExtender JSON: personal, faction, origin and global files, including Items:null.
## Also checks the Players page VIRTUAL BACKPACK grid and a copied local folder (Season 4 inspect, no writes).
## ==========================================

# region Imports

import json
import os

import pytest

from PyQt6.QtGui import QColor, QImage
from PyQt6.QtWidgets import QLineEdit

from features.players import inventory_catalog
from features.players import virtual_backpacks
from features.server_files import file_store
from features.settings import app_settings
from tests.page_helpers import get_qapp, host, install, settle
from tests.test_players_inventory_grid import INVENTORY, PLAYERS, cell_texts

# endregion


# region Fixtures

PERSONAL = {
    "OpendBySteamId": None,
    "OpendByName": None,
    "LastUsed": 1,
    "LastAccessPlayerName": "E21L",
    "LastAccessFactionName": "MEC",
    "Backpacks": [
        {"Items": [{"id": 8200, "name": None, "count": 2, "slotIdx": 0, "ammo": 0, "decay": 0}]},
        {"Items": None},
        {"Items": []},
    ],
}
EMPTY = {"Backpacks": [{"Items": None}, {"Items": []}]}
FACTION_FULL = {"Backpacks": [{"Items": [{"id": 8195, "name": None, "count": 1, "slotIdx": 0, "ammo": 0, "decay": 0}]}]}

ITEMS_ECF = """{ +Item Id: 3, Name: Pistol
  Category: Weapons/Items
}

{ +Item Id: 8, Name: Drill
  Category: Tools/Items
}
"""

BLOCKS_ECF = """{ +Block Id: 558, Name: Core
  CustomIcon: Core
}
"""


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle)


def write_picture(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    image = QImage(16, 16, QImage.Format.Format_RGB32)
    image.fill(QColor(0, 200, 255))
    assert image.save(path)


@pytest.fixture
def qapp():
    return get_qapp()


@pytest.fixture
def downloaded_files(tmp_path, monkeypatch):
    """A small downloaded scenario so backpack item ids can be named."""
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


def backpack_reply(personal=PERSONAL, faction=EMPTY, origin=EMPTY, global_file=EMPTY):
    def packed(kind, item_id, data):
        parsed = virtual_backpacks.parse_backpack_file(data, kind, item_id)
        parsed["ok"] = True
        return parsed

    return {
        "type": "BACKPACKS",
        "cmd": "player",
        "ok": True,
        "readOnly": True,
        "personal": packed("personal", "76561198000000001", personal),
        "faction": packed("faction", "103", faction),
        "origin": packed("origin", "1", origin),
        "origins": [packed("origin", "1", origin)],
        "global": packed("global", "global", global_file),
    }


def backpack_page(qapp, monkeypatch, tmp_path, reply):
    from features.players.players_page import PlayersPage
    from features.shared import loadouts
    monkeypatch.setattr(loadouts, "TEMPLATES_FILE", str(tmp_path / "loadouts.json"))
    players = {"type": "PLAYER_CACHE", "player_list": [dict(PLAYERS["player_list"][0], steamId="76561198000000001", factionId=103)]}
    install(monkeypatch, tmp_path, {"plys": players, "api:Request_Player_GetInventory": INVENTORY, "backpacks:": reply})
    page = PlayersPage()
    host(page, "admin")
    settle(qapp)
    page.tbl_players.selectRow(0)
    settle(qapp)
    return page

# endregion


# region Tests

def test_flatten_skips_null_and_empty_items():
    items = virtual_backpacks.flatten_items(PERSONAL)
    assert items == [{"id": 8200, "name": None, "count": 2, "slotIdx": 0, "ammo": 0, "decay": 0, "backpackIndex": 0}]
    assert virtual_backpacks.flatten_items(EMPTY) == []
    assert virtual_backpacks.parse_backpack_file(EMPTY, "faction", "103")["empty"] is True


def test_read_local_folder_covers_all_four_kinds(tmp_path):
    root = tmp_path / "Season4Copy" / "Mods" / "EmpyrionBackpackExtender"
    write_json(str(root / "Personal" / "76561198000000001.json"), PERSONAL)
    write_json(str(root / "Faction" / "103.json"), EMPTY)
    write_json(str(root / "Origin" / "1.json"), EMPTY)
    write_json(str(root / "Global" / "global.json"), EMPTY)
    listing = virtual_backpacks.read_local_folder(str(tmp_path / "Season4Copy"))
    assert listing["available"] is True
    assert listing["kinds"]["personal"][0]["items"][0]["id"] == 8200
    assert listing["kinds"]["faction"][0]["empty"] is True
    assert listing["kinds"]["origin"][0]["empty"] is True
    assert listing["kinds"]["global"][0]["empty"] is True
    missing = virtual_backpacks.read_local_file(str(root), "personal", "1")
    assert missing["exists"] is False and missing["empty"] is True


def test_player_command_is_read_only_json():
    line = virtual_backpacks.player_command("76561198000000001", 103, 1)
    assert line.startswith("backpacks:player:")
    body = json.loads(line.split(":", 2)[2])
    assert body == {"steamId": "76561198000000001", "factionId": 103, "originId": 1}


def test_grid_shows_personal_and_empty_shared_backpacks(qapp, monkeypatch, tmp_path, downloaded_files):
    page = backpack_page(qapp, monkeypatch, tmp_path, backpack_reply())

    ## Personal items use the 1.17 API id lookup: 8200 is Mechanical Drill.
    assert cell_texts(page, "virtualBackpack") == [("Mechanical Drill", "2")]
    assert page.inventory_sections["virtualBackpack"][2][0].findChild(QLineEdit, "PlayerInventoryAmount").isReadOnly()

    ## Empty faction, origin and global files show Empty, not Not available.
    assert cell_texts(page, "factionBackpack") == []
    assert page.inventory_sections["factionBackpack"][1].text() == "Empty."
    assert cell_texts(page, "originBackpack") == []
    assert page.inventory_sections["originBackpack"][1].text() == "Empty."
    assert cell_texts(page, "globalBackpack") == []
    assert page.inventory_sections["globalBackpack"][1].text() == "Empty."


def test_grid_names_block_ids_below_8192(qapp, monkeypatch, tmp_path, downloaded_files):
    personal = {"Backpacks": [{"Items": [{"id": 558, "count": 3, "slotIdx": 0}, {"id": 8538, "count": 1, "slotIdx": 1}]}]}
    page = backpack_page(qapp, monkeypatch, tmp_path, backpack_reply(personal=personal, faction=FACTION_FULL))
    assert cell_texts(page, "virtualBackpack") == [("Core", "3"), ("Item 8538", "1")]
    assert cell_texts(page, "factionBackpack") == [("M-5 Pistol", "1")]
    catalog = inventory_catalog.load_catalog()
    assert inventory_catalog.describe_item(558, catalog)[0] == "Core"
    assert inventory_catalog.describe_item(8538, catalog)[0] == "Item 8538"

# endregion
