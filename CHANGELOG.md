# Changes

OrionLayer has no numbered release yet; `main` is what there is.

## January 2027

- Battle effects: OrionLayer's own missiles, fighters, beams, shield hits,
  special weapons and explosions, with light, sparks and debris, over a new
  star field. The pictures are made on your computer after the first start,
  in the background, in about half a minute.
- Colony activity: traffic on the roads, lamps on the roofs and steam over
  the industry.
- Both are on; each has its switch in the OrionLayer settings under Graphics.
- macOS on Apple silicon: experimental build from source, contributed by
  ideologysec. Tried in a virtual machine, not on a real Mac.
- `tools/install.sh` and `tools/engine_build.py` stop when the engine's
  source does not match OrionLayer.

## December 2026

- All languages of the original: English, German, French, Spanish and
  Italian. German needs the files of a German copy of the game; in French,
  Spanish and Italian the engine's own messages stay English.
- With the rule mods ICE, ICE-X and VDC-GM3 the research screens are HD too
  (needs the current engine).
- Installers for Windows and Linux (preview): the engine, Python and the
  libraries are inside; you bring your copy of Master of Orion 2.
- The hidden engine no longer moves your mouse pointer, which could lose a
  click (needs the current engine).
- The galactic council's vote buttons and text are visible again; on wide
  screens the frame art lay over them.
- The galaxy map's fleet and system windows can be dragged by their title bar.
- A fleet can be sent to a star that lies under the game's own, unseen fleet
  window (needs the current engine).
- Game Settings: the last row has its word on a German copy of the game.
- The battle log says "missed" only when no shot hit, shows what shields and
  other defences blocked of beam, missile and fighter hits on ships, and lists
  ship moves (needs the current engine).
- A launcher before the game: window size and fullscreen, language, graphics
  mod, the engine's rule mods, updates you choose yourself, the ambassador
  films. `play.py --no-launcher` starts without it.
- Runs on orion2re v2.0.3. The move passed automated live tests (new game,
  turns, battles, every HD screen) but has not been play-tested as a whole.
- Windows: experimental; tried in a Windows 11 virtual machine, not on a
  real PC.
- A new look, "Astra": a painted steel console for every screen and a new
  galaxy map. It replaces the earlier look.
- One picture download (about 1.9 GB) holds the screens, the Astra look and
  the leaders' painted portraits; the ambassador films stay an optional one.
  After updating, run `tools/setup.py` again.

## Known problems

- Loading a save that carries damaged ship builds from the main menu can
  crash the engine (orion2re v2.0.3 itself).
- Saves written by this engine cannot be read by older engines or by the
  original game.
- A screen without an HD version keeps its last picture with the notice
  "F12 to answer"; F12 shows the original's screen.
