"""Flex/grid helpers keep children inside padded parents."""
import pygame

from ui.flex import GAP, HEADER_H, PAD, fit_stack, grid, header_actions, header_and_body, inset, row

pygame.init()


def test_inset_keeps_padding():
    inner = inset(pygame.Rect(0, 0, 100, 40), 10)
    assert inner == pygame.Rect(10, 10, 80, 20)


def test_header_and_body_do_not_overlap():
    header, body = header_and_body(pygame.Rect(0, 0, 200, 120))
    assert header.h == HEADER_H
    assert body.y >= header.bottom + GAP
    assert body.bottom <= 120 - PAD
    assert header.x >= PAD


def test_row_and_grid_stay_inside_parent():
    parent = pygame.Rect(10, 10, 200, 80)
    cells = row(parent, 5, gap=8)
    assert len(cells) == 5
    assert cells[0].x == parent.x
    assert cells[-1].right <= parent.right
    tiles = grid(parent, 2, 2, gap=8)
    assert len(tiles) == 4
    assert all(parent.contains(tile) for tile in tiles)


def test_header_actions_keep_chips_inside_header():
    header = pygame.Rect(10, 10, 200, 26)
    title, chips = header_actions(header, 2, 26, gap=6)
    assert title.right <= chips[0].x
    assert chips[-1].right <= header.right
    assert all(header.contains(chip) for chip in chips)


def test_fit_stack_keeps_rows_inside_short_panel():
    parent = pygame.Rect(0, 0, 300, 180)
    rows = fit_stack(parent, 11, gap=4, min_h=18, max_h=32)
    assert len(rows) == 11
    assert rows[-1].bottom <= parent.bottom
    assert rows[0].y == parent.y
