"""Saved display mode: fullscreen plus common window sizes."""
import pygame

from core.app import App, SCREEN_MAIN
from core.display import DisplayStore, resolve_mode, set_active
from ui.layout import UILayout
from unittest.mock import MagicMock


def setup_function():
    set_active(True, "desktop")


def test_fullscreen_uses_desktop_size():
    size, flags = resolve_mode(True, "1920x1080", desktop=(1600, 900))
    assert size == (1600, 900)
    assert flags == pygame.FULLSCREEN


def test_windowed_size_clamps_to_desktop():
    size, flags = resolve_mode(False, "1920x1080", desktop=(1366, 768))
    assert size == (1366, 768)
    assert flags == 0


def test_windowed_desktop_leaves_frame_room():
    size, flags = resolve_mode(False, "desktop", desktop=(1920, 1080))
    assert size == (1904, 1032)
    assert flags == 0


def test_persist_roundtrip(tmp_path):
    path = str(tmp_path / "display.json")
    store = DisplayStore(path=path)
    store.set_size("1600x900")
    again = DisplayStore(path=path)
    assert again.fullscreen is False
    assert again.size == "1600x900"


def test_headless_display_does_not_write_disk():
    app = App(headless=True, minimal_mode=True)
    assert app.display.path is None


def test_settings_display_controls_fit_and_apply():
    pygame.init()
    app = App(headless=True, minimal_mode=True)
    assert app.screen == SCREEN_MAIN
    app.process_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": app.settings_button_rect().center, "button": 1}))
    assert app.settings_open is True

    size = app._settings_size()
    display = app.settings_display_rects(size)
    panel, rows = app.settings_row_rects(size)
    actions = app.settings_action_rects(size)
    tight = app.settings_display_rects((1280, 720))
    _tight_panel, tight_rows = app.settings_row_rects((1280, 720))
    assert len(tight["sizes"]) == 4
    assert len(tight_rows) == 13
    assert display["fullscreen"].w >= 200
    confirm = next(rect for action, rect in rows if action == "confirm")
    assert confirm.w - 120 >= 280
    assert len(display["sizes"]) == 4
    assert len(rows) == 13
    for _size_id, rect in display["sizes"]:
        assert rect.w >= 140
        assert panel.contains(rect)
        assert not rect.colliderect(actions["reset"])
    for _action, rect in rows:
        assert rect.h >= 22
        assert not rect.colliderect(display["fullscreen"])
        assert not rect.colliderect(actions["back"])

    app.process_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": display["fullscreen"].center, "button": 1}))
    assert app.display.fullscreen is False
    chip = next(rect for size_id, rect in display["sizes"] if size_id == "1280x720")
    app.process_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": chip.center, "button": 1}))
    assert app.display.size == "1280x720"
    assert app.display.fullscreen is False
    assert app.settings_open is True


def test_layout_fits_common_window_sizes():
    game = MagicMock()
    game.width = 18
    game.height = 14
    game.loot_bag = [None] * 4
    game.bench = [None] * 5
    for viewport in ((1280, 720), (1600, 900), (1920, 1080)):
        layout = UILayout(game, viewport=viewport)
        assert layout.WIDTH == viewport[0]
        assert layout.HEIGHT == viewport[1]
        assert layout.grid_y + game.height * layout.TILE <= layout.HEIGHT
        assert game.width * layout.TILE <= layout.GRID_W
