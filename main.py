"""OrionLayer v3 — HD frontend for orion2re."""
import sys
import logging
import time
import pygame
from core.config import (load_settings, TARGET_FPS, SCREENS_DIR,  # noqa: F401
                         build_line, display_line, environment_line)
from core import resources, palette, usermod, usersettings, frameslot, lang
from core import framerate, textsize, wheelroute
from core import lastword, fsurface
from core import hdkeys
from core import ports  # work order 440
from core import cursor as cursor_gfx
from core import mouse as mouse_input
from core.layout import Layout
from core.style import StyleRenderer
from core.dispatcher import Dispatcher
from core.game_client import GameClient
from core.original_view import OriginalView
from core.editor import Editor
from core import debuginput
from core import fallbacknote
from core import frametrace
from core import inputlog
from core import entrytiming
from core import handover
from core import helppopup
from core import f12notice
from core import colourstate, graphicsmods, softreload
from core import overlays
from core import pointergate
from core.pointergate import coalesce_motion
from core import frameguard
from core import logredact
from core import enginelink
from core.resizeexpect import ResizeExpect
from core import drawgate
from core import displaytools

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s.%(msecs)03d %(name)s: %(message)s",
                    datefmt="%H:%M:%S")
log = logging.getLogger("orionlayer")


class App:
    #: One fault in one screen does not end the game (work order 229 B,
    #: `core/frameguard`). DISARMED here, on the class, so a tool or check
    #: that drives a frame by hand — or borrows these methods on a host of
    #: its own — still raises and finds the attribute; `run` arms its own.
    _guard = frameguard.FrameGuard()

    def __init__(self):
        pygame.init()
        # FIRST LINE OF EVERY LOG (work order 139 C). 138 could not say
        # which commit Data's run was on, and the answer decided
        # whether a rule that had never run live was even in that
        # build. `build_line` asks git and degrades to "unknown"; it
        # raises nothing, because a diagnostic that takes the program
        # down is worse than no diagnostic.
        log.info("build: %s", build_line())
        log.info(environment_line())
        self.settings = load_settings()
        self.screens_dir = SCREENS_DIR

        # Mod-aware resource resolver (must run before anything loads)
        self.res = resources.init(self.settings)

        # The player's own OrionLayer settings BEFORE the palette: the
        # colour preset is applied by palette.init, and every screen
        # binds its colours at import (decision 18, fundament 63).
        self.user_settings = usersettings.load()
        # The player's mod folder (HD EXTENSION, decision 72), before
        # anything is loaded through the resolver: skin colours, the HUD
        # style, the frame colour and every picture below come through it.
        # HD EXTENSION `graphics_mods`: a chosen library mod is the root
        # (`core.graphicsmods`); "" is the player's own folder as before
        _gm = graphicsmods.resolve_at_start(self.user_settings)
        usermod.init(_gm[1], root=_gm[2])
        # selective colour is the active mod's own wish (mod.json), off for
        # the default design (HD EXTENSION `graphics_mods`)
        colourstate.configure(usermod.meta().get("selective_colour"))
        # the colony's painted buildings, read while the menu is up
        # (HD EXTENSION `building_pictures`: no wait at the first opening)
        from core import buildingart
        buildingart.prewarm()
        # The language (work order 200 C, `core/lang`): the player's switch,
        # else settings.json's — read here once, so a change needs a restart.
        self.settings["language"] = lang.configure(self.user_settings.get(
            "language") or self.settings.get("language"), self.res)

        # Skin colors (per-screen palettes resolve at screen import)
        skin = self.settings.get("skin", "default")
        self.colors = self.res.load_json(
            f"assets/shared/skins/{skin}/colors.json", {})
        self.colors = usermod.palette_overrides(self.colors)
        palette.init(self.colors,
                     preset=self.user_settings.get("player_colors"),
                     base=self.user_settings.get("player_color_base"))
        # The HUD frame colour (HD EXTENSION, work order 170): applied
        # here once, and live from the Settings dialog afterwards.
        from core.hud import style as hudstyle
        hudstyle.apply_settings(self.user_settings)

        # Window
        win = self.settings.get("window", {})
        self.win_w = win.get("width", 1920)
        self.win_h = win.get("height", 1080)
        flags = pygame.RESIZABLE if win.get("resizable", True) else 0
        if win.get("fullscreen", False):
            flags |= pygame.FULLSCREEN
        self.surface = self._set_mode(self.win_w, self.win_h, flags)
        log.info(display_line(pygame.display.get_driver(), self.win_w,
                              self.win_h))      # once (work order 202)
        pygame.display.set_caption("OrionLayer v3")

        # Custom cursor
        self._load_cursor()

        # Layout (reference -> window scaling)
        self.layout = Layout(self.win_w, self.win_h)

        # Style renderer (skins, font, corners) — mod-resolved
        skin_dir = self.res.skin_dir()
        font_path = self.res.font() or ""
        self.style = StyleRenderer(skin_dir, font_path, self.colors)

        # Game client (TCP connection to orion2re)
        self.client = GameClient()
        self.connected = False

        # Original view (framebuffer fallback)
        self.original_view = OriginalView()

        # Render mode: "original", "hd"
        self.render_mode = self.settings.get("render_mode", "hd")

        # Dispatcher + screens + editor
        self.dispatcher = Dispatcher()
        self._register_screens()
        self.dispatcher.switch_to("main_menu")
        self.editor = Editor(self)
        self._come_back_after_reload()

        self.clock = pygame.time.Clock()
        self.running = True
        self._fullscreen = False
        self._resize = ResizeExpect()   # work order 324 a
        self._fs_surface = None
        self._fs_offset = None
        mouse_input.set_offset(None)
        #: What `_showing_original` last decided and why, so the log
        #: carries a CHANGE and never a frame count (work order 139 A).
        self._reporter = fallbacknote.Reporter()
        #: The sentence to draw over the game's picture while an HD
        #: screen with a known id is handing over, or None (139 D).
        self._fallback_note = None
        #: The cockpit fill the note writes on, and its wording. Same
        #: source as the help popup's, for the reason that entry gives
        #: (work order 139 D).
        self._note_backdrop = helppopup.Backdrop()
        #: TOOL, off unless ORIONLAYER_DEBUG_INPUT is set: mouse and
        #: key events from a socket, posted into the ordinary queue so
        #: they take the same path a real click does (work order 142 C).
        self._debug_input = debuginput.DebugInput.open()
        #: TOOL, off unless ORIONLAYER_FRAME_TRACE is set: the source of
        #: every presented frame (work order 180 A1). None costs one
        #: `is None` test per frame.
        self._frame_trace = frametrace.FrameTrace.open()
        #: TOOL, off unless ORIONLAYER_INPUT_LOG is set: every click and
        #: key, and whether it reached the engine (work order 182 part 3).
        self._input_log = inputlog.InputLog.open(self.client)
        #: TOOL, off unless ORIONLAYER_ENTRY_TIMING is set: the research
        #: screen's entry, phase by phase (work order 184). Off, nothing
        #: is wrapped and the loop pays nothing.
        self._entry_timing = entrytiming.EntryTiming.open(self)
        #: Which way into the game's picture `_showing_original` last
        #: took — `frametrace.NO_SCREEN`, `HAND_OVER`, `F12` — or "".
        self._net_kind = ""
        #: A screen HD draws never presents a native frame (work order
        #: 180 A2): every hand-over is asked here first.
        self._handover = handover.Gate()
        #: The surface shows only HD or the background (for a held frame).
        self._surface_hd = False
        #: The F12 notice over a held frame (work order 188, Stage 1): the
        #: game's picture is never shown without F12.
        self._notice_view = f12notice.Notice()
        #: EVERY presented frame of the game's picture, by whether the
        #: player asked for it with F12 — always counted, one integer a
        #: frame: "without_f12" must stay 0 (work order 188: the flash
        #: rule everywhere, not only on the walks' recorded transitions).
        self.native_frames = {"f12": 0, "without_f12": 0}
        #: A still screen's frame that would draw the same picture again
        #: is not drawn (work order 273, `core/drawgate.py`).
        self._draw_gate = drawgate.DrawGate()
        #: The HD message box and the turn-time popups (open fixes 29 and
        #: 49, work order 188), drawn over the held frame: `core/overlays`.
        self._overlays = overlays.Overlays(self)
        #: Motion, wheel and release ask the hold and F12 too (226 A, D13).
        self._pointer_gate = pointergate.PointerGate()
        self._right_gate = pointergate.PointerGate()    # the right button's
        self._note_labels = self.res.load_json(
            "assets/shared/fallback/labels.json", {}) or {}

        # Resolution presets (F7 to cycle, `core/hdkeys.py`)
        self._resolutions = [
            (1920, 1080, "1080p"),
            (2560, 1440, "1440p"),
            (3440, 1440, "Ultrawide"),
            (3840, 2160, "4K"),
        ]
        self._res_index = next(
            (i for i, r in enumerate(self._resolutions)
             if r[0] == self.win_w and r[1] == self.win_h),
            1
        )

        # Try connecting to orion2re
        self._link = enginelink.Link.from_env()
        self._connect()

    def _load_cursor(self):
        """Custom sci-fi cursor (mod-overridable), sized to the window.

        The artwork is 4K-sized; core.cursor scales it to the same
        share of screen height the original's cursor occupies, and is
        called again after every resolution change.
        """
        cursor_gfx.apply(self.res, self.win_h, self.settings)

    def _connect(self):
        """Connect to orion2re Extension API."""
        cfg = self.settings.get("orion2re", {})
        host = cfg.get("host", "localhost")
        port = ports.resolve_port(cfg.get("port"))
        self.connected = self.client.connect(host=host, port=port)
        if self.connected:
            log.info(f"Connected to orion2re at {host}:{port}")
        else:
            log.warning(f"Could not connect to orion2re at {host}:{port}")
            log.info("Running in standalone mode (no game data)")

    def _come_back_after_reload(self):
        """After a graphics-mod reload in place: the window size and the
        screen the player was on (`core.softreload`). A start finds nothing."""
        carry = softreload.take_carry()
        if not carry:
            return
        try:
            w, h = carry["size"]
            if w and h and (w, h) != (self.win_w, self.win_h):
                self._apply_resolution(w, h)
            name = carry["screen"]
            if name and name != "main_menu" and name in self.dispatcher.screens:
                self.dispatcher.switch_to(name)
        except Exception:
            log.exception("graphics mod: could not return to the screen")

    def _register_screens(self):
        """Auto-discover screens in screens/ and active mods."""
        from core.screens_loader import register_all
        register_all(self, self.dispatcher, self.res)

    def run(self):
        """Main loop."""
        self._guard = frameguard.FrameGuard.for_app()
        self._input_at = time.monotonic()
        try:
            while self.running:
                self._guard.frame(self)
                self.clock.tick(self.frame_cap())
                if softreload.due():        # HD EXTENSION `soft_reload`
                    break
        finally:
            usersettings.save_at_exit(self.user_settings)

        if self._debug_input is not None:
            self._debug_input.close()
        self.client.disconnect()
        if softreload.due():
            # the window stays; the modules are dropped and the program
            # starts again from them (`core.softreload.run_forever`)
            softreload.finish()
            return "reload"
        pygame.quit()
        sys.exit()

    def frame_cap(self):
        """The loop's cap: the player's frame rate (decision 79,
        `core/framerate`), the monitor's rate asked again every two
        seconds, since the window can move to another display.
        `TARGET_FPS` stays the rate the measuring tools drive the loop at.
        A quiet second drops it to the idle rate (`framerate.loop_cap`)."""
        now = time.monotonic()
        if now >= getattr(self, "_hz_at", 0.0):
            self._hz, self._hz_at = framerate.monitor_hz(), now + 2.0
        base = framerate.cap(self.user_settings.get("frame_rate"), self._hz)
        last = getattr(self, "_input_at", None)
        screen = getattr(getattr(self, "dispatcher", None), "active", None)
        return framerate.loop_cap(
            base, self.user_settings.get("idle_frame_rate"),
            None if last is None else now - last,
            getattr(screen, "FULL_RATE", False))

    def _handle_events(self):
        """One frame's events. An exception in a handler used to throw away
        the rest of the frame's events — a QUIT, a mouse release (the press
        stayed held), a key-up; they are put back in the queue, so the next
        frame reads them (audit TD-06). The event that raised is not."""
        pending = []
        try:
            self._drain_events(pending)
        except BaseException:
            for event in pending:
                try:
                    pygame.event.post(event)
                except pygame.error:
                    pass
            raise

    def _drain_events(self, pending):
        # BEFORE the queue is drained, so anything posted here is in
        # this frame's events and not the next one's. It posts and
        # stops: from here on a debug click IS a click (decision 5).
        if self._debug_input is not None:
            self._debug_input.pump()
        # a hold or F12 under a held right button spoils its press, even
        # when it is gone again by the release (work order 299)
        self._right_gate.watch(self._pointer_open())
        pending[:] = coalesce_motion(pygame.event.get())
        while pending:
            event = pending.pop(0)
            self._input_at = time.monotonic()
            # Adjust mouse positions for fullscreen offset
            if self._fs_offset and hasattr(event, 'pos'):
                ox, oy = self._fs_offset
                adjusted = (event.pos[0] - ox, event.pos[1] - oy)
                if event.type == pygame.MOUSEBUTTONDOWN:
                    event = pygame.event.Event(event.type,
                        button=event.button, pos=adjusted)
                elif event.type == pygame.MOUSEBUTTONUP:
                    event = pygame.event.Event(event.type,
                        button=event.button, pos=adjusted)
                elif event.type == pygame.MOUSEMOTION:
                    event = pygame.event.Event(event.type,
                        pos=adjusted, rel=event.rel,
                        buttons=event.buttons)

            if self._input_log is not None:
                self._input_log.begin(self, event)
            if frameguard.blocks(self, event) or \
                    enginelink.blocks(self, event):
                pass                     # a suspended screen, a lost engine
            elif event.type == pygame.QUIT:
                lastword.ended("the window was closed")
                self.running = False
            elif event.type == pygame.VIDEORESIZE:
                if not self._resize.is_ours(event.w, event.h):
                    self._on_resize(event.w, event.h)
            elif event.type == pygame.KEYDOWN:
                # HD's own keys (`core/hdkeys.py`, work order 231 D): never
                # with Alt held — those are the original's game options
                own = hdkeys.own(event)
                if own == hdkeys.EDITOR:
                    self.editor.toggle()
                elif own == hdkeys.FULLSCREEN:
                    self._toggle_fullscreen()
                elif own == hdkeys.WINDOW_SIZE:
                    if not self._fullscreen:
                        self._cycle_resolution()
                elif own == hdkeys.SCREENSHOT:
                    displaytools.save_screenshot()
                elif own == hdkeys.ORIGINAL:
                    self._cycle_render_mode()
                elif self.editor.handle_event(event):
                    pass
                elif self._showing_original():
                    # THE SAFETY NET'S KEYS (work order 177): the picture
                    # is the game's, so the keys are the game's too —
                    # typing into a name field, Enter, ESC. DEVIATION
                    # `fallback_keys` (the original has no such window).
                    self.original_view.forward_key(self.client, event)
                elif self._handover.holding:
                    if self._overlays.active:  # the HD box's / popup's keys
                        self._overlays.key(event)
                    elif (self._handover.notice is not None and
                          event.key == pygame.K_ESCAPE and self.connected):
                        # ESC UNDER THE F12 NOTICE IS THE GAME'S (work order
                        # 208 B3): the game waits for an answer HD cannot
                        # draw, and ESC is the original's own way out of its
                        # dialogs (the race report's EXIT takes it). HD
                        # EXTENSION `f12_notice_esc`.
                        self.client.inject_key(pygame.K_ESCAPE)
                    # nothing else reaches a held frame (180 A2)
                else:
                    self.dispatcher.route_key_event(event)
            elif self.editor.handle_event(event):
                pass  # editor consumed it
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self._pointer_gate.press(self._handle_click(*event.pos))
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                # The end of a held press, duck-typed like the right button:
                # screens with a drag (the GAME menu's volume bars) answer —
                # only for a press they got, and only while HD shows the
                # game's state; otherwise the gesture ends unsent (D13).
                top = self.dispatcher.top
                verdict = self._pointer_gate.release(self._pointer_open())
                if top is None or self.editor.active:
                    pass
                elif verdict == pointergate.DELIVER:
                    if hasattr(top, "handle_left_release"):
                        top.handle_left_release(*event.pos)
                elif verdict == pointergate.CANCEL:
                    if hasattr(top, "handle_left_cancel"):
                        top.handle_left_cancel()
            elif (event.type == pygame.MOUSEBUTTONDOWN and event.button == 3
                  and self.connected and self._showing_original()):
                # The F12 view: the game's own right click, at the point
                # (open fix 61; work order 194). The engine pushes down
                # AND up, so the release is not forwarded.
                self.original_view.forward_right_click(
                    self.client, *event.pos, self.win_w, self.win_h)
            elif (event.type in (pygame.MOUSEBUTTONDOWN,
                                 pygame.MOUSEBUTTONUP)
                  and event.button == 3):
                # Right button, duck-typed like handle_mousewheel:
                # screens that pan (galaxy map) implement it, all
                # others simply do not answer.
                top = self.dispatcher.top
                down = event.type == pygame.MOUSEBUTTONDOWN
                answers = bool(top) and hasattr(top, "handle_right_button")
                # a press the screen got whose release an overlay takes ends
                # unsent (work order 299, P2 of 298), as the left button's
                verdict = None if down else \
                    self._right_gate.release(self._pointer_open())
                if down:
                    self._right_gate.press(answers and
                                           not self._handover.holding)
                if verdict == pointergate.CANCEL and \
                        hasattr(top, "handle_right_cancel"):
                    top.handle_right_cancel()
                elif self._handover.holding:   # a box's / popup's (200 B)
                    self._overlays.right(down, *event.pos)
                elif answers:
                    top.handle_right_button(down, *event.pos)
            elif event.type == pygame.MOUSEMOTION:
                if pointergate.PointerGate.passes(self._pointer_open()):
                    self.dispatcher.route_motion(*event.pos)
            elif event.type == pygame.WINDOWLEAVE:
                self.dispatcher.route_leave()
            elif event.type == pygame.MOUSEWHEEL:
                wheelroute.route(self, event)
            if self._input_log is not None:
                self._input_log.end()

    def _showing_original(self):
        """True when the window shows orion2re's own framebuffer.

        TWO WAYS IN, ONE VIEW. F12's render mode is one; the
        dispatcher's fallback for a screen id no HD screen claims
        (decision 22) is the other. They differ in how they are
        entered and in nothing else, so the renderer and the click
        handler both ask this one question rather than each testing
        for a mode (decision 9 — the framebuffer path has one home).

        Work order 130 A. Until then `use_original` was set by the
        dispatcher and read by nothing: the fallback filled the window
        with a flat colour and swallowed every click, so the two
        turn-start research dialogs (52, 53) were a dead end inside
        OrionLayer's window.
        """
        if frameguard.suspended(self) is not None and \
                self.render_mode != "original":
            # A SUSPENDED SCREEN (work order 229 B) is asked nothing; the
            # guard's notice stands in its place, and F12 is the way on.
            self._net_kind = ""
            self._handover.holding = False
            return False
        if not self.connected:
            self._net_kind = ""
            self._handover.holding = False
            return self._verdict(False, None)
        # A SCREEN PLAYING ITS LAST EVENTS (work order 202 D,
        # `handover.finishing`): drawn to its end, nothing over it.
        if handover.finishing(self):
            self._net_kind = ""
            return self._gated(False, self.dispatcher.top)
        # A GENERIC BOX OR A TURN-TIME POPUP HD CAN DRAW (open fixes 29 and
        # 49, work order 188): drawn in HD over the held last frame,
        # whatever screen it opened on — the rule is `handover.overlay_for`.
        if self._overlays.update():
            self._net_kind = ""
            self._handover.holding, self._handover.notice = True, None
            return False
        if self.render_mode == "original" or self.dispatcher.use_original:
            self._net_kind = (frametrace.F12 if self.render_mode == "original"
                              else frametrace.NO_SCREEN)
            return self._gated(True, None)
        # A THIRD WAY IN, work order 130 E: a screen that KNOWS the id
        # but cannot vouch for what it would draw. The research select
        # screen does this when the game's field list contradicts its
        # reconstruction or the extracted names are absent — it hands
        # over rather than draw a list it cannot stand behind, and the
        # player answers the dialog through the picture instead.
        top = self.dispatcher.top
        if top is not None and top.wants_original():
            self._net_kind = frametrace.HAND_OVER
            return self._gated(True, top)
        self._net_kind = ""
        return self._gated(False, top)

    def _gated(self, want, top):
        """The answer through the hand-over gate (work order 180 A2):
        a held frame reports nothing — the gate logs its own lines."""
        shown = handover.decide_for(self, want, self._net_kind, top)
        if self._handover.holding:
            self._fallback_note = None
            if self._handover.notice is not None:
                # Work order 188, Stage 1: the picture withheld — logged
                # with the screen's reason, on change only.
                self._reporter.withheld(
                    top, self.dispatcher,
                    getattr(self.client.state, "current_screen", -1))
            return False
        return self._verdict(shown, top)

    def _verdict(self, shown, top):
        """Return the decision, and report it. Work order 139 A.

        ONE PLACE, because this is the one place the question is
        answered: every screen that hands over passes through
        `_showing_original`, so none of them needs a rule or a log call
        of its own. Until now `fallback_reason()` had exactly one
        caller in the whole tree — `dev:tools/researchphases.py` — and a
        player saw a screen that did not appear with nothing anywhere
        saying why (work order 138).

        The reporting itself lives in `core.fallbacknote`, beside the
        drawing of the same sentence: they are one behaviour and the
        log line and the note must never be able to disagree.
        """
        sid = (getattr(self.client.state, "current_screen", -1)
               if self.connected else -1)
        self._fallback_note = self._reporter.note(
            shown, top, self.dispatcher, sid)
        return shown

    def _pointer_open(self):
        """True while the HD screen on top shows the game's state: not the
        game's picture (F12, decision 76) and not a held frame (decision
        74). Work order 226 A (D13): motion, wheel and release ask this, as
        a click and a key always did."""
        return not self._showing_original() and not self._handover.holding

    def _handle_click(self, screen_x, screen_y):
        """True when the click reached the HD screen on top."""
        if self.editor.active:
            return False  # editor handles all clicks
        if self._showing_original():
            self.original_view.forward_click(
                self.client, screen_x, screen_y,
                self.win_w, self.win_h)
        elif self._handover.holding:
            if self._overlays.active:
                self._overlays.click(screen_x, screen_y)
            return False  # a held frame is not the game's state (180 A2)
        elif self.dispatcher.active:
            self.dispatcher.route_click(screen_x, screen_y)
            return True
        return False

    def _update(self):
        """Poll game state and update active screen + overlay."""
        state = None
        # the poll, a lost engine and the requested end (322 C, decision 62)
        if enginelink.follow(self):
            state = self.client.state

            if state.framebuffer and state.palette:
                self.original_view.update(state.framebuffer, state.palette)

            if state.current_screen >= 0:
                self.dispatcher.update_from_game(state)

        if not enginelink.down(self) and \
                frameguard.suspended(self) is None:  # nothing reaches it
            self.dispatcher.update_screens(state)

    def _render(self):
        """Render based on current mode."""
        shown = self._showing_original()
        if shown or frameguard.suspended(self) is not None or \
                enginelink.down(self) or self._handover.holding or \
                not self.dispatcher.active:
            self._draw_gate.forget()     # another picture: redraw after it
            # a screen's own pointer (the battle's move arrow, work order
            # 303) never outlives the frames that screen draws
            cursor_gfx.clear_override()
        if self._frame_trace is not None:
            frametrace.record_app_frame(self, shown)
        if shown:
            self._surface_hd = False
            self.native_frames["f12" if self._net_kind == frametrace.F12
                               else "without_f12"] += 1
            picture = self.original_view.render(self.surface, self.layout)
            # WORK ORDER 139 D — the reason, where the player is
            # looking. Drawn AFTER the picture and outside it, and it
            # is drawing only: `_handle_click` above forwards every
            # click to the game whatever this returns.
            fallbacknote.render(self.surface, self.style, self.res,
                                self._note_backdrop, self._fallback_note,
                                self._note_labels, picture)
            if self.render_mode == "original":
                # The status bar belongs to the F12 MODE, not to the
                # picture: it names the mode and the key that leaves it.
                # The fallback is not a mode and has no key, and Data
                # chose the plain forwarding fallback over the one with
                # a visible hint (work order 130, decided; 129 parked
                # point 1, option a over option c). This one line is the
                # only difference between the two entries.
                state = self.client.state
                self.original_view.render_status_bar(
                    self.surface, self.style, self.colors, state,
                    self.dispatcher.screen_name_for(state.current_screen),
                    self.render_mode)
        elif enginelink.down(self):
            enginelink.render(self)       # the engine lost (322 C)
        elif frameguard.suspended(self) is not None:
            self._guard.render(self)      # the fault notice (229 B)
        elif self._handover.holding:
            # THE LAST HD FRAME, or the universal background (180 A2).
            handover.render_hold(self)
            notice = self._handover.notice
            if self._overlays.render(self.surface):
                pass                      # the HD box or turn popup (188)
            elif notice is not None:
                # WORK ORDER 188, STAGE 1: where the game's picture would
                # have been shown, the held frame dimmed and "F12 to
                # answer" (HD EXTENSION `f12_notice`).
                kind, sid, top = notice
                self._notice_view.render(
                    self.surface, self.style, self._note_labels,
                    f12notice.what_for(
                        kind, sid, top, labels=self._note_labels,
                        declined=sid in self.dispatcher.screen_map,
                        reason=self._handover.reason))
            else:
                self._notice_view.reset(self.surface)
        elif self.dispatcher.active:
            if not self._draw_gate.needed(self):
                return          # the window keeps this very picture (273)
            self._notice_view.reset()
            self.surface.fill((4, 6, 14))
            self.dispatcher.render(self.surface)
            # A mod's painted frame over the screen, where it fits (work
            # order 197 E; HD EXTENSION, `core.frameslot`).
            framed = frameslot.draw(self.surface, self.res,
                                    self.dispatcher.active_name)
            ov = self.dispatcher.overlay      # ASTRA EXTENSION: an overlay (a picker,
            if framed and ov is not None and \
                    getattr(ov, "OVERLAY_DIM", 1) == 0:     # a box) stands above the
                ov.render(self.surface)       # parent's frame, not under its bars
            over = getattr(self.dispatcher.screens.get(
                self.dispatcher.active_name), "render_over_frame", None)
            if over is not None:            # (ASTRA EXTENSION: over the frame)
                over(self.surface)
            hover_help = getattr(self.dispatcher.screens.get(
                self.dispatcher.active_name), "render_help_over_frame", None)
            if hover_help is not None:
                hover_help(self.surface)
            textsize.render(self)
            self._surface_hd = True
        else:
            self.surface.fill((6, 8, 16))
            self._surface_hd = False

        if not self._handover.holding:
            self.editor.render(self.surface)
        if self._fs_surface:
            self._fs_surface.fill((0, 0, 0))
            self._fs_surface.blit(self.surface, self._fs_offset)
        pygame.display.flip()

    def _cycle_render_mode(self):
        """F12: cycle through render modes.

        Entering "original" also SHOWS THE ENGINE'S OWN WINDOW and returning
        to "hd" hides it again — open fix 43 (work order 186): since fix 41
        the engine starts hidden, and this is how the player gets the
        original's window back, as it was before 41. This window keeps the
        engine's picture meanwhile (either can be played). An engine
        without fix 43 drops the message.
        """
        modes = ["original", "hd"]
        idx = (modes.index(self.render_mode)
               if self.render_mode in modes else 0)
        self.render_mode = modes[(idx + 1) % len(modes)]
        log.info(f"Render mode: {self.render_mode}")
        if self.client.connected:
            self.client.show_window(self.render_mode == "original")

    def _set_mode(self, w, h, flags):
        """`set_mode`, and ADOPT the size that was actually granted: a
        requested size is not a window size (`core/displaytools.set_mode`
        says why); `win_w`/`win_h` are what the window manager gave."""
        surface = displaytools.set_mode(w, h, flags)
        self.win_w, self.win_h = surface.get_size()
        return surface

    def _apply_resolution(self, w, h, caption=None):
        """Set windowed mode at (w, h) and refresh layout/caches/screens."""
        self.surface = self._set_mode(w, h, pygame.RESIZABLE)
        if caption:
            pygame.display.set_caption(f"OrionLayer v3 — {caption}")
        self._after_resolution_change()

    def _after_resolution_change(self):
        """Common refresh after any resolution/surface change."""
        self._surface_hd = False      # a new surface holds no HD frame
        self.layout.update(self.win_w, self.win_h)
        self.style.clear_caches()
        cursor_gfx.apply(self.res, self.win_h, self.settings)
        # DROP THE EDITOR'S SELECTION, because `dispatcher.on_resize`
        # reaches `ScreenBase._reload_boxes`, which REPLACES every Box
        # object — and `Editor.selected` is the one other place in the
        # tree that holds one across frames. A stale selection draws
        # its outline from a device rect computed for the previous
        # window, and worse, `save_boxes` writes `scr.boxes`, so a
        # drag on the discarded object is silently thrown away. Found
        # by the sweep for retained Box references, 9 September 2026;
        # same class as the colony column table one commit back.
        self.editor.selected = None
        self.dispatcher.on_resize()

    def _on_resize(self, new_w, new_h):
        """Window resized."""
        min_w = self.settings.get("window", {}).get("min_width", 1280)
        min_h = self.settings.get("window", {}).get("min_height", 720)
        w, h = max(new_w, min_w), max(new_h, min_h)
        if not self._fullscreen:
            if abs(w / h - 16 / 9) > 16 / 9 * 0.01 and \
                    frameslot.mod_has_frames(self.res):
                self._apply_letterbox(w, h)
                return
            if self._fs_surface is not None:      # back to a 16:9 window
                self._fs_surface = None
                self._fs_offset = None
                mouse_input.set_offset(None)
        self._apply_resolution(w, h)

    def _apply_letterbox(self, w, h):
        """ASTRA EXTENSION: a mod with painted frames draws at 16:9 only. In a
        window of another shape the screen is drawn on a 16:9 surface and
        centred with black bars — the way fullscreen already does it (`_fs_*`,
        `mouse_input.set_offset`) — instead of falling back to the frameless
        look."""
        disp = displaytools.set_mode(w, h, pygame.RESIZABLE)
        gw, gh = disp.get_size()
        cw = min(gw, gh * 16 // 9)
        ch = cw * 9 // 16
        self._fs_surface = disp
        self.win_w, self.win_h = cw, ch
        self.surface = fsurface.content_surface(cw, ch)
        self._fs_offset = ((gw - cw) // 2, (gh - ch) // 2)
        mouse_input.set_offset(self._fs_offset)
        self._after_resolution_change()
        self._resize.expect((w, h), (gw, gh))

    def _toggle_fullscreen(self):
        """F11: toggle fullscreen with black bars at current F7 resolution."""
        self._fullscreen = not self._fullscreen
        if self._fullscreen:
            # Get native monitor resolution
            try:
                sizes = pygame.display.get_desktop_sizes()
                native_w, native_h = sizes[0]
            except (AttributeError, IndexError):
                info = pygame.display.Info()
                native_w = info.current_w
                native_h = info.current_h
            # Open fullscreen at native resolution.
            #
            # NOT through `_set_mode`: that adopts the granted size
            # into `win_w`/`win_h`, and here those must stay the F7
            # CONTENT size — the surface below is a plain Surface of
            # exactly that size, blitted into the middle of the
            # display. What is read back is the DISPLAY, because the
            # centring offset is about it and a
            # refused native size would put the content off centre
            # by half the difference.
            self._fs_surface = pygame.display.set_mode(
                (native_w, native_h), pygame.FULLSCREEN
            )
            got_w, got_h = self._fs_surface.get_size()
            if (got_w, got_h) != (native_w, native_h):
                log.warning(
                    "fullscreen: asked for %dx%d, granted %dx%d — "
                    "centring on what was granted",
                    native_w, native_h, got_w, got_h)
            native_w, native_h = got_w, got_h
            # Content rendered at F7 resolution, centered
            w, h, label = self._resolutions[self._res_index]
            self.win_w = w
            self.win_h = h
            self.surface = fsurface.content_surface(w, h)   # no alpha (390)
            # Offset for centering content on native screen
            self._fs_offset = ((native_w - w) // 2, (native_h - h) // 2)
            mouse_input.set_offset(self._fs_offset)
            self._after_resolution_change()
            self._resize.expect((native_w, native_h))
        else:
            self._fs_surface = None
            self._fs_offset = None
            mouse_input.set_offset(None)
            w, h, label = self._resolutions[self._res_index]
            self._apply_resolution(w, h, caption=label)
            self._resize.expect((w, h), (self.win_w, self.win_h))

    def _cycle_resolution(self):
        """F7: cycle window resolution (`core/hdkeys.py`)."""
        self._res_index = (self._res_index + 1) % len(self._resolutions)
        w, h, label = self._resolutions[self._res_index]
        self._apply_resolution(w, h, caption=label)
        self._resize.expect((w, h), (self.win_w, self.win_h))


if __name__ == "__main__":
    # every way the client ends leaves a line saying why (work order 213:
    # Data's client died silently as a battle opened) — the program's, not
    # the tools' that build an App of their own
    # the console's log is kept in the player's folder too, redacted
    # (work order 333): a tester's report carries the build line from it
    logredact.attach_file()
    lastword.install()
    # the pictures are outside the repository (work order 241): without the
    # base pack every screen would draw holes, so say where it was looked for
    from core import basepack
    if basepack.explain_missing():
        lastword.ended("no base pack")
        sys.exit(2)
    # HD EXTENSION `soft_reload`: the program loop lives in core.softreload,
    # which builds the App from fresh modules after a graphics-mod change
    softreload.run_forever()
