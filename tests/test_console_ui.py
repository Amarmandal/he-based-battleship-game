"""Tests for the console display: fog of war, own-board marks, colors and the fleet prompt."""

from battleship.board import BOARD_SIZE, TOTAL_SHIP_CELLS, Board, validate_fleet
from battleship.console_ui import (
    HIT_MARK,
    MISS_MARK,
    SHIP_MARK,
    WATER_MARK,
    GameView,
    choose_fleet,
    describe,
)


def result(attacker, row, col, outcome, winner=None):
    return {"type": "RESULT", "attacker": attacker, "row": row, "col": col, "outcome": outcome, "winner": winner}


def make_view():
    return GameView("Alice", Board.random(seed=7), use_color=False)


# ---------- fog of war ----------


def test_target_grid_starts_completely_unknown():
    view = make_view()

    for row in range(BOARD_SIZE):
        for col in range(BOARD_SIZE):
            assert view.target_cell(row, col) == WATER_MARK


def test_target_grid_reveals_only_my_own_shots():
    view = make_view()
    view.record_result(result("Alice", 2, 3, "HIT"))
    view.record_result(result("Alice", 5, 5, "MISS"))

    assert view.target_cell(2, 3) == HIT_MARK
    assert view.target_cell(5, 5) == MISS_MARK
    revealed = [
        (r, c) for r in range(BOARD_SIZE) for c in range(BOARD_SIZE) if view.target_cell(r, c) != WATER_MARK
    ]
    assert revealed == [(2, 3), (5, 5)]


def test_opponent_shots_do_not_change_my_target_grid():
    view = make_view()
    view.record_result(result("Bob", 1, 6, "HIT"))

    assert view.target_cell(1, 6) == WATER_MARK


# ---------- own board ----------


def test_own_board_shows_ships_and_opponent_shots():
    view = make_view()  # seed 7 has a ship at B7 = (1, 6) and water at A1 = (0, 0)
    assert view.own_cell(1, 6) == SHIP_MARK
    assert view.own_cell(0, 0) == WATER_MARK

    view.record_result(result("Bob", 1, 6, "HIT"))
    view.record_result(result("Bob", 0, 0, "MISS"))

    assert view.own_cell(1, 6) == HIT_MARK
    assert view.own_cell(0, 0) == MISS_MARK


def test_score_line_counts_hits():
    view = make_view()
    view.record_result(result("Alice", 0, 0, "HIT"))
    view.record_result(result("Bob", 1, 6, "HIT"))
    view.record_result(result("Bob", 2, 6, "HIT"))

    text = view.render()

    assert f"Your hits: 1/{TOTAL_SHIP_CELLS}" in text
    assert f"Hits on you: 2/{TOTAL_SHIP_CELLS}" in text


# ---------- colors ----------


def test_no_escape_codes_when_colors_are_off():
    assert "\033[" not in make_view().render()


def test_escape_codes_when_colors_are_on():
    view = GameView("Alice", Board.random(seed=7), use_color=True)

    assert "\033[" in view.render()


# ---------- fleet prompt ----------


def test_choose_fleet_keeps_the_first_fleet_on_y():
    answers = iter(["y"])
    shown = []

    board = choose_fleet("Alice", ask=lambda prompt: next(answers), show=shown.append, use_color=False)

    validate_fleet(board.ships)
    assert sum(1 for text in shown if "Your fleet" in text) == 1


def test_choose_fleet_reshuffles_until_kept():
    answers = iter(["r", "what?", "r", ""])  # reshuffle, nonsense, reshuffle, Enter = keep
    shown = []

    choose_fleet("Alice", ask=lambda prompt: next(answers), show=shown.append, use_color=False)

    assert sum(1 for text in shown if "Your fleet" in text) == 3
    assert "Please type y to keep or r to reshuffle." in shown


# ---------- messages ----------


def test_describe_speaks_to_the_player():
    assert describe(result("Alice", 3, 7, "HIT"), "Alice") == "You fired at D8: HIT"
    assert describe(result("Bob", 3, 7, "MISS"), "Alice") == "Bob fired at D8: MISS"
    assert describe({"type": "GAME_OVER", "winner": "Alice", "reason": "x"}, "Alice").endswith("You win!")
