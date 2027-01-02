"""Every bench interaction draws, including the egrem flash."""
import pygame
import pytest

from core.game import Game
from data.tiles import TILE_TYPES
from models.tower import Tower
from ui.events import EventHandler
from ui.renderer import Renderer

N, P = "Neural Processor", "Plasma Capacitor"


def _base(kind=N):
    return Tower(0, 0, kind)


def _pure(kind=N):
    return Tower.merge_towers(_base(kind), _base(kind))


def _hybrid():
    return Tower.merge_towers(_base(N), _base(P))


def _egrem():
    return _base("Nanite Swarm")


@pytest.fixture(params=[False, True], ids=["full", "minimal"])
def ui(request, monkeypatch):
    pygame.init()
    g = Game(minimal_mode=request.param)
    g.gold = 500
    g.bench = [None] * len(g.bench)
    r = Renderer(g)
    r.screen = pygame.Surface((1280, 720))
    r.update_dimensions()
    h = EventHandler(g, r)
    h.SELL_GUARD_MS = 0
    mouse = [0, 0]
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: tuple(mouse))

    def click(pos, frame=10):
        mouse[:] = pos
        h._handle_left_click(*pos, frame)
        r.draw(frame)
        r.draw(frame + 1)

    def hover(pos, frame=12):
        mouse[:] = pos
        r.draw(frame)

    return g, r, click, hover


def _card(r, i):
    return r.layout.bench_card_rect(i).center


def _confirm(r, label):
    return r.layout.merge_action_rect(0, 1, label, r.font_merge).center


def _cell(g, r, kind):
    x, y = next((x, y) for y in range(g.height) for x in range(g.width) if g.grid[y][x] == kind)
    return (x, y), tuple(int(v) for v in r._tile_center(x, y))


@pytest.mark.parametrize("pair", [(_base, _pure), (_pure, _base)])
@pytest.mark.parametrize("gold", [500, 0])
def test_egrem_flow_draws(ui, pair, gold):
    g, r, click, hover = ui
    g.gold = gold
    g.bench[0], g.bench[1] = pair[0](), pair[1]()
    click(_card(r, 0))
    click(_card(r, 1))
    assert g.egrem_preview and g.egrem_flash_bench_idx is not None
    r.draw(g.egrem_flash_until - 60)
    r.draw(g.egrem_flash_until + 1)
    click(_confirm(r, "egrem"), 20)
    if not gold:
        assert g.bench[1] is not None
        return
    idx = next(i for i, t in enumerate(g.bench) if t is not None)
    assert g.bench[idx].get_merge_type() == "egrem"
    hover(_card(r, idx))
    click(_card(r, idx))
    cell, pos = _cell(g, r, ".")
    hover(pos)
    click(pos)
    assert any((t.x, t.y) == cell for t in g.towers)
    click(pos)


@pytest.mark.parametrize("pair", [(_base, _base), (_pure, _pure), (_base, lambda: _base(P)), (_hybrid, _hybrid)])
@pytest.mark.parametrize("gold", [500, 0])
def test_merge_flow_draws(ui, pair, gold):
    g, r, click, hover = ui
    g.gold = gold
    g.merge_caption = True
    g.bench[0], g.bench[1] = pair[0](), pair[1]()
    hover(_card(r, 0))
    click(_card(r, 0))
    hover(_card(r, 1))
    click(_card(r, 1))
    assert g.merge_preview is not None
    affordable = gold >= g.current_merge_cost
    click(_confirm(r, "Merge"))
    assert (g.bench[1] is None) == affordable


@pytest.mark.parametrize("pair", [(_base, lambda: _base("Interlink Scanner")), (_egrem, _egrem)])
def test_incompatible_preview_draws_and_expires(ui, pair):
    g, r, click, _hover = ui
    g.bench[0], g.bench[1] = pair[0](), pair[1]()
    click(_card(r, 0))
    click(_card(r, 1))
    assert g.incompatible_preview
    r.draw(500)
    assert not g.incompatible_preview


@pytest.mark.parametrize("make", [_base, _pure, _hybrid, _egrem])
def test_sell_and_placement_draw(ui, make):
    g, r, click, hover = ui
    _title, sell, auto = r.layout.bench_controls()
    g.bench[0], g.bench[1] = make(), make()
    hover(sell.center)
    click(auto.center)
    hover(auto.center)
    click(_card(r, 0))
    hover(_cell(g, r, ".")[1])
    hover(_cell(g, r, "P")[1])
    hover(sell.center)
    click(sell.center)
    assert g.economy.bench_sell_armed()
    click(sell.center)
    assert g.bench[0] is None


def test_loot_selection_draws(ui):
    g, r, click, hover = ui
    g.loot_bag[0], g.loot_bag[1] = TILE_TYPES[0], "charge_1"
    click(r.layout.loot_card_rect(0).center)
    hover(_cell(g, r, "P")[1])
    hover(_cell(g, r, ".")[1])
    click(r.layout.rotate_button_rects()[1].center)
    click(r.layout.loot_card_rect(1).center)
    hover(_cell(g, r, ".")[1])
