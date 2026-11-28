"""Custom Race description panel.

Shows the trait the player last clicked: its name as a heading
plus a wrapped body text. Uses the same markup convention as the
Select Race descriptions:

    *text*   highlight (accent)
    ~text~   keyword (accent)

Trait texts live in traits.json (mod-overridable), so this file
contains no game content — only layout.
"""
import re
import pygame
from core.hud import system
from screens.custom_race.renderer import _c

# HD EXTENSION ui_system: the roles. The trait's name is the panel_title, the
# text the `description` role in text_primary, the hint the `caption` role in
# text_tertiary, a highlighted word or keyword the one accent colour (gold,
# as Select Race), no longer green and blue.
COL_HEADING  = _c("desc_heading",  system.colour("text_primary"))
COL_BODY     = _c("desc_body",     system.colour("text_primary"))
COL_HINT     = _c("desc_hint",     system.colour("text_tertiary"))
COL_HIGHLIGHT = _c("highlight",    system.colour("gold"))
COL_KEYWORD  = _c("keyword",       system.colour("gold"))

HEAD_FONT = system.font_px("panel_title")
BODY_FONT = system.font_px("description")
HINT_FONT = system.font_px("caption")
LINE_GAP = 10
PANEL_INSET = 22
HEAD_GAP = 28
#: Space between the panel's own header and the trait's name.
TOP_GAP = 22
BULLET_INDENT = 18

_TOKEN = re.compile(r"(\*[^*]+\*|~[^~]+~)")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z*~])")

#: A paragraph is closed once it is this long (characters, markup counted).
PARA_MIN = 110


def _blocks(text):
    """The description as paragraphs, "" standing for a gap.

    INVENTION `description_paragraphs`: the game's trait texts are one
    unbroken paragraph each, which reads as a wall of words at the larger
    sizes. A text with no line break of its own is cut at sentence ends
    into paragraphs of at least PARA_MIN characters; a text the mod
    already broke up (a newline) is left as it is.
    """
    chunks = text.split("\n")
    if len(chunks) > 1:
        return chunks
    out = []
    for chunk in chunks:
        stripped = chunk.strip()
        if not stripped or stripped.startswith("- "):
            out.append(chunk)
            continue
        group = ""
        parts = []
        for sentence in _SENTENCE_END.split(stripped):
            group = f"{group} {sentence}".strip()
            if len(group) >= PARA_MIN:
                parts.append(group)
                group = ""
        if group:
            if parts and len(group) < PARA_MIN // 2:
                parts[-1] = f"{parts[-1]} {group}"
            else:
                parts.append(group)
        for n, part in enumerate(parts):
            if n:
                out.append("")
            out.append(part)
    return out


def _words(text):
    """Split text into words, each a list of (fragment, color).

    A word can span several markup runs so that punctuation
    directly after a marked-up run stays attached: "*grow*."
    renders as one word, green "grow" plus a normal ".".
    """
    words = []
    current = []
    for part in _TOKEN.split(text):
        if not part:
            continue
        if part.startswith("*") and part.endswith("*"):
            color, body = COL_HIGHLIGHT, part[1:-1]
        elif part.startswith("~") and part.endswith("~"):
            color, body = COL_KEYWORD, part[1:-1]
        else:
            color, body = COL_BODY, part
        # Split on spaces but keep word continuity across runs
        chunks = body.split(" ")
        for i, chunk in enumerate(chunks):
            if i > 0:                 # a space ended the previous word
                if current:
                    words.append(current)
                    current = []
            if chunk:
                current.append((chunk, color))
    if current:
        words.append(current)
    return words


def render_description_panel(surface, L, style, entry, rect,
                             fs=1.0, scroll=0):
    """Draw heading + wrapped body for the selected trait.

    entry: dict with "name" and "description" (or None).
    """
    rx, ry, rw, rh = rect
    ix = rx + PANEL_INSET
    iw = rw - 2 * PANEL_INSET
    body_font = style.get_font(L.font_size(int(BODY_FONT * fs)))

    if not entry:
        hx, hy = L.pos(ix, ry + TOP_GAP)
        hint = style.get_font(L.font_size(int(HINT_FONT * fs))).render(
            "Select a trait to see its details.", True, COL_HINT)
        surface.blit(hint, (hx, hy))
        return

    clip_x, clip_y = L.pos(rx, ry)
    clip_w, clip_h = L.size(rw, rh)
    prev_clip = surface.get_clip()
    surface.set_clip(pygame.Rect(clip_x, clip_y, clip_w, clip_h))

    y = ry + TOP_GAP - scroll
    head_font = style.get_font(L.font_size(int(HEAD_FONT * fs)))
    hx, hy = L.pos(ix, y)
    head = head_font.render(entry.get("name", "").upper(), True,
                            COL_HEADING)
    surface.blit(head, (hx, hy))
    y += HEAD_FONT * fs + HEAD_GAP

    max_w = int(iw * L.scale)
    space_w = body_font.size(" ")[0]
    line_h = (BODY_FONT + LINE_GAP) * fs

    for para in _blocks(entry.get("description", "")):
        if not para.strip():
            y += line_h * 0.6
            continue
        bullet = para.lstrip().startswith("- ")
        indent = BULLET_INDENT if bullet else 0
        if bullet:
            para = para.lstrip()[2:]
            bx, by = L.pos(ix + 4, y)
            surface.blit(body_font.render("\u2022", True, COL_BODY),
                         (bx, by))
        px, py = L.pos(ix + indent, y)
        cursor = 0
        for word in _words(para):
            surfs = [body_font.render(frag, True, col)
                     for frag, col in word]
            word_w = sum(s.get_width() for s in surfs)
            if cursor and cursor + word_w > max_w - indent * L.scale:
                y += line_h
                px, py = L.pos(ix + indent, y)
                cursor = 0
            for s in surfs:
                surface.blit(s, (px + cursor, py))
                cursor += s.get_width()
            cursor += space_w
        y += line_h

    surface.set_clip(prev_clip)


def description_height(entry, L, style, rect, fs=1.0):
    """Total content height in reference units (for scrolling)."""
    if not entry:
        return 0
    rx, ry, rw, rh = rect
    iw = rw - 2 * PANEL_INSET
    body_font = style.get_font(L.font_size(int(BODY_FONT * fs)))
    max_w = int(iw * L.scale)
    space_w = body_font.size(" ")[0]
    line_h = (BODY_FONT + LINE_GAP) * fs
    h = TOP_GAP + HEAD_FONT * fs + HEAD_GAP
    for para in _blocks(entry.get("description", "")):
        if not para.strip():
            h += line_h * 0.6
            continue
        indent = BULLET_INDENT if para.lstrip().startswith("- ") else 0
        if indent:
            para = para.lstrip()[2:]
        cursor = 0
        lines = 1
        for word in _words(para):
            w = sum(body_font.size(frag)[0] for frag, _ in word)
            if cursor and cursor + w > max_w - indent * L.scale:
                lines += 1
                cursor = 0
            cursor += w + space_w
        h += lines * line_h
    return h
