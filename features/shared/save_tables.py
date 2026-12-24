## =====================================================================
## MODULE: features/shared/save_tables.py
## DESCRIPTION: Read-only access to the bridge store of extracted global.db tables.
## The store lives on the server at Logs/ZeroGBridge/save_tables.db, next to players.json.
## ZAH asks for it with savetables / savetables:<table>. The game database is never written.
## =====================================================================

# region Imports

from features.shared import server_actions

# endregion


# region Reads

STORE_PATH = "Logs/ZeroGBridge/save_tables.db"


def list_command():
    """Bridge line that lists the stored tables."""
    return "savetables"


def table_command(table_name):
    """Bridge line that returns one stored table."""
    name = str(table_name or "").strip().replace(":", "")
    return "savetables:" + name


def read_save_tables(on_ok, on_error):
    """Reads the stored-table list (read-only)."""
    server_actions.read_bridge(list_command(), ("SAVE_TABLES", "ERROR"), on_ok, on_error)


def read_save_table(table_name, on_ok, on_error):
    """Reads one stored table (read-only)."""
    server_actions.read_bridge(table_command(table_name), ("SAVE_TABLES", "ERROR"), on_ok, on_error)

# endregion
