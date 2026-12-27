"""Text fitting helpers so labels wrap or ellipsize inside a rect."""
from __future__ import annotations

from typing import List, Tuple

import pygame


def ellipsize(font, text, max_width: int) -> str:
    raw = "" if text is None else str(text)
    if max_width <= 0:
        return ""
    if font.size(raw)[0] <= max_width:
        return raw
    ell = "..."
    if font.size(ell)[0] > max_width:
        return ""
    lo, hi = 0, len(raw)
    best = ell
    while lo <= hi:
        mid = (lo + hi) // 2
        trial = raw[:mid].rstrip() + ell
        if font.size(trial)[0] <= max_width:
            best = trial
            lo = mid + 1
        else:
            hi = mid - 1
    return best


def wrap_lines(font, text, max_width: int, max_lines: int = 2) -> List[str]:
    words = ("" if text is None else str(text)).split()
    if not words:
        return []
    lines: List[str] = []
    current = ""
    for word in words:
        trial = (current + " " + word).strip()
        if font.size(trial)[0] <= max_width:
            current = trial
            continue
        if current:
            lines.append(current)
            if len(lines) >= max_lines:
                lines[-1] = ellipsize(font, lines[-1], max_width)
                return lines
        current = word if font.size(word)[0] <= max_width else ellipsize(font, word, max_width)
    if current and len(lines) < max_lines:
        lines.append(current)
    elif current and lines:
        lines[-1] = ellipsize(font, (lines[-1] + " " + current).strip(), max_width)
    return lines


def blit_in(surf, font, text, rect, color, align="left", valign="middle", pad=8) -> Tuple[int, int]:
    """Draw one fitted line inside rect. Returns the blit position."""
    rect = pygame.Rect(rect)
    pad = max(0, int(pad))
    inner_w = max(0, rect.w - pad * 2)
    shown = ellipsize(font, text, inner_w)
    image = font.render(shown, True, color)
    if align == "center":
        x = rect.centerx - image.get_width() // 2
    elif align == "right":
        x = rect.right - pad - image.get_width()
    else:
        x = rect.x + pad
    if valign == "top":
        y = rect.y + pad
    elif valign == "bottom":
        y = rect.bottom - pad - image.get_height()
    else:
        y = rect.centery - image.get_height() // 2
    # Keep glyphs inside the padded box even when the font is taller than the rect.
    x = min(max(x, rect.x + pad), max(rect.x + pad, rect.right - pad - image.get_width()))
    y = min(max(y, rect.y + min(pad, max(0, (rect.h - image.get_height()) // 2))), rect.bottom - image.get_height())
    prev = surf.get_clip()
    surf.set_clip(rect)
    surf.blit(image, (x, y))
    surf.set_clip(prev)
    return x, y


def blit_wrapped(surf, font, text, rect, color, pad=6, line_h=None, max_lines=2) -> int:
    """Draw wrapped lines inside rect. Returns the y after the last line."""
    line_h = int(line_h or (font.get_height() + 1))
    inner = rect.inflate(-pad * 2, -pad * 2)
    y = inner.y
    glyph_h = font.get_height()
    prev_clip = surf.get_clip()
    surf.set_clip(rect)
    drawn = 0
    for line in wrap_lines(font, text, max(1, inner.w), max_lines=max_lines):
        if drawn and y + glyph_h > inner.bottom + 1:
            break
        if y >= rect.bottom:
            break
        surf.blit(font.render(line, True, color), (inner.x, y))
        drawn += 1
        y += line_h
    surf.set_clip(prev_clip)
    return y
