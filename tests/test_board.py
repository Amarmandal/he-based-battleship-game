"""Tests for the plaintext board: ship cells, fleet validation and random placement."""

import pytest

from battleship.board import (
    BOARD_SIZE,
    TOTAL_SHIP_CELLS,
    Board,
    FleetError,
    Ship,
    random_fleet,
    validate_fleet,
)


def make_valid_fleet() -> list[Ship]:
    """A hand-made legal fleet. The last two ships touch at a corner on purpose.

        col: 0 1 2 3 4 5 6 7 8 9
      row 0: # # # # # . . . . .
      row 1: . . . . . . . . . .
      row 2: # # # # . . . . . .
      row 3: . . . . . . . . . .
      row 4: # . . . . . . . . .
      row 5: # . . . . . . . . .
      row 6: # . . . . . . . . .
      row 7: . . . . . . . . . #
      row 8: . . . . . . . . . #
      row 9: . . . . . . . . # #
    """
    return [
        Ship(row=0, col=0, length=5, horizontal=True),
        Ship(row=2, col=0, length=4, horizontal=True),
        Ship(row=4, col=0, length=3, horizontal=False),
        Ship(row=7, col=9, length=2, horizontal=False),
        Ship(row=9, col=8, length=2, horizontal=True),
    ]


# ---------- Ship.cells ----------


def test_horizontal_ship_covers_cells_to_the_right():
    ship = Ship(row=3, col=4, length=3, horizontal=True)

    assert ship.cells() == [(3, 4), (3, 5), (3, 6)]


def test_vertical_ship_covers_cells_downwards():
    ship = Ship(row=3, col=4, length=3, horizontal=False)

    assert ship.cells() == [(3, 4), (4, 4), (5, 4)]


# ---------- valid fleets ----------


def test_valid_fleet_is_accepted():
    validate_fleet(make_valid_fleet())  # Must not raise.


def test_ships_may_be_listed_in_any_order():
    validate_fleet(list(reversed(make_valid_fleet())))  # Must not raise.


def test_board_grid_marks_exactly_the_ship_cells():
    board = Board(make_valid_fleet())

    total = sum(sum(row) for row in board.grid)

    assert total == TOTAL_SHIP_CELLS == 16
    assert board.has_ship_at(0, 0)
    assert board.has_ship_at(9, 9)
    assert not board.has_ship_at(1, 0)


# ---------- invalid fleets ----------


def test_missing_ship_is_rejected():
    fleet = make_valid_fleet()[:-1]  # Drop the last ship.

    with pytest.raises(FleetError, match="sizes"):
        validate_fleet(fleet)


def test_extra_ship_is_rejected():
    fleet = make_valid_fleet() + [Ship(row=5, col=5, length=2, horizontal=True)]

    with pytest.raises(FleetError, match="sizes"):
        validate_fleet(fleet)


def test_wrong_ship_size_is_rejected():
    fleet = make_valid_fleet()
    fleet[3] = Ship(row=9, col=7, length=3, horizontal=True)  # 2 -> 3

    with pytest.raises(FleetError, match="sizes"):
        validate_fleet(fleet)


def test_ship_running_off_the_right_edge_is_rejected():
    fleet = make_valid_fleet()
    fleet[0] = Ship(row=0, col=6, length=5, horizontal=True)  # cols 6..10

    with pytest.raises(FleetError, match="off the board"):
        validate_fleet(fleet)


def test_ship_running_off_the_bottom_edge_is_rejected():
    fleet = make_valid_fleet()
    fleet[2] = Ship(row=8, col=0, length=3, horizontal=False)  # rows 8..10

    with pytest.raises(FleetError, match="off the board"):
        validate_fleet(fleet)


def test_ship_starting_at_negative_coordinate_is_rejected():
    fleet = make_valid_fleet()
    fleet[2] = Ship(row=-1, col=0, length=3, horizontal=False)

    with pytest.raises(FleetError, match="off the board"):
        validate_fleet(fleet)


def test_overlapping_ships_are_rejected():
    fleet = make_valid_fleet()
    fleet[1] = Ship(row=0, col=2, length=4, horizontal=False)  # crosses the 5-ship at (0, 2)

    with pytest.raises(FleetError, match="overlap"):
        validate_fleet(fleet)


def test_board_refuses_an_invalid_fleet():
    with pytest.raises(FleetError):
        Board(make_valid_fleet()[:-1])


# ---------- random placement ----------


def test_random_fleets_are_always_valid():
    for seed in range(200):
        validate_fleet(random_fleet(seed))  # Must not raise for any seed.


def test_same_seed_gives_same_fleet():
    assert random_fleet(seed=42) == random_fleet(seed=42)


def test_different_seeds_give_different_fleets():
    assert random_fleet(seed=1) != random_fleet(seed=2)


def test_random_board_without_seed_has_sixteen_ship_cells():
    board = Board.random()  # Real-game path: secure randomness.

    assert sum(sum(row) for row in board.grid) == TOTAL_SHIP_CELLS
    assert len(board.grid) == BOARD_SIZE
    assert all(len(row) == BOARD_SIZE for row in board.grid)
