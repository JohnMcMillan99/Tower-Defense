"""Core panel and Round Guide drawing. Hit rects come from ui/layout.py."""
from __future__ import annotations

import math
import re

import pygame

from config import HUD_CONFIG
from ui import chrome, kit
from ui.flex import row
from ui.glyphs import blit_glyph, ordered_composition_names

ON_FILL, ON_EDGE = chrome.SIGNAL_FILL, chrome.SIGNAL
OFF_FILL = chrome.PLATE
TELL = (220, 150, 120)
RESIST, WEAK = (255, 130, 110), (235, 250, 255)
GROUPS = {"Assimilators": "Assimilators", "Others": "Other enemies", "Adapted": "All enemies"}


def toggle(surf, rect, label, on):
    kit.box(surf, rect, ON_FILL if on else OFF_FILL, ON_EDGE if on else kit.EDGE, 2 if on else 1, 5)
    lamp = (rect.x + 7, rect.centery - 4, 6, 8)
    pygame.draw.rect(surf, chrome.SIGNAL if on else (104, 120, 110), lamp, 0 if on else 1)
    kit.text(surf, label, (rect.centerx + 6, rect.centery), 12, kit.TEXT if on else kit.MUTED, on, "center")


def button(surf, rect, label):
    kit.box(surf, rect, OFF_FILL, kit.EDGE, 1, 5)
    kit.text(surf, label, rect.center, 12, kit.TEXT, anchor="center")


def draw_reroll(r, rect, cost):
    """Square reroll control: a broken ring with an arrowhead, the key, and the price."""
    surf = r.screen
    ok = r.game.gold >= cost
    col = chrome.SIGNAL if ok else (104, 120, 110)
    chrome.draw_box(surf, rect, chrome.PLATE, col if ok else chrome.STEEL_LO, 2, 8)
    rad = 14
    cx, cy = rect.centerx, rect.centery - 12
    pts = [(cx + rad * math.cos(a), cy + rad * math.sin(a)) for a in (math.radians(d) for d in range(-40, 250, 15))]
    pygame.draw.lines(surf, col, False, pts, 3)
    ex, ey = pts[0]
    pygame.draw.polygon(surf, col, [(ex + 5, ey + 6), (ex - 6, ey + 3), (ex + 3, ey - 7)])
    kit.text(surf, "R", (cx, cy), 13, kit.TEXT, True, "center")
    kit.text(surf, f"${cost}", (cx, cy + 22), 15, kit.GOLD if ok else kit.DANGER, True, "midtop")


def draw_core(r):
    L, surf, game = r.layout, r.screen, r.game
    r._hud_panel(L.core_rail_rect(), r.PANEL_BG, "CORE")
    stats = (("GOLD", f"${game.gold}", kit.GOLD), ("LIVES", game.lives, kit.DANGER), ("WAVE", game.round_num, kit.TEXT))
    for rect, (label, value, color) in zip(L.core_stat_rects(), stats):
        kit.box(surf, rect, kit.WELL, chrome.STEEL_LO, 1)
        surf.fill(chrome.mix(color, kit.WELL, 0.45), (rect.x + 4, rect.bottom - 4, rect.w - 14, 2))
        kit.text(surf, label, (rect.centerx, rect.y + 6), 12, kit.MUTED, anchor="midtop")
        size = 22
        while size > 12 and kit.font(size, True).size(str(value))[0] > rect.w - 8:
            size -= 2
        kit.text(surf, value, (rect.centerx, rect.y + 35), size, color, True, "center")

    show_spl = L.show_spl(game)
    if show_spl:
        x = L.core_xp_rect()
        kit.text(surf, f"Shop level {game.shop_power_level}", x.topleft, 12, kit.MUTED)
        kit.text(surf, f"{game.xp}/{game.xp_to_next} XP", x.topright, 12, kit.MUTED, anchor="topright")
        kit.bar(surf, (x.x, x.y + 18, x.w, 6), game.xp / game.xp_to_next if game.xp_to_next > 0 else 0, chrome.SIGNAL)

    menu, nxt, auto = L.panel_control_rects(show_spl=show_spl)
    if getattr(game, "wave_active", False):
        kit.box(surf, nxt, (10, 28, 17), (40, 120, 70), 2, 9)
        kit.text(surf, f"Wave {game.round_num} in progress", nxt.center, 15, (150, 220, 175), True, "center")
    else:
        kit.box(surf, nxt, (22, 120, 62), (150, 250, 180), 2, 9)
        for i in range(3):
            x0 = nxt.right - 34 + i * 8
            pygame.draw.polygon(surf, (60, 180, 105), [(x0, nxt.bottom - 8), (x0 + 4, nxt.bottom - 8), (x0 + 10, nxt.y + 8), (x0 + 6, nxt.y + 8)])
        label = kit.text(surf, f"Start wave {game.round_num}", (nxt.centerx + 10, nxt.centery), 17, (255, 255, 255), True, "center")
        ax, ay = label.x - 20, nxt.centery
        pygame.draw.polygon(surf, (255, 255, 255), [(ax, ay - 8), (ax, ay + 8), (ax + 12, ay)])

    speed = float(getattr(game, "sim_speed", 1.0) or 1.0)
    for label, rect, choice in zip(("0.5x", "1x", "1.5x"), L.speed_button_rects(show_spl=show_spl), (0.5, 1.0, 1.5)):
        toggle(surf, rect, label, abs(speed - choice) < 0.01)
    hud = L.hud_toggle_rects()
    for key, label, cfg in (("bars", "HP", "enemy_health_bars"), ("names", "Name", "enemy_names"), ("pops", "DMG", "damage_numbers")):
        toggle(surf, hud[key], label, bool(HUD_CONFIG.get(cfg, True)))
    toggle(surf, L.radius_toggle_rect(show_spl=show_spl), "Range", bool(getattr(game, "show_tower_radius", False)))
    toggle(surf, auto, "Auto", bool(game.auto_mode))
    toggle(surf, L.stats_toggle_rect(), "Stats", game.tower_stats_open)
    button(surf, menu, "Menu")


# --- Round Guide data ---

def wave_mix(entry):
    """[(type, percent or None)] allowed by this entry's intel fog."""
    comp = entry.get("composition") or {}
    names = ordered_composition_names(comp)
    if not (entry.get("show_types") and names):
        return []
    total = float(sum(comp.values()))
    if not entry.get("show_percents") or total <= 0:
        return [(n, None) for n in names]
    return [(n, int(round(100.0 * comp[n] / total))) for n in names]


def parse_tell(tell):
    """[(group, [(label, lineage or None, percent, is_speed)])], or None when the text has another form."""
    groups = []
    for part in (tell or "").split(" · "):
        m = re.match(r"(\w+): (.*)", part)
        if m:
            if m.group(1) not in GROUPS:
                return None
            groups.append((GROUPS[m.group(1)], []))
            part = m.group(2)
        if not groups:
            groups.append(("Assimilators", []))
        speed = re.fullmatch(r"\+(\d+)% spd", part)
        hit = re.fullmatch(r"(?:tuned )?([\w ]+?) ([+-]\d+)%", part)
        if speed:
            groups[-1][1].append(("Enemy speed", None, int(speed.group(1)), True))
        elif hit:
            name = hit.group(1)
            tag = None if name in ("other lines", "hybrids") else name
            groups[-1][1].append((name.capitalize(), tag, int(hit.group(2)), False))
        else:
            return None
    return groups


def _next_note(preview):
    if "adaptation_tell_next" not in preview:
        return None, ""
    tell, nxt = preview.get("adaptation_tell") or "", preview.get("adaptation_tell_next") or ""
    if not nxt:
        return "Next: no adapt", ""
    if nxt == tell:
        return "Next: same", ""
    return "Next:", "Next: " + nxt.split(" · Others:")[0]


def loot_text(preview):
    loot = preview.get("loot") or {}
    n = loot.get("waves", 0)
    name = "Boss" if loot.get("kind") == "boss" else "Mini-boss"
    out = f"{name} draft this wave" if n == 0 else f"{name} draft in {n} wave{'s' if n != 1 else ''}"
    if preview.get("bag_pressure"):
        out += " · bag full"
    elif preview.get("loot_misses"):
        out += f" · miss {preview['loot_misses']}"
    return out


def guide_tooltip(preview):
    out = [str(preview.get("directive_hint") or "???")]
    if preview.get("directive_blurb"):
        out.append(preview["directive_blurb"])
    for entry in (preview.get("waves") or [])[:3]:
        mix = ", ".join(n if p is None else f"{n} {p}%" for n, p in wave_mix(entry)) or "???"
        out.append(f"W{entry.get('wave', '?')} ({entry.get('count', 0)}): {mix}")
    if preview.get("adaptation_tell"):
        out.append(preview["adaptation_tell"])
    note, full = _next_note(preview)
    if note:
        out.append(full or note)
    return out


# --- Round Guide drawing ---

def draw_guide(r):
    """Identity, then waves, loot, and adaptation. Returns the drawn rect."""
    room = r.layout.round_guide_rect()
    wm = getattr(r.game, "wave_manager", None)
    preview = wm.preview_upcoming() if wm else None
    r._guide_preview = preview
    if not preview:
        rect = pygame.Rect(room.x, room.y, room.w, r.layout.GUIDE_H)
        chrome.draw_panel(r.screen, rect, chrome.HULL)
        return rect
    layer = getattr(r, "_guide_layer", None)
    if layer is None or layer.get_size() != room.size:
        layer = r._guide_layer = pygame.Surface(room.size)
    layer.blit(chrome.texture(room.size), (0, 0))
    used = _guide_body(r, layer, preview, room.w, room.h, False)
    if used is None:
        layer.blit(chrome.texture(room.size), (0, 0))
        used = _guide_body(r, layer, preview, room.w, room.h, True)
    rect = pygame.Rect(room.x, room.y, room.w, min(room.h, max(used, 80)))
    chrome.draw_panel(r.screen, rect, chrome.HULL)
    inner = pygame.Rect(6, 6, rect.w - 12, rect.h - 12)
    r.screen.blit(layer, (rect.x + 6, rect.y + 6), inner)
    return rect


def _guide_body(r, s, pv, W, H, compact):
    x, w, y = 12, W - 24, 8 if compact else 12
    foot = 30 if compact else 36
    limit = H - foot - 8
    gap = 5 if compact else 10

    hint = str(pv.get("directive_hint") or "???")
    y = kit.para(s, hint, (x, y), w, 14 if compact else 16, kit.MUTED if hint == "???" else (140, 200, 160),
                 True, max_lines=1 if compact else 2)
    blurb = pv.get("directive_blurb") or ""
    if blurb and (H >= 300 or hint == "???"):
        y = kit.para(s, blurb, (x, y + 1), w, 12 if compact else 13, kit.MUTED, lh=15 if compact else 17,
                     max_lines=2 if compact else 3)
    mods = pv.get("modifier_labels") or []
    if mods:
        kit.text(s, "+" + " · ".join(m.split()[0] for m in mods), (x, y + 1), 12, (200, 214, 205), max_w=w)
        y += 16
    y += gap
    if not compact:
        t = kit.text(s, "UPCOMING WAVES", (x, y), 12, kit.MUTED, True)
        chrome.draw_conduit(s, t.right + 10, t.centery, x + w - t.right - 10, chrome.SWARM)
        y += 19

    waves = (pv.get("waves") or [])[:3]
    loot_h = 20 if compact else 24
    pip_h = 20 if compact else 28
    if waves:
        y = _lead_wave(s, waves[0], x, y, w, compact)
    for entry in waves[1:]:
        _pip_wave(s, entry, x, y, w, pip_h)
        y += pip_h
    y += 2 if compact else 6

    warn = pv.get("bag_pressure")
    rect = kit.box(s, (x - 4, y, w + 8, loot_h), (60, 30, 36) if warn else (12, 44, 25),
                   (200, 90, 90) if warn else (50, 170, 95), 1, 5)
    msg = loot_text(pv)
    if kit.font(12, True).size(msg)[0] > rect.w - 8:
        msg = msg.replace(" draft", "").replace(" waves", "").replace(" wave", "")
    kit.text(s, msg, rect.center, 12, (255, 190, 180) if warn else (190, 250, 208), True, "center", max_w=rect.w - 8)
    y += loot_h + gap

    if not compact and y > limit:
        return None
    y = _adaptation(r, s, pv, x, y, w, limit, compact)
    if y is None:
        return None

    y = min(y + (2 if compact else 6), H - foot - 8)
    intel, top = pv.get("intel", 0), max(1, pv.get("intel_max", 100))
    conf = int(round(100 * pv.get("confidence", 0)))
    right = f"{conf}% conf." + (" · noise" if pv.get("egrem_noise") else "")
    rr = kit.text(s, right, (x + w, y), 12, (230, 170, 110) if pv.get("egrem_noise") else kit.MUTED, anchor="topright")
    left = f"Intel {intel}/{top} · {pv.get('tier_label', 'Contact')}"
    if kit.font(12).size(left)[0] > rr.x - x - 6:
        left = f"{intel}/{top} {pv.get('tier_label', 'Contact')}"
    kit.text(s, left, (x, y), 12, (190, 204, 195), max_w=rr.x - x - 4)
    kit.bar(s, (x, y + 17, w, 5), intel / top, chrome.SIGNAL)
    return y + foot - 4


def _wave_name(entry, short=False):
    n = entry.get("wave", "?")
    event = entry.get("kind") == "event"
    name = (f"E{n}" if event else f"W{n}") if short else (f"Event {n}" if event else f"Wave {n}")
    return name + (" *" if entry.get("loot") else "")


def _lead_wave(s, entry, x, y, w, compact):
    mix = wave_mix(entry)
    pct = any(p is not None for _n, p in mix)
    count = entry.get("count", 0)
    if compact:
        rect = kit.box(s, (x - 4, y, w + 8, 46 if pct else 40), chrome.PLATE, chrome.STEEL_LO, 1)
        kit.text(s, _wave_name(entry, True), (x + 4, rect.y + 5), 13, kit.TEXT, True)
        kit.text(s, f"x{count}", (x + 4, rect.y + 22), 12, kit.MUTED)
        area = pygame.Rect(x + 50, rect.y + 3, w - 50, rect.h - 6)
        if not mix:
            kit.text(s, "??? more intel", (area.centerx, area.centery), 12, kit.MUTED, anchor="center")
        for cell, (n, p) in zip(row(area, len(mix), gap=0), mix):
            size = 24 if pct else 30
            blit_glyph(s, n, pygame.Rect(cell.centerx - size // 2, cell.y + (0 if pct else 2), size, size), 0, "center")
            if p is not None:
                kit.text(s, f"{p}%", (cell.centerx, cell.y + 25), 11, kit.MUTED, anchor="midtop")
        return rect.bottom + 4
    h = (92 if pct else 76) if mix else 62
    rect = kit.box(s, (x - 4, y, w + 8, h), chrome.PLATE, chrome.STEEL_LO, 1)
    kit.text(s, _wave_name(entry), (x + 6, y + 8), 15, kit.TEXT, True)
    kit.text(s, f"{count} enem{'y' if count == 1 else 'ies'}", (x + w - 6, y + 9), 13, kit.TEXT, anchor="topright")
    if not mix:
        kit.text(s, "???  more intel reveals types", (rect.centerx, y + 36), 12, kit.MUTED, anchor="midtop")
    for cell, (n, p) in zip(row(pygame.Rect(x, y + 32, w, 56), len(mix), gap=2), mix):
        blit_glyph(s, n, pygame.Rect(cell.centerx - 17, cell.y, 34, 34), 0, "center")
        if p is not None:
            kit.text(s, f"{p}%", (cell.centerx, cell.y + 38), 13, kit.MUTED, anchor="midtop")
    return rect.bottom + 8


def _pip_wave(s, entry, x, y, w, h):
    cy = y + h // 2
    kit.text(s, _wave_name(entry, True), (x + 4, cy), 13, kit.TEXT, True, "midleft")
    kit.text(s, f"x{entry.get('count', 0)}", (x + 56, cy), 12, kit.MUTED, anchor="midleft")
    mix = wave_mix(entry)
    if not mix:
        kit.text(s, "???", (x + w - 4, cy), 12, kit.MUTED, anchor="midright")
    size = h - 2
    stepw = min(size + 6, (w - 96) // max(1, len(mix)))
    for j, (n, _p) in enumerate(mix):
        blit_glyph(s, n, pygame.Rect(x + w - (len(mix) - j) * stepw, y + 1, size, size), 0, "center")


def _adaptation(r, s, pv, x, y, w, limit, compact):
    tell = pv.get("adaptation_tell") or ""
    note, full = _next_note(pv)
    if not tell and not note:
        return y
    groups = parse_tell(tell) if tell else []
    f = kit.font(12)
    next_rows = len(kit.lines(f, full, w)) if full else 0
    need = 18 + sum(17 + 18 * len(rows) for _g, rows in groups or []) + next_rows * 15
    if groups is not None and not compact and y + need <= limit:
        kit.text(s, "ADAPTATION", (x, y), 12, kit.MUTED, True)
        if note and not full:
            kit.text(s, note, (x + w, y), 12, kit.MUTED, anchor="topright")
        y += 18
        for group, rows in groups:
            kit.text(s, group, (x, y), 12, TELL)
            y += 17
            for label, tag, val, is_speed in rows:
                _adapt_row(r, s, x, y, w, label, tag, val, is_speed)
                y += 18
        return kit.para(s, full, (x, y + 2), w, 12, TELL, lh=15) if full else y
    if not compact and (groups is not None or y + 15 * len(kit.lines(f, tell, w)) > limit):
        return None
    # Short on room: wrapped text, with the full version on hover.
    room = max(0, (limit - y) // 15)
    if room == 0:
        return y
    body = tell or note
    if tell and note:
        body = f"{tell} · {full or note}" if room >= 3 else tell
    return kit.para(s, body, (x, y), w, 12, TELL, lh=15, max_lines=room)


def _adapt_row(r, s, x, y, w, label, tag, val, is_speed):
    swatch = r.lineage_color(tag) if tag else (180, 190, 184)
    kit.box(s, (x, y + 3, 10, 10), swatch, radius=2)
    kit.text(s, label, (x + 16, y), 13, kit.TEXT, max_w=100)
    good = val > 0 and not is_speed
    color = WEAK if good else RESIST
    mid = x + 156
    pygame.draw.line(s, (90, 108, 96), (mid, y + 1), (mid, y + 14))
    ln = max(2, min(34, int(abs(val) * 0.7)))
    s.fill(color, (mid + 1 if good else mid - ln, y + 4, ln, 8))
    kit.text(s, f"{val:+d}%", (x + w, y), 13, color, anchor="topright")
