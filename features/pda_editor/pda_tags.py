## ==========================================
## ZERO-G ADMIN HELPER - PDA COLOR TAGS
## Turns Empyrion PDA text tags into HTML
## that a Qt label can show, and into
## plain text for the chapter filter box.
##
##   [c][ff0000]Hi[-][/c]  ->  red Hi
##   [b], [i], [u] and the matching closers
##   a bare [25b642] also sets a colour
##   a written backslash-n is a line break
##   [ IDA ] stays as written, not a tag
## ==========================================

# region Imports

import html
import re

# endregion


# region Tag Pattern

## A real tag is [c], [b], [i], [u], their
## closers, [-], or a 6 or 8 digit hex
## colour. Spaces inside the brackets,
## like [ IDA ], are not tags and are
## left alone.
##
## The r-strings sit next to each other,
## so Python joins them into one pattern.
TAG_PATTERN = re.compile(
    r"\[("
    r"/?[cbiuCBIU]"
    r"|-"
    r"|[0-9a-fA-F]{6}"
    r"|[0-9a-fA-F]{8}"
    r")\]"
)

# endregion


# region Helpers

def _escape_chunk(chunk):
    ## Escape <, > and & so player text
    ## cannot break the HTML. quote=False
    ## leaves ' and " as written. Then
    ## turn each written backslash-n
    ## into a line break.
    safe = html.escape(chunk, quote=False)
    return safe.replace("\\n", "<br>")

# endregion


# region Plain Text

def plain_text(text):
    """The same words with every tag
    removed, so the filter box can
    search titles."""

    ## A written backslash-n in the file
    ## is one line in the title, so a
    ## search still finds it.
    without_tags = TAG_PATTERN.sub("", text)
    return without_tags.replace("\\n", " ")

# endregion


# region HTML

def tags_to_html(text):
    """HTML Qt can show: colours, bold,
    italic, underline, and line breaks."""
    parts = []
    colors = []
    pos = 0
    for match in TAG_PATTERN.finditer(text):
        parts.append(
            _escape_chunk(text[pos:match.start()])
        )
        pos = match.end()
        tag = match.group(1)
        lower = tag.lower()
        if lower in ("c", "/c"):
            ## [c] and [/c] mark a colour
            ## block. The hex tag opens the
            ## colour, and [-] closes it.
            continue
        if lower == "-":
            if colors:
                colors.pop()
                parts.append("</span>")
            continue
        if len(lower) in (6, 8):
            ## A hex tag opens a colour.
            ## 8-digit tags include alpha;
            ## CSS uses the first six.
            colors.append(lower[:6])
            parts.append(
                '<span style="color:#'
                + lower[:6]
                + '">'
            )
            continue
        if lower.startswith("/"):
            parts.append("</" + lower[1] + ">")
            continue
        parts.append("<" + lower + ">")
    parts.append(_escape_chunk(text[pos:]))

    ## Close any colour still open at the
    ## end, so the HTML stays valid.
    while colors:
        colors.pop()
        parts.append("</span>")
    return "".join(parts)

# endregion
