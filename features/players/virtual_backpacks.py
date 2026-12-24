## ==========================================
## ZERO-G ADMIN HELPER - VIRTUAL BACKPACKS
## Reads EmpyrionBackpackExtender save JSON (Personal, Faction, Origin, Global). Read-only.
## The live files sit in Saves/Games/<SaveName>/Mods/EmpyrionBackpackExtender/. ZeroGBridge returns them with backpacks: commands.
## A copied Season 4 folder can be read on this PC with read_local_folder; nothing here writes a game save.
## Item ids in the JSON are the ItemStack.id values the mod stored from the game exchange.
## In Empyrion 1.17 those are ItemsConfig Id + 8192 for items, and the BlocksConfig Id for blocks, so the Players grid names them with describe_item.
## ==========================================

# region Imports

import json
import os

# endregion


# region Constants

## Bridge command prefix. files:get still refuses .json; these commands open only the backpack files.
COMMAND_PREFIX = "backpacks:"

## Reply type from ZeroGBridge.
REPLY_TYPE = "BACKPACKS"

## Kind name -> sub-folder under Mods/EmpyrionBackpackExtender.
KIND_FOLDERS = {"personal": "Personal", "faction": "Faction", "origin": "Origin", "global": "Global"}

## Folder name of the backpack mod inside a save.
MOD_FOLDER = "EmpyrionBackpackExtender"

# endregion


# region Commands

def player_command(steam_id, faction_id=None, origin_id=None, save_name=None):
    """One read-only backpacks:player line for the picked player's personal, faction, origin and global backpacks."""
    body = {"steamId": str(steam_id)}
    try:
        if faction_id not in (None, "", 0, "0"):
            body["factionId"] = int(faction_id)
    except (TypeError, ValueError):
        pass
    try:
        if origin_id not in (None, ""):
            body["originId"] = int(origin_id)
    except (TypeError, ValueError):
        pass
    if save_name:
        body["save"] = str(save_name)
    return COMMAND_PREFIX + "player:" + json.dumps(body, separators=(",", ":"))


def get_command(kind, item_id=None, save_name=None):
    """One read-only backpacks:get line for personal, faction, origin or global."""
    body = {"kind": str(kind)}
    if str(kind) != "global" and item_id is not None:
        body["id"] = str(item_id)
    if save_name:
        body["save"] = str(save_name)
    return COMMAND_PREFIX + "get:" + json.dumps(body, separators=(",", ":"))

# endregion


# region Parse

def flatten_items(data):
    """Stacks from every backpack in one file. Items:null and Items:[] add nothing."""
    items = []
    packs = (data or {}).get("Backpacks") if isinstance(data, dict) else None
    if not isinstance(packs, list):
        return items
    for pack_index, pack in enumerate(packs):
        stacks = pack.get("Items") if isinstance(pack, dict) else None
        if not isinstance(stacks, list):
            continue
        for stack in stacks:
            if not isinstance(stack, dict):
                continue
            items.append({
                "id": stack.get("id"),
                "name": stack.get("name"),
                "count": stack.get("count", 0),
                "slotIdx": stack.get("slotIdx", 0),
                "ammo": stack.get("ammo", 0),
                "decay": stack.get("decay", 0),
                "backpackIndex": pack_index,
            })
    return items


def parse_backpack_file(data, kind="", item_id=""):
    """One backpack file as {kind, id, exists, empty, items, data}. Missing data is exists False and empty True."""
    if not isinstance(data, dict):
        return {"kind": kind, "id": str(item_id), "exists": False, "empty": True, "items": [], "data": None, "backpackCount": 0}
    items = flatten_items(data)
    packs = data.get("Backpacks") if isinstance(data.get("Backpacks"), list) else []
    return {
        "kind": kind,
        "id": str(item_id),
        "exists": True,
        "empty": len(items) == 0,
        "items": items,
        "data": data,
        "backpackCount": len(packs),
        "lastAccessPlayerName": data.get("LastAccessPlayerName"),
        "lastAccessFactionName": data.get("LastAccessFactionName"),
        "lastUsed": data.get("LastUsed"),
    }


def file_from_reply(reply):
    """One backpacks:get (or nested player) object, or an empty missing file when the reply is not usable."""
    if not isinstance(reply, dict):
        return parse_backpack_file(None)
    if reply.get("items") is not None or reply.get("exists") is not None:
        items = reply.get("items") if isinstance(reply.get("items"), list) else flatten_items(reply.get("data"))
        return {
            "kind": reply.get("kind") or "",
            "id": str(reply.get("id") or ""),
            "exists": bool(reply.get("exists")),
            "empty": bool(reply.get("empty")) if "empty" in reply else len(items) == 0,
            "items": [stack for stack in items if isinstance(stack, dict)],
            "data": reply.get("data"),
            "backpackCount": int(reply.get("backpackCount") or 0),
            "error": reply.get("error"),
        }
    return parse_backpack_file(reply.get("data"), reply.get("kind") or "", reply.get("id") or "")


def stacks_from_file(parsed):
    """Item stacks for the inventory grid. A missing or empty file gives []."""
    if not isinstance(parsed, dict):
        return []
    return [stack for stack in (parsed.get("items") or []) if isinstance(stack, dict)]

# endregion


# region Local folder

def _read_json(path):
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else None
    except Exception as e:
        print(f"[ERROR] VirtualBackpacks: Could not read {path}: {e}")
        return None


def _ids_in(folder, kind):
    if not folder or not os.path.isdir(folder):
        return []
    ids = []
    try:
        for name in os.listdir(folder):
            if not name.endswith(".json"):
                continue
            stem = name[:-5]
            if kind == "global":
                if stem.lower() == "global":
                    ids.append("global")
            elif stem.isdigit():
                ids.append(stem)
    except Exception as e:
        print(f"[ERROR] VirtualBackpacks: Could not list {folder}: {e}")
    ids.sort()
    return ids


def backpack_mod_folder(save_or_mod_folder):
    """The EmpyrionBackpackExtender folder, whether the caller passed the save root or the mod folder itself."""
    if not save_or_mod_folder:
        return None
    folder = os.path.abspath(save_or_mod_folder)
    if os.path.basename(folder) == MOD_FOLDER:
        return folder
    nested = os.path.join(folder, "Mods", MOD_FOLDER)
    if os.path.isdir(nested):
        return nested
    if os.path.isdir(folder) and any(os.path.isdir(os.path.join(folder, name)) for name in KIND_FOLDERS.values()):
        return folder
    return nested


def read_local_file(mod_folder, kind, item_id=None):
    """Reads one local backpack JSON file. A missing file is exists False and empty True."""
    kind = str(kind or "").lower()
    folder_name = KIND_FOLDERS.get(kind)
    if folder_name is None:
        return parse_backpack_file(None, kind, item_id or "")
    file_id = "global" if kind == "global" else str(item_id or "")
    path = os.path.join(mod_folder, folder_name, file_id + ".json")
    if not os.path.isfile(path):
        parsed = parse_backpack_file(None, kind, file_id)
        parsed["path"] = path
        return parsed
    parsed = parse_backpack_file(_read_json(path), kind, file_id)
    parsed["path"] = path
    return parsed


def read_local_folder(save_or_mod_folder):
    """Read-only listing of Personal, Faction, Origin and Global files in a copied save or backpack folder."""
    mod_folder = backpack_mod_folder(save_or_mod_folder)
    result = {"folder": mod_folder, "available": bool(mod_folder and os.path.isdir(mod_folder)), "kinds": {}}
    for kind, folder_name in KIND_FOLDERS.items():
        files = []
        kind_folder = os.path.join(mod_folder, folder_name) if mod_folder else None
        for item_id in _ids_in(kind_folder, kind):
            files.append(read_local_file(mod_folder, kind, item_id))
        result["kinds"][kind] = files
    return result

# endregion
