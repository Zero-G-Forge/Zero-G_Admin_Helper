## ==========================================
## ZERO-G ADMIN HELPER - PDA FILE LOADING
## Reads PDA.csv and PDA.yaml from a folder
## on this computer. utf-8-sig drops the
## hidden BOM at the start of both files.
##
##   load_csv(path)  ->  {KEY: English}
##   load_yaml(path)  ->  parsed dict with a Chapters list
##   write_yaml_field(text, path, field, value)  ->  new text
##   yaml_key_line(text, path, field, key) -> line number
## ==========================================

# region Imports

import csv
import json
import re

import yaml

# endregion


# region CSV

def load_csv(path):
    """{KEY: English} from a PDA.csv file.
    Rows with no KEY or no English, and
    comment rows, are skipped."""

    ## utf-8-sig drops the BOM. newline=""
    ## lets the csv module handle quotes.
    names = {}
    with open(
        path,
        encoding="utf-8-sig",
        errors="replace",
        newline="",
    ) as text_file:
        for row in csv.DictReader(text_file):
            key = (row.get("KEY") or "").strip()
            english = row.get("English") or ""
            if not key or key.startswith("#"):
                continue
            if not english.strip():
                continue
            names[key] = english
    return names

# endregion


# region YAML

def load_yaml(path):
    """Parsed PDA.yaml as a dict, with a
    'Chapters' list inside it."""

    ## CSafeLoader is the fast C version.
    ## SafeLoader is the fallback if the
    ## C extension is not installed.
    loader = getattr(
        yaml, "CSafeLoader", yaml.SafeLoader
    )
    with open(
        path,
        encoding="utf-8-sig",
        errors="replace",
    ) as text_file:
        data = yaml.load(
            text_file.read(), Loader=loader
        )
    return data or {}

# endregion


# region YAML field edits

TITLE_KEYS = (
    "ActionTitle",
    "TaskTitle",
    "ChapterTitle",
)


def yaml_plain_value(value):
    """A YAML scalar. Simple names stay
    unquoted, like the rest of PDA.yaml.
    Whole numbers stay unquoted too, so
    a field such as PlayerLevel keeps
    its int form. Anything else is a
    JSON string, which YAML also accepts."""
    text = str(value)
    if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_./-]*", text):
        return text
    if re.fullmatch(r"-?[0-9]+", text):
        return text
    return json.dumps(text)


def _unquote(text):
    """Strip one layer of quotes, if the
    value has them."""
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
    """The line without its newline, and
    the newline characters, if any."""
    if line.endswith("\r\n"):
        return line[:-2], "\r\n"
    if line.endswith("\n"):
        return line[:-1], "\n"
    if line.endswith("\r"):
        return line[:-1], "\r"
    return line, ""


def _line_indent(line):
    """Spaces before the first non-space
    character, ignoring the newline."""
    body, unused = _split_ending(line)
    return len(body) - len(body.lstrip(" "))


def _find_block(lines, path):
    """The start, end, and dash indent of
    the block for a path such as
    [(ChapterTitle, pda_a)]."""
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
    """Replace one plain field in YAML
    text. path is a list of (key, value)
    steps, such as ChapterTitle then
    TaskTitle, so only that block changes.
    The rest of the file is left as it is.
    Nothing is written to disk."""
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


def _line_has_key(body, key):
    """True if this YAML line holds that
    localisation key as a value, or as
    one part of a notify string."""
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
    """The text after field: on a plain
    or dashed YAML line, or None."""
    stripped = body.lstrip(" ")
    if stripped.startswith("- "):
        stripped = stripped[2:].lstrip()
    prefix = field + ":"
    if not stripped.startswith(prefix):
        return None
    return stripped[len(prefix):]


def yaml_key_line(text, path, field, key):
    """The 0-based line of a localisation
    key in YAML text. Prefers the named
    field in that node block, then any
    line in the block, then the first
    line in the file. None if not found.
    Nothing is written to disk."""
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
