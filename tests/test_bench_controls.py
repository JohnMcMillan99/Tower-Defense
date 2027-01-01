"""Bench cards, bench selling, and auto-merge."""
import pygame
import pytest

from core.display import DisplayStore
from core.game import Game
from models.tower import Tower
from ui import shop_card
from ui.events import EventHandler
from ui.renderer import Renderer
from ui.tower_art import BORDER_COLORS

N, P = "Neural Processor", "Plasma Capacitor"


def _pure(kind=N):
    return Tower.merge_towers(Tower(0, 0, kind), Tower(0, 0, kind))


def _hybrid():
    return Tower.merge_towers(Tower(0, 0, N), Tower(0, 0, P))


@pytest.fixture
def ui():
    pygame.init()
    g = Game(minimal_mode=True)
    g.gold = 100
    r = Renderer(g)
    r.screen = pygame.Surface((1280, 720))
    r.update_dimensions()
    h = EventHandler(g, r)
    h.SELL_GUARD_MS = 0
    return g, r, h


def _click(h, i):
    h._handle_left_click(*h.layout.bench_card_rect(i).center, 1)


def _sell(h):
    h._handle_left_click(*h.layout.bench_controls()[1].center, 1)


def _toggle(h):
    h._handle_left_click(*h.layout.bench_controls()[2].center, 1)


def test_sell_needs_selection_and_second_click(ui):
    g, _r, h = ui
    g.bench[0] = _pure()
    g.bench[0].gold_invested = 20
    _sell(h)
    _sell(h)
    assert g.bench[0] is not None
    _click(h, 0)
    _sell(h)
    assert g.bench[0] is not None and g.economy.bench_sell_armed()
    _sell(h)
    assert g.bench[0] is None and g.gold == 109 and g.merge_tower_1 is None


def test_bench_and_grid_refunds_match(ui):
    g, _r, _h = ui
    a, b = _pure(), _pure()
    a.gold_invested = b.gold_invested = 26
    g.bench[0], g.bench[1] = a, b
    g.economy.sell_from_bench(0)
    bench_gain = g.gold - 100
    gx, gy = next((x, y) for y in range(g.height) for x in range(g.width) if g.grid[y][x] == ".")
    assert g.economy.place_tower(gx, gy, 1) and g.economy.sell_tower_from_grid(gx, gy)
    assert bench_gain == 11 == g.gold - 100 - bench_gain


def test_sell_disarms_and_ignores_double_click(ui):
    g, _r, h = ui
    g.bench[0] = Tower(0, 0, N)
    _click(h, 0)
    h.SELL_GUARD_MS = 10_000
    _sell(h)
    _sell(h)
    assert g.bench[0] is not None
    h._cancel_action()
    assert not g.economy.bench_sell_armed() and g.merge_tower_1 == 0
    _sell(h)
    _toggle(h)
    assert not g.economy.bench_sell_armed()


def test_auto_merge_defaults_off_and_merges_pure(ui):
    g, _r, h = ui
    g.bench[0], g.bench[1] = _pure(), _pure()
    assert g.auto_merge is False
    _toggle(h)
    _click(h, 0)
    _click(h, 1)
    assert g.merge_preview is None and g.bench[0].get_merge_tier() == 2 and g.gold == 80


@pytest.mark.parametrize("pair", [(lambda: Tower(0, 0, N), lambda: Tower(0, 0, P)), (_hybrid, _hybrid)])
def test_auto_merge_still_confirms_hybrids(ui, pair):
    g, _r, h = ui
    g.auto_merge = True
    g.bench[0], g.bench[1] = pair[0](), pair[1]()
    _click(h, 0)
    _click(h, 1)
    assert g.merge_preview is not None and g.bench[1] is not None


def test_auto_merge_still_confirms_egrem(ui):
    g, _r, h = ui
    g.auto_merge = True
    g.bench[0], g.bench[1] = Tower(0, 0, N), _pure()
    _click(h, 0)
    _click(h, 1)
    assert g.egrem_preview and g.bench[1] is not None


def test_auto_merge_without_gold_keeps_preview(ui):
    g, _r, h = ui
    g.auto_merge, g.gold = True, 5
    g.bench[0], g.bench[1] = _pure(), _pure()
    _click(h, 0)
    _click(h, 1)
    assert g.merge_preview is not None and "Need $" in g.reward_toast_text


def test_selection_fixes(ui):
    g, _r, h = ui
    g.bench[0], g.bench[1], g.bench[2] = Tower(0, 0, N), Tower(0, 0, "Interlink Scanner"), Tower(0, 0, N)
    _click(h, 0)
    _click(h, 1)
    assert g.incompatible_preview
    _click(h, 2)
    assert g.economy.get_incompatible_preview_info(500) is None and g.merge_preview is not None
    _click(h, 0)
    assert g.merge_tower_1 == 2 and g.selected_tower == 2 and g.merge_preview is None


def test_auto_merge_setting_persists(tmp_path):
    path = str(tmp_path / "display.json")
    DisplayStore(path).set_auto_merge(True)
    assert DisplayStore(path).auto_merge is True


def _colors(surf, rect):
    return {tuple(surf.get_at((x, y)))[:3] for x in range(rect.x, rect.right) for y in range(rect.y, rect.bottom)}


def test_bench_cards_keep_lineage_cues(ui):
    g, r, _h = ui
    egrem = Tower(0, 0, "Nanite Swarm")
    g.bench[:4] = [Tower(0, 0, N), _pure(), _hybrid(), egrem]
    g.economy.select_for_merge(1, 1)
    r._draw_bench(1)
    seen = [_colors(r.screen, r.layout.bench_card_rect(i)) for i in range(4)]
    assert tuple(r.tower_colors[N]) in seen[0]
    assert {BORDER_COLORS["pure"], shop_card.PURE_STRIP, shop_card.SELECTED} <= seen[1]
    assert {BORDER_COLORS["hybrid"], shop_card.HYBRID_STRIP} <= seen[2]
    for parent in (N, P):
        assert shop_card._mix(r.tower_colors[parent], shop_card.INK, 0.3) in seen[2]
    assert BORDER_COLORS["egrem"] in seen[3]
    for name in ("Advanced Quantum Field Gen", "Quantum Field Gen Enhanced", "Neural Field Generator"):
        assert " ".join(shop_card.fit_bench_name(name, 128, 74)[1]) == name
