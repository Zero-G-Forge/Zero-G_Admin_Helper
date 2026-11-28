## ==========================================
## TEST: tests/test_pda_tags.py
## DESCRIPTION: Checks that PDA colour
## tags become HTML, and that plain_text
## strips them for the filter box.
## Run from the app root:
##   .venv/bin/python -m pytest
##   tests/test_pda_tags.py -q
## No window is opened and no server
## files are touched.
## ==========================================

# region Imports

import os
import sys

ROOT = os.path.dirname(
    os.path.dirname(
        os.path.abspath(__file__)
    )
)
sys.path.insert(0, ROOT)

from features.pda_editor.pda_tags import (
    tags_to_html,
    plain_text,
)

# endregion


# region Plain Text

def test_plain_text_strips_tags():
    assert plain_text("[b]Hi[/b]") == "Hi"
    assert (
        plain_text("[c][ff0000]Hi[-][/c]")
        == "Hi"
    )


def test_plain_text_turns_breaks_into_spaces():
    assert plain_text("Find\\nthe wreck") == (
        "Find the wreck"
    )


def test_plain_text_keeps_literal_brackets():
    assert (
        plain_text("call [ IDA ] now")
        == "call [ IDA ] now"
    )


def test_plain_text_empty_and_plain():
    assert plain_text("") == ""
    assert plain_text("Hello") == "Hello"

# endregion


# region HTML

def test_html_bold_italic_underline():
    assert tags_to_html("[b]Hi[/b]") == (
        "<b>Hi</b>"
    )
    assert tags_to_html("[i][u]Hi[/u][/i]") == (
        "<i><u>Hi</u></i>"
    )


def test_html_tag_letter_case():
    assert tags_to_html("[B]Hi[/B]") == (
        "<b>Hi</b>"
    )


def test_html_turns_breaks_into_br():
    assert tags_to_html("a\\nb") == "a<br>b"


def test_html_colour_block():
    assert tags_to_html(
        "[c][ff0000]Hi[-][/c]"
    ) == (
        '<span style="color:#ff0000">Hi</span>'
    )


def test_html_colour_without_minus():
    ## [/c] alone still leaves a valid tag,
    ## because leftover colours are closed.
    assert tags_to_html("[c][00ffee]Hi[/c]") == (
        '<span style="color:#00ffee">Hi</span>'
    )


def test_html_bare_hex_and_restore():
    out = tags_to_html(
        "[25b642]Go [ffffff]on[-]!"
    )
    assert out == (
        '<span style="color:#25b642">'
        "Go "
        '<span style="color:#ffffff">'
        "on"
        "</span>"
        "!"
        "</span>"
    )


def test_html_eight_digit_hex_uses_six():
    assert tags_to_html("[ff000080]Hi[-]") == (
        '<span style="color:#ff0000">Hi</span>'
    )


def test_html_keeps_literal_brackets():
    assert tags_to_html("Hi [ IDA ]") == (
        "Hi [ IDA ]"
    )


def test_html_escapes_special_characters():
    assert tags_to_html("5 < 6 & 7") == (
        "5 &lt; 6 &amp; 7"
    )


def test_html_empty_and_plain():
    assert tags_to_html("") == ""
    assert tags_to_html("Hello") == "Hello"


def test_html_unclosed_colour_is_closed():
    assert tags_to_html("[ff0000]Hi") == (
        '<span style="color:#ff0000">Hi</span>'
    )

# endregion
