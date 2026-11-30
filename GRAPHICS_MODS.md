# Graphics mods

A graphics mod is a folder that changes how OrionLayer looks: pictures,
colours, and (optionally) a grey-and-colour treatment of the pictures. You
need no programming. This guide is for people who make such a folder; the
other guide, `MODDING.md`, covers your own mod folder, texts and the
mods that change data and layouts. The two use the same file names.

The complete list of names a mod can fill, which screens draw them and
which are shared between screens is generated from the code: run
`python tools/graphics_mod_assets.py` (it writes `doc/graphics_mod_assets.md`).
Sizes of each picture are in the `NAMES.txt` that
`python tools/mod_template.py` writes into your mod folder
(`<user dir>/mod/NAMES.txt`; it reads the game files you have extracted).

## The smallest complete mod

`graphics_mods/example_minimal/` has two files. The picture is not stored in
the repository (no picture is), so **first run
`python tools/example_mod_png.py`**, which draws it; a fresh clone has only
`mod.json` until then, and the mod would change nothing:

```
example_minimal/
├── mod.json                 name, version, author, description, api
└── hud/icon_leaders.png     replaces the Leaders icon of the HUD
```

The picture is circles and a polygon; no game artwork. To make your own:
copy the folder **into your user directory's `graphics_mods` folder** (see
"Where a mod lives"; not into the program's folder), rename the copy (the
folder name is the mod's id), edit `mod.json`, replace the picture, start
OrionLayer, choose the mod (see "Switching a mod on and off").
`icon_leaders` is the id of that HUD piece; every other piece is named the
same way (`hud/<piece>.png`, the pieces are in the generated list).

## Where a mod lives

| Place | Folder | For |
|---|---|---|
| The program | `<tree>/graphics_mods/<id>/` | mods shipped with OrionLayer (`monochrome`, `testmod_one_image`, `example_minimal`) |
| The player | `<user dir>/graphics_mods/<id>/` | mods you install |

`<id>` is the folder's name; a name that starts with `.`, `_` or `@`, or
is `cache`, is not a mod. The user directory is
`~/.config/orionlayer` (or `$XDG_CONFIG_HOME/orionlayer`) on Linux,
`%APPDATA%\OrionLayer` on Windows, `~/Library/Application Support/OrionLayer`
on macOS; `ORIONLAYER_USER_DIR` replaces it. When both places hold the same
id, the player's folder wins. A mod's generated pictures are kept in
`<user dir>/graphics_mods_cache/<id>/` and `<user dir>/cache/derived/`,
never inside the mod's folder. Your own mod folder (`<user dir>/mod`,
`MODDING.md`) is a different thing: it is used only while no library mod is
chosen.

## mod.json

A folder without a readable `mod.json` is listed but cannot be chosen, and
the settings window says why. All fields are optional except that the file
must be a JSON object and `api` must be the number 1 (1.0 too) when present. Text fields are cut
at 400 characters. Keys the program does not read are ignored, so do not
expect any other key to do anything.

<!-- mod-json-keys -->
| Key | Value | Read by | Meaning |
|---|---|---|---|
| `name` | text | `core/graphicsmods.py` | the name shown in the settings window; the folder name if absent |
| `version` | text | `core/graphicsmods.py` | shown in the details |
| `author` | text | `core/graphicsmods.py` | shown in the details |
| `description` | text | `core/graphicsmods.py` | shown in the details |
| `api` | number 1 | `core/graphicsmods.py` | the mod format; any other value makes the folder unusable |
| `derive` | object | `core/artfilter.py` | derived pictures, see below |
| `greyscale` (in `derive`) | list of text | `core/artfilter.py` | tree-path patterns whose pictures are shown in grey |
| `keep_colour` (in `derive`) | object | `core/artfilter.py` | colours that stay in a grey picture, see below |
| `selective_colour` | object | `core/colourstate.py` | switches selective colour on, see below |
| `enabled` (in `selective_colour`) | `true` | `core/colourstate.py` | only the value `true` switches it on |
| `duration_ms` (in `selective_colour`) | number | `core/colourstate.py` | length of a change, 0 to 2000, default 250 |
| `hover_glow` (in `selective_colour`) | `false` | `core/colourstate.py` | `false` removes the weak hover value |
| `frames` | object | `core/usermod.py` | `{"<screen>": "<layout hash>"}`, see Frames in `MODDING.md` |
<!-- /mod-json-keys -->

## Pictures

**Where they lie.** Inside the mod folder, under the names of the generated
list: `background.png` (every screen), `backgrounds/<screen>.png` (one
screen, wins over `background.png`), `hud/<piece>.png`, `frames/<screen>.png`,
the subject folders (`buildings/`, `ships/`, `planets/`, `landscapes/`,
`stars/`, `leaders/`, `races/`, `research/`, `popups/`, `fleets/`) and a
screen's own folder (`new_game/...`, `galaxy_map/...`). `shared/<path>` is the
program's `assets/shared/<path>`. `files/<tree path>` is the old way and still
works. A name that is not in the list costs one log line and is ignored.

**One picture or the whole set.** Every name is optional. A picture you do
not supply is the default one, so a mod can change one icon (the example) or
every picture. Nothing is copied into the program.

**Formats.** PNG, JPG/JPEG and BMP are read (`.png` is the safe choice). A
picture may not have more than 64 million pixels (8000 x 8000); a bigger or
unreadable one is refused with one log line and the default is used. Keep
JPG for backgrounds; use PNG for anything that needs transparency.

**Transparency.** PNG alpha is kept. The HUD pieces, buildings, frames,
figures and planet pictures need it; save them as RGBA PNG.

**Size.** A picture of another size than the default's is scaled once to
the default's width and height (smooth scaling, a copy in the cache) and
the log says so. The aspect ratio is not kept, so work in the default's
proportions. The exceptions:

- `background.png` and `backgrounds/<screen>.png` are fitted to the window
  by their own rule: any size is fine, 3840 x 2160 is recommended;
- `planets/maps/` (turning planet maps, 2:1) are never rescaled;
- the pictures a loader reads through the mod's tree-shaped copy
  (population figures, colony surfaces, planet discs, the colony's output
  icons) are checked by that loader, which refuses a wrong size and keeps
  the default: use the size `NAMES.txt` gives;
- many pictures are named in the list as "any size" (the ships on the map,
  the popups, the buildings): they are fitted by their loader and not
  stretched.

**9-slice.** A 9-slice picture is one small picture cut into nine parts
(four fixed corners, four edges that stretch, a middle that stretches), so a
frame can be any size without its corners blurring. No picture of a
graphics mod is cut that way today. The
program once composited a skin frame from nine tiles
(`assets/shared/skins/default/frame/`); the tiles and the compositing were
removed, and only `9slice.json` (source size and content inset, read by
`core/frame.py`) is left, loaded as part of a whole skin directory through
`mods/` and not through a graphics mod. Frames, HUD pieces and panels are
either whole pictures (`frames/<screen>.png`, 3840 x 2160, drawn over the
screen) or drawn by the program from colours (see below). A mod cannot
supply a 9-slice picture.

## Switching a mod on and off

Game Settings has the button **ORIONLAYER SETTINGS**; in its window, tab
**SYSTEM**, the row **Graphics mod** lists "OrionLayer default", "Own mod
folder" and every usable mod by its `name`; the details row shows name,
version, author, description and, for the mod that was active at the start, how many files are in use. When you pick a mod, the program starts `tools/derive_prewarm.py` in
another process that makes the mod's grey pictures (Monochrome: about
seven seconds), then loads the mod **at once, without a restart**: the
window stays, the program drops its modules and starts again from fresh ones in the same process
(`core/softreload.py`), comes back to the same screen and window size, and the
game keeps running. What is lost is what a start does not read from the
settings files (an unsaved F3 layout). Only one mod is active. "OrionLayer
default" is the program as shipped. The choice is stored as `user_mod_name`
in `user_settings.json` (empty means the default). A stored id that is
unknown or whose `mod.json` is broken gives the default and one log line.

## Colours and values

Four JSON files in the mod folder carry values. Each holds only what you
change; the rest stays as the program has it. A key the default does not
have, or whose value is of another kind (a number where a list stands, a
list of another length), is named in the log once and skipped; the rest of
the file is still used. A file that is not a JSON object is skipped whole.

- `style.json`: HUD style values (`originals/style.json`, written by
  `tools/mod_template.py`, lists all of them).
- `colour.json`: the default frame colour: `hue` (0 to 360), `saturation`
  (0 to 1), `brightness` (0.1 to 1.6). An absent or out-of-range key keeps
  the measured value. `saturation` 0 gives a grey frame.
- `colors.json`: the skin's palette, **partial**: sections and keys are
  merged one by one over `assets/shared/skins/default/colors.json`, so a mod
  names only the colours it changes, for example
  `{"select_race": {"gold": [232, 232, 236]}}`. A colour is a list of
  numbers of the same length as the default's. The sections and keys are in
  the generated list. Nothing keeps a key from being changed, including the
  ones with a meaning in the game (the owners' colours of the galaxy map, the
  warning colours): changing those makes the game harder to read, so do it
  on purpose.
- `planets.json`: the turning planets' values (speed, shade, glow).

Colours are read once at the start, like pictures. Many colours are fixed in
the code and no file reaches them (see the end).

## Pictures in grey (`derive.greyscale`)

`"derive": {"greyscale": [...]}` lists patterns of **tree paths** (the
program's own paths, `assets/shared/backgrounds/*.png`), not mod names. `*`
stays inside one folder, `**` crosses folders. For a picture one of them
names, OrionLayer shows a grey version of the picture that would have been
shown (yours if the mod has one, else the default): the weighted brightness
(0.2126 R + 0.7152 G + 0.0722 B), alpha unchanged, nothing darkened. The
grey file is made once in `<user dir>/cache/derived/`; the original and
your picture are never written. If a picture cannot be read or the cache
cannot be written, the original is shown and one line is logged. It works
for the pictures that go through the resolver, the tree-shaped roots and
the directory loaders (banner, skin); not for those named under "not
possible". `monochrome` shows a full example.

## Colours that stay in a grey picture (`derive.keep_colour`)

`"derive": {"keep_colour": {"<tree path glob>": [band, ...]}}` makes a
grey picture keep chosen colours, for a picture that is mostly neutral and
has a few lights that carry meaning (Monochrome's main menu: blue engine
flames, warm station windows). The picture must also be named in
`greyscale`. A band is one of:

- `{"hue": [from, to], "sat": 0.5, "val": 0.3, "strength": 1}`: pixels with a
  hue between the two angles (0 to 360) and at least that saturation and
  brightness keep their own colour; the edges are soft. Purple and blue are
  close in hue, so give the band a narrow range and a high `sat`.
- `{"tint": [r, g, b], "region": [x0, y0, x1, y1], "bright": 0.8,
  "strength": 0.8}`: the bright pixels inside a rectangle (shares of the
  picture, 0 to 1) are mixed toward a warm or cold tint. For lights that
  are white in the file.
- `{"gamma": 0.72}`: lifts the grey's shadows (below 1 is brighter); a
  grey that would be too dark for its picture.

A malformed band costs one log line and is skipped. The result is cached
like every grey picture; the original is never written.

## Your own mod folder stays

A graphics mod is laid over the player's own mod folder (`mod/`), when that
folder is switched on: the pictures the player installed (leader portraits,
ships, landscapes, planets) are still used, and a name the graphics mod also
fills is the graphics mod's. Nothing is written to either folder; the
combination is made from links at each start in `graphics_mods_cache/<id>/`.
Derived grey pictures (`derive.greyscale`) are made from whichever file wins,
so the player's pictures turn grey too.

## Selective colour

With `"selective_colour": {"enabled": true}` a screen shows its pictures
grey and gives the ones you chose their colour back, with a smooth change of
`duration_ms` milliseconds; the old choice goes grey as the new one gains
colour. A mod switches it **on** with `enabled: true` and **off** by
leaving the block out or `enabled: false`; the default design has it off and
pays nothing. Hovering never gives colour, only a weak hover value (a glow
or frame), which `"hover_glow": false` removes. It acts only where a screen
asks for it. Today that is: the race pictures, home world and icons of
Select Race (the chosen race and its information turn to colour together);
the Info screen's Tech Review and Reference pictures and the Race Report;
the hull list and ship picture of the Ship Designer; the research boxes of
the Change Research panel (the current field is in colour); the Leaders
screen (a leader's slot, portrait and skill icons are one group); the
council's wall screens (the member who votes); the landscape of the colony
in the Colonies list; the building drawings in the Build list; the research
boxes of Select Research and the ship pictures of Refit (the box under the
pointer is the chosen one there). The planets of the galaxy map's system window and
the Planets list's climate pictures,
ships on the map and in the build list (they carry a
player's colour) and everything else stay as they are. In the Ship Designer
the hulls are drawn in the player's colour and still start grey: the designer
shows the player's own design, not a marker of who owns what. It does not by itself grey anything; combine it with
`derive.greyscale` or grey pictures of your own. Colours with a meaning in the
game (star classes, borders, player and race colours, warnings) are never
passed to it.

## When something is missing or broken

OrionLayer does not stop. A missing picture is the default picture. A
picture that cannot be read, a name nobody uses, a JSON file that is no
object, a wrong key: each costs one line in the log (`mod: ...`) and the
default is used. A mod folder whose `mod.json` is missing or unreadable is
listed with the reason and cannot be chosen. The log is in
`<user dir>/logs/`; look at it after the start (a picture scaled to the
default's size is noted there at the information level, the rest as
warnings).

## Artwork Monochrome still needs

The Monochrome design is complete as far as it can be made from OrionLayer's
own pictures. One look of the reference is not: **the race characters
standing alone on a dark star field** on the Select Race screen. The
shipped portraits (`select_race/portraits/<race>.png`) are scenes with a
city or landscape behind the character, and a character cannot be cut out of
such a scene cleanly by a program. A rough cut would show jagged edges, so
none is shipped. Whoever paints or cuts them can add them as a mod without
touching any code:

| What | Name in the mod folder | Size | Notes |
|---|---|---|---|
| 13 characters, one per race (alkari, bulrathi, darlok, elerian, gnolam, human, klackon, meklar, mrrshan, psilon, sakkra, silicoid, trilarian) | `select_race/portraits/<race>.png` | 675 x 590 px (the shipped size) | the character alone, same size and position in every picture, a small dark star field behind it (or transparency: the box draws its own dark fill); full colour, because the mod turns it grey itself until the race is chosen |
| the Custom Race figure | `select_race/portraits/custom.png` | 1448 x 1086 px | the grid drawing already used there; optional |

A picture of another size is scaled to the shipped size, so keep the
proportions. Because the picture stays in colour in the file, the grey of an
unchosen race and the colour of the chosen one come from the same file.

## Not possible

Honestly, a graphics mod cannot change:

- the pictures read only from your own mod folder's `files/...` (the
  ambassador's films, the audience's decoration and menu icons, the Info
  screen's icons, the science room, the restored films): a library mod does not
  reach them;
- the banner pictures and the skin directory (whole directories, through
  `mods/` only);
- everything drawn by code: panels and glass, buttons, borders, the stars,
  fleet markers, battle effects, diagrams, text and fonts; only colours and
  the frame colour reach them, through the JSON files;
- colours written into the code (several golds and oranges of the Races,
  Info, Leaders, audience and combat screens; the owners' defaults);
- the pictures decoded from the game's own files (`.bin`): each picture can
  be replaced only by painting a PNG for every entry and frame;
- the original game window (F12);
- the colours and pictures of a *running* module: a switch is a reload in
  place, not a patch of the old modules (see "Switching a mod").
