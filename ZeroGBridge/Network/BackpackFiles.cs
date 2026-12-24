// =====================================================================
// MODULE: ZeroGBridge/Network/BackpackFiles.cs
// DESCRIPTION: 1.6.16 READ-ONLY EmpyrionBackpackExtender save access for ZAH.
//   backpacks:info
//   backpacks:list
//   backpacks:list:{"kind":"personal|faction|origin|global"}
//   backpacks:get:{"kind":"personal","id":"<steamId>"}
//   backpacks:get:{"kind":"faction","id":"<factionId>"}
//   backpacks:get:{"kind":"origin","id":"<originId>"}
//   backpacks:get:{"kind":"global"}
//   backpacks:player:{"steamId":"...","factionId":N,"originId":N}
// Optional "save":"<folder name>" reads another save under Saves/Games (for a copied Season 4 folder).
// Nothing here writes, renames or deletes. files:get still refuses .json; only these backpack files are opened.
// Files live in Saves/Games/<SaveName>/Mods/EmpyrionBackpackExtender/{Personal,Faction,Origin,Global}/.
// =====================================================================

using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace ZeroGBridge
{
    public static class BackpackFiles
    {
        #region Constants

        // Prefix of every command handled here.
        public const string Prefix = "backpacks:";

        // Largest backpack JSON file the bridge will parse.
        public const long MaxFileBytes = 16L * 1024 * 1024;

        // Folder under the save that holds the mod's backpack files.
        private const string ModFolderName = "EmpyrionBackpackExtender";

        // Kind name -> sub-folder. Global files are always global.json.
        private static readonly Dictionary<string, string> KindFolders = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
        {
            { "personal", "Personal" },
            { "faction", "Faction" },
            { "origin", "Origin" },
            { "global", "Global" }
        };

        #endregion

        #region Command entry

        public static bool IsBackpackLine(string lower) => lower != null && lower.StartsWith(Prefix, StringComparison.Ordinal);

        /// <summary>Routes backpacks:info, list, get and player. Always returns exactly one JSON line. Never writes.</summary>
        public static string Handle(string line)
        {
            string reqId = null;
            try
            {
                string rest = line.Substring(Prefix.Length).Trim();
                int colon = rest.IndexOf(':');
                string sub = (colon >= 0 ? rest.Substring(0, colon) : rest).Trim().ToLowerInvariant();
                string body = colon >= 0 ? rest.Substring(colon + 1).Trim() : "";

                JObject request = null;
                if (body.Length > 0)
                {
                    try { request = JObject.Parse(body); }
                    catch { return Fail(sub, null, "bad_request", "The request after the second colon must be a JSON object."); }
                }
                reqId = ReadReqId(request);

                switch (sub)
                {
                    case "info": return HandleInfo(request, reqId);
                    case "list": return HandleList(request, reqId);
                    case "get": return HandleGet(request, reqId);
                    case "player": return HandlePlayer(request, reqId);
                    default: return Fail(sub, reqId, "unknown_command", "Use backpacks:info, backpacks:list, backpacks:get or backpacks:player.");
                }
            }
            catch (Exception ex)
            {
                ZgbLog.Write("[ZGB] -ERROR- [BackpackFiles] Unhandled error: " + ex.Message);
                return Fail("error", reqId, "exception", "The backpack command could not be processed.");
            }
        }

        #endregion

        #region Handlers

        private static string HandleInfo(JObject request, string reqId)
        {
            string fail;
            string saveRoot = ResolveSaveRoot(request, "info", reqId, out fail);
            if (saveRoot == null) return fail;
            string modRoot = ModRoot(saveRoot);
            bool folderAvailable = Directory.Exists(modRoot) && !IsReparsePoint(modRoot);
            var kinds = new List<object>();
            foreach (string kind in new[] { "personal", "faction", "origin", "global" })
            {
                List<string> ids = folderAvailable ? ListIds(modRoot, kind) : new List<string>();
                kinds.Add(new { kind, folder = KindFolders[kind], count = ids.Count, ids });
            }
            ZgbLog.Write($"[ZGB] -INFO- [BackpackFiles] info save=\"{LastSegment(saveRoot)}\" folder={folderAvailable}");
            return JsonConvert.SerializeObject(new
            {
                type = "BACKPACKS",
                cmd = "info",
                req_id = reqId,
                ok = true,
                readOnly = true,
                save = LastSegment(saveRoot),
                folder = "Mods/" + ModFolderName,
                folderAvailable,
                kinds
            });
        }

        private static string HandleList(JObject request, string reqId)
        {
            string fail;
            string saveRoot = ResolveSaveRoot(request, "list", reqId, out fail);
            if (saveRoot == null) return fail;
            string kindFilter = ReadKind(request, false, out fail, "list", reqId);
            if (fail != null) return fail;

            string modRoot = ModRoot(saveRoot);
            var files = new List<object>();
            foreach (string kind in new[] { "personal", "faction", "origin", "global" })
            {
                if (kindFilter != null && !string.Equals(kind, kindFilter, StringComparison.OrdinalIgnoreCase)) continue;
                foreach (string id in ListIds(modRoot, kind))
                {
                    JObject one = ReadOne(saveRoot, kind, id);
                    files.Add(new
                    {
                        kind,
                        id,
                        path = (string)one["path"],
                        exists = (bool)one["exists"],
                        empty = (bool)one["empty"],
                        itemCount = (int)one["itemCount"],
                        backpackCount = (int)one["backpackCount"]
                    });
                }
            }
            return JsonConvert.SerializeObject(new
            {
                type = "BACKPACKS",
                cmd = "list",
                req_id = reqId,
                ok = true,
                readOnly = true,
                save = LastSegment(saveRoot),
                files
            });
        }

        private static string HandleGet(JObject request, string reqId)
        {
            string fail;
            string saveRoot = ResolveSaveRoot(request, "get", reqId, out fail);
            if (saveRoot == null) return fail;
            string kind = ReadKind(request, true, out fail, "get", reqId);
            if (kind == null) return fail;
            string id = ReadId(request, kind, out fail, "get", reqId);
            if (fail != null) return fail;

            JObject one = ReadOne(saveRoot, kind, id);
            one["type"] = "BACKPACKS";
            one["cmd"] = "get";
            one["req_id"] = reqId;
            one["ok"] = one["error"] == null;
            one["readOnly"] = true;
            one["save"] = LastSegment(saveRoot);
            return one.ToString(Formatting.None);
        }

        // One reply with the picked player's personal backpack plus faction, origin and global.
        private static string HandlePlayer(JObject request, string reqId)
        {
            string fail;
            string saveRoot = ResolveSaveRoot(request, "player", reqId, out fail);
            if (saveRoot == null) return fail;

            string steamId = ReadDigits(request?["steamId"] ?? request?["id"], out fail, "player", reqId, "steamId");
            if (fail != null) return fail;

            JObject personal = ReadOne(saveRoot, "personal", steamId);
            JObject faction = null;
            string factionId = OptionalDigits(request?["factionId"]);
            if (factionId != null) faction = ReadOne(saveRoot, "faction", factionId);

            JObject origin = null;
            var origins = new List<JObject>();
            string originId = OptionalDigits(request?["originId"]);
            if (originId != null) origin = ReadOne(saveRoot, "origin", originId);
            else
            {
                foreach (string id in ListIds(ModRoot(saveRoot), "origin")) origins.Add(ReadOne(saveRoot, "origin", id));
            }

            JObject global = ReadOne(saveRoot, "global", "global");
            return JsonConvert.SerializeObject(new
            {
                type = "BACKPACKS",
                cmd = "player",
                req_id = reqId,
                ok = true,
                readOnly = true,
                save = LastSegment(saveRoot),
                steamId,
                personal,
                faction,
                origin,
                origins,
                global
            });
        }

        #endregion

        #region Read one file

        // Reads one allowed backpack JSON file. A missing file is exists:false and empty:true, not an error.
        private static JObject ReadOne(string saveRoot, string kind, string id)
        {
            string relative = RelativePath(kind, id);
            var result = new JObject
            {
                ["kind"] = kind,
                ["id"] = id,
                ["path"] = relative,
                ["exists"] = false,
                ["empty"] = true,
                ["itemCount"] = 0,
                ["backpackCount"] = 0,
                ["items"] = new JArray(),
                ["data"] = null
            };

            string error;
            string full = ResolveBackpackFile(saveRoot, kind, id, out error);
            if (full == null)
            {
                if (error == "not_found") return result;
                result["error"] = error;
                result["empty"] = false;
                return result;
            }

            try
            {
                var info = new FileInfo(full);
                if (info.Length > MaxFileBytes)
                {
                    result["error"] = "too_large";
                    result["empty"] = false;
                    return result;
                }
                string text;
                using (var stream = new FileStream(full, FileMode.Open, FileAccess.Read, FileShare.ReadWrite))
                using (var reader = new StreamReader(stream, Encoding.UTF8, true))
                    text = reader.ReadToEnd();

                JObject data = JObject.Parse(string.IsNullOrWhiteSpace(text) ? "{}" : text);
                JArray items = FlattenItems(data);
                int backpackCount = data["Backpacks"] is JArray packs ? packs.Count : 0;
                result["exists"] = true;
                result["data"] = data;
                result["items"] = items;
                result["itemCount"] = items.Count;
                result["backpackCount"] = backpackCount;
                result["empty"] = items.Count == 0;
                result["lastAccessPlayerName"] = data["LastAccessPlayerName"];
                result["lastAccessFactionName"] = data["LastAccessFactionName"];
                result["lastUsed"] = data["LastUsed"];
                return result;
            }
            catch (Exception ex)
            {
                ZgbLog.Write("[ZGB] -WARN- [BackpackFiles] Could not read \"" + relative + "\": " + ex.GetType().Name);
                result["error"] = "read_failed";
                result["empty"] = false;
                return result;
            }
        }

        // Items:null and Items:[] are both empty. Each kept stack keeps id, name, count, slotIdx, ammo, decay and backpackIndex.
        public static JArray FlattenItems(JObject data)
        {
            var items = new JArray();
            JArray packs = data?["Backpacks"] as JArray;
            if (packs == null) return items;
            for (int packIndex = 0; packIndex < packs.Count; packIndex++)
            {
                JObject pack = packs[packIndex] as JObject;
                JArray stacks = pack?["Items"] as JArray;
                if (stacks == null) continue;
                foreach (JToken stackToken in stacks)
                {
                    JObject stack = stackToken as JObject;
                    if (stack == null) continue;
                    items.Add(new JObject
                    {
                        ["id"] = stack["id"],
                        ["name"] = stack["name"],
                        ["count"] = stack["count"] ?? 0,
                        ["slotIdx"] = stack["slotIdx"] ?? 0,
                        ["ammo"] = stack["ammo"] ?? 0,
                        ["decay"] = stack["decay"] ?? 0,
                        ["backpackIndex"] = packIndex
                    });
                }
            }
            return items;
        }

        #endregion

        #region Paths

        private static string ModRoot(string saveRoot)
        {
            return Path.Combine(saveRoot, "Mods", ModFolderName);
        }

        private static string RelativePath(string kind, string id)
        {
            string folder = KindFolders[kind];
            string file = kind == "global" ? "global.json" : id + ".json";
            return "Mods/" + ModFolderName + "/" + folder + "/" + file;
        }

        // Only Personal/<digits>.json, Faction/<digits>.json, Origin/<digits>.json and Global/global.json.
        private static string ResolveBackpackFile(string saveRoot, string kind, string id, out string error)
        {
            error = null;
            try
            {
                string relative = RelativePath(kind, id).Replace('/', Path.DirectorySeparatorChar);
                string rootWithSeparator = saveRoot.TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar) + Path.DirectorySeparatorChar;
                string candidate = Path.GetFullPath(Path.Combine(rootWithSeparator, relative));
                StringComparison comparison = Path.DirectorySeparatorChar == '\\' ? StringComparison.OrdinalIgnoreCase : StringComparison.Ordinal;
                if (!candidate.StartsWith(rootWithSeparator, comparison)) { error = "bad_path"; return null; }

                string current = rootWithSeparator.TrimEnd(Path.DirectorySeparatorChar);
                foreach (string segment in RelativePath(kind, id).Split('/'))
                {
                    current = Path.Combine(current, segment);
                    if (!File.Exists(current) && !Directory.Exists(current)) { error = "not_found"; return null; }
                    if (IsReparsePoint(current)) { error = "not_allowed"; return null; }
                }
                if (!File.Exists(candidate)) { error = "not_found"; return null; }
                return candidate;
            }
            catch { error = "bad_path"; return null; }
        }

        private static List<string> ListIds(string modRoot, string kind)
        {
            var ids = new List<string>();
            try
            {
                string folder = Path.Combine(modRoot, KindFolders[kind]);
                if (!Directory.Exists(folder) || IsReparsePoint(folder)) return ids;
                foreach (string file in Directory.GetFiles(folder, "*.json"))
                {
                    if (IsReparsePoint(file)) continue;
                    string name = Path.GetFileNameWithoutExtension(file);
                    if (kind == "global")
                    {
                        if (string.Equals(name, "global", StringComparison.OrdinalIgnoreCase)) ids.Add("global");
                    }
                    else if (IsDigits(name)) ids.Add(name);
                }
            }
            catch { }
            ids.Sort(StringComparer.Ordinal);
            return ids;
        }

        // Live save from ServerFiles, or a named sibling save folder. A bad name fails closed.
        private static string ResolveSaveRoot(JObject request, string cmd, string reqId, out string failLine)
        {
            failLine = null;
            string named = null;
            JToken token = request?["save"];
            if (token != null && token.Type != JTokenType.Null)
            {
                if (token.Type != JTokenType.String)
                {
                    failLine = Fail(cmd, reqId, "bad_path", "The save value must be a folder name.");
                    return null;
                }
                string raw = ((string)token).Trim();
                if (raw.Length > 0)
                {
                    if (!IsPlainFolderName(raw))
                    {
                        failLine = Fail(cmd, reqId, "bad_path", "The save value must be a plain folder name.");
                        return null;
                    }
                    named = raw;
                }
            }

            string live = ServerFiles.CurrentSaveRoot;
            if (named == null)
            {
                if (string.IsNullOrEmpty(live))
                {
                    failLine = Fail(cmd, reqId, "root_unavailable", "The server has not reported the save folder yet.");
                    return null;
                }
                return live;
            }

            try
            {
                string parent = null;
                if (!string.IsNullOrEmpty(live))
                {
                    var liveParent = Directory.GetParent(live.TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar));
                    if (liveParent != null) parent = liveParent.FullName;
                }
                if (parent == null)
                {
                    failLine = Fail(cmd, reqId, "root_unavailable", "The server has not reported the save folder yet.");
                    return null;
                }
                string parentWithSeparator = parent.TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar) + Path.DirectorySeparatorChar;
                string candidate = Path.GetFullPath(Path.Combine(parentWithSeparator, named));
                StringComparison comparison = Path.DirectorySeparatorChar == '\\' ? StringComparison.OrdinalIgnoreCase : StringComparison.Ordinal;
                if (!candidate.StartsWith(parentWithSeparator, comparison) || !Directory.Exists(candidate) || IsReparsePoint(candidate))
                {
                    failLine = Fail(cmd, reqId, "unknown_folder", "That save folder is not next to the live save.");
                    return null;
                }
                return candidate;
            }
            catch
            {
                failLine = Fail(cmd, reqId, "bad_path", "The save value must be a plain folder name.");
                return null;
            }
        }

        #endregion

        #region Request fields

        private static string ReadKind(JObject request, bool required, out string fail, string cmd, string reqId)
        {
            fail = null;
            JToken token = request?["kind"];
            if (token == null || token.Type == JTokenType.Null || (token.Type == JTokenType.String && string.IsNullOrWhiteSpace((string)token)))
            {
                if (!required) return null;
                fail = Fail(cmd, reqId, "bad_request", "kind must be personal, faction, origin or global.");
                return null;
            }
            if (token.Type != JTokenType.String)
            {
                fail = Fail(cmd, reqId, "bad_request", "kind must be personal, faction, origin or global.");
                return null;
            }
            string kind = ((string)token).Trim().ToLowerInvariant();
            if (!KindFolders.ContainsKey(kind))
            {
                fail = Fail(cmd, reqId, "bad_request", "kind must be personal, faction, origin or global.");
                return null;
            }
            return kind;
        }

        private static string ReadId(JObject request, string kind, out string fail, string cmd, string reqId)
        {
            fail = null;
            if (kind == "global") return "global";
            return ReadDigits(request?["id"], out fail, cmd, reqId, "id");
        }

        private static string ReadDigits(JToken token, out string fail, string cmd, string reqId, string field)
        {
            fail = null;
            string text = TokenText(token);
            if (!IsDigits(text))
            {
                fail = Fail(cmd, reqId, "bad_request", field + " must be a number.");
                return null;
            }
            return text;
        }

        private static string OptionalDigits(JToken token)
        {
            string text = TokenText(token);
            return IsDigits(text) ? text : null;
        }

        private static string TokenText(JToken token)
        {
            if (token == null || token.Type == JTokenType.Null) return null;
            if (token.Type == JTokenType.String) return ((string)token).Trim();
            if (token.Type == JTokenType.Integer) return Convert.ToString(((JValue)token).Value, CultureInfo.InvariantCulture);
            return null;
        }

        private static bool IsDigits(string text)
        {
            if (string.IsNullOrEmpty(text) || text.Length > 20) return false;
            for (int i = 0; i < text.Length; i++) if (text[i] < '0' || text[i] > '9') return false;
            return true;
        }

        private static bool IsPlainFolderName(string name)
        {
            if (string.IsNullOrWhiteSpace(name) || name == "." || name == ".." || name.Length > 255) return false;
            return name.IndexOfAny(new[] { '/', '\\', ':', '*', '?', '"', '<', '>', '|' }) < 0 && !name.Any(c => c < 0x20);
        }

        private static bool IsReparsePoint(string path)
        {
            try { return (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0; }
            catch { return true; }
        }

        private static string LastSegment(string fullPath)
        {
            return Path.GetFileName(fullPath.TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar));
        }

        private static string Fail(string cmd, string reqId, string code, string message)
        {
            return JsonConvert.SerializeObject(new { type = "BACKPACKS", cmd, req_id = reqId, ok = false, readOnly = true, error = code, message });
        }

        private static string ReadReqId(JObject request)
        {
            JToken token = request?["req_id"];
            if (token == null) return null;
            if (token.Type == JTokenType.String) return (string)token;
            if (token.Type == JTokenType.Integer || token.Type == JTokenType.Float) return Convert.ToString(((JValue)token).Value, CultureInfo.InvariantCulture);
            return null;
        }

        #endregion
    }
}
