## ==========================================
## TEST: tests/test_players_saved_db.py
## DESCRIPTION: The global.db tables used for offline saved health and inventory. PlayerInventoryItems.id is the row key; the item id is the item column.
## The latest snapshot is the PlayerInventory row with the greatest gametime for that entity. This test uses a temporary SQLite file only.
## ==========================================

# region Imports

import os
import sqlite3

# endregion


# region Schema

SCHEMA = """
CREATE TABLE Entities (
    entityid INTEGER PRIMARY KEY,
    health INTEGER,
    etype INTEGER
);
CREATE TABLE PlayerInventory (
    piid INTEGER PRIMARY KEY,
    entityid INTEGER NOT NULL,
    gametime INTEGER NOT NULL
);
CREATE TABLE PlayerInventoryItems (
    id INTEGER PRIMARY KEY,
    piid INTEGER NOT NULL,
    item INTEGER NOT NULL,
    count INTEGER NOT NULL
);
"""

# endregion


# region Tests

def test_latest_inventory_snapshot_uses_item_column_not_row_id(tmp_path):
    path = os.path.join(str(tmp_path), "global.db")
    connection = sqlite3.connect(path)
    connection.executescript(SCHEMA)
    connection.execute("INSERT INTO Entities (entityid, health, etype) VALUES (3003, 80, 1)")
    connection.execute("INSERT INTO PlayerInventory (piid, entityid, gametime) VALUES (1, 3003, 100)")
    connection.execute("INSERT INTO PlayerInventory (piid, entityid, gametime) VALUES (2, 3003, 1200)")
    connection.execute("INSERT INTO PlayerInventoryItems (id, piid, item, count) VALUES (50, 1, 8, 9)")
    connection.execute("INSERT INTO PlayerInventoryItems (id, piid, item, count) VALUES (51, 2, 3, 2)")
    connection.execute("INSERT INTO PlayerInventoryItems (id, piid, item, count) VALUES (52, 2, 558, 1)")
    connection.commit()

    health = connection.execute("SELECT health FROM Entities WHERE entityid = 3003").fetchone()[0]
    latest = connection.execute(
        "SELECT piid FROM PlayerInventory WHERE entityid = 3003 AND gametime = "
        "(SELECT MAX(gametime) FROM PlayerInventory WHERE entityid = 3003)").fetchone()[0]
    rows = connection.execute(
        "SELECT id, item, count FROM PlayerInventoryItems WHERE piid = ? ORDER BY id", (latest,)).fetchall()
    connection.close()

    assert health == 80
    assert latest == 2
    assert rows == [(51, 3, 2), (52, 558, 1)]
    assert all(item < 8192 for _, item, _ in rows)


def test_store_copy_keeps_extracted_tables_and_refreshes(tmp_path):
    source_path = os.path.join(str(tmp_path), "global.db")
    store_path = os.path.join(str(tmp_path), "save_tables.db")
    source = sqlite3.connect(source_path)
    source.executescript(SCHEMA)
    source.execute("INSERT INTO Entities (entityid, health, etype) VALUES (3003, 80, 1)")
    source.execute("INSERT INTO PlayerInventory (piid, entityid, gametime) VALUES (2, 3003, 1200)")
    source.execute("INSERT INTO PlayerInventoryItems (id, piid, item, count) VALUES (51, 2, 3, 2)")
    source.commit()

    store = sqlite3.connect(store_path)
    store.execute("CREATE TABLE StoreMeta (key TEXT PRIMARY KEY, value TEXT)")
    for table in ("Entities", "PlayerInventory", "PlayerInventoryItems"):
        rows = source.execute(f'SELECT * FROM "{table}"').fetchall()
        cols = [info[1] for info in source.execute(f'PRAGMA table_info("{table}")')]
        store.execute(f'DROP TABLE IF EXISTS "{table}"')
        store.execute(f'CREATE TABLE "{table}" ({", ".join(cols)})')
        store.executemany(f'INSERT INTO "{table}" VALUES ({", ".join("?" for _ in cols)})', rows)
    store.execute("INSERT OR REPLACE INTO StoreMeta (key, value) VALUES ('tables', 'Entities,PlayerInventory,PlayerInventoryItems')")
    store.commit()

    source.execute("UPDATE Entities SET health = 55 WHERE entityid = 3003")
    source.commit()
    rows = source.execute('SELECT * FROM "Entities"').fetchall()
    cols = [info[1] for info in source.execute('PRAGMA table_info("Entities")')]
    store.execute('DROP TABLE IF EXISTS "Entities"')
    store.execute(f'CREATE TABLE "Entities" ({", ".join(cols)})')
    store.executemany(f'INSERT INTO "Entities" VALUES ({", ".join("?" for _ in cols)})', rows)
    store.commit()

    assert store.execute("SELECT health FROM Entities WHERE entityid = 3003").fetchone()[0] == 55
    assert store.execute("SELECT item, count FROM PlayerInventoryItems WHERE piid = 2").fetchone() == (3, 2)
    source.close()
    store.close()


def test_save_tables_commands():
    from features.shared import save_tables
    assert save_tables.STORE_PATH == "Logs/ZeroGBridge/save_tables.db"
    assert save_tables.list_command() == "savetables"
    assert save_tables.table_command("PlayerInventoryItems") == "savetables:PlayerInventoryItems"

# endregion
