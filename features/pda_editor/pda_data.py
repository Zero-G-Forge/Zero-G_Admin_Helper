## ==========================================
## ZERO-G ADMIN HELPER - PDA FILE LOADING
## Reads PDA.csv and PDA.yaml from a folder on this computer. utf-8-sig drops the hidden BOM at the start of both files.
##
##   load_csv(path)  ->  {KEY: English}
##   csv_names(text)  ->  {KEY: English}, from text in memory
##   load_yaml(path)  ->  parsed dict with a Chapters list
##   parse_yaml(text)  ->  the same, from text in memory (the CODE tab)
##   write_yaml_field(text, path, field, value)  ->  new text
##   write_csv_field(text, key, value)  ->  new text
##   csv_key_line(text, key)  ->  line of that key's row
##   yaml_key_line(text, path, field, key) -> line number
##   write_yaml_sub(text, path, steps, value)  ->  new text, for a value inside a block or a list, such as RepeatConditions > NumRepeats
##   add_yaml_item(text, path, steps, value) / remove_yaml_item(text, path, steps)  ->  new text, one list item added after, or removed
##   chapter_index(chapters, names)  ->  {chapter key: search text}
##   search_matches(text, query)  ->  True if every word is in it
## ==========================================

# region Imports

import csv
import io
import json
import re

import yaml

## Removes the colour tags, so a search sees plain words.
from features.pda_editor.pda_tags import plain_text

# endregion


# region CSV

def load_csv(path):
    """{KEY: English} from a PDA.csv file. Rows with no KEY or no English, and comment rows, are skipped."""

    ## utf-8-sig drops the BOM. newline="" lets the csv module handle quotes.
    names = {}
    with open(path, encoding="utf-8-sig", errors="replace", newline="") as text_file:
        for row in csv.DictReader(text_file):
            key = (row.get("KEY") or "").strip()
            english = row.get("English") or ""
            if not key or key.startswith("#"):
                continue
            if not english.strip():
                continue
            names[key] = english
    return names


def csv_names(text):
    """{KEY: English} from PDA.csv text that is already in memory. Same rules as load_csv. A BOM at the start is dropped."""
    if text.startswith("\ufeff"):
        text = text[1:]
    names = {}
    rows = csv.DictReader(io.StringIO(text, newline=""))
    for row in rows:
        key = (row.get("KEY") or "").strip()
        english = row.get("English") or ""
        if not key or key.startswith("#"):
            continue
        if not english.strip():
            continue
        names[key] = english
    return names


## One CSV cell: either a quoted one, or plain text up to the next comma or line end.
CSV_CELL = r'(?:"(?:[^"]|"")*"|[^,\r\n]*)'

## The first two cells of a row: KEY, the comma, then English.
CSV_ROW_START = re.compile("(" + CSV_CELL + ")(,?)(" + CSV_CELL + ")")


def csv_cell(value):
    """One CSV cell for this text. It only gets quote marks when it has to: a comma, a quote mark or a line break inside."""
    if value == "":
        return ""
    if not any(mark in value for mark in ',"\r\n'):
        return value
    return '"' + value.replace('"', '""') + '"'


def csv_row_span(text, key):
    """Where the row for a key sits in PDA.csv text: its first line, the line after its last one (a quoted cell can hold a line break), and all the lines.
    The first two are None if the key is not there."""
    lines = io.StringIO(text, newline="").readlines()
    reader = csv.reader(lines)
    start = 0
    for row in reader:
        end = reader.line_num
        if row and row[0].lstrip("\ufeff") == key:
            return start, end, lines
        start = end
    return None, None, lines


def write_csv_field(text, key, value):
    """Replace the English text of one row in PDA.csv text. Only that cell changes. Every other row and column, the quoting, the BOM and the line ends stay
    as they are. If the key is not found the text comes back unchanged. Nothing is written to disk."""
    start, end, lines = csv_row_span(text, key)
    if start is None or end is None:
        return text
    row_text = "".join(lines[start:end])
    match = CSV_ROW_START.match(row_text)
    if match is None:
        return text
    cell = csv_cell(value)
    if match.group(2) == "":

        ## A row with only a KEY: add the comma and the cell.
        stop = match.end(1)
        new_row = row_text[:stop] + "," + cell
        new_row += row_text[stop:]
    else:
        first, last = match.span(3)
        new_row = row_text[:first] + cell + row_text[last:]
    return "".join(lines[:start] + [new_row] + lines[end:])


def csv_key_line(text, key):
    """The 0-based line where the row for a key starts in PDA.csv text, or None if the key is not there."""
    return csv_row_span(text, key)[0]


# endregion


# region Search

def node_strings(node):
    """Every text inside a chapter, task or action: its own string fields, and everything in the tasks and actions under it."""
    found = []
    if isinstance(node, dict):
        for value in node.values():
            found.extend(node_strings(value))
    elif isinstance(node, list):
        for value in node:
            found.extend(node_strings(value))
    elif isinstance(node, str):
        found.append(node)
    return found


def chapter_search_text(chapter, names):
    """One lowercase text to search for a chapter. It holds every string in the chapter, its tasks and its actions, including each pda_ key, and the
    English text of every key (colour tags removed). A notify string such as high;12|pda_x is split on the bars, so its keys count."""
    words = []
    for text in node_strings(chapter):
        words.append(text)
        for part in text.split("|"):
            if part in names:
                words.append(plain_text(names[part]))
    return " ".join(words).lower()


def chapter_index(chapters, names):
    """{ChapterTitle key: search text} for every chapter."""
    index = {}
    for chapter in chapters:
        if not isinstance(chapter, dict):
            continue
        key = chapter.get("ChapterTitle")
        if isinstance(key, str):
            index[key] = chapter_search_text(chapter, names)
    return index


def search_matches(text, query):
    """True when every word of the query is somewhere in the text, ignoring upper and lower case. An empty query matches everything."""
    lowered = text.lower()
    words = query.lower().split()
    return all(word in lowered for word in words)

# endregion


# region YAML

def load_yaml(path):
    """Parsed PDA.yaml as a dict, with a 'Chapters' list inside it."""

    ## CSafeLoader is the fast C version.
    ## SafeLoader is the fallback if the C extension is not installed.
    loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    with open(path, encoding="utf-8-sig", errors="replace") as text_file:
        data = yaml.load(text_file.read(), Loader=loader)
    return data or {}


def parse_yaml(text):
    """Parsed PDA.yaml text that is already in memory, such as the CODE tab, as a dict with a 'Chapters' list. A BOM at the start is dropped."""
    if text.startswith("\ufeff"):
        text = text[1:]
    loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    data = yaml.load(text, Loader=loader)
    return data or {}

# endregion


# region YAML field edits

TITLE_KEYS = ("ActionTitle", "TaskTitle", "ChapterTitle")


def yaml_plain_value(value):
    """A YAML scalar. Simple names stay unquoted, like the rest of PDA.yaml. Whole numbers stay unquoted too, so a field such as PlayerLevel keeps its int
    form. Anything else is a JSON string, which YAML also accepts."""
    text = str(value)
    if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_./-]*", text):
        return text
    if re.fullmatch(r"-?[0-9]+", text):
        return text

    ## A notify string, such as norm;20|pda_x, stays unquoted, like the rest of PDA.yaml.
    if re.fullmatch(r"[A-Za-z]+;[A-Za-z0-9_.-]*\|[A-Za-z0-9_.|-]*", text):
        return text
    return json.dumps(text)


def _unquote(text):
    """Strip one layer of quotes, if the value has them."""
    text = text.strip()
    if len(text) < 2:
        return text
    mark = text[0]
    if mark not in ('"', "'"):
        return text
    if text[-1] != mark:
        return text
    if mark == '"':
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return text[1:-1]
    return text[1:-1]


def _split_ending(line):
    """The line without its newline, and the newline characters, if any."""
    if line.endswith("\r\n"):
        return line[:-2], "\r\n"
    if line.endswith("\n"):
        return line[:-1], "\n"
    if line.endswith("\r"):
        return line[:-1], "\r"
    return line, ""


def _line_indent(line):
    """Spaces before the first non-space character, ignoring the newline."""
    body, unused = _split_ending(line)
    return len(body) - len(body.lstrip(" "))


def _find_block(lines, path):
    """The start, end, and dash indent of the block for a path such as [(ChapterTitle, pda_a)]."""
    search_start = 0
    search_end = len(lines)
    dash_indent = 0
    for key, val in path:
        found = None
        want = str(val)
        i = search_start
        while i < search_end:
            body, unused = _split_ending(lines[i])
            stripped = body.lstrip(" ")
            indent = len(body) - len(stripped)
            if stripped.startswith("- "):
                rest = stripped[2:].lstrip()
                prefix = key + ":"
                if rest.startswith(prefix):
                    got = _unquote(rest[len(prefix):])
                    if got == want:
                        found = i
                        dash_indent = indent
                        break
            i += 1
        if found is None:
            return None, None, None
        block_end = search_end
        for j in range(found + 1, search_end):
            body, unused = _split_ending(lines[j])
            if body.strip() == "":
                continue
            if body.lstrip().startswith("#"):
                continue
            if _line_indent(lines[j]) <= dash_indent:
                block_end = j
                break
        search_start = found
        search_end = block_end
    return search_start, search_end, dash_indent


def write_yaml_field(text, path, field, value):
    """Replace one plain field in YAML text. path is a list of (key, value) steps, such as ChapterTitle then TaskTitle, so only that block changes. The
    rest of the file is left as it is. Nothing is written to disk."""
    lines = text.splitlines(keepends=True)
    start, end, dash_indent = _find_block(lines, path)
    if start is None or end is None or dash_indent is None:
        return text
    field_indent = dash_indent + 2
    prefix = (" " * field_indent) + field + ":"
    new_core = prefix + " " + yaml_plain_value(value)
    for i in range(start, end):
        body, ending = _split_ending(lines[i])
        if not body.startswith(prefix):
            continue
        if len(body) > len(prefix):
            if body[len(prefix)] not in " \t":
                continue
        lines[i] = new_core + ending
        return "".join(lines)
    return text


## A value inside a block or a list, such as RepeatConditions > NumRepeats, Rewards > 2nd item > Count, or Names > 1st item.

def yaml_scalar(value, old_raw=""):
    """One YAML value written the way PDA.yaml writes it. A number or a yes/no stays plain. Text keeps the quote style it had before ('true' stays
    quoted). New text is only quoted when YAML would read it as something else, such as true, On, or a colon followed by a space."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    text = str(value)
    old = old_raw.strip()
    if old.startswith("'"):
        return "'" + text.replace("'", "''") + "'"
    if old.startswith('"'):
        return json.dumps(text)

    ## Plain only when YAML reads it back as the same text.
    plain = bool(text) and text == text.strip() and "#" not in text and not text.startswith(("'", '"', "-", "[", "{", "&", "*", "!", "|", ">", "%", "@"))
    if plain:
        try:
            plain = yaml.safe_load(text) == text
        except yaml.YAMLError:
            plain = False
    if plain:
        return text
    return "'" + text.replace("'", "''") + "'"


def _is_content(line):
    """True for a line that holds YAML, not a blank line or a # comment."""
    body, unused = _split_ending(line)
    stripped = body.strip()
    return bool(stripped) and not stripped.startswith("#")


def _span_end(lines, first, end, indent, allow_dash=False):
    """The line after a value that starts above first: the first content line indented indent or less. With allow_dash, a '- ' line at exactly indent
    still belongs to the value (a list written under its key without extra spaces)."""
    for i in range(first, end):
        if not _is_content(lines[i]):
            continue
        line_indent = _line_indent(lines[i])
        if line_indent > indent:
            continue
        stripped = _split_ending(lines[i])[0].lstrip(" ")
        if allow_dash and line_indent == indent and stripped.startswith("-"):
            continue
        return i
    return end


def _find_key(lines, start, end, key_col, key):
    """Find key: in a mapping whose keys start at column key_col, between start and end. The key can be on its own line, or right after the - of a list
    item. Returns (line, rest after the colon, end of its value), or (None, None, None)."""
    prefix = key + ":"
    for i in range(start, end):
        body, unused = _split_ending(lines[i])
        indent = _line_indent(lines[i])
        stripped = body.lstrip(" ")
        rest = None
        if indent == key_col and stripped.startswith(prefix):
            rest = stripped[len(prefix):]
        elif indent == key_col - 2 and stripped.startswith("- " + prefix):
            rest = stripped[len(prefix) + 2:]
        if rest is None:
            continue
        if rest and rest[0] not in " \t":
            continue
        has_value = bool(rest.strip())
        return i, rest, _span_end(lines, i + 1, end, key_col, allow_dash=not has_value)
    return None, None, None


def _first_indent(lines, start, end):
    """The indent of the first content line, and that line's text without spaces, or (None, "")."""
    for i in range(start, end):
        if _is_content(lines[i]):
            return _line_indent(lines[i]), _split_ending(lines[i])[0].lstrip(" ")
    return None, ""


def _find_item(lines, start, end, dash_col, index):
    """The index-th '- ' item of a list whose dashes are at column dash_col. Returns (line, rest after the dash, end of the item) or (None, None,
    None)."""
    count = 0
    for i in range(start, end):
        if not _is_content(lines[i]):
            continue
        body, unused = _split_ending(lines[i])
        stripped = body.lstrip(" ")
        if _line_indent(lines[i]) != dash_col or not (stripped == "-" or stripped.startswith("- ")):
            continue
        if count == index:
            return i, stripped[1:], _span_end(lines, i + 1, end, dash_col)
        count += 1
    return None, None, None


def yaml_sub_span(text, path, steps):
    """Where a value inside a node sits in YAML text. path finds the node, as for write_yaml_field. steps walk into it: a name for a block field, a
    number (from 0) for a list item, such as ["Rewards", 1, "Count"]. Returns (lines, first line, end line, kind, column, rest) where kind is "key"
    or "item", or None when it is not found."""
    lines = text.splitlines(keepends=True)
    start, end, dash_indent = _find_block(lines, path)
    if start is None or end is None or dash_indent is None or not steps:
        return None
    region_start, region_end = start, end
    key_col = dash_indent + 2
    dash_col = None
    found = None
    for number, step in enumerate(steps):
        last = number == len(steps) - 1
        if isinstance(step, str):
            if key_col is None:
                return None
            line, rest, stop = _find_key(lines, region_start, region_end, key_col, step)
            if line is None or rest is None or stop is None:
                return None
            found = (line, stop, "key", key_col, rest)
            if last:
                break

            ## Go inside: the next step is a field of a block, or an item of a list.
            indent, first_text = _first_indent(lines, line + 1, stop)
            if indent is None:
                return None
            region_start, region_end = line + 1, stop
            if first_text.startswith("-"):
                key_col, dash_col = None, indent
            else:
                key_col, dash_col = indent, None
        else:
            if dash_col is None:
                return None
            line, rest, stop = _find_item(lines, region_start, region_end, dash_col, step)
            if line is None or rest is None or stop is None:
                return None
            found = (line, stop, "item", dash_col, rest)
            if last:
                break

            ## Inside a list item: its fields start two columns after the dash, and the first one shares the dash line.
            region_start, region_end = line, stop
            key_col, dash_col = dash_col + 2, None
    if found is None:
        return None
    line, stop, kind, column, rest = found
    return lines, line, stop, kind, column, rest


def _split_comment(raw):
    """A YAML value and a # comment after it, such as 'Transponder   # note' -> ('Transponder', '   # note'). The comment keeps its spaces."""
    if raw.startswith(("'", '"')):
        mark = raw[0]
        i = 1
        while i < len(raw):
            if raw[i] == mark:
                if mark == "'" and raw[i + 1:i + 2] == "'":
                    i += 2
                    continue
                break
            if mark == '"' and raw[i] == "\\":
                i += 1
            i += 1
        value_end = i + 1
    else:
        match = re.search(r"\s#", raw)
        value_end = match.start() if match else len(raw)
    rest = raw[value_end:]
    if "#" not in rest:
        return raw, ""
    value_text = raw[:value_end].rstrip()
    return value_text, raw[len(value_text):].rstrip()


def write_yaml_sub(text, path, steps, value):
    """Replace one value inside a block or a list, such as RepeatConditions > NumRepeats. Only that value's line changes (a long folded text becomes one
    line). A block or a list is never replaced. If the place is not found, the text comes back unchanged. Nothing is written to disk."""
    span = yaml_sub_span(text, path, steps)
    if span is None:
        return text
    lines, line, stop, kind, column, rest = span
    old_raw = rest.strip()

    ## Only a value that is on the line (or a folded text, > or |) can be replaced, not a nested block.
    if not old_raw:
        return text
    body, ending = _split_ending(lines[line])
    if not ending:
        ending = _split_ending(lines[stop - 1])[1]
    if old_raw.startswith((">", "|")):
        old_raw = ""

    ## A # comment after the value stays on the line.
    old_raw, comment = _split_comment(old_raw)
    scalar = yaml_scalar(value, old_raw) + comment
    stripped = body.lstrip(" ")
    if kind == "item":
        new_line = " " * column + "- " + scalar
    elif stripped.startswith("- "):
        new_line = body[:len(body) - len(stripped)] + "- " + str(steps[-1]) + ": " + scalar
    else:
        new_line = " " * column + str(steps[-1]) + ": " + scalar
    return "".join(lines[:line] + [new_line + ending] + lines[stop:])


def _item_lines(text, path, steps):
    """The lines of one plain list item, such as RewardedChapters > #1: (lines, first line, end line, column, raw value), or None. A comment or blank
    line after the item is not part of it."""
    span = yaml_sub_span(text, path, steps)
    if span is None:
        return None
    lines, line, stop, kind, column, rest = span
    raw = rest.strip()

    ## Only a plain item can be added or removed, not a block such as a Rewards item. An item that starts with an unquoted key: is a block.
    if kind != "item" or not raw or re.match(r"[^'\"\s#>|][^#]*?:(\s|$)", raw):
        return None
    while stop > line + 1 and not _is_content(lines[stop - 1]):
        stop -= 1
    return lines, line, stop, column, raw


def add_yaml_item(text, path, steps, value):
    """Add a plain list item right after the item at steps, such as ["RewardedChapters", 0], with the same dash column and quote style. If the item is
    not found, the text comes back unchanged. Nothing is written to disk."""
    found = _item_lines(text, path, steps)
    if found is None:
        return text
    lines, line, stop, column, raw = found
    if raw.startswith((">", "|")):
        raw = ""
    raw, unused = _split_comment(raw)
    body, ending = _split_ending(lines[stop - 1])

    ## The last line of the file may have no newline. It gets one, so the new item starts on its own line.
    newline = ending or ("\r\n" if "\r\n" in text else "\n")
    lines = lines[:stop - 1] + [body + newline] + lines[stop:]
    new_line = " " * column + "- " + yaml_scalar(value, raw) + (ending or "")
    return "".join(lines[:stop] + [new_line] + lines[stop:])


def remove_yaml_item(text, path, steps):
    """Remove the plain list item at steps, such as ["RewardedChapters", 1]. Its lines go; the rest of the file stays the same. If the item is not
    found, the text comes back unchanged. Nothing is written to disk."""
    found = _item_lines(text, path, steps)
    if found is None:
        return text
    lines, line, stop, unused, unused_raw = found
    return "".join(lines[:line] + lines[stop:])


def _line_has_key(body, key):
    """True if this YAML line holds that localisation key as a value, or as one part of a notify string."""
    if ":" not in body:
        return False
    raw = body.split(":", 1)[1].strip()
    if _unquote(raw) == key:
        return True
    if "|" not in raw:
        return False
    for part in raw.split("|"):
        if _unquote(part.strip()) == key:
            return True
    return False


def _field_rest(body, field):
    """The text after field: on a plain or dashed YAML line, or None."""
    stripped = body.lstrip(" ")
    if stripped.startswith("- "):
        stripped = stripped[2:].lstrip()
    prefix = field + ":"
    if not stripped.startswith(prefix):
        return None
    return stripped[len(prefix):]


def yaml_key_line(text, path, field, key):
    """The 0-based line of a localisation key in YAML text. Prefers the named field in that node block, then any line in the block, then the first line in
    the file. None if not found. Nothing is written to disk."""
    lines = text.splitlines(keepends=True)
    start, end, unused = _find_block(lines, path)
    if start is not None and end is not None:
        for i in range(start, end):
            body, unused = _split_ending(lines[i])
            rest = _field_rest(body, field)
            if rest is None:
                continue
            if _unquote(rest.strip()) == key:
                return i
            if _line_has_key(body, key):
                return i
        for i in range(start, end):
            body, unused = _split_ending(lines[i])
            if _line_has_key(body, key):
                return i
    for i, line in enumerate(lines):
        body, unused = _split_ending(line)
        if _line_has_key(body, key):
            return i
    return None

# endregion
