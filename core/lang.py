"""The language OrionLayer shows — work order 200 C
(`dev:doc/briefs/200-german-inventory.md`).

THREE KINDS OF WORDS, ONE LANGUAGE (decision C-1):

  the game's, extracted   a derived file per language (`*_<lang>.json`,
                          written by the extractors from the player's own
                          install). A file the install has no German source
                          for is read in English — `source` — and named once
                          in the log: "no German source".
  the game's, on the wire the engine formats them in the language it is
                          told (open fix 70, `doc/ext_language.patch`): the
                          start passes the language and the German folder
                          (`tools/language_files.py`) only when every German
                          file is there; their German characters are
                          decoded only when the engine's settings say German
  OrionLayer's own        one table per language, `assets/shared/lang/
                          <lang>.json`: {the English words: the German}, read
                          through the resources (a mod replaces the file,
                          decision C-3); `tr` is applied where text reaches a
                          font (`core/style.StyleRenderer.render_text`) and
                          where a sentence is wrapped (`core/textfit`), so a
                          sentence is translated whole before it is cut

ENGLISH IS THE IDENTITY. With "en" `tr` returns its argument unchanged and
`source` the path it was given: nothing in an English session changes
(090zs holds it byte for byte).

THE GERMAN CHARACTERS of the original's LBX texts are its German font's
slots (`CHARSET`), decoded when a German file is loaded (`decode`, applied
in `core/derivedjson.load`, `core/helptext`, `core/kentext`).
"""
import contextlib
import logging
import os
import re

log = logging.getLogger("lang")

#: The languages the switch offers, in its order; the first is the default.
LANGUAGES = ("en", "de", "fr", "es", "it")
DEFAULT = "en"
#: The original's language number for each (mox2.cpp, `_settings.language`).
NUMBERS = {"en": 0, "de": 1, "fr": 2, "es": 3, "it": 4}
#: The languages the ENGINE can be told: those whose files an install or
#: another one can hold complete. French, Spanish and Italian need a local
#: language pack instead (`PACK_FILES`), else the engine stays English.
ENGINE_LANGUAGES = ("en", "de")
#: French, Spanish and Italian have no install here: the engine speaks them
#: only from a language pack, a local folder (`pack_dir`) holding every file
#: it opens for that language (translated from the English install's;
#: never shipped — the texts are the game's).
PACK_FILES = {code: tuple(f"{name}.LBX" for name in names.split()) for
              code, names in {
    "fr": "FONTSF ESTRFREN HFSTRNGS MAINFREN FRESKLLS FRETECD FRE_HELP "
          "HERODATF FRECRDTS DIPLOMSF EVENTMSF RSTRING2 JIMTEXT2",
    "es": "FONTSS ESTRSPAN HSSTRNGS MAINSPAN SPASKLLS SPATECD SPA_HELP "
          "HERODATS SPACRDTS DIPLOMSS EVENTMSS RSTRING3",
    "it": "FONTSI ESTRITAL HISTRNGS MAINITAL ITASKLLS ITATECD ITA_HELP "
          "HERODATI ITACRDTS DIPLOMSI EVENTMSI RSTRING4",
}.items()}


def pack_dir(language):
    """Where a language pack lies: beside the base pack, `lang/<code>`."""
    from core import basepack
    return os.path.join(os.path.dirname(basepack.base_dir()), "lang",
                        language)
#: The files a German MOO2 has and an English one lacks, every one the
#: engine opens by `_settings.language` (textbox.cpp:25, harold.cpp:51 and
#: :1531, estrings.cpp:18, design.cpp:1025, officer.cpp:3474,
#: mainmenu.cpp:604, the font `fontsg.lbx` — a missing one is the engine's
#: fatal exit "fontsg.lbx [entry 0] could not be found", seen 2 October
#: 2026) and the extractors read (`tools/language_files.py`).
GERMAN_FILES = ("GER_HELP.LBX", "HGSTRNGS.LBX", "ESTRGERM.LBX", "MAINGERM.LBX",
                "GERSKLLS.LBX", "GERTECD.LBX", "FONTSG.LBX", "HERODATG.LBX",
                "GERCRDTS.LBX")
#: Every file the German language owns — the ones above and two an English
#: install DOES have, as English copies under the German names (Data's:
#: DIPLOMSG.LBX and EVENTMSG.LBX byte for byte DIPLOMSE / EVENTMSE, the
#: audience's statements and the events, dip_scrn_main.cpp:579,
#: events.cpp:2366). With another install named, the engine reads these
#: from there FIRST (open fix 70, `ORION2RE_LANGUAGE_FILES`); every other
#: file stays the game folder's own.
GERMAN_OWNED = GERMAN_FILES + ("DIPLOMSG.LBX", "EVENTMSG.LBX")

#: The German font's slots for the characters ASCII lacks, read off the
#: words of TECHNAME and BILLTEXT ("Geb[ude", "K#nstliche", "Bewu|tsein",
#: "Galaktische {konomie", "TECHNOLOGIE$BERSICHT", "GEB]UDE"); `\x08` marks
#: where a word may be hyphenated and is not drawn.
#: French, Spanish and Italian the same way, from their TECHNAME, BILLTEXT,
#: KENTEXT and RACESTUF words ("d#part", "Biolog{a", "Universit&").
CHARSET = {code: str.maketrans({**slots, "\x08": ""}) for code, slots in {
    "de": {"[": "ä", "]": "Ä", "}": "ö", "{": "Ö", "#": "ü", "$": "Ü",
           "|": "ß"},
    "fr": {"#": "é", "&": "à", ">": "è", "{": "ô", "$": "â", "[": "ï",
           "=": "ê", "<": "ç", "}": "ù", "|": "û"},
    "es": {"}": "ó", "{": "í", "<": "á", "]": "é", "|": "ñ", "&": "Í",
           "`": "ú", "$": "¿", "#": "¡", ">": "Á", "[": "Ó"},
    "it": {"&": "à", "|": "ò", ">": "è", "}": "ù", "{": "ì", "#": "é"},
}.items()}

_FILE = re.compile(r"_([a-z]{2})\.json$")
#: {asked path: path read} for every file read in English instead.
FALLBACKS = {}

_state = {"language": DEFAULT, "table": {}, "upper": {}, "templates": [],
          "memo": {}, "verbatim": False, "engine": 0,
          #: True once a snapshot named the engine's language (0 included):
          #: `number()` cannot tell "English" from "no engine" otherwise
          "engine_seen": False}
#: Placeholders that stand for a number, matched as one: a template "{job}:
#: {count} of {pops}" took "Cost[0]: In this form of government" for a
#: count while its placeholders matched anything (the German walk).
NUMERIC = {"n", "i", "id", "count", "pops", "max_pop", "total", "landed",
           "carried", "turns", "growth", "food", "industry", "research",
           "bc", "morale", "shortage", "made", "hz", "k",
           # the Colonies scan box (work order 437)
           "cost", "inbound", "net_industry", "pop_change", "roundoff",
           "spent"}
#: Placeholders that stand for OrionLayer's own words ("Barren", "Farmers",
#: a screen's name): the one kind of group `_fill` translates. Every other
#: group is carried over as it was drawn (work order 209 A3): a value the
#: table does not declare a word may be a name the game stored — a star, a
#: ship, a leader — and stored text is never translated (decision 5 of
#: work order 208). The table says which by its placeholder's name; check
#: 090zz holds every placeholder of `de.json` to NUMERIC or WORDS.
WORDS = {"climate", "size", "gravity", "mineral", "job", "screen"}
_FIELD = re.compile(r"\{(\w+)\}|%[sd]")


def state_key():
    """Everything `tr` depends on, as a value to key a cache of rendered
    text on (work order 324): the language, the verbatim switch and the
    table that was configured. Two renders of one string under an equal
    key are the same picture."""
    return (_state["language"], _state["verbatim"], id(_state["table"]))


def current():
    return _state["language"]


def configure(language, res=None):
    """Make `language` the one `tr` translates into; its table is read
    through `res` (mod resolution). Unknown languages are English."""
    if language not in LANGUAGES:
        if language:
            log.warning("language %r is not offered — English", language)
        language = DEFAULT
    table = {}
    if language != DEFAULT and res is not None:
        table = res.load_json(f"assets/shared/lang/{language}.json", {}) or {}
        # a mod's table may replace the file (decision C-3), so its shape is
        # the mod author's: a list, or `words` as one, ended the start
        # (audit pass 2)
        words = table.get("words") if isinstance(table, dict) else None
        if not isinstance(words, dict):
            if table:
                log.warning("lang/%s.json has no \"words\" object — English",
                            language)
            words = {}
        table = {k: v for k, v in words.items()
                 if isinstance(k, str) and isinstance(v, str)}
    _state["language"], _state["table"] = language, table
    # a label the HUD draws in capitals ("COLONIES") is the table's word
    # ("Colonies") in capitals: German capitals, `str.upper` (ß -> SS)
    _state["upper"] = {k.upper(): v.upper() for k, v in table.items()
                       if k.upper() not in table}
    templates = []
    for k, v in table.items():
        try:
            t = _template(k, v)
        except re.error as err:
            log.warning("lang: %r is not a usable template (%s) — read "
                        "as a plain key", k, err)
            continue
        if t:
            templates.append(t)
    _state["templates"] = templates
    _state["memo"] = {}
    return language


def _template(english, german):
    """A key with placeholders ({name}, %s, %d) as (regex, german, names):
    the screens format first and draw after, so the drawn text is matched
    against the template and its values carried over."""
    fields = list(_FIELD.finditer(english))
    # a template needs something of its own besides spaces: "{size}
    # {climate}" would match every two-word string ("Trade Goods" ->
    # "Trade, Goods", seen in the German walk of work order 200 C), while
    # "{climate} {pops}/{max_pop}" is held by its slash
    if not fields or not _FIELD.sub("", english).strip():
        return None
    parts, names, at = [], [], 0
    for i, m in enumerate(fields):
        parts.append(re.escape(english[at:m.start()]))
        # `{0}` and `{2x}` are not group names: positional, like `%s`
        name = m.group(1) if m.group(1) and m.group(1).isidentifier() \
            else f"_{i}"
        if name in names:              # the same value twice: one group
            parts.append(f"(?P={name})")
        else:
            names.append(name)
            numeric = m.group() == "%d" or m.group(1) in NUMERIC
            parts.append(f"(?P<{name}>[-+]?[\\d.,]+)" if numeric
                         else f"(?P<{name}>.+?)")
        at = m.end()
    parts.append(re.escape(english[at:]))
    return re.compile("^" + "".join(parts) + "$", re.S), german, names


class Stored(str):
    """STORED TEXT, NEVER TRANSLATED (Data's decision 5 of work order 208):
    a name the game keeps in a save — a save's description, a ship's,
    a design's, a star's, a leader's, a race's — is shown as stored. It
    was translated whenever it happened to equal a key of the table
    ("Androids" in the Load dialog became "Androiden"), because every
    drawn string passes `tr` (`core/style.py` `render_text`). The wire's
    readers mark it (`stored`); `tr` leaves a marked string alone. A
    marked string stays marked only as itself: a text built around it
    is a new, unmarked string."""


def stored(text):
    """`text` marked as stored text (see `Stored`)."""
    return Stored(text) if isinstance(text, str) else text


def _fill(german, values):
    """The German template with the drawn text's values put back: a WORDS
    group translated, every other group (a number, a positional %s, a
    stored name) exactly as it was drawn."""
    seq = iter(values[n] for n in sorted(values) if n.startswith("_"))

    def put(m):
        name = m.group(1)
        if not name or not name.isidentifier():
            return next(seq, m.group())
        if name not in values:      # a placeholder the English key lacks
            return m.group()
        return tr(values[name]) if name in WORDS else values[name]
    return _FIELD.sub(put, german)


def tr(text):
    """OrionLayer's own words in the current language; anything the table
    does not hold (the game's words, names, numbers) unchanged."""
    if _state["language"] == DEFAULT or _state["verbatim"] or \
            not isinstance(text, str) or isinstance(text, Stored):
        return text
    hit = _state["table"].get(text)
    if hit is None and text.isupper():
        hit = _state["upper"].get(text)
    if hit is not None:
        return hit
    memo = _state["memo"]
    if text in memo:
        return memo[text]
    out = text
    for rx, german, _names in _state["templates"]:
        m = rx.match(text)
        if m:
            out = _fill(german, m.groupdict())
            break
    if len(memo) >= 20000:      # a long session: start over, never scan on
        memo.clear()
    memo[text] = out
    if out is text and _MISSES is not None:
        _MISSES.add(text)
    return out


#: A developer's record of every string `tr` left as it was (the language
#: walk's: `ORIONLAYER_LANG_TRACE=<file>` writes them at exit).
_MISSES = set() if os.environ.get("ORIONLAYER_LANG_TRACE") else None
if _MISSES is not None:
    import atexit
    import json as _json

    def _dump():
        with open(os.environ["ORIONLAYER_LANG_TRACE"], "w",
                  encoding="utf-8") as fh:
            _json.dump(sorted(_MISSES), fh, ensure_ascii=False, indent=0)
    atexit.register(_dump)


@contextlib.contextmanager
def verbatim():
    """The game's own text being drawn (a help entry, a message box, a
    popup's lines): `tr` leaves every piece of it alone, so a highlighted
    word inside a sentence ("~Farmers~ produce food") is not translated on
    its own (seen in the German walk).

    TRANSCRIPTION `engine_words_verbatim` (WO 408): every name, race word and
    message line the ENGINE supplies is drawn under this, wherever a screen
    draws one next to HD's own words (which keep `tr`), so a name that
    equals a de.json key is not translated alone."""
    old, _state["verbatim"] = _state["verbatim"], True
    try:
        yield
    finally:
        _state["verbatim"] = old


def source(path):
    """(the path to read, its language) for a derived file: a file in a
    language whose file is absent is read in English."""
    m = _FILE.search(path)
    if m is None:
        return path, None
    lang = m.group(1)
    # only a language the switch offers falls back: a file in any other
    # stays what it was, absent (decision 38's state, 061 #2)
    if lang == DEFAULT or lang not in LANGUAGES or os.path.exists(path):
        return path, lang
    english = path[:m.start()] + f"_{DEFAULT}.json"
    if path not in FALLBACKS:
        FALLBACKS[path] = english
        log.info("lang: no %s source for %s — the English file is read",
                 lang, os.path.basename(path))
    return english, DEFAULT


def set_engine_language(number):
    """The language the engine's own texts are in: `_settings.language`,
    byte 210 of every snapshot's settings (open fix 70 lets it be other than
    0). Read before any block of the snapshot is parsed (`game_state`)."""
    _state["engine"] = number
    _state["engine_seen"] = True


def engine_settings(raw):
    """`set_engine_language` from a snapshot's settings bytes; returns
    them."""
    from core.structs import settings      # imports this module
    try:
        language = settings.parse(raw).language
    except ValueError:                      # a block too short to hold it
        language = 0
    set_engine_language(language or 0)
    return raw


def engine_language_number():
    """`_settings.language` as the engine reports it (0 English, 1 German,
    2.. the other languages HD does not offer)."""
    return _state["engine"]


def engine_language():
    """The engine's language as a code ("en", "de"), None for one HD does
    not offer."""
    return next((k for k, v in NUMBERS.items() if v == _state["engine"]), None)


def number():
    """The original's `_settings.language` for the text HD prints itself
    where the original formats a number or a unit by it (work order 402).
    TRANSCRIPTION: once a snapshot has named the engine's language (0,
    English, included) that number is the answer, 2.. being the ones HD does
    not offer, whose rules the original still knows.
    DEVIATION `number_without_engine`: before any snapshot (a standalone
    session, no engine, so nothing on the wire) the session's language
    stands in, so a German session without the game still prints German
    numbers; the engine is started in the session's language (`engine_env`),
    so the two agree whenever both exist."""
    if _state["engine_seen"]:
        return _state["engine"]
    return NUMBERS.get(_state["language"], 0)


def thousands_separator():
    """TRANSCRIPTION `Get_Comma_String` (misc.cpp:594-598): ' ' for
    language 1 (German), ',' for every other."""
    return " " if number() == 1 else ","


def decimal_separator():
    """TRANSCRIPTION `Print_Main_Screen_Data` (mainscr_main.cpp:8): the
    stardate's decimal sign is ',' for languages 1 and 2, '.' otherwise."""
    return "," if number() in (1, 2) else "."


#: TRANSCRIPTION `Get_Research_Unit_String` (mainscr.cpp:1041-1062), by
#: `_settings.language`; anything not listed prints "RP".
RESEARCH_UNITS = {1: "FP", 2: "PR", 3: "PI", 4: "PR"}


def research_unit():
    return RESEARCH_UNITS.get(number(), "RP")


def group_thousands(value):
    """`Get_Comma_String` (misc.cpp:594-): the value in groups of three
    with the language's separator, '-' in front of a negative."""
    return f"{value:,}".replace(",", thousands_separator())


def wire_text(raw, encoding="latin-1"):
    """A string the engine sent: its bytes in latin-1 (or `encoding`), and
    in the German font's slots decoded when the engine speaks German
    (`CHARSET`) — an English engine's "[" stays a bracket."""
    text = raw.decode(encoding, errors="replace")
    table = CHARSET.get(engine_language())
    return text.translate(table) if table else text


def find_file(folder, name):
    """`name` in `folder`, in whatever case the install wrote it; None."""
    if not folder or not os.path.isdir(folder):
        return None
    wanted = name.lower()
    return next((os.path.join(folder, f) for f in sorted(os.listdir(folder))
                 if f.lower() == wanted), None)


def missing_files(language, *folders):
    """The language's files that none of `folders` holds."""
    names = GERMAN_FILES if language == "de" else ()
    return [n for n in names
            if not any(find_file(f, n) for f in folders if f)]


def engine_env(settings, game_dir=None):
    """`(env, missing)`: the variables an engine with open fix 70 reads at
    start — the player's language (`ORION2RE_LANGUAGE`, the original's
    number) and the other install holding its files (`ORION2RE_LANGUAGE_DIR`,
    recorded by `tools/language_files.py`, with the files the language owns,
    `ORION2RE_LANGUAGE_FILES`, read from there first) — and the files that
    keep it
    English. ONLY WITH EVERY FILE: an engine told German without them stops
    at its first one (the font). English sets nothing: an engine starts as
    before the fix."""
    language = (settings or {}).get("language") or DEFAULT
    if language in PACK_FILES:
        return _pack_env(language)
    if language == DEFAULT or language not in ENGINE_LANGUAGES:
        return {}, []
    folder = (settings or {}).get("language_dir")
    # the engine also looks in the game's data folder (vfs_path.cpp
    # VFS_DATA_PATH), where Steam's Linux copy keeps every file; a named
    # other install it reads flat (work order 455)
    inside = find_file(game_dir, "data")
    gone = missing_files(language, game_dir, inside, folder)
    if gone:
        return {}, gone
    env = {"ORION2RE_LANGUAGE": str(NUMBERS[language])}
    if folder:
        env["ORION2RE_LANGUAGE_DIR"] = folder
        env["ORION2RE_LANGUAGE_FILES"] = ",".join(GERMAN_OWNED)
    return env, []


def _pack_env(language):
    """`engine_env` for a pack's language: all of its files or English."""
    folder, names = pack_dir(language), PACK_FILES[language]
    gone = [n for n in names if not find_file(folder, n)]
    if gone:
        return {}, gone
    return {"ORION2RE_LANGUAGE": str(NUMBERS[language]),
            "ORION2RE_LANGUAGE_DIR": folder,
            "ORION2RE_LANGUAGE_FILES": ",".join(names)}, []


def decode(value, language):
    """A file's strings in the language's characters in Unicode
    (`CHARSET`); dict KEYS and non-strings untouched; a file already in
    Unicode ("_unicode", a translation not read from the game) unchanged."""
    table = CHARSET.get(language)
    if table is None or isinstance(value, dict) and value.get("_unicode"):
        return value
    if isinstance(value, str):
        return value.translate(table)
    if isinstance(value, list):
        return [decode(v, language) for v in value]
    if isinstance(value, dict):
        return {k: (v if k.startswith("_") else decode(v, language))
                for k, v in value.items()}
    return value
