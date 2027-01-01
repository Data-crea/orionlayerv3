# OrionLayer

A high-resolution interface for **Master of Orion 2**, up to 4K. The rules,
the AI and your saves stay the game's: OrionLayer only replaces what you see
and click.

**[Download for Windows or Linux](https://github.com/Data-crea/orionlayerv3/releases/tag/installer-20261230-e2790b9)** (preview).
You need your own copy of Master of Orion 2 (Steam or GOG).

![The galaxy map in OrionLayer](https://github.com/Data-crea/orionlayerv3/releases/download/readme-images/screenshot-galaxy-map.jpg)

It runs on [orion2re](https://github.com/orion2re/orion2re), the C++
reimplementation of the original engine by Joes and the orion2re team.
orion2re runs the game; OrionLayer draws it and passes your clicks and
keys back. A screen that has no HD version yet keeps its last picture
with the notice "F12 to answer", and F12 shows the original's own screen,
so the game stays playable.

| | |
|---|---|
| ![The main menu](https://github.com/Data-crea/orionlayerv3/releases/download/readme-images/screenshot-main-menu.jpg) | ![Choosing a race](https://github.com/Data-crea/orionlayerv3/releases/download/readme-images/screenshot-select-race.jpg) |
| Main menu | Choose your race |
| ![Setting up a new game](https://github.com/Data-crea/orionlayerv3/releases/download/readme-images/screenshot-new-game.jpg) | ![A colony](https://github.com/Data-crea/orionlayerv3/releases/download/readme-images/screenshot-colony.jpg) |
| New game | A colony |
| ![The list of your colonies](https://github.com/Data-crea/orionlayerv3/releases/download/readme-images/screenshot-colony-summary.jpg) | ![The planet summary](https://github.com/Data-crea/orionlayerv3/releases/download/readme-images/screenshot-planets.jpg) |
| Colonies | Planet summary |

## Status

> **Not ready to use yet.** OrionLayer is under heavy development. It is
> not ready to play or to rely on yet, and only some of its screens have
> been accepted so far.
>
> Linux is the tested system. On Windows it has only run in a virtual
> machine: treat it as experimental.

The download above is a preview for trying it out. You can start a game and
play through the HD screens, but expect missing pieces, screens that still
fall back to the original, and bugs. Please report them as an issue.

What changed lately and which problems are known: [CHANGELOG.md](CHANGELOG.md).

## Which systems this works on

| System | State |
|---|---|
| **Ubuntu 24.04 LTS** | The reference. The download was installed and played in a fresh virtual machine; building from source was tested from an empty machine with the package line below. |
| Debian | Not tried. Debian 13 uses the same package names as Ubuntu (Debian 12's Python is too old to build from source). |
| **Arch Linux / CachyOS** | Runs (tested on CachyOS with its build tools and SDL libraries already installed), but **not tested from an empty machine**. The package line below is Debian's; install the equivalents with `pacman` (build tools, cmake, ninja, git, python, xdotool and SDL3's build dependencies). |
| Fedora, openSUSE, other Linux | **Not tested.** It should work with the equivalent packages, but nobody has tried. |
| Windows | **Experimental.** Tried in a Windows 11 virtual machine, not on a real PC. See [On Windows](#on-windows). |
| macOS (Apple silicon) | Experimental source build. The HD main menu ran in a macOS 15.5 arm64 virtual machine. See [On macOS](#on-macos-apple-silicon). |

You also need a desktop session (X11 or Wayland on Linux), a sound device (the engine
stops at start without one) and your own copy of Master of Orion 2.

## What you need

- **Master of Orion 2**, your own copy (GOG or Steam). OrionLayer is a
  modification, not a game: it includes none of the game's files and reads
  the texts and pictures it needs from your installation.
- **About 4 GB** of free space and an internet connection for the setup.

That is all for the download. The points below are only for building from
source:

- **Python 3.12 or newer**, with git. Python 3.12 and 3.13 install ready-made
  packages. With **Python 3.14 or newer** pip has no ready-made pygame and
  compiles it, which needs the SDL2 development files (on Debian or Ubuntu
  `libsdl2-dev`); on such a system use an older Python if you have one.
- **The engine**: the orion2re fork
  [Data-crea/orion2re](https://github.com/Data-crea/orion2re), branch
  `orionlayer`, based on orion2re v2.0.3. That branch carries every engine
  change OrionLayer needs, and setup checks that they are all there; how
  the two talk is described in the fork's
  [docs/extension-api.md](https://github.com/Data-crea/orion2re/blob/orionlayer/docs/extension-api.md).
  You build it yourself in step 1 below, which needs CMake, Ninja and a C++
  compiler — and, on Linux, the development packages of SDL3, the library
  the engine draws and plays sound with.
- **xdotool** (optional, Linux): the start skips the game's intro with one key through it; without it the engine
  is told to leave the intro out (`-skip-intro`).

On Debian or Ubuntu everything but the game comes with this one line (the
build tools, git, Python's venv, xdotool, and what SDL3 needs to build):

```sh
sudo apt install build-essential cmake ninja-build pkg-config git \
    python3-venv xdotool libasound2-dev libpulse-dev libaudio-dev \
    libfribidi-dev libjack-dev libsndio-dev libx11-dev libxext-dev \
    libxrandr-dev libxcursor-dev libxfixes-dev libxi-dev libxss-dev \
    libxtst-dev libxkbcommon-dev libdrm-dev libgbm-dev libgl1-mesa-dev \
    libgles2-mesa-dev libegl1-mesa-dev libdbus-1-dev libibus-1.0-dev \
    libudev-dev libthai-dev libusb-1.0-0-dev libpipewire-0.3-dev \
    libwayland-dev libdecor-0-dev liburing-dev
```

## Getting started

### Download and install

The installers bring the engine, Python and every library; you do not build
anything. Get them from the
[preview release](https://github.com/Data-crea/orionlayerv3/releases/tag/installer-20261230-e2790b9).

**Windows 10 or 11** (experimental: tried in a Windows 11 virtual machine
only):

1. Install Master of Orion 2 from Steam or GOG.
2. Download [OrionLayer-Setup-20261230-e2790b9.exe](https://github.com/Data-crea/orionlayerv3/releases/download/installer-20261230-e2790b9/OrionLayer-Setup-20261230-e2790b9.exe)
   and run it. The file is not signed, so Windows may warn you: "More info",
   then "Run anyway".
3. In the setup window check the game folder and press **Install**. It
   downloads the pictures (about 1.9 GB) and reads texts and pictures from
   your game; this takes some minutes.
4. Close the window, start **OrionLayer** from the desktop and press
   **PLAY** in the launcher.

**Linux** (Ubuntu 24.04 or newer; other systems need glibc 2.39 or newer and
have not been tried):

1. Install Master of Orion 2 (Steam works).
2. Download [OrionLayer-20261230-e2790b9-x86_64.AppImage](https://github.com/Data-crea/orionlayerv3/releases/download/installer-20261230-e2790b9/OrionLayer-20261230-e2790b9-x86_64.AppImage),
   make it executable (file properties, or `chmod +x`) and start it.
3. Press **Install** in the setup window, wait for "Ready", close it.
4. Press **PLAY** in the launcher.

If your Master of Orion 2 is a German copy, choose **Deutsch** as the
language in the launcher. When there is a newer version, the launcher says
so, and **Update now** loads what changed, the engine included; only when it
asks for a new installer do you download one. "Set up / uninstall" in the
launcher removes what the installer put into your game folder.

### Building from source

These are the steps on Linux, from an empty folder to the HD main menu.
Below, the game is in `~/Master of Orion 2`; use your own folder. Do
steps 1 and 2 in the same folder: setup looks for the engine's source
beside OrionLayer's (`orion2re` next to `orionlayerv3`) and checks there
that it carries every change OrionLayer needs. For other systems, see
[On macOS](#on-macos-apple-silicon) or [On Windows](#on-windows).

**Clone `main`.** The base pack that setup downloads is published before
every push to `main`, so a fresh install from it works from empty.

**The short way.** Clone OrionLayer and let one script do steps 1 to 3
(it clones the engine beside it, builds it into your game folder, makes
the Python environment and runs setup):

```sh
git clone https://github.com/Data-crea/orionlayerv3.git
cd orionlayerv3
tools/install.sh "$HOME/Master of Orion 2"
```

Then play (step 4).

**Updating** such a copy: **Update now** in the launcher does it, when the
two clones lie beside each other as the script makes them and neither has
changes of its own. It then builds the engine too, which takes a few minutes.
By hand, update both clones and run the script again (it does not update the
engine's clone by itself):

```sh
cd orionlayerv3
git pull
git -C ../orion2re pull --recurse-submodules
tools/install.sh "$HOME/Master of Orion 2"
```

The same as the short way, step by step:

**1. Build the engine.** This puts the engine and its own data into your
game folder:

```sh
git clone --recurse-submodules --branch orionlayer https://github.com/Data-crea/orion2re.git
cd orion2re
cmake --preset linux-release -DORION2RE_EXT=ON -DORION2RE_GAME_DIR="$HOME/Master of Orion 2"
cmake --build --preset linux-release
cd ..
```

If `cmake` stops with "requires the Dear ImGui submodule" or "requires
generated configuration bindings", the submodules were not fetched (a clone
without `--recurse-submodules`): run `git submodule update --init --recursive`,
delete the `out/` folder (its cache remembers the missing submodules) and
configure again.

**2. Get OrionLayer and what it needs:**

```sh
git clone https://github.com/Data-crea/orionlayerv3.git
cd orionlayerv3
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

**3. Set it up.** This tells OrionLayer where the engine and the game are,
downloads OrionLayer's own pictures (the base pack, checked file by file)
and reads the texts and pictures it needs from your game:

```sh
.venv/bin/python tools/setup.py --engine "$HOME/Master of Orion 2/orion2re" --game "$HOME/Master of Orion 2" --extract
```

At its end setup reports the engine it found and whether every change
OrionLayer needs is in it.

**About the pictures.** The repository holds no pictures. OrionLayer's own
pictures (the "base pack", about 1.9 GB) are a separate download from this
project's GitHub releases, and the game's own pictures, texts and sounds
are read from *your* Master of Orion 2 folder. Setup does both for you:
it downloads the base pack, checks every file, and extracts what it needs
from your game (`--extract`). You do not unpack or copy any picture by hand.
Both land in your user folders (`~/.local/share/orionlayer/` and
`~/.config/orionlayer/`), not in the project folder, so deleting and
re-cloning the project loses nothing. This needs an internet connection
once; afterwards OrionLayer runs offline.

*Optional:* the ambassador's film on the audience screen comes as its own
download, one zip per race (about 60 to 95 MB each, thirteen races), on the
[`ambassador-films`](https://github.com/Data-crea/orionlayerv3/releases/tag/ambassador-films-f10e3556dadd)
release. Take the races you want and unpack each zip into the same mod
folder; no ffmpeg is needed. Without a film the audience shows its still
picture.

**4. Play:**

```sh
.venv/bin/python play.py
```

A launcher opens first: window size or fullscreen, language, graphics mod,
game rules (the engine's mods) and updates; **PLAY** starts the game.
`play.py --no-launcher` skips it, and so does "Start without this window"
(`--launcher` brings it back).

The game starts with its own window hidden, the intro is skipped (with
xdotool), and OrionLayer opens on the HD main menu. Choose LOAD GAME or
NEW GAME as in the original. Closing OrionLayer stops the game.

### If something goes wrong

- **"The base pack could not be downloaded (404)."** The base pack belongs
  to the version you cloned. Update (`git pull`) and run
  setup again; if it still fails, open an issue with the build line.
- **"REFUSED: the screen is blanked or locked"** (GNOME). Unlock the screen
  and start again; the engine cannot start while it is locked.
- **The game stops at start with "SOUND ERROR: Unable to open SDL audio stream".** The engine needs a sound
  device; connect or enable one.
- **Setup says engine changes are missing.** You built the wrong engine:
  it must be the `orionlayer` branch of `Data-crea/orion2re`, built with
  `-DORION2RE_EXT=ON` (step 1).
- **`pip` fails building pygame.** See "Python 3.14" under "What you need".
- Anything else: open an issue on GitHub with the output of
  `.venv/bin/python tools/version_check.py` and the end of
  `~/.cache/orionlayer/orion2re.log`.

### On macOS (Apple silicon)

There is no macOS installer. The source build reached the HD main menu in
a macOS 15.5 arm64 virtual machine. That test did not cover a full game,
Intel Macs or physical Apple silicon Macs.

Use a native arm64 Terminal session. If you do not have the Xcode Command
Line Tools, run `xcode-select --install` and finish the installation. You
also need CMake, Ninja and native Python 3.12 or 3.13. With Homebrew:

```sh
eval "$(/opt/homebrew/bin/brew shellenv)"
brew install cmake ninja python@3.13
```

If you want the launcher's folder picker with Homebrew Python 3.13, also
install `python-tk@3.13`. The setup command below does not need it.

Use a writable copy of the folder that contains the game's `.LBX` files.
For the GOG Mac release, copy `Contents/Resources/game` from inside
`Master of Orion 2.app` to a separate folder such as `~/Master of Orion 2`.
The build writes the engine and its data there. Do not point it at the
original app bundle.

From the OrionLayer checkout, run:

```sh
tools/install.sh "$HOME/Master of Orion 2"
.venv/bin/python play.py
```

The script uses the engine source in `../orion2re`, or clones the fork
there if it is absent. It builds the `osx-release` preset with
`ORION2RE_EXT=ON`, installs the Python dependencies and runs setup. The
base pack goes in `~/Library/Application Support/OrionLayer/base`.
To skip the launcher window, run `.venv/bin/python play.py --no-launcher`.

Updating the engine on macOS is done by hand (the launcher says when it is
out of date): run `git pull` and
`git -C ../orion2re pull --recurse-submodules` in the OrionLayer folder, then
`tools/install.sh` again.

### On Windows

**Experimental.** A prepared package has run in a clean Windows 11 virtual
machine (set-up, a new game, the first turns, a colony, sound). It has not
run on a real PC, the steps below have not been tried on Windows, and no
whole game has been played. If you try it, please report what happens.
You need Python 3.12 or newer, git and Visual Studio 2022 with "Desktop
development with C++". In an "x64 Native Tools Command Prompt for VS
2022", in one folder, with the game in `C:\GOG Games\Master of Orion 2`:

```bat
git clone --recurse-submodules --branch orionlayer https://github.com/Data-crea/orion2re.git
cd orion2re
cmake --preset win64-release -DORION2RE_EXT=ON -DORION2RE_GAME_DIR="C:\GOG Games\Master of Orion 2"
cmake --build --preset win64-release
cd ..
git clone https://github.com/Data-crea/orionlayerv3.git
cd orionlayerv3
py -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python tools\setup.py --engine "C:\GOG Games\Master of Orion 2\orion2re.exe" --game "C:\GOG Games\Master of Orion 2" --extract
.venv\Scripts\python play.py
```

Updating on Windows is done by hand (the launcher says when the engine is out
of date): `git pull` in both folders, build the engine again with the two
`cmake` lines and run the `tools\setup.py` line.

### Where your game and engine are

Step 3 saves both paths in your OrionLayer settings. To change them later:

```sh
.venv/bin/python play.py --engine /path/to/orion2re --game "/path/to/Master of Orion 2"
```

When one is missing or wrong, `play.py` says which and starts nothing.
`.venv/bin/python main.py` starts OrionLayer without the game, to look at
the screens without game data.

### Keys

- **Right click**: the game's help, where the original has it.
- **F12**: the original's screen and back.
- **F11** fullscreen, **F7** the next window size, **F8** a screenshot
  (into `~/.config/orionlayer/screenshots/`).
- Every other F key is the game's own: F1 / F2 the previous and next
  fleet, F5 / F6 the previous and next own star, F9 the distance between
  stars, F10 a quick save.
- On the galaxy map the mouse wheel zooms and a right drag pans.
- **F3** opens the layout editor, for moving and resizing a screen's boxes
  with the mouse or by typing numbers. It is safe to try: a save goes into
  your mod folder and never into the project itself, and you cannot delete
  a box. The note on `boxes.json` under "What you can override" in
  [MODDING.md](MODDING.md) says how the panel works.

### French, Spanish, Italian

Game Settings → LANGUAGE, then restart. OrionLayer's own words and the
game's names (technologies, buildings, races) change; an English
installation holds no other texts in these languages. The engine's own
messages stay English unless a language pack lies in
`orionlayer/lang/<fr|es|it>/` beside the base pack; none is shipped.

### German

Game Settings → LANGUAGE → Deutsch, then restart. OrionLayer's own words
are German at once; the game's words need the files of a German Master of
Orion 2. If your installation is English, name a German one once (it is
only read):

```sh
.venv/bin/python tools/language_files.py "/path/to/a German Master of Orion 2"
```

## Saves

Your saves are the game's own (`SAVE1.GAM` … in the game folder). This
engine writes them in its own format: **older engines — orion2re before
2.0 and the original game — cannot read them.** It reads the older saves.

## Modding

Pictures, colours, texts and whole screens can be replaced without
touching the code: put your files in your mod folder
(`~/.config/orionlayer/mod` on Linux), and
`.venv/bin/python tools/mod_template.py`
writes a starting point with every name it can hold. Mods inside the
project folder can also change data, layouts and screens. Everything is
in [MODDING.md](MODDING.md); the galaxy map's pictures have their own
part, [doc/modding_galaxy_map.md](doc/modding_galaxy_map.md).

## Licences and credits

- **OrionLayer's code** is under the MIT licence: [LICENSE](LICENSE).
  [NOTICE.md](NOTICE.md) says what it does not cover.
- **orion2re** is by Joes and the orion2re team, under GPL-3.0-or-later.
  OrionLayer includes no part of it; the two talk over a local connection.
- **The base pack**, OrionLayer's own pictures, is by Data (Daniel
  Sattler) under Creative Commons Attribution 4.0 (CC BY 4.0); its
  `LICENSE.txt` comes with it. Where a picture redraws artwork of the
  game, the copyright in the original stays with its rightsholder; the
  main-menu logo, for one, recreates the lettering of the game's title,
  which remains the rightsholder's.
- **The leaders' portraits** in the base pack are redrawings of the game's
  portraits; the copyright in the original artwork stays with its
  rightsholder.
- **The font** is Aldrich by Matthew Desmond (MADType), under the SIL Open
  Font License.
- OrionLayer is a fan project. It is not affiliated with or endorsed by the
  owners of Master of Orion.
- **Master of Orion II** is by Simtex / MicroProse. Its makers and the
  MOO2 1.50 patch team are credited in [doc/CREDITS.md](doc/CREDITS.md).
