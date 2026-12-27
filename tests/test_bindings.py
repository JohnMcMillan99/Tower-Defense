"""Bindings store + Settings overlay (headless)."""
import pygame

from core.app import App, SCREEN_MAIN
from core.bindings import BindingsStore, defaults, normalize_key_name


def test_normalize_aliases():
    assert normalize_key_name("Esc") == "escape"
    assert normalize_key_name("ENTER") == "return"


def test_defaults_cover_all_actions():
    mapping = defaults()
    assert mapping["pause"] == "escape"
    assert mapping["confirm"] == "return"
    assert mapping["next_wave"] == "n"
    assert mapping["reroll"] == "r"
    assert mapping["loot_1"] == "1"
    assert mapping["cycle_target"] == "f"


def test_rebind_steals_duplicate_key():
    store = BindingsStore(path=None)
    stolen = store.rebind("pause", "n")
    assert stolen == "next_wave"
    assert store.key_for("pause") == "n"
    assert store.key_for("next_wave") == ""
    assert store.action_for_name("n") == "pause"


def test_reset_restores_defaults():
    store = BindingsStore(path=None)
    store.rebind("pause", "p")
    store.reset()
    assert store.key_for("pause") == "escape"


def test_persist_roundtrip(tmp_path):
    path = str(tmp_path / "bindings.json")
    store = BindingsStore(path=path)
    store.rebind("auto", "g")
    again = BindingsStore(path=path)
    assert again.key_for("auto") == "g"


def test_settings_open_from_main_and_rebind():
    pygame.init()
    app = App(headless=True, minimal_mode=True)
    assert app.screen == SCREEN_MAIN
    app.process_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": app.settings_button_rect().center, "button": 1}))
    assert app.settings_open is True
    _panel, rows = app.settings_row_rects()
    pause_rect = next(rect for action, rect in rows if action == "pause")
    app.process_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": pause_rect.center, "button": 1}))
    assert app.settings_listening == "pause"
    app.process_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_p}))
    assert app.bindings.key_for("pause") == "p"
    assert app.settings_listening is None
    app.process_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_x}))
    assert app.settings_open is False


def test_pause_settings_button_opens_editor():
    pygame.init()
    app = App(headless=True, minimal_mode=True)
    app.select_slot(0)
    app.new_run()
    app.open_pause()
    rs = app.pause_rects()
    app.process_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": rs["settings"].center, "button": 1}))
    assert app.settings_open is True
    assert app.pause_open is True


def test_headless_bindings_do_not_write_disk():
    app = App(headless=True, minimal_mode=True)
    assert app.bindings.path is None
