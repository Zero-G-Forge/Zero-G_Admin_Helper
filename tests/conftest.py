## ==========================================
## TEST: tests/conftest.py
## DESCRIPTION: Shared fixtures for every test. ZAH backups are pointed at a temporary folder, so the real backups/ folder is never touched.
## ==========================================

# region Imports

import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from features.shared import zah_backups

# endregion


# region Backups

@pytest.fixture(autouse=True)
def backups_in_tmp(tmp_path, monkeypatch):
    """Ray's backups go in backups/ at the ZAH root. Tests use a temporary root, so the real backups/ folder is never touched."""
    monkeypatch.setattr(zah_backups, "ZAH_ROOT", str(tmp_path))

# endregion
