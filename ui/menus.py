"""Menu layout and drawing. core/app.py owns the state and input."""
from __future__ import annotations

import pygame

from config import GAME_TITLE
from core.bindings import ACTION_META
from core.collective import CURRENCY, ensure_shop, shop_offerings
from core.display import SIZE_CHOICES
from ui import chrome, hull_art, kit
from ui.chrome import HULL, PLATE, SIGNAL, STEEL, STEEL_HI, STEEL_LO, SWARM, mix
from ui.flex import center_box, row, stack

TEXT, MUTED, DIM = (238, 242, 239), (162, 174, 166), (110, 122, 114)
CRYSTAL = (190, 255, 210)
ALERT = (255, 120, 100)
_CURVES = {}


# --- layout ---

def _screen(size):
    return pygame.Rect(0, 0, *size)


def column(size):
    """Left-hand console shared by the main menu and run select."""
    w, h = size
    cw = min(460, max(380, w * 3 // 10))
    ch = min(570, h - 100)
    return pygame.Rect(max(60, w // 12), (h - ch) // 2, cw, ch)


def _console(size):
    c = column(size)
    return pygame.Rect(c.x, c.y + 150, c.w, c.h - 150 - 60)


def slot_rects(size):
    body = _console(size).inflate(-40, -40)
    body.y += 30
    body.h -= 30
    return stack(body, 3, min(84, (body.h - 24) // 3), gap=12)


def footer_rects(size):
    c = column(size)
    band = pygame.Rect(c.x, c.bottom - 44, c.w, 44)
    return {"settings": pygame.Rect(band.x, band.y, 180, 44), "devtools": pygame.Rect(band.right - 140, band.y, 140, 44)}


def run_select_rects(size):
    body = _console(size).inflate(-40, -40)
    body.y += 96
    body.h -= 96
    h = min(52, (body.h - 30) // 4)
    rows = stack(body, 4, h, gap=10)
    return dict(zip(("continue", "new", "collective", "back"), rows))


def collective_layout(size):
    panel = center_box(_screen(size), min(720, size[0] - 80), min(580, size[1] - 80))
    body = pygame.Rect(panel.x + 28, panel.y + 112, panel.w - 56, panel.h - 112 - 64)
    cards = stack(body, 3, (body.h - 24) // 3, gap=12)
    return {"panel": panel, "cards": cards, "close": pygame.Rect(panel.right - 128, panel.y + 26, 100, 34),
            "status": pygame.Rect(body.x, panel.bottom - 50, body.w, 28)}


def offer_layout(size, n=3):
    w, h = size
    panel = center_box(_screen(size), min(w - 80, max(1000, n * 290 + 80)), min(h - 80, 640))
    body = pygame.Rect(panel.x + 28, panel.y + 112, panel.w - 56, panel.h - 112 - 92)
    band = pygame.Rect(body.x, panel.bottom - 72, body.w, 46)
    back, reroll, comp = row(band, 3, gap=16)
    return {"panel": panel, "cards": row(body, max(1, n), gap=16),
            "actions": {"compile": comp, "reroll": reroll, "back": back}}


def pause_layout(size):
    panel = center_box(_screen(size), 440, 340)
    rows = stack(pygame.Rect(panel.x + 32, panel.y + 116, panel.w - 64, 200), 3, 50, gap=14)
    return {"panel": panel, "resume": rows[0], "settings": rows[1], "forfeit": rows[2]}


def settings_layout(size):
    w, h = size
    panel = center_box(_screen(size), min(940, w - 60), min(h - 60, 640))
    x, y, iw = panel.x + 28, panel.y + 112, panel.w - 56
    full = pygame.Rect(x, y, 220, 34)
    chips = row(pygame.Rect(full.right + 12, y, iw - 232, 34), len(SIZE_CHOICES), gap=8)
    top, bottom = y + 76, panel.bottom - 104
    per = (len(ACTION_META) + 1) // 2
    step = max(24, min(44, (bottom - top) // per))
    cols = row(pygame.Rect(x, top, iw, 10), 2, gap=16)
    rows = [(a, pygame.Rect(cols[i // per].x, top + (i % per) * step, cols[i // per].w, step - 6 if step > 28 else step - 2))
            for i, (a, _l) in enumerate(ACTION_META)]
    reset, back = row(pygame.Rect(x, panel.bottom - 66, iw, 42), 2, gap=16)
    return {"panel": panel, "fullscreen": full, "sizes": [(s, c) for (s, _l), c in zip(SIZE_CHOICES, chips)],
            "rows": rows, "actions": {"reset": reset, "back": back},
            "status": pygame.Rect(x, panel.bottom - 98, iw, 24)}


# --- widgets ---

def _hover(rect, live=True):
    return live and pygame.Rect(rect).collidepoint(pygame.mouse.get_pos())


def dim(surf, alpha=200):
    veil = chrome.cached(("veil", surf.get_size(), alpha), lambda: _veil(surf.get_size(), alpha))
    surf.blit(veil, (0, 0))


def _veil(size, alpha):
    v = pygame.Surface(size)
    v.fill((2, 3, 4))
    v.set_alpha(alpha)
    return v


def spaced(surf, s, pos, size, color, track=3, anchor="topleft"):
    f = kit.font(size, True)
    glyphs = [kit.render(f, ch, color) for ch in s]
    rect = pygame.Rect(0, 0, sum(g.get_width() + track for g in glyphs) - track, f.get_height())
    setattr(rect, anchor, pos)
    x = rect.x
    for g in glyphs:
        surf.blit(g, (x, rect.y))
        x += g.get_width() + track
    return rect


def button(surf, rect, label, kind="normal", enabled=True, live=True, size=17, note=None):
    rect = pygame.Rect(rect)
    hot = enabled and _hover(rect, live)
    accent = {"primary": SIGNAL, "danger": ALERT, "crystal": CRYSTAL, "on": SIGNAL}.get(kind, SIGNAL if hot else STEEL_HI)
    if not enabled:
        chrome.draw_button(surf, rect, (8, 11, 9), (38, 50, 42))
        color = DIM
    else:
        strong = kind in ("primary", "on")
        fill = mix(PLATE, accent, (0.26 if strong else 0.04) + (0.12 if hot else 0))
        edge = accent if strong or hot or kind == "danger" else STEEL
        chrome.draw_button(surf, rect, fill, edge, accent if strong or hot or kind in ("danger", "crystal") else None)
        color = (255, 255, 255) if strong or hot else TEXT
    if note:
        kit.text(surf, label, (rect.x + 20, rect.centery), size, color, True, "midleft")
        kit.text(surf, note, (rect.right - 16, rect.centery), 14, accent if enabled else DIM, anchor="midright")
    else:
        kit.text(surf, label, rect.center, size, color, True, "center", max_w=rect.w - 20)


def window(surf, panel, title, sub="", accent=SIGNAL, center=False):
    chrome.draw_panel(surf, panel, HULL, STEEL_HI, 22, True, 0 if center else (95 if sub else 74))
    if center:
        t = spaced(surf, title, (panel.centerx, panel.y + 28), 30, TEXT, 5, "midtop")
        chrome.draw_conduit(surf, panel.centerx - 80, t.bottom + 10, 160, accent)
        kit.text(surf, sub, (panel.centerx, t.bottom + 24), 14, MUTED, anchor="midtop", max_w=panel.w - 40)
        return
    t = spaced(surf, title, (panel.x + 30, panel.y + 22), 28, TEXT, 4)
    kit.text(surf, sub, (panel.x + 30, t.bottom + 6), 15, MUTED, max_w=panel.w - 60)
    chrome.draw_conduit(surf, panel.x + 28, panel.y + 94 if sub else t.bottom + 14, panel.w - 56, accent)


def section(surf, label, pos, w, color=MUTED):
    t = spaced(surf, label, pos, 13, color, 2)
    chrome.draw_conduit(surf, t.right + 12, t.centery, pos[0] + w - t.right - 12, mix(SIGNAL, HULL, 0.3))


def _live(app):
    return not (app.settings_open or app.collective_open or app.sort_offer_open or getattr(app.devtools, "open", False))


def _shell(app, surf, kicker, title, sub):
    surf.blit(hull_art.backdrop(surf.get_size()), (0, 0))
    c = column(surf.get_size())
    if kicker:
        spaced(surf, kicker, (c.x + 4, c.y + 6), 14, SWARM, 4)
    size = 46
    while size > 16 and (kit.font(size, True).size(title)[0] + 3 * len(title)) > c.w:
        size -= 2
    if sub:
        t = spaced(surf, title, (c.x + 2, c.y + 34), size, (240, 244, 244), 3)
        kit.text(surf, sub, (c.x + 4, t.bottom + 30), 15, MUTED)
    else:
        t = spaced(surf, title, (c.x + 2, c.y + 104), size, (240, 244, 244), 3, "bottomleft")
    chrome.draw_conduit(surf, c.x + 4, t.bottom + 14, c.w - 8, SWARM)
    chrome.draw_panel(surf, _console(surf.get_size()), HULL, STEEL_HI, 20, True)
    return c


def _plural(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


# --- screens ---

def draw_main(app, surf):
    size, live = surf.get_size(), _live(app)
    _shell(app, surf, "", GAME_TITLE.upper(), "")
    body = _console(size).inflate(-40, -40)
    section(surf, "SELECT SAVE SLOT", (body.x, body.y + 2), body.w)
    for i, r in enumerate(slot_rects(size)):
        p = app.save_store.profile(i)
        ckpt = app.save_store.checkpoints.get(i) if app.save_store.has_checkpoint(i) else None
        fresh = not (p.runs_played or p.dilithium or p.unlock_ids or ckpt)
        hot = _hover(r, live)
        chrome.draw_box(surf, r, mix(PLATE, SIGNAL, 0.16) if hot else PLATE, SIGNAL if hot else STEEL, 2 if hot else 1, 10)
        bay = pygame.Rect(r.x + 10, r.y + 10, 52, r.h - 20)
        chrome.draw_box(surf, bay, (4, 6, 5), STEEL_LO, 1, 6)
        kit.text(surf, f"0{i + 1}", bay.center, 22, SIGNAL if hot else (DIM if fresh else STEEL_HI), True, "center")
        x = bay.right + 16
        kit.text(surf, f"Slot {i + 1}", (x, r.centery - 20), 19, TEXT, True)
        info = "Empty slot" if fresh else f"{_plural(p.runs_played, 'run')} · {_plural(p.runs_won, 'win')} · {p.dilithium} {CURRENCY}"
        kit.text(surf, info, (x, r.centery + 6), 14, MUTED, max_w=r.right - x - 12)
        if ckpt:
            kit.text(surf, f"WAVE {ckpt.wave_number} SAVED", (r.right - 14, r.centery - 17), 13, SWARM, True, "topright")
    f = footer_rects(size)
    button(surf, f["settings"], "Settings", live=live)
    button(surf, f["devtools"], "Dev Tools", live=live, size=14)


def draw_run_select(app, surf):
    size, live = surf.get_size(), _live(app)
    _shell(app, surf, GAME_TITLE.upper(), "RUN SELECT", f"Save slot {app.slot + 1}")
    p = app.save_store.profile(app.slot)
    body = _console(size).inflate(-40, -40)
    stats = (("RUNS", p.runs_played, TEXT), ("WINS", p.runs_won, TEXT), ("UNLOCKS", len(p.unlock_ids or []), TEXT),
             (CURRENCY.upper(), p.dilithium, CRYSTAL))
    for r, (label, val, col) in zip(row(pygame.Rect(body.x, body.y, body.w, 76), 4, gap=8), stats):
        chrome.draw_box(surf, r, (4, 6, 5), STEEL_LO, 1, 6)
        kit.text(surf, val, (r.centerx, r.y + 14), 24, col, True, "midtop", max_w=r.w - 8)
        kit.text(surf, label, (r.centerx, r.bottom - 24), 12, MUTED, anchor="midtop", max_w=r.w - 6)
    rs = run_select_rects(size)
    can = app.save_store.has_checkpoint(app.slot)
    ckpt = app.save_store.checkpoints.get(app.slot)
    button(surf, rs["continue"], "Continue", "primary", can, live, note=f"Wave {ckpt.wave_number}" if can and ckpt else "No saved run")
    button(surf, rs["new"], "New Run", "normal" if can else "primary", live=live, note="Pick a directive")
    button(surf, rs["collective"], "Collective", "crystal", live=live, note=f"{p.dilithium} {CURRENCY}")
    button(surf, rs["back"], "Back", live=live, note=" ")
    button(surf, footer_rects(size)["devtools"], "Dev Tools", live=live, size=14)


def pressure_curve(name, bars=20):
    """Typical enemy strength per stretch of a run, from fixed sample seeds so the live run stays hidden."""
    if name in _CURVES:
        return _CURVES[name]
    from core.sort_orchestrator import SortOrchestrator
    total, count = [0.0] * bars, [0] * bars
    try:
        for seed in (101, 202, 303):
            waves = SortOrchestrator.create(seed=seed, directive_name=name).remaining
            for i, wave in enumerate(waves):
                b = min(bars - 1, i * bars // len(waves))
                total[b] += sum(d.power for d in wave)
                count[b] += len(wave)
        total = [t / c if c else 0.0 for t, c in zip(total, count)]
    except Exception:
        total = []
    _CURVES[name] = total
    return total


def _curve(surf, area, name, scale, on):
    data = pressure_curve(name)
    chrome.draw_box(surf, area, (9, 11, 11), STEEL_LO, 1, 6)
    kit.text(surf, "ENEMY STRENGTH", (area.x + 10, area.y + 8), 11, MUTED, True, max_w=area.w - 20)
    plot = pygame.Rect(area.x + 10, area.y + 30, area.w - 20, area.h - 56)
    if not data or plot.h < 10:
        return
    for q in (1, 2, 3):
        surf.fill((24, 28, 30), (plot.x, plot.y + plot.h * q // 4, plot.w, 1))
    for cell, v in zip(row(plot, len(data), gap=2), data):
        lo, hi = scale
        k = 0.12 + 0.88 * (v - lo) / max(1e-6, hi - lo)
        h = max(2, int(plot.h * k))
        col = mix((30, 110, 70), SWARM, k) if on else mix((50, 62, 60), (130, 160, 145), k)
        surf.fill(col, (cell.x, plot.bottom - h, cell.w, h))
        surf.fill(mix(col, (255, 255, 255), 0.4), (cell.x, plot.bottom - h, cell.w, 2))
    kit.text(surf, "EARLY", (plot.x, plot.bottom + 7), 11, DIM)
    kit.text(surf, "LATE", (plot.right, plot.bottom + 7), 11, DIM, anchor="topright")


def draw_offer(app, surf):
    from core.run_setup import DIRECTIVE_BLURBS, MODIFIER_DEFS
    from core.sort_directives import get_directive
    offer = app.sort_offer
    L = offer_layout(surf.get_size(), len(offer.directives))
    dim(surf, 215)
    mods = [MODIFIER_DEFS[m] for m in offer.modifier_ids if m in MODIFIER_DEFS]
    mod_line = " · ".join(f"{m['name']} ({m['desc']})" if m.get("desc") else m["name"] for m in mods) or "none"
    window(surf, L["panel"], "SORT DIRECTIVE", f"Choose how the swarm is ordered.   Modifiers: {mod_line}", SWARM)
    vals = [v for n in offer.directives for v in pressure_curve(n)] or [0, 1]
    peak = (min(vals), max(vals))
    for i, (name, r) in enumerate(zip(offer.directives, L["cards"])):
        on, hot = i == offer.selected, _hover(r)
        chrome.draw_box(surf, r, mix(PLATE, SWARM, 0.1) if on else (PLATE if hot else (13, 17, 14)),
                        SWARM if on else (STEEL_HI if hot else STEEL_LO), 2 if on or hot else 1, 14)
        inner = r.inflate(-32, -32)
        kit.text(surf, f"DIRECTIVE {i + 1:02d}", inner.topleft, 12, SWARM if on else DIM, True)
        label = get_directive(name).display_name
        size = 22 if inner.w > 220 else 18
        y = kit.para(surf, label, (inner.x, inner.y + 24), inner.w, size, TEXT, True, lh=size + 5, max_lines=2)
        y = max(y, inner.y + 24 + (size + 5) * (1 if inner.w > 260 else 2))
        kit.para(surf, DIRECTIVE_BLURBS.get(name, ""), (inner.x, y + 8), inner.w, 15, (196, 206, 199), lh=20, max_lines=3)
        top = y + 8 + 70
        _curve(surf, pygame.Rect(inner.x, top, inner.w, max(60, inner.bottom - 40 - top)), name, peak, on)
        tag = pygame.Rect(inner.x, inner.bottom - 26, inner.w, 26)
        if on:
            chrome.draw_box(surf, tag, SWARM, None, 0, 5)
        kit.text(surf, "SELECTED" if on else "SELECT", tag.center, 14, (6, 20, 10) if on else MUTED, True, "center")
    a = L["actions"]
    left = int(getattr(app, "compile_rerolls_left", 0) or 0)
    button(surf, a["back"], "Back")
    button(surf, a["reroll"], f"Reroll ({left})" if left else "Reroll locked", enabled=left > 0)
    button(surf, a["compile"], "Compile", "primary")


def draw_collective(app, surf):
    L = collective_layout(surf.get_size())
    dim(surf, 215)
    profile = app.save_store.profile(app.slot)
    window(surf, L["panel"], "COLLECTIVE", f"{profile.dilithium} {CURRENCY}  ·  {len(profile.unlock_ids or [])} owned  ·  applies on your next New Run", CRYSTAL)
    button(surf, L["close"], "Close", size=14)
    ensure_shop(profile)
    closed = list(getattr(profile, "shop_closed", None) or [False, False, False])
    for i, (card, r) in enumerate(zip(shop_offerings(profile), L["cards"])):
        sold = bool(i < len(closed) and closed[i])
        can = bool(card) and not sold and profile.dilithium >= card["cost"]
        hot = can and _hover(r)
        edge = STEEL if sold else SIGNAL if can else STEEL_LO
        chrome.draw_box(surf, r, mix(PLATE, edge, 0.18 if hot else 0.08) if can or sold else (13, 17, 14), edge, 2 if can else 1, 12)
        if not card:
            kit.text(surf, "Empty", r.center, 16, DIM, anchor="center")
            continue
        price = pygame.Rect(r.right - 150, r.y + 14, 134, r.h - 28)
        chrome.draw_box(surf, price, (4, 6, 5), mix(edge, HULL, 0.4), 1, 6)
        if sold:
            kit.text(surf, "SOLD", price.center, 20, STEEL_HI, True, "center")
        else:
            kit.text(surf, card["cost"], (price.centerx, price.centery - 10), 26, CRYSTAL if can else ALERT, True, "center")
            kit.text(surf, CURRENCY, (price.centerx, price.centery + 16), 13, MUTED, anchor="center")
        x, w = r.x + 22, price.x - r.x - 40
        kit.text(surf, card["name"], (x, r.y + 16), 20, TEXT, True, max_w=w)
        kit.para(surf, card["blurb"], (x, r.y + 46), w, 15, (200, 210, 203), lh=19, max_lines=2)
        kit.text(surf, "Refreshes after this run" if sold else card["effect"], (x, r.bottom - 28), 13,
                 STEEL_HI if sold else (146, 160, 151), max_w=w)
    if app.collective_status:
        kit.text(surf, app.collective_status, L["status"].center, 15, TEXT, True, "center", max_w=L["status"].w)


def draw_pause(app, surf, size):
    L = pause_layout(size)
    live = not app.settings_open
    dim(surf, 200)
    window(surf, L["panel"], "PAUSED", f"Wave {getattr(app.game, 'round_num', '')}  ·  game frozen", center=True)
    button(surf, L["resume"], "Resume", "primary", live=live)
    button(surf, L["settings"], "Settings", live=live)
    button(surf, L["forfeit"], "Forfeit run", "danger", live=live)


def draw_settings(app, surf, size):
    L = settings_layout(size)
    dim(surf, 220)
    p = L["panel"]
    window(surf, p, "SETTINGS", "Display mode and key bindings")
    full = bool(app.display.fullscreen)
    button(surf, L["fullscreen"], "Fullscreen ON" if full else "Fullscreen OFF", "on" if full else "normal", size=14)
    names = dict(SIZE_CHOICES)
    for sid, r in L["sizes"]:
        button(surf, r, names.get(sid, sid), "on" if not full and app.display.size == sid else "normal", size=14)
    first = L["rows"][0][1]
    section(surf, "KEY BINDINGS  ·  CLICK TO REBIND", (first.x, first.y - 26), p.w - 56)
    labels = dict(ACTION_META)
    for action, r in L["rows"]:
        on, hot = action == app.settings_listening, _hover(r)
        chrome.draw_box(surf, r, mix(PLATE, SIGNAL, 0.25) if on else (mix(PLATE, STEEL, 0.15) if hot else PLATE),
                        SIGNAL if on else STEEL_LO, 2 if on else 1, 5)
        kit.text(surf, labels.get(action, action), (r.x + 14, r.centery), 15, TEXT, anchor="midleft", max_w=r.w - 150)
        bound = app.bindings.key_for(action)
        cap = pygame.Rect(r.right - 124, r.y + 4, 116, r.h - 8)
        chrome.draw_box(surf, cap, (4, 6, 5), SIGNAL if on else STEEL, 1, 4)
        kit.text(surf, "PRESS KEY" if on else (bound.upper() if bound else "UNBOUND"), cap.center, 13,
                 SIGNAL if on else (TEXT if bound else ALERT), True, "center", max_w=cap.w - 8)
    if app.settings_status:
        kit.text(surf, app.settings_status, L["status"].center, 15, SIGNAL, True, "center", max_w=L["status"].w)
    button(surf, L["actions"]["reset"], "Reset defaults")
    button(surf, L["actions"]["back"], "Back", "primary")


def draw_game_over(r):
    g, surf = r.game, r.screen
    reason = getattr(g, "run_over_reason", None) or "defeat"
    title, color, sub = {
        "defeat": ("RUN FAILED", (255, 90, 90), "The swarm reached the core."),
        "victory": ("SORT COMPLETE", (100, 255, 140), "The circuit held."),
        "forfeit": ("RUN FORFEIT", (255, 180, 80), "You withdrew from the run."),
    }.get(reason, ("RUN FAILED", (255, 90, 90), "The swarm reached the core."))
    dim(surf, 200)
    p = center_box(pygame.Rect(0, 0, r.WIDTH, r.HEIGHT), 600, 360)
    chrome.draw_panel(surf, p, HULL, mix(STEEL_HI, color, 0.5), 24, True)
    t = spaced(surf, title, (p.centerx, p.y + 44), 44, color, 4, "midtop")
    chrome.draw_conduit(surf, p.centerx - 140, t.bottom + 14, 280, color)
    kit.text(surf, sub, (p.centerx, t.bottom + 32), 16, MUTED, anchor="midtop")
    setup = getattr(g, "run_setup", None)
    stats = [("WAVE", getattr(g, "final_wave", g.round_num), TEXT), ("GOLD", f"${getattr(g, 'final_gold', g.gold)}", kit.GOLD),
             ("TOWERS", len(getattr(g, "towers", []) or []), TEXT)]
    for cell, (label, val, col) in zip(row(pygame.Rect(p.x + 50, p.y + 170, p.w - 100, 80), 3, gap=12), stats):
        chrome.draw_box(surf, cell, (4, 6, 5), STEEL_LO, 1, 8)
        kit.text(surf, val, (cell.centerx, cell.y + 14), 28, col, True, "midtop")
        kit.text(surf, label, (cell.centerx, cell.bottom - 24), 13, MUTED, anchor="midtop")
    if setup is not None and not getattr(setup, "directive_hidden", True):
        from core.sort_directives import get_directive
        try:
            name = get_directive(setup.directive_name).display_name
            kit.text(surf, f"Directive: {name}", (p.centerx, p.y + 268), 14, MUTED, anchor="midtop")
        except Exception:
            pass
    kit.text(surf, "Click anywhere to return to run select", (p.centerx, p.bottom - 48), 16, TEXT, True, "midtop")
