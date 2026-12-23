"""The Info screen's five pages, drawn — each a function of the screen,
the surface and the local player's record (`screen.py` routes by page).
Every text by its key through `core/modtexts`; see `screen.py` for what
each page may send (nothing but RETURN) and `infotexts` for the keys.
"""

import pygame

from core import lang
from core import modtexts

from core import fontscale
from . import (infochart, infodraw, infofacts, infogeom as geom, inforace, inforef, infoprose,
               infopages as pages)

T = modtexts.text


def history(screen, surface, me):
    """`History_Subscreen_`: the legend in the players' colours
    (`Display_Graphed_Players_Names_`, info.cpp:1350-1386), the axes, the
    y maximum and the eight stardate labels (`Draw_The_History_Graph_`,
    :1565-1643) and one curve per player (`Draw_Histories_`, :1222-1347)
    — from open fix 32's divisors; an engine without it gets the notice."""
    state = screen._state
    n = int(getattr(state, "num_players", 0) or 0) or 8
    order = pages.race_list(screen._players, state.player_num, n)
    infodraw.field(surface, screen, geom.HISTORY_LEGEND)
    x, y, gap = 351, 64, 0
    if len(order) > 3:
        x, gap = 295, 150
    if len(order) > 6:
        x, gap = 233, 122
    for k, p in enumerate(order):
        colour = infodraw.player_colour(screen._players[p])
        with lang.verbatim():       # the race's name is the game's (WO 408)
            infodraw.infobox.line(
                surface, screen, screen._players[p].race_name,
                infodraw.R(screen, (x, y, x + max(gap, 120) - 8, y + 17)),
                # HD EXTENSION ui_polish: legend names larger
                int(infodraw.px(screen, "skill") * 1.15), colour)
        y += 19
        if k in (2, 5):
            x, y = x + gap, 64
    block = getattr(state, "info_screen", None)
    keys = ("population", "production", "fleet", "tech")
    gsize = infodraw.group_size(screen, [
        (geom.history_button_rect(k), T(f"info.history.metric.{key}", key))
        for k, key in enumerate(keys)])
    for k, key in enumerate(keys):
        infodraw.button(surface, screen, geom.history_button_rect(k),
                        T(f"info.history.metric.{key}", key),
                        bool(screen.hist_bits >> k & 1), group=gsize)
    if block is None:
        infodraw.text(surface, screen, "history.graph", geom.HISTORY_GRAPH,
                      T("info.history.no_block", ""))
        return
    infodraw.field(surface, screen, geom.HISTORY_GRAPH)
    graph = pages.history(screen._players, order, screen.hist_bits,
                          state.stardate, block["bill"])
    infodraw.draw_graph(surface, screen, graph, order, state.stardate)


def _facts(me, app):
    """The facts block's lines for the chosen application ("" for none or
    for one without a research field)."""
    got = infofacts.facts(app) if app is not None else None
    if got is None:
        return ""
    field, cost, group, level, rungs, previous = got
    hyper = field >= 75

    def fill(key, **kw):
        text = T(key, "") or ""
        # The block is drawn as one multi-line text, which is no key of the
        # table, so each line is translated here (German audit, 28 Nov).
        # A line that carries a game name is translated by its label only:
        # the name is stored text and stays as the game sent it.
        if "name" in kw or "names" in kw:
            head, brace, tail = text.partition("{")
            label = head.rstrip()
            text = lang.tr(label) + head[len(label):] + brace + tail
            for name, value in kw.items():
                text = text.replace("{" + name + "}", str(value))
            return text
        for name, value in kw.items():
            text = text.replace("{" + name + "}", str(value))
        return lang.tr(text)

    lines = [fill("info.tech.facts.cost_hyper" if hyper
                  else "info.tech.facts.cost", n=cost),
             fill("info.tech.facts.area",
                  name=T(f"info.tech.branch.{group}.name", "") or f"#{group}"),
             fill("info.tech.facts.level", n=level, m=rungs),
             fill("info.tech.facts.requires",
                  name=T(f"info.tech.field.{previous}.name", "")
                  or f"#{previous}") if previous
             else fill("info.tech.facts.requires_none")]
    names = [T(f"info.tech.app.{a}.name", "") or f"#{a}"
             for a in infofacts.same_field(
                 app, {i for i, st in enumerate(me.tech_applications)
                       if st == pages.RESEARCHED})]
    if names:
        lines.append(fill("info.tech.facts.same", names=", ".join(names)))
    return "\n".join(lines)


# HD EXTENSION ui_final: the Tech Review reads larger inside its unchanged
# boxes: list rows +10 %, facts +10 % up to text factor 1.10 (at 1.20 the five lines no longer fit their box: they keep the base size), description +14 % (text and line
# height together, `infobox.Box` steps down if a long text would not fit).
TECH_LIST_UP = 1.10
TECH_TEXT_UP = 1.10
TECH_BODY_UP = 1.14


def tech(screen, surface, me):
    groups = pages.tech_review(me, screen.tech_tab)
    totals = pages.tech_totals(screen.tech_tab)
    query = screen.search.value.strip().lower()
    items = []
    for gid, apps in groups:
        names = [(T(f"info.tech.app.{a}.name", "") or f"#{a}", a)
                 for a in apps]
        if query:
            names = [n for n in names if query in n[0].lower()]
            if not names:
                continue
        # a search shows what it finds, folded or not
        opened = bool(query) or gid not in screen.tech_closed
        items.append((T(f"info.tech.group.{gid}", "") or "", ("group", gid),
                      True, f"{len(apps)} / {totals.get(gid, len(apps))}",
                      opened))
        if opened:
            items += [(n, a, False) for n, a in names]
    if not items:
        items = [(T("info.tech.none", ""), None, True)]
    if screen.tech_app is None:
        screen.tech_app = next((i[1] for i in items
                                if isinstance(i[1], int)), None)
    screen.search.placeholder = T("info.tech.search", "")
    screen.search.render(surface, screen,
                         infodraw.R(screen, geom.TECH_SEARCH))
    infodraw.rows(surface, screen, "tech.list", geom.TECH_LIST, items,
                  screen.tech_app, size_mul=TECH_LIST_UP)
    title, body = pages.record(screen.tech_app) if screen.tech_app is not None \
        else ("", "")
    name = T(f"info.tech.app.{screen.tech_app}.name", "") \
        if screen.tech_app is not None else ""
    infodraw.text(surface, screen, "tech.name", geom.TECH_NAME, name or title,
                  "name", infodraw.HIGH, "center")
    infodraw.field(surface, screen, geom.TECH_PICTURE)
    # TRANSCRIBED (work order 196 F): the application's picture,
    # APP_PICS.LBX entry `id` at native (0x1B1, 0x73) (info.cpp:893, :1555),
    # extracted by the player (`infoart`); none drawn while it is absent.
    art = getattr(screen, "_art", None)
    pic = art.picture(screen.tech_app) if art is not None else None
    # HD EXTENSION `graphics_mods`: the picture is the chosen row's detail;
    # it turns to colour with the choice (the source itself when the mod is
    # off; `pic` is the art cache's stable surface, scaled after the mix)
    pic = infodraw.tone(screen, "info:%s" % screen.tech_app, pic)
    field = infodraw.R(screen, geom.TECH_PICTURE)
    inside = field.inflate(-6, -6)
    back = art.background_covering(inside.size) if art is not None else None
    if back is not None and pic is not None:
        # HD EXTENSION `tech_picture_background`: covers the field, cut to
        # its inside (the field's outline stays).
        keep = surface.get_clip()
        surface.set_clip(inside)
        surface.blit(back, back.get_rect(center=inside.center))
        surface.set_clip(keep)
    if pic is not None:
        nat_w = geom.TECH_PICTURE[2] - geom.TECH_PICTURE[0]
        nat_h = geom.TECH_PICTURE[3] - geom.TECH_PICTURE[1]
        if pic.get_width() > nat_w or pic.get_height() > nat_h:
            # HD EXTENSION `tech_picture_fit`: a picture painted larger than
            # the original's field is fitted whole, never stretched, into it
            # (the integer step would overrun the field).
            k = 0.94 * min(field.w / pic.get_width(),
                           field.h / pic.get_height())
            big = pygame.transform.smoothscale(
                pic, (max(1, round(pic.get_width() * k)),
                      max(1, round(pic.get_height() * k))))
        else:
            big = infodraw.nd.magnified(pic, screen.layout)
        surface.blit(big, big.get_rect(center=field.center))
    # HD EXTENSION `tech_review_facts`: the application's research field —
    # its cost, category, place on the category's ladder, the field before
    # it and the other applications of the field you have (`infofacts`).
    infodraw.text(surface, screen, "tech.facts", geom.TECH_FACTS,
                  _facts(me, screen.tech_app), size_key="status",
                  colour=infodraw.HIGH,
                  size_mul=TECH_TEXT_UP if fontscale.factor() <= 1.1 else 1.0)
    with lang.verbatim():          # the game's application text (WO 408)
        infodraw.text(surface, screen, f"tech.body.{screen.tech_app}",
                      geom.TECH_BODY, body, size_key="status",
                      colour=infodraw.READ, size_mul=TECH_BODY_UP)
    gsize = infodraw.group_size(screen, [
        (geom.tech_tab_rect(k), T(f"info.tech.tab.{key}", key))
        for k, key in enumerate(pages.TECH_TABS)])
    for k, key in enumerate(pages.TECH_TABS):
        infodraw.button(surface, screen, geom.tech_tab_rect(k),
                        T(f"info.tech.tab.{key}", key), k == screen.tech_tab,
                        group=gsize)

def races(screen, surface, me):
    n = int(getattr(screen._state, "num_players", 0) or 0) or 8
    order = pages.race_list(screen._players, screen._state.player_num, n,
                            previously=True)
    screen._race_total = len(order)
    if 4 * screen.race_page >= len(order):  # the list shrank: back to page 1
        screen.race_page = 0
    first = 4 * screen.race_page
    screen._race_shown = {}
    screen._race_rows = {}
    most = max([len(pages.trait_rows(screen._players[order[first + k]]))
                for k in range(4) if first + k < len(order)] or [0])
    for k in range(4):
        box = geom.RACE_PANELS[k]
        j = first + k
        if j >= len(order):
            infodraw.text(surface, screen, f"races.{k}", box,
                          (T("info.races.none", "") or "").replace("^", ""),
                          colour=infodraw.NORMAL)
            continue
        p = screen._players[order[j]]
        # HD EXTENSION `race_cards`: a card, not a box of words. Each race
        # in its own colour, as the original prints name and specials in
        # `_hist_graph_palettes[player]` (info.cpp:1683-1690) — the History
        # legend's stand-in, `infodraw.player_colour` (196 E3).
        colour = infodraw.player_colour(p)
        # the trait names are HD's mod texts, translated here; the race's
        # name is the game's own word (WO 408)
        words = [(f, ik, lang.tr(nm), lang.tr(val))
                 for f, ik, nm, val in pages.trait_rows(p)]
        tag = lang.tr(T("info.races.eliminated_tag", "ELIMINATED") or "")
        helps = [] if p.eliminated else pages.trait_help(p)    # :1719-1723
        helps = helps if helps else pages.trait_help(p)
        with lang.verbatim():
            screen._race_rows[k] = inforace.card(
                surface, screen, f"races.{k}", infodraw.field(
                    surface, screen, box), p, colour, bool(p.eliminated),
                words, tag, infodraw.px(screen, "skill"),
                int(infodraw.px(screen, "name") * 1.5), helps, most)
        if p.eliminated:
            screen._race_rows[k] = []
    if len(order) > 4:
        infodraw.button(surface, screen, geom.RACE_PAGE_BUTTON,
                        f"{screen.race_page + 1}/2")

def turns(screen, surface, me):
    """`Turn_Summary_Subscreen_`: the header "… as of SD: ê" with the
    stardate, then every message as `sprintf_msg_` rendered it (open fix
    32), each a "^" paragraph (info.cpp:1953-1995), or NO MESSAGES; an
    engine without the fix gets the notice."""
    block = getattr(screen._state, "info_screen", None)
    if block is None:
        infodraw.text(surface, screen, "turns", geom.TURNS_BOX,
                      T("info.turns.no_block", ""))
        return
    msgs = pages.messages(block)
    head = pages.year(T("info.turns.header", "") or "",
                      screen._state.stardate)
    body = "\n\n".join(m.replace("^", "").strip() for m in msgs) if msgs \
        else (T("info.turns.empty", "") or "")
    with lang.verbatim():          # the engine's messages (200 C)
        infodraw.text(surface, screen, "turns",
                      geom.TURNS_BOX, f"{head}\n\n{body}".strip())


def _fill(key, n):
    return lang.tr(T(key, "") or "").replace("{n}", str(n)).upper()


def reference(screen, surface, me):
    if screen.ref_mode == "index":
        # HD's own two rows: translated before the verbatim block below
        chart = infochart.words()
        hazards = lang.tr(T("info.reference.group.hazards", "") or "")
        with lang.verbatim():      # the game's words (200 C)
            # HD EXTENSION `reference_groups`: the planet chart's row stands
            # with the categories (it is a table to look things up in, not a
            # how-to), and two how-to rows are folded under one group row
            # (`inforef.HAZARDS`), so the lists are of one length. Nothing
            # of this is sent to the engine: the page is HD's own state.
            cats = [(label, ("cat", i), False)
                    for i, label in pages.categories()]
            cats.append((chart, ("howto", infochart.CHART),
                         False))
            how = []
            opened = "hazards" in screen.ref_open
            headed = False
            for t, i in pages.topics(screen._info, 15, sort=False):
                # the group row stands before the FIRST hazard topic there
                # is: a file with 223 and no 220 lost its topic (WO 428)
                if i in inforef.HAZARDS and not headed:
                    headed = True
                    how.append((hazards, ("group", "hazards"), True, None,
                                opened))
                if i in inforef.HAZARDS:
                    if opened:
                        how.append((t, ("howto", i), False, None, None, 1))
                    continue
                how.append((t, ("howto", i), False))
        for k, head in enumerate(("info.reference.categories",
                                  "info.reference.howto")):
            infodraw.head(surface, screen, geom.REFERENCE_HEADS[k],
                          T(head, "") or "",
                          _fill("info.reference.entries" if k == 0
                                else "info.reference.topics",
                                len(cats) if k == 0 else len(how)))
        with lang.verbatim():
            infodraw.rows(surface, screen, "ref.categories",
                          geom.REFERENCE_LISTS[0], cats,
                          icons=inforef.icon_for, reserve=infodraw.ART_H,
                          back=True)
            infodraw.rows(surface, screen, "ref.howto",
                          geom.REFERENCE_LISTS[1], how,
                          icons=inforef.icon_for, reserve=infodraw.ART_H,
                          back=True)
        infodraw.art_below(surface, screen, "ref.categories",
                           inforef.art("technology"))
        infodraw.art_below(surface, screen, "ref.howto", inforef.art("guide"))
        return
    back = geom.BACK_BUTTON
    if screen.ref_mode == "category":
        label = T(f"info.reference.category.{screen.ref_ix}", "") or ""
        infodraw.text(surface, screen, "ref.cat.head", geom.CATEGORY_HEAD,
                      (T("info.reference.category_prefix", "") or "")
                      + label, "name", infodraw.HIGH, "center",
                      size_mul=1.25)
        items = pages.topics(screen._info, screen.ref_ix)
        if screen.topic is None and items:
            screen.topic = items[0][1]
        title, body = pages.record(screen.topic) if screen.topic is not None \
            else ("", "")
        with lang.verbatim():      # the game's words (200 C)
            infodraw.rows(surface, screen, "ref.cat.list",
                          geom.CATEGORY_LIST,
                          [(t, i, False) for t, i in items], screen.topic,
                          back=True, marks=True, anchor=(0.0, 1.0))
            end = infodraw.prose(
                surface, screen, f"ref.cat.text.{screen.topic}",
                geom.CATEGORY_TEXT, "",
                given=infoprose.article_items(
                    title, body, inforef.CATEGORY_ICONS.get(screen.ref_ix)),
                picture=inforef.art("technology"), anchor=(1.0, 1.0),
                inset=0.7)
            infodraw.art_in(surface, screen, geom.CATEGORY_TEXT,
                            inforef.art("technology"), infodraw.HOWTO_ART_H,
                            key="ref:cat")   # one picture for every topic: no fade per topic
    elif screen.ref_ix == infochart.CHART:
        infodraw.text(surface, screen, "ref.howto.head", geom.HOWTO_HEAD,
                      (T("info.reference.howto_prefix", "") or "")
                      + infochart.title(), "name", infodraw.HIGH, "center")
        infochart.draw(surface, screen, geom.HOWTO_TEXT)
    else:
        title, body = pages.record(screen.ref_ix)
        struct = infoprose.structure(screen.ref_ix, T)   # HD's own words
        infodraw.text(surface, screen, "ref.howto.head", geom.HOWTO_HEAD,
                      (T("info.reference.howto_prefix", "") or "") + title,
                      "name", infodraw.HIGH, "center", size_mul=1.25)
        with lang.verbatim():      # the game's words (200 C)
            end = infodraw.prose(surface, screen,
                                 f"ref.howto.text.{screen.ref_ix}",
                                 geom.HOWTO_TEXT, body, struct,
                                 picture=inforef.art("guide"))
            infodraw.art_in(surface, screen, geom.HOWTO_TEXT,
                            inforef.art("guide"), infodraw.HOWTO_ART_H,
                            key="ref:howto")
    infodraw.button(surface, screen, back, T("info.reference.back", "BACK"))
