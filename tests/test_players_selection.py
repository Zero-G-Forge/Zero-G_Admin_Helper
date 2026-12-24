## ==========================================
## TEST: tests/test_players_selection.py
## DESCRIPTION: Clicking a player in PLAYER LIST fills PLAYER DETAIL and INVENTORY. Online players get live health and inventory. Offline players keep the
## plys identity fields, show stored stats or inventory when the cache has them, and otherwise show a clear note instead of blank bars or "Pick a player".
## ==========================================

# region Imports

import pytest

from tests.page_helpers import get_qapp, host, install, settle

# endregion


# region Fixtures

PLAYERS = {"type": "PLAYER_CACHE", "player_list": [
    {"name": "Amy", "entityId": "1001", "status": "Online", "faction": "BBB", "playfield": "Omicron", "ping": 40, "steamId": "s1"},
    {"name": "Zed", "entityId": "2002", "status": "Offline", "faction": "AAA", "playfield": "Akua", "ping": 0, "steamId": "s2",
     "health": 0, "healthKnown": False, "inventory": {}},
    {"name": "Ned", "entityId": "3003", "status": "Offline", "faction": "CCC", "playfield": "Nesoi", "ping": 0, "steamId": "s3",
     "healthKnown": True, "health": 80, "stats": {"health": 80, "playtime": "4h"},
     "inventory": {"playerId": 3003, "toolbelt": [], "bag": [{"id": 3, "count": 2}, {"id": 558, "count": 1}],
                   "saved": True, "source": "global.db", "splitKnown": False, "itemIdForm": "config", "gametime": 1200}},
]}
INFO_AMY = {"type": "API_RESULT", "status": "ok", "data": {"health": 50, "healthMax": 100, "oxygen": 10, "oxygenMax": 40, "food": 0, "foodMax": 100}}
INVENTORY_AMY = {"type": "API_RESULT", "status": "ok", "data": {"playerId": 1001, "toolbelt": [{"id": 10, "count": 5, "slotIdx": 0}],
                                                                "bag": [{"id": 20, "count": 1, "slotIdx": 3}]}}
INFO_OFFLINE = {"type": "API_RESULT", "status": "rejected", "error": "Game_Request returned false", "data": None}
INVENTORY_OFFLINE = {"type": "API_RESULT", "status": "error", "error": "PlayerNotFound", "data": None}
INVENTORY_ZED = {"type": "API_RESULT", "status": "ok", "data": {"playerId": 2002, "toolbelt": [{"id": 30, "count": 4, "slotIdx": 0}], "bag": []}}


@pytest.fixture
def qapp():
    return get_qapp()


def _id_in(command):
    if '"id":1001' in command:
        return "1001"
    if '"id":2002' in command:
        return "2002"
    if '"id":3003' in command:
        return "3003"
    return ""


def _info_reply(command):
    return INFO_AMY if _id_in(command) == "1001" else INFO_OFFLINE


def _inventory_reply(command):
    entity_id = _id_in(command)
    if entity_id == "1001":
        return INVENTORY_AMY
    if entity_id == "2002":
        return INVENTORY_OFFLINE
    return INVENTORY_OFFLINE


def selection_page(qapp, monkeypatch, tmp_path, info=_info_reply, inventory=_inventory_reply):
    from features.players.players_page import PlayersPage
    from features.shared import loadouts
    monkeypatch.setattr(loadouts, "TEMPLATES_FILE", str(tmp_path / "loadouts.json"))
    bridge = install(monkeypatch, tmp_path, {"plys": PLAYERS, "api:Request_Player_Info": info,
                                             "api:Request_Player_GetInventory": inventory})
    page = PlayersPage()
    host(page, "admin")
    settle(qapp)
    page.btn_list_filter.click()
    settle(qapp)
    return page, bridge


def _row_named(page, name):
    for row in range(page.tbl_players.rowCount()):
        if page.tbl_players.item(row, 0).text() == name:
            return row
    raise AssertionError(f"{name} is not in the player list")


def _pick(page, qapp, name):
    page.tbl_players.selectRow(_row_named(page, name))
    settle(qapp)

# endregion


# region Tests

def test_online_player_click_fills_detail_and_inventory(qapp, monkeypatch, tmp_path):
    page, bridge = selection_page(qapp, monkeypatch, tmp_path)
    _pick(page, qapp, "Amy")
    assert page.lbl_player_name.text() == "AMY"
    assert page.lbl_player_status.text() == "ONLINE"
    assert page.lbl_steam_id.text() == "STEAM ID:  s1"
    assert page.lbl_faction.text() == "FACTION:  BBB"
    assert page.lbl_playfield.text() == "PLAYFIELD:  Omicron"
    assert page.stat_bars["HEALTH"].value() == 50
    assert page.stat_bars["OXYGEN"].value() == 25
    assert page.stat_bars["FOOD"].value() == 0
    assert not page.lbl_stats_note.isVisible()
    assert page.tbl_inventory.rowCount() == 2
    assert page.inventory_scroll.isVisible()
    assert not page.lbl_inventory_empty.isVisible()
    assert 'api:Request_Player_Info {"id":1001}' in bridge.sent
    assert 'api:Request_Player_GetInventory {"id":1001}' in bridge.sent
    assert page._inventory_id_form == "api"


def test_offline_player_click_shows_identity_and_unavailable_notes(qapp, monkeypatch, tmp_path):
    from features.players.players_page import INVENTORY_OFFLINE, INVENTORY_PICK, STATS_OFFLINE
    page, bridge = selection_page(qapp, monkeypatch, tmp_path)
    _pick(page, qapp, "Zed")
    assert page.lbl_player_name.text() == "ZED"
    assert page.lbl_player_status.text() == "OFFLINE"
    assert page.lbl_steam_id.text() == "STEAM ID:  s2"
    assert page.lbl_faction.text() == "FACTION:  AAA"
    assert page.lbl_playfield.text() == "PLAYFIELD:  Akua"
    assert page.stat_bars["HEALTH"].value() == 0
    assert page.stat_bars["OXYGEN"].value() == 0
    assert page.stat_bars["FOOD"].value() == 0
    assert page.lbl_stats_note.isVisible()
    assert page.lbl_stats_note.text().startswith(STATS_OFFLINE)
    assert "Saved health" not in page.lbl_stats_note.text()
    assert "Game_Request returned false" in page.lbl_stats_note.text()
    assert page.lbl_inventory_empty.isVisible()
    assert page.lbl_inventory_empty.text() != INVENTORY_PICK
    assert page.lbl_inventory_empty.text().startswith(INVENTORY_OFFLINE)
    assert "PlayerNotFound" in page.lbl_inventory_empty.text()
    assert not page.inventory_scroll.isVisible()
    assert 'api:Request_Player_Info {"id":2002}' in bridge.sent
    assert 'api:Request_Player_GetInventory {"id":2002}' in bridge.sent


def test_switching_players_replaces_the_previous_detail_and_inventory(qapp, monkeypatch, tmp_path):
    from features.players.players_page import INVENTORY_OFFLINE, STATS_OFFLINE
    page, bridge = selection_page(qapp, monkeypatch, tmp_path)
    _pick(page, qapp, "Amy")
    assert page.stat_bars["HEALTH"].value() == 50 and page.tbl_inventory.rowCount() == 2
    _pick(page, qapp, "Zed")
    assert page.lbl_player_name.text() == "ZED"
    assert page.stat_bars["HEALTH"].value() == 0
    assert page.lbl_stats_note.text().startswith(STATS_OFFLINE)
    assert page.tbl_inventory.rowCount() == 0
    assert page.lbl_inventory_empty.text().startswith(INVENTORY_OFFLINE)
    _pick(page, qapp, "Amy")
    assert page.lbl_player_name.text() == "AMY"
    assert page.stat_bars["HEALTH"].value() == 50
    assert page.tbl_inventory.rowCount() == 2
    assert not page.lbl_inventory_empty.isVisible()


def test_offline_player_uses_stored_plys_stats_and_inventory(qapp, monkeypatch, tmp_path):
    from features.players.players_page import INVENTORY_SAVED, STATS_SAVED_HEALTH
    page, bridge = selection_page(qapp, monkeypatch, tmp_path)
    _pick(page, qapp, "Ned")
    assert page.lbl_player_name.text() == "NED"
    assert page.lbl_player_status.text() == "OFFLINE"
    assert page.stat_bars["HEALTH"].toolTip().startswith("80")
    assert page.stat_bars["OXYGEN"].value() == 0
    assert page.stat_bars["FOOD"].value() == 0
    assert page.lbl_stats_note.isVisible()
    assert page.lbl_stats_note.text() == STATS_SAVED_HEALTH.format(health=80)
    assert "Oxygen and food are not stored" in page.lbl_stats_note.text()
    assert page.tbl_inventory.rowCount() == 2
    assert page.inventory_scroll.isVisible()
    assert not page.lbl_inventory_empty.isVisible()
    assert page.lbl_inventory_note.isVisible()
    assert page.lbl_inventory_note.text() == INVENTORY_SAVED
    assert page.inventory_sections["toolbelt"][1].text() == "Not recorded in the saved snapshot."
    assert not page.btn_inventory_save.isEnabled()


def test_offline_player_shows_inventory_when_the_live_read_succeeds(qapp, monkeypatch, tmp_path):
    def inventory_reply(command):
        if _id_in(command) == "2002":
            return INVENTORY_ZED
        return _inventory_reply(command)

    page, bridge = selection_page(qapp, monkeypatch, tmp_path, inventory=inventory_reply)
    _pick(page, qapp, "Zed")
    assert page.lbl_player_name.text() == "ZED"
    assert page.tbl_inventory.rowCount() == 1
    assert page.inventory_scroll.isVisible()
    assert not page.lbl_inventory_empty.isVisible()
    assert page.lbl_stats_note.isVisible()
    assert not page.lbl_inventory_note.isVisible()


def test_saved_config_item_ids_are_not_read_as_api_ids():
    from features.players.players_page import describe_saved_item, saved_item_id_form
    catalog = {
        3: {"kind": "block", "name": "StoneGrass", "display_name": "StoneGrass", "image_path": None, "hidden": False},
        558: {"kind": "block", "name": "Core", "display_name": "Core", "image_path": "Core.png", "hidden": False},
        8195: {"kind": "item", "name": "Pistol", "display_name": "M-5 Pistol", "image_path": "Pistol.png", "hidden": False},
    }
    assert saved_item_id_form({"itemIdForm": "config", "saved": True}, [{"id": 3}]) == "config"
    assert saved_item_id_form({"toolbelt": [{"id": 3}], "bag": [{"id": 558}]}, [{"id": 3}, {"id": 558}]) == "api"
    assert describe_saved_item(3, catalog, "config") == ("M-5 Pistol", "Pistol.png")
    assert describe_saved_item(558, catalog, "config") == ("Core", "Core.png")
    assert describe_saved_item(8195, catalog, "api")[0] == "M-5 Pistol"


def test_health_key_without_health_known_is_not_saved_health():
    from features.players.players_page import stats_from_player
    assert stats_from_player({"health": 0, "healthKnown": False, "stats": {"playtime": "1h"}}) is None
    assert stats_from_player({"health": 80, "healthKnown": True})["health"] == 80

# endregion
