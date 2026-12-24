## ==========================================
## ZERO-G ADMIN HELPER - INVENTORY ITEM CATALOG
## Looks up the name and picture for an inventory item id, so the Players page INVENTORY grid can show thumbnails and names instead of numbers.
## Reads the downloaded server files only (ItemsConfig.ecf, BlocksConfig.ecf, Localization.csv, Images and ItemIcons). Read-only.
## In Empyrion an item id and a block id can be the same number. The inventory reply does not say which one a stack is, so a visible item wins, then a
## block, then a hidden (ShowUser: No) item.
## (Dec 24, 2026: Empyrion 1.17 inventory ids are the ItemsConfig Id plus 8192 for items, while block ids stay the BlocksConfig Id. So an id of 8192 or
## more is an item (id - 8192), and an id below 8192 is a block. This only changes the name and picture shown; SAVE & APPLY still sends the ids as read.)
## ==========================================

# region Imports

import os

from features.shared.ecf_parser import parse_ecf_blocks, resolve_refs, read_english_names

## Where the downloaded server files are, and the item pictures inside them.
from features.server_files import local_files

# endregion


# region Constants

## Localization.csv sits in Extras in some scenarios and in Content/Extras in others.
NAMES_LOCATIONS = (("Extras", "Localization.csv"), local_files.NAMES_FILE)

## Added to an ItemsConfig Id to get the id the inventory reply uses for that item (Empyrion 1.17).
API_ITEM_ID_OFFSET = 8192

# endregion


# region Catalog

## The catalog built last, with the scenario folder it came from, so the files are read once instead of on every 15 s refresh.
_CACHE: dict = {"key": None, "catalog": None}


def _read_blocks(folder, parts, block_type):
    root, path = local_files.find_file(folder, parts)
    if path is None:
        return []
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            return [block for block in resolve_refs(parse_ecf_blocks(handle.read())) if block.get("type") == block_type]
    except Exception as e:
        print(f"[ERROR] InventoryCatalog: Could not read {path}: {e}")
        return []


def _prop(block, key):
    prop = (block.get("props") or {}).get(key)
    return str(prop.get("value") or "") if prop else ""


def _entries(folder, blocks, kind, english_names, image_index):
    entries = {}
    for block in blocks:
        block_id = str((block.get("header") or {}).get("Id") or "").strip()
        if not block_id.isdigit():
            continue
        name = (block.get("header") or {}).get("Name", "")
        image_path = local_files.find_item_image(folder, name, image_index, custom_icon=_prop(block, "CustomIcon") or None)
        entries[int(block_id)] = {
            "kind": kind,
            "name": name,
            "display_name": english_names.get(name) or name,
            "image_path": image_path,
            "hidden": _prop(block, "ShowUser").strip().lower() == "no",
        }
    return entries


def build_catalog(folder):
    """{inventory id: entry} from one downloaded scenario folder. Items and blocks are merged by the rule in the header."""
    if not folder:
        return {}
    english_names = {}
    for parts in NAMES_LOCATIONS:
        _, names_path = local_files.find_file(folder, parts)
        if names_path:
            english_names = read_english_names(names_path)
            break
    image_index = local_files.build_image_index(folder)
    items = _entries(folder, _read_blocks(folder, local_files.ITEMS_FILE, "Item"), "item", english_names, image_index)
    blocks = _entries(folder, _read_blocks(folder, local_files.BLOCKS_FILE, "Block"), "block", english_names, image_index)
    catalog = {}
    for item_id in set(items) | set(blocks):
        item = items.get(item_id)
        block = blocks.get(item_id)
        if item is not None and not item["hidden"]:
            catalog[item_id] = item
        elif block is not None:
            catalog[item_id] = block
        else:
            catalog[item_id] = item

    ## Key the catalog by the inventory id: blocks keep their BlocksConfig Id, items move up by 8192.
    api_catalog = {block_id: block for block_id, block in blocks.items() if block_id < API_ITEM_ID_OFFSET}
    api_catalog.update({item_id + API_ITEM_ID_OFFSET: item for item_id, item in items.items()})

    ## A block whose id is 8192 or more could not be told apart from an item, so it is only used if the merged rule had picked it.
    for block_id, block in blocks.items():
        if block_id >= API_ITEM_ID_OFFSET and catalog.get(block_id) is block:
            api_catalog[block_id] = block
    return api_catalog


def load_catalog():
    """The catalog for the selected downloaded scenario, rebuilt only when that folder changes. {} when nothing is downloaded."""
    try:
        folder = local_files.current_scenario_folder()
        key = (folder, os.path.getmtime(folder)) if folder and os.path.isdir(folder) else None
        if _CACHE["catalog"] is None or _CACHE["key"] != key:
            _CACHE["catalog"] = build_catalog(folder)
            _CACHE["key"] = key
        return _CACHE["catalog"]
    except Exception as e:
        print(f"[ERROR] InventoryCatalog: Could not load the item catalog: {e}")
        return {}


def describe_item(item_id, catalog=None):
    """(display name, picture path) for an inventory id (items: ItemsConfig Id + 8192, blocks: BlocksConfig Id). Unknown ids show as 'Item 8198'."""
    if catalog is None:
        catalog = load_catalog()
    try:
        entry = catalog.get(int(item_id))
    except (TypeError, ValueError):
        entry = None
    if entry is None:
        return f"Item {item_id}", None
    return entry["display_name"] or entry["name"], entry["image_path"]

# endregion
