## ==========================================
## TEST: tests/test_pda_ops.py
## DESCRIPTION: Checks that Ops strings split into named parts and join back exactly, keeping the spaces around each part.
## No files are written. No Qt window is opened.
## Run from the app root:
##   .venv/bin/python -m pytest
##   tests/test_pda_ops.py -q
## ==========================================

# region Imports

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from features.pda_editor.pda_choices import VISIBILITY, YES_NO
from features.pda_editor.pda_ops import OPS_FIELDS, join_op, join_stat, op_choices, op_labels, parse_op, parse_stat, set_op_part

# endregion


# region Split and join

def test_a_semicolon_op_splits_and_joins_back_exactly():
    text = "DevicePower: Communications Relay 451; PirateWave1; true"
    op = parse_op(text)
    assert op is not None
    assert op["kind"] == "DevicePower"
    assert op_labels(op) == ["StructureName", "DeviceName", "Powered"]
    assert [part.strip() for part in op["groups"][0]] == ["Communications Relay 451", "PirateWave1", "true"]
    assert join_op(op) == text


def test_changing_a_part_keeps_the_spaces_around_it():
    op = parse_op("SpawnEnemy: 20; AlienAssassinInfected; 50")
    assert op is not None
    set_op_part(op, 0, 0, "5")
    set_op_part(op, 0, 2, "75")
    assert join_op(op) == "SpawnEnemy: 5; AlienAssassinInfected; 75"


def test_a_trailing_semicolon_stays():
    op = parse_op("ChapterData: pda_x;Activatable;Never;")
    assert op is not None
    assert op_labels(op) == ["Chapter", "Target", "ChangeTo", "Reset"]
    set_op_part(op, 0, 2, "Always")
    assert join_op(op) == "ChapterData: pda_x;Activatable;Always;"


def test_inventory_op_entries_split_on_bar_and_hash():
    op = parse_op("InventoryOp: Salmon#3#0#9999|alienfish#1#0#9999")
    assert op is not None
    assert op["groups"] == [["Salmon", "3", "0", "9999"], ["alienfish", "1", "0", "9999"]]
    assert op_labels(op) == ["Item", "Count", "Meta", "Max"]
    set_op_part(op, 1, 1, "-2")
    assert join_op(op) == "InventoryOp: Salmon#3#0#9999|alienfish#-2#0#9999"


def test_effect_sign_is_its_own_part():
    op = parse_op("Effect: +Asc_Status_ExtendedLevel_27")
    assert op is not None
    assert op["groups"] == [["+", "Asc_Status_ExtendedLevel_27"]]
    set_op_part(op, 0, 0, "-")
    assert join_op(op) == "Effect: -Asc_Status_ExtendedLevel_27"


def test_spawndrone_labels_follow_this_scenario():
    op = parse_op("SpawnDrone: 1; SpaceDroneLaser; NearPlayer; dummy; false;false;false")
    assert op is not None
    assert op_labels(op) == ["Count", "SpawnDroneType", "SpawnDroneBehavior", "NamedPOI", "Faction", "InPlayerViewCone", "IgnoreOtherTarget"]
    assert op_choices("SpawnDrone", "Faction", "false") is None
    assert op_choices("SpawnDrone", "InPlayerViewCone", "false") == YES_NO

    ## A shorter string, such as AttackNamedPOI with only the POI name, still uses the same labels for the parts it has.
    op = parse_op("SpawnDrone: 2; LightBomberBase; AttackNamedPOI; PolSurveyStory")
    assert op is not None
    assert op_labels(op) == ["Count", "SpawnDroneType", "SpawnDroneBehavior", "NamedPOI"]


def test_unknown_parts_are_called_part_n():
    op = parse_op("Mystery: a; b")
    assert op is not None
    assert op_labels(op) == ["Part 1", "Part 2"]


def test_text_without_a_kind_is_not_an_op():
    assert parse_op("just words") is None
    assert parse_op("two words: x") is None
    assert parse_op(5) is None

# endregion


# region Choices

def test_part_choices():
    assert op_choices("DevicePower", "Powered", "true") == YES_NO
    assert op_choices("DevicePower", "DeviceName", "PirateWave1") is None
    assert op_choices("Effect", "Sign", "+") == ("+", "-")
    assert op_choices("ChapterData", "ChangeTo", "Never") == VISIBILITY
    assert "NearPlayer" in (op_choices("SpawnDrone", "SpawnDroneBehavior", "NearPlayer") or ())


def test_ops_fields_cover_each_kind_and_moment():
    assert "OnCompletePlayfieldOps" in OPS_FIELDS
    assert "OnActivatePlayerOps" in OPS_FIELDS
    assert "OnCompletePdaDataOps" in OPS_FIELDS
    assert len(OPS_FIELDS) == 12

# endregion


# region StatChange

def test_stat_change_splits_with_or_without_spaces():
    assert parse_stat("Food < 100") == ("Food", "<", "100")
    assert parse_stat("Health>=5") == ("Health", ">=", "5")
    assert parse_stat("Radiation != 0.5") == ("Radiation", "!=", "0.5")
    assert join_stat("Food", "<=", "100") == "Food <= 100"


def test_text_that_is_not_a_condition_is_not_split():
    assert parse_stat("Food") is None
    assert parse_stat("Food = 5") is None
    assert parse_stat(None) is None

# endregion
