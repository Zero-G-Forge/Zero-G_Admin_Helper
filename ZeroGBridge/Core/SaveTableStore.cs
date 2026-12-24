// =====================================================================
// MODULE: ZeroGBridge/Core/SaveTableStore.cs
// DESCRIPTION: Regularly updated stored copy of extracted global.db tables.
// The game database is opened read-only. The copy lives in the bridge's own
// Logs/ZeroGBridge folder, next to players.json, and is refreshed when
// global.db changes. Later pages can add more extracted tables to this store.
// =====================================================================

using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using Mono.Data.Sqlite;
using Newtonsoft.Json;

namespace ZeroGBridge
{
    /// <summary>
    /// Bridge-owned SQLite store of tables copied out of the save's global.db.
    /// ZAH reads this store through the read-only savetables command.
    /// </summary>
    public static class SaveTableStore
    {
        /// <summary>Tables copied on each refresh. Add a name here when a later page needs another extracted table.</summary>
        public static readonly string[] ExtractedTables = { "Entities", "PlayerInventory", "PlayerInventoryItems" };

        public static string StoreDirectory()
        {
            return Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "Logs", "ZeroGBridge");
        }

        public static string StorePath()
        {
            return Path.Combine(StoreDirectory(), "save_tables.db");
        }

        public static bool Exists()
        {
            return File.Exists(StorePath());
        }

        /// <summary>
        /// Copies the extracted tables from a read-only global.db connection into save_tables.db.
        /// The game file is never written.
        /// </summary>
        public static bool RefreshFrom(SqliteConnection source, string sourceStamp)
        {
            if (source == null) return false;
            string storePath = StorePath();
            try
            {
                string dir = StoreDirectory();
                if (!Directory.Exists(dir)) Directory.CreateDirectory(dir);

                string connString = "Data Source=" + storePath + ";Version=3;Journal Mode=Memory;Pooling=False;";
                using (var store = new SqliteConnection(connString))
                {
                    store.Open();
                    EnsureMeta(store);
                    var copied = new List<string>();
                    foreach (string table in ExtractedTables)
                    {
                        if (CopyTable(source, store, table)) copied.Add(table);
                    }
                    WriteMeta(store, "source_stamp", sourceStamp ?? "");
                    WriteMeta(store, "updated_utc", DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm:ss"));
                    WriteMeta(store, "tables", string.Join(",", copied));
                    ZgbLog.Write($"[ZGB] -INFO- save_tables.db refreshed: {string.Join(",", copied)}");
                    return copied.Count > 0;
                }
            }
            catch (Exception ex)
            {
                ZgbLog.Write($"[ZGB] -WARN- save_tables.db refresh skipped: {ex.Message}");
                return false;
            }
        }

        public static SqliteConnection OpenRead()
        {
            if (!Exists()) return null;
            var connection = new SqliteConnection("Data Source=" + StorePath() + ";Version=3;Pooling=False;");
            connection.Open();
            return connection;
        }

        public static string HandleCommand(string cleanCmd)
        {
            try
            {
                string table = "";
                int colon = (cleanCmd ?? "").IndexOf(':');
                if (colon >= 0) table = cleanCmd.Substring(colon + 1).Trim();

                using (var store = OpenRead())
                {
                    if (store == null)
                    {
                        return JsonConvert.SerializeObject(new
                        {
                            type = "SAVE_TABLES",
                            ok = false,
                            message = "save_tables.db is not ready yet.",
                            path = "Logs/ZeroGBridge/save_tables.db"
                        });
                    }

                    var tables = ReadMeta(store, "tables");
                    if (string.IsNullOrEmpty(table))
                    {
                        return JsonConvert.SerializeObject(new
                        {
                            type = "SAVE_TABLES",
                            ok = true,
                            path = "Logs/ZeroGBridge/save_tables.db",
                            tables = string.IsNullOrEmpty(tables) ? new string[0] : tables.Split(','),
                            source_stamp = ReadMeta(store, "source_stamp"),
                            updated_utc = ReadMeta(store, "updated_utc")
                        });
                    }

                    if (!ExtractedTables.Any(name => string.Equals(name, table, StringComparison.OrdinalIgnoreCase)))
                    {
                        return JsonConvert.SerializeObject(new
                        {
                            type = "SAVE_TABLES",
                            ok = false,
                            message = "That table is not in the stored copy.",
                            table = table
                        });
                    }

                    var rows = ReadRows(store, table);
                    return JsonConvert.SerializeObject(new
                    {
                        type = "SAVE_TABLES",
                        ok = true,
                        path = "Logs/ZeroGBridge/save_tables.db",
                        table = table,
                        count = rows.Count,
                        rows = rows,
                        updated_utc = ReadMeta(store, "updated_utc")
                    });
                }
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { type = "SAVE_TABLES", ok = false, message = ex.GetType().Name + ": " + ex.Message });
            }
        }

        public static bool IsSaveTablesLine(string lowerCmd)
        {
            return lowerCmd == "savetables" || (lowerCmd != null && lowerCmd.StartsWith("savetables:"));
        }

        private static void EnsureMeta(SqliteConnection store)
        {
            using (var cmd = new SqliteCommand("CREATE TABLE IF NOT EXISTS StoreMeta (key TEXT PRIMARY KEY, value TEXT);", store))
            {
                cmd.ExecuteNonQuery();
            }
        }

        private static void WriteMeta(SqliteConnection store, string key, string value)
        {
            using (var cmd = new SqliteCommand("INSERT OR REPLACE INTO StoreMeta (key, value) VALUES (@key, @value);", store))
            {
                cmd.Parameters.Add(new SqliteParameter("@key", key));
                cmd.Parameters.Add(new SqliteParameter("@value", value ?? ""));
                cmd.ExecuteNonQuery();
            }
        }

        private static string ReadMeta(SqliteConnection store, string key)
        {
            using (var cmd = new SqliteCommand("SELECT value FROM StoreMeta WHERE key = @key;", store))
            {
                cmd.Parameters.Add(new SqliteParameter("@key", key));
                object value = cmd.ExecuteScalar();
                return value == null || value == DBNull.Value ? "" : Convert.ToString(value);
            }
        }

        /// <summary>Copies one source table into the store. Missing source tables are skipped so later extracts can be added safely.</summary>
        public static bool CopyTable(SqliteConnection source, SqliteConnection store, string table)
        {
            var columns = GetColumns(source, table);
            if (columns.Count == 0) return false;

            string quoted = QuoteIdent(table);
            using (var drop = new SqliteCommand("DROP TABLE IF EXISTS " + quoted + ";", store))
            {
                drop.ExecuteNonQuery();
            }

            string create = "CREATE TABLE " + quoted + " (" + string.Join(", ", columns.Select(QuoteIdent)) + ");";
            using (var cmd = new SqliteCommand(create, store))
            {
                cmd.ExecuteNonQuery();
            }

            string select = "SELECT " + string.Join(", ", columns.Select(QuoteIdent)) + " FROM " + QuoteIdent(table) + ";";
            string insert = "INSERT INTO " + quoted + " (" + string.Join(", ", columns.Select(QuoteIdent)) + ") VALUES ("
                + string.Join(", ", columns.Select((c, i) => "@p" + i)) + ");";

            using (var read = new SqliteCommand(select, source))
            using (var reader = read.ExecuteReader())
            using (var tx = store.BeginTransaction())
            {
                while (reader.Read())
                {
                    using (var write = new SqliteCommand(insert, store, tx))
                    {
                        for (int i = 0; i < columns.Count; i++)
                        {
                            object value = reader.IsDBNull(i) ? (object)DBNull.Value : reader.GetValue(i);
                            write.Parameters.Add(new SqliteParameter("@p" + i, value));
                        }
                        write.ExecuteNonQuery();
                    }
                }
                tx.Commit();
            }
            return true;
        }

        private static List<Dictionary<string, object>> ReadRows(SqliteConnection store, string table)
        {
            var rows = new List<Dictionary<string, object>>();
            var columns = GetColumns(store, table);
            if (columns.Count == 0) return rows;
            string sql = "SELECT " + string.Join(", ", columns.Select(QuoteIdent)) + " FROM " + QuoteIdent(table) + ";";
            using (var cmd = new SqliteCommand(sql, store))
            using (var reader = cmd.ExecuteReader())
            {
                while (reader.Read())
                {
                    var row = new Dictionary<string, object>();
                    for (int i = 0; i < columns.Count; i++)
                    {
                        row[columns[i]] = reader.IsDBNull(i) ? null : reader.GetValue(i);
                    }
                    rows.Add(row);
                }
            }
            return rows;
        }

        private static List<string> GetColumns(SqliteConnection connection, string table)
        {
            var cols = new List<string>();
            try
            {
                using (var cmd = new SqliteCommand("PRAGMA table_info(" + QuoteIdent(table) + ");", connection))
                using (var reader = cmd.ExecuteReader())
                {
                    while (reader.Read())
                    {
                        cols.Add(Convert.ToString(reader.GetValue(1)));
                    }
                }
            }
            catch { }
            return cols;
        }

        private static string QuoteIdent(string name)
        {
            return "\"" + (name ?? "").Replace("\"", "") + "\"";
        }
    }
}
