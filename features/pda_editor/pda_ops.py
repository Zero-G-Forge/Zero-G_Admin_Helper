## ==========================================
## ZERO-G ADMIN HELPER - PDA OPS STRINGS
## Splits one Ops string, such as 'DevicePower: Communications Relay 451; PirateWave1; true', into its kind and its parts, and joins them back.
## The spaces around each part are kept, so an unchanged part writes back exactly as it was. Part names follow the eWPDA guide pages 22 and 23.
## InventoryOp is a list of Item#Count#Meta#Max entries joined by |. Effect is a + or - sign stuck to the effect name.
## A part the guide does not name is called Part N. SpawnDrone and SpawnOPV follow the order this scenario writes, which differs from the guide list.
## A StatChange condition, such as Food < 100, splits into its stat, sign, and number the same way.
## ==========================================

# region Imports

import re

from features.pda_editor.pda_choices import STAT_SIGNS, VISIBILITY, YES_NO

# endregion


# region Part names

## eWPDA guide pages 22 and 23: the parts of each Ops kind, in the order they are written.
## SpawnOPV follows the order this scenario uses, Faction first; the guide lists Count first.
OP_PARTS = {
    "Status": ("StatusPreset", "StatusOp", "Val"),
    "Boost": ("BoostPreset", "BoostOp"),
    "Effect": ("Sign", "Effect"),
    "InventoryOp": ("Item", "Count", "Meta", "Max"),
    "SpawnEnemy": ("Count", "SpawnEnemyType", "SpawnEnemyMaxDistance", "Faction"),

    ## This scenario writes Count, Type, Behavior, NamedPOI (PolSurveyStory, or dummy when unused), Faction (or false when unused), then two bools.
    ## The last two bools are never true here; their names follow the guide's InPlayerViewCone then IgnoreOtherTarget.
    "SpawnDrone": ("Count", "SpawnDroneType", "SpawnDroneBehavior", "NamedPOI", "Faction", "InPlayerViewCone", "IgnoreOtherTarget"),
    "DeviceUnlock": ("StructureName", "DeviceName", "Code"),
    "DeviceUnlockMulti": ("StructureName", "DeviceName", "Code"),
    "DevicePower": ("StructureName", "DeviceName", "Powered"),
    "DevicePowerMulti": ("StructureName", "DeviceName", "Powered"),
    "AI": ("AI",),
    "StructPower": ("StructureName", "StructPower"),
    "SignalStructure": ("POI", "SignalName", "SignalState"),
    "SpawnOPV": ("Faction", "OPVSpawn", "Count", "UseWarpEffect", "Behavior", "AttackTargetName", "Distance", "DifficultyLevel", "InPlayerViewCone",
                 "SpawnSpeed", "IgnoreOtherTarget"),
    "ReplaceStructureStandingIn": ("ReplaceToStructure", "SetPOI", "SetPlayer", "SetFaction", "SetName"),
    "HUD": ("Part", "Visible"),
    "ChapterData": ("Chapter", "Target", "ChangeTo", "Reset"),
    "DeactivateCurrentChapter": ("Option",),
}

## Parts with a short fixed list. A true or false part always gets the yes/no list.
OP_CHOICES = {
    ("Effect", "Sign"): ("+", "-"),
    ("Status", "StatusPreset"): ("Set", "Add"),
    ("Boost", "BoostPreset"): ("Add", "Remove"),
    ("SpawnDrone", "SpawnDroneBehavior"): ("NearPlayer", "AttackStructureNearPlayer", "AttackNamedPOI"),
    ("SpawnOPV", "Behavior"): ("HoldPosition", "AttackTarget"),
    ("ChapterData", "Target"): ("Visibility", "Activatable"),

    ## ChangeTo is a Visibility or Activatable setting. VISIBILITY holds every Activatable one too.
    ("ChapterData", "ChangeTo"): VISIBILITY,
    ("DeactivateCurrentChapter", "Option"): ("norm", "cont"),
}

## Ops lists the form opens up. eWPDA guide page 21: each can run on activate, on deactivate, or on complete.
OPS_FIELDS = tuple(when + kind for when in ("OnActivate", "OnDeactivate", "OnComplete") for kind in ("PlayerOps", "PlayfieldOps", "UIOps", "PdaDataOps"))

# endregion


# region Split and join

def _split_keep(text, sep):
    """Split on sep. An empty text is one empty part, so a trailing ; keeps its empty last part."""
    return text.split(sep) if sep else [text]


def parse_op(text):
    """Split an Ops string into kind, head, and groups of raw parts. head is the kind, the colon, and the spaces after it.
    None if the text has no kind before a colon."""
    if not isinstance(text, str) or ":" not in text:
        return None
    kind, rest = text.split(":", 1)
    if not kind.strip() or " " in kind.strip():
        return None
    body = rest.lstrip(" ")
    head = text[:len(text) - len(body)]
    kind = kind.strip()
    if kind == "InventoryOp":
        groups = [_split_keep(entry, "#") for entry in body.split("|")]
        return {"kind": kind, "head": head, "groups": groups, "group_sep": "|", "part_sep": "#"}
    if kind == "Effect":

        ## The sign is stuck to the name, such as +Asc_Status_ExtendedLevel_27. No sign is an empty first part.
        sign = body[:1] if body[:1] in ("+", "-") else ""
        return {"kind": kind, "head": head, "groups": [[sign, body[len(sign):]]], "group_sep": "", "part_sep": ""}
    return {"kind": kind, "head": head, "groups": [_split_keep(body, ";")], "group_sep": "", "part_sep": ";"}


def join_op(op):
    """Put an Ops string back together from parse_op's parts."""
    return op["head"] + op["group_sep"].join(op["part_sep"].join(group) for group in op["groups"])


def set_op_part(op, group, index, value):
    """Change one part, keeping the spaces that were around it."""
    raw = op["groups"][group][index]
    lead = raw[:len(raw) - len(raw.lstrip())]
    trail = raw[len(raw.rstrip()):] if raw.strip() else ""
    op["groups"][group][index] = lead + value + trail


def op_labels(op):
    """The name of each part in one group. Parts past the known names are Part N, counted from 1."""
    names = OP_PARTS.get(op["kind"], ())
    size = max(len(group) for group in op["groups"])
    return [names[i] if i < len(names) else "Part " + str(i + 1) for i in range(size)]


def parse_stat(text):
    """Split a StatChange condition, such as Food < 100, into (stat, sign, number). None if it does not have that shape."""
    if not isinstance(text, str):
        return None

    ## The two-character signs come first in the pattern, so <= is not read as < followed by =.
    signs = "|".join(re.escape(sign) for sign in sorted(STAT_SIGNS, key=len, reverse=True))
    match = re.fullmatch(r"\s*([^\s<>=!]+)\s*(" + signs + r")\s*(\S+)\s*", text)
    if match is None:
        return None
    return match.group(1), match.group(2), match.group(3)


def join_stat(stat, sign, number):
    """Put a StatChange condition back together, with one space around the sign, as the guide writes it."""
    return stat + " " + sign + " " + number


def op_choices(kind, label, text):
    """The dropdown list for one part, or None for a type-in box."""
    choices = OP_CHOICES.get((kind, label))

    ## Faction is sometimes written as false when unused, but it is still a name, not a yes/no.
    if choices is None and text in YES_NO and label != "Faction":
        choices = YES_NO
    return choices

# endregion
