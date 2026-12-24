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

# endregion
