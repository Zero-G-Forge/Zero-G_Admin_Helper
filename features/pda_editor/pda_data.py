## ==========================================
## ZERO-G ADMIN HELPER - PDA FILE LOADING
## Reads PDA.csv and PDA.yaml from a folder
## on this computer. utf-8-sig drops the
## hidden BOM at the start of both files.
##
##   load_csv(path)  ->  {KEY: English}
##   load_yaml(path)  ->  parsed dict with
##                        a Chapters list
## ==========================================

# region Imports

import csv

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
