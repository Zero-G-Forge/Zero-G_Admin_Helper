## ==========================================
## ZERO-G ADMIN HELPER - PDA FIELD CHOICES
## Fixed lists for PDA form fields that only have a few options. The lists follow the eWPDA guide. NodeForm uses a dropdown when the field name is in
## FIELD_CHOICES. If the current value is not in the list, it is added so nothing is lost. Integer fields, such as PlayerLevel, use a spin box.
## If the YAML value is not an int, the form keeps a type-in box so nothing is lost. No files are written.
## BLOCK_FIELDS are blocks and lists the form opens up into indented rows, such as RepeatConditions. CONTEXT_CHOICES gives a dropdown for a field that
## means something different inside one block, such as Type inside OnCompleteSignal.
## Rewards is a block too, with REWARD_TYPES as the dropdown for its Type.
## ChapterActivation and the plain lists, such as RewardedChapters and Names, open up too. KEY_LIST_FIELDS hold chapter or task keys.
## NAME_SUGGESTIONS are the eWPDA built-in Names lists for a few Checks, offered while typing a Name. They are hints, not limits.
## ==========================================

# region Lists


## When a chapter can be started.
## eWPDA guide pages 17 and 19.
ACTIVATABLE = ("Never", "Always", "ByLevel", "WhenRewarded", "ByReputation", "ByCredits")

## When a chapter can be seen. Same as Activatable, plus WhenChecked and WhileCompleted. eWPDA pages 17, 19.
VISIBILITY = ACTIVATABLE + ("WhenChecked", "WhileCompleted")

## In-game category tab keys, same as CATEGORY_TABS in pda_tree.py.
## eWPDA page 12 also lists four more names that are outdated or unused here, so they are left out.
CATEGORY = ("Tutorial", "SoloMission", "FAQ", "JourneyBook")

## ChapterActivation start-message mode.
## eWPDA guide page 19.
ACTIVATION_MESSAGE_TYPE = ("None", "Info", "MessageBox", "Auto")

## NeedOne or NeedAll, used by Required and NamesRequired on a Check.
## eWPDA guide pages 26 and 35.
NEED_ONE_OR_ALL = ("NeedOne", "NeedAll")

## The 50 Check types an action can wait for, in eWPDA guide order. eWPDA guide pages 26 to 28.
CHECKS = (
    "ArmorEquipped",
    "ArmorUnequipped",
    "ArmorBoostEquipped",
    "ArmorBoostUnequipped",
    "BiomeChanged",
    "BlockDestroyed",
    "BlocksPlaced",
    "BlocksRemoved",
    "ConstructionQueueContains",
    "DayNightChange",
    "DeviceNamePowered",
    "DeviceUsed",
    "DialogOption",
    "HoldingItem",
    "InventoryContains",
    "InventoryContainsCountOfItem",
    "InventoryEmptied",
    "InventoryOpened",
    "InventoryClosed",
    "InventoryOpenedPoi",
    "InventoryClosedPoi",
    "ItemsConsumed",
    "ItemsCrafted",
    "ItemsPickedUp",
    "ItemsUnlocked",
    "MainPowerSwitched",
    "NearPoi",
    "NearResource",
    "NearUnit",
    "PlantHarvested",
    "PlayerLevelUp",
    "PlayerStatChanged",
    "PlayfieldEntered",
    "PlayfieldLeft",
    "PlayfieldTypeEntered",
    "PlayfieldTypeLeft",
    "PoiDiscovered",
    "ResourceDiscovered",
    "Signal",
    "StarClassEntered",
    "StatusEffectApplied",
    "StatusEffectRemoved",
    "StructureProduced",
    "StructureSpawned",
    "SubjectKilled",
    "ToolbarContains",
    "ViewSelected",
    "WaitAction",
    "WindowOpened",
    "WindowClosed",
)

## A signal sent to a structure: OnCompleteSignal and the other signal blocks. eWPDA guide pages 21 and 24.
SIGNAL_TYPES = ("On", "Off", "OnOff")

## A Rewards item Type. eWPDA guide page 22. Reputation and ReputationTarget also have a Faction list. An item reward has Item, Count and Meta instead.
REWARD_TYPES = ("XP", "UP", "LevelIncrease", "LevelTarget", "Reputation", "ReputationTarget", "DropBox")

## How the waypoint behaves. eWPDA guide page 35: Waypoint stays until it triggers (the ChapterActivation default), and WaypointDiscard is removed on
## approach (the Action default).
GUIDING = ("Waypoint", "WaypointDiscard")

## eWPDA guide page 26: the signs a StatChange condition can use, such as Food < 100.
STAT_SIGNS = ("<", "<=", ">", ">=", "==", "!=")

## eWPDA guide page 28: the built-in suggestion lists. PLAYER_STATS also fills the StatChange stat dropdown.
WINDOWS = ("BlueprintLibrary", "ConsoleNew", "ControlPanel", "CreateOffer", "Creative", "Factions", "ItemGenerator", "Map", "GalaxyMap", "SystemMap",
           "Marketplace", "Pda", "Player", "Registry", "StarMap", "TechTree", "VesselStatistics", "ATM", "Constructor", "Container", "FoodProcessor",
           "FuelTank", "O2Tank", "RecursiveConstructor", "ArmorLocker", "RepairStation", "Furnace", "FridgeT1", "FridgeT2", "DifficultySettings",
           "PlayerSetup", "SignEdit", "EscapePod", "TraderNPC", "[Fuel]", "[Oxygen]", "Logistics", "StationInterface")
PLAYER_STATS = ("Health", "Food", "Oxygen", "ArmorO2", "Radiation", "Temperature")
NAME_SUGGESTIONS = {
    "WindowOpened": WINDOWS,
    "WindowClosed": WINDOWS,
    "DayNightChange": ("Sunrise", "Sunset"),
    "PlayerStatChanged": PLAYER_STATS,
    "SubjectKilled": ("Animal", "Enemy"),
}

## Yes/no fields in PDA.yaml.
YES_NO = ("true", "false")

## Yes/no field names from the eWPDA chapter, task, and action forms, plus a few ChapterActivation flags.
YES_NO_FIELDS = (
    "NoSkip",
    "HideTasks",
    "AutoActivateOnGameStart",
    "PopupActivatesChapter",
    "HighPrio",
    "NoReminder",
    "OnlyVisibleWhenRewarded",
    "HasUniqueItems",
    "IsOptional",
    "IsOrdered",
    "AllowManualCompletion",

    ## eWPDA guide page 35: true means every name or type in the list must count.
    "NeedAllNames",
    "NeedAllTypes",
)

# endregion


# region Numbers

## Integer fields that get a spin box.
## The pair is (low, high). If the current value is outside that range, the range grows so nothing is lost.
## Fields usually hidden inside skipped blocks are still listed, ready for later.

## eWPDA page 17: number, default 1.
## No max is given. This scenario goes to 25; 100 leaves room to spare.
PLAYER_LEVEL_RANGE = (1, 100)

## eWPDA page 17: number, default 0.
## No max is given. Credits can be in the millions, so the high end is large.
PLAYER_CREDITS_RANGE = (0, 999999999)

## eWPDA pages 17 and 19: default 0.
## The reputation table goes to 30000 (Honored).
REPUTATION_LEVEL_RANGE = (0, 30000)

## eWPDA page 21: 0-99999, default 0.
## Also seen on a few chapters.
START_DELAY_RANGE = (0, 99999)

## eWPDA page 26: a count, or the WaitAction countdown. No max given.
## This scenario goes to 250000.
AMOUNT_RANGE = (0, 999999)

## eWPDA page 26: DialogOption (0 is ESC) or a PlayerLevelUp level.
VALUE_RANGE = (0, 99999)

## eWPDA page 26: meters to the target.
## No range given. This scenario goes to 2500.
TRIGGER_DISTANCE_RANGE = (0, 99999)

## eWPDA pages 26 and 35: -1 means the waypoint is always visible. This scenario goes to 100000.
GUIDING_DISTANCE_RANGE = (-1, 100000)

## eWPDA page 20, usually inside
## RepeatConditions, which the form opens up into rows.
NUM_REPEATS_RANGE = (0, 9999)
DELAY_RANGE = (0, 99999)

## eWPDA page 22, usually inside Rewards, which the form opens up into rows. Meta for Tokens is 1-9999.
COUNT_RANGE = (0, 999999)
META_RANGE = (1, 9999)

## eWPDA page 18: A notify Duration is in seconds, default set at 20. The guide gives no upper limit.
NOTIFY_DURATION_RANGE = (0, 9999)

NUMBER_FIELDS = {
    "PlayerLevel": PLAYER_LEVEL_RANGE,
    "PlayerCredits": PLAYER_CREDITS_RANGE,
    "ReputationLevel": REPUTATION_LEVEL_RANGE,
    "StartDelay": START_DELAY_RANGE,
    "Amount": AMOUNT_RANGE,
    "Value": VALUE_RANGE,
    "TriggerDistance": TRIGGER_DISTANCE_RANGE,
    "GuidingDistance": GUIDING_DISTANCE_RANGE,
    "NumRepeats": NUM_REPEATS_RANGE,
    "Delay": DELAY_RANGE,
    "DelaySeconds": DELAY_RANGE,
    "DelayAdd": DELAY_RANGE,
    "Count": COUNT_RANGE,
    "Meta": META_RANGE,
}

# endregion


# region Lookup

## Blocks and lists the form opens up into indented rows. Anything else that is a block or a list is still skipped, such as Tasks.
## eWPDA guide pages 20, 21 and 24: RepeatConditions, and the signal blocks (Name plus Type).
BLOCK_FIELDS = (
    "RepeatConditions",
    "OnActivateSignal",
    "OnDeactivateSignal",
    "OnCompleteSignal",

    ## eWPDA guide page 22: a list of rewards, each with a Type and a Count, or an Item and a Count.
    "Rewards",

    ## eWPDA guide pages 17 to 19 and 26: ChapterActivation is a list of Checks, each with its own values. The rest are plain lists of names or keys.
    "ChapterActivation",
    "RewardedChapters",
    "RewardedChaptersOnSkip",
    "RewardedTasks",
    "PlayfieldTypes",
    "VisibleOnStartPlayfields",
    "Names",
    "Types",
)

## Lists of chapter or task keys, such as RewardedChapters. Each item is a type-in box for the key, with the English title as its tooltip.
KEY_LIST_FIELDS = ("RewardedChapters", "RewardedChaptersOnSkip", "RewardedTasks")

FIELD_CHOICES = {
    "Category": CATEGORY,
    "Activatable": ACTIVATABLE,
    "Visibility": VISIBILITY,
    "ActivationMessageType": ACTIVATION_MESSAGE_TYPE,
    "Required": NEED_ONE_OR_ALL,
    "NamesRequired": NEED_ONE_OR_ALL,
    "Check": CHECKS,
    "Guiding": GUIDING,
}

for _name in YES_NO_FIELDS:
    FIELD_CHOICES[_name] = YES_NO

## (block, field): choices. Used before FIELD_CHOICES, for a field whose choices depend on the block it is in.
CONTEXT_CHOICES = {
    ("OnActivateSignal", "Type"): SIGNAL_TYPES,
    ("OnDeactivateSignal", "Type"): SIGNAL_TYPES,
    ("OnCompleteSignal", "Type"): SIGNAL_TYPES,
    ("Rewards", "Type"): REWARD_TYPES,
}


def choice_text(value):
    """A combo item string. Bools become true or false, to match PDA.yaml."""
    if value is True:
        return "true"
    if value is False:
        return "false"
    return str(value)


def int_value(value):
    """A whole number for a spin box, or None if the YAML value is not an int."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    return None


def spin_range(field, value):
    """The low and high for a spin box. If the current int is outside the usual range, the range grows so nothing is lost."""
    low, high = NUMBER_FIELDS[field]
    if value < low:
        low = value
    if value > high:
        high = value
    return low, high

# endregion
