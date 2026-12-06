## ==========================================
## TEST: tests/test_pda_choices.py
## DESCRIPTION: Checks the fixed PDA field lists and number ranges used by the form dropdowns and spin boxes.
## No files are written. No Qt window is opened.
## Run from the app root:
##   .venv/bin/python -m pytest
##   tests/test_pda_choices.py -q
## ==========================================

# region Imports

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from features.pda_editor.pda_choices import (
    ACTIVATABLE,
    ACTIVATION_MESSAGE_TYPE,
    AMOUNT_RANGE,
    BLOCK_FIELDS,
    CATEGORY,
    CHECKS,
    CONTEXT_CHOICES,
    FIELD_CHOICES,
    GUIDING_DISTANCE_RANGE,
    NEED_ONE_OR_ALL,
    NUMBER_FIELDS,
    PLAYER_CREDITS_RANGE,
    PLAYER_LEVEL_RANGE,
    REPUTATION_LEVEL_RANGE,
    REWARD_TYPES,
    KEY_LIST_FIELDS,
    GUIDING,
    NAME_SUGGESTIONS,
    STAT_SIGNS,
    SIGNAL_TYPES,
    START_DELAY_RANGE,
    VISIBILITY,
    YES_NO,
    YES_NO_FIELDS,
    choice_text,
    int_value,
    spin_range,
)

# endregion


# region Lists

def test_activatable_matches_ewpda():
    assert ACTIVATABLE == ("Never", "Always", "ByLevel", "WhenRewarded", "ByReputation", "ByCredits")


def test_visibility_adds_two_extra_choices():
    assert VISIBILITY[:len(ACTIVATABLE)] == ACTIVATABLE
    assert VISIBILITY[-2:] == ("WhenChecked", "WhileCompleted")


def test_category_uses_the_known_tab_keys():
    assert CATEGORY == ("Tutorial", "SoloMission", "FAQ", "JourneyBook")
    assert FIELD_CHOICES["Category"] == CATEGORY


def test_activation_message_type_matches_ewpda():
    assert ACTIVATION_MESSAGE_TYPE == ("None", "Info", "MessageBox", "Auto")
    got = FIELD_CHOICES["ActivationMessageType"]
    assert got == ACTIVATION_MESSAGE_TYPE


def test_required_fields_use_need_one_or_all():
    assert NEED_ONE_OR_ALL == ("NeedOne", "NeedAll")
    assert FIELD_CHOICES["Required"] == NEED_ONE_OR_ALL
    assert FIELD_CHOICES["NamesRequired"] == NEED_ONE_OR_ALL


def test_checks_match_ewpda():
    assert len(CHECKS) == 50
    assert len(set(CHECKS)) == 50
    assert CHECKS[0] == "ArmorEquipped"

    ## WaitAction is number 48 in the guide, so index 47.
    assert CHECKS[47] == "WaitAction"
    assert CHECKS[-1] == "WindowClosed"
    assert FIELD_CHOICES["Check"] == CHECKS


def test_yes_no_fields_use_true_false():
    assert YES_NO == ("true", "false")
    for name in YES_NO_FIELDS:
        assert FIELD_CHOICES[name] == YES_NO


def test_choice_text_normalizes_bools():
    assert choice_text(True) == "true"
    assert choice_text(False) == "false"
    assert choice_text("Always") == "Always"

# endregion


# region Numbers

def test_number_field_ranges_match_ewpda():
    assert NUMBER_FIELDS["PlayerLevel"] == (1, 100)
    assert NUMBER_FIELDS["PlayerLevel"] == PLAYER_LEVEL_RANGE
    assert NUMBER_FIELDS["PlayerCredits"] == PLAYER_CREDITS_RANGE
    assert PLAYER_CREDITS_RANGE == (0, 999999999)
    got_rep = NUMBER_FIELDS["ReputationLevel"]
    assert got_rep == REPUTATION_LEVEL_RANGE
    assert REPUTATION_LEVEL_RANGE == (0, 30000)
    assert NUMBER_FIELDS["StartDelay"] == START_DELAY_RANGE
    assert START_DELAY_RANGE == (0, 99999)
    assert NUMBER_FIELDS["Amount"] == AMOUNT_RANGE
    assert AMOUNT_RANGE == (0, 999999)
    got_guide = NUMBER_FIELDS["GuidingDistance"]
    assert got_guide == GUIDING_DISTANCE_RANGE
    assert GUIDING_DISTANCE_RANGE == (-1, 100000)


def test_int_value_accepts_only_ints():
    assert int_value(3) == 3
    assert int_value(0) == 0
    assert int_value(-1) == -1
    assert int_value("3") is None
    assert int_value(True) is None
    assert int_value(False) is None
    assert int_value(None) is None


def test_spin_range_grows_for_an_out_of_range_value():
    assert spin_range("PlayerLevel", 3) == (1, 100)
    assert spin_range("PlayerLevel", 150) == (1, 150)
    assert spin_range("PlayerLevel", 0) == (0, 100)
    assert spin_range("GuidingDistance", -1) == (-1, 100000)

# endregion


# region Blocks

def test_signal_blocks_open_up_with_an_on_off_type():
    assert SIGNAL_TYPES == ("On", "Off", "OnOff")
    for block in ("OnActivateSignal", "OnDeactivateSignal", "OnCompleteSignal"):
        assert block in BLOCK_FIELDS
        assert CONTEXT_CHOICES[(block, "Type")] == SIGNAL_TYPES
    assert "RepeatConditions" in BLOCK_FIELDS

    ## Tasks and Actions are never opened up in the form; the tree shows them.
    assert "Tasks" not in BLOCK_FIELDS
    assert "Actions" not in BLOCK_FIELDS


def test_rewards_open_up_with_the_reward_types():
    assert "Rewards" in BLOCK_FIELDS
    assert CONTEXT_CHOICES[("Rewards", "Type")] == REWARD_TYPES
    assert "ReputationTarget" in REWARD_TYPES
    assert NUMBER_FIELDS["Count"] and NUMBER_FIELDS["Meta"]


def test_chapter_activation_and_plain_lists_open_up():
    for field in ("ChapterActivation", "RewardedChapters", "PlayfieldTypes", "VisibleOnStartPlayfields", "Names", "Types"):
        assert field in BLOCK_FIELDS
    assert KEY_LIST_FIELDS == ("RewardedChapters", "RewardedChaptersOnSkip", "RewardedTasks")


def test_guiding_need_all_and_name_suggestions():
    assert FIELD_CHOICES["Guiding"] == GUIDING == ("Waypoint", "WaypointDiscard")
    assert FIELD_CHOICES["NeedAllNames"] == YES_NO
    assert FIELD_CHOICES["NeedAllTypes"] == YES_NO
    assert STAT_SIGNS == ("<", "<=", ">", ">=", "==", "!=")
    assert "StationInterface" in NAME_SUGGESTIONS["WindowOpened"]
    assert NAME_SUGGESTIONS["DayNightChange"] == ("Sunrise", "Sunset")

# endregion
