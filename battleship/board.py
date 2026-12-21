"""The plaintext board: ships, fleet rules and random placement.

Nothing in this file is encrypted. A player builds and checks their board here,
on their own machine, *before* encrypting it. Once the board is encrypted nobody
can check its shape any more, so this is where the fleet rules are enforced.

Coordinates are (row, col), both counted from 0 to 9.
Row 0 is the top row and col 0 is the left column.
"""

import random
from dataclasses import dataclass

BOARD_SIZE = 10

# The fleet for this assignment (not the commercial game's fleet).
FLEET_SIZES = (5, 4, 3, 2, 2)

# 5 + 4 + 3 + 2 + 2 = 16 cells. A player wins by hitting all of them.
TOTAL_SHIP_CELLS = sum(FLEET_SIZES)


class FleetError(ValueError):
    """Raised when a fleet breaks the placement rules."""


def is_in_bounds(row: int, col: int) -> bool:
    """Return True if (row, col) is a cell on the board."""
    return 0 <= row < BOARD_SIZE and 0 <= col < BOARD_SIZE


@dataclass(frozen=True)
class Ship:
    """A straight ship, described by its first cell, length and direction.

    Because a ship is "start + length + direction", a bent or diagonal ship
    cannot even be written down. Straightness is guaranteed by the design.
    """

    row: int
    col: int
    length: int
    horizontal: bool

    def cells(self) -> list[tuple[int, int]]:
        """Return every (row, col) this ship covers, from its first cell onwards."""
        covered = []
        for step in range(self.length):
            if self.horizontal:
                covered.append((self.row, self.col + step))
            else:
                covered.append((self.row + step, self.col))
        return covered


def validate_fleet(ships: list[Ship]) -> None:
    """Check every placement rule. Raise FleetError with a clear message if one fails.

    Rules:
      1. Exactly the ship sizes in FLEET_SIZES (5, 4, 3, 2, 2).
      2. Every ship is entirely inside the board.
      3. No two ships share a cell. (Touching side by side is allowed.)
    """
    # Rule 1: compare sizes ignoring order, so ships can be listed in any order.
    actual_sizes = sorted(ship.length for ship in ships)
    expected_sizes = sorted(FLEET_SIZES)
    if actual_sizes != expected_sizes:
        raise FleetError(
            f"fleet must have ships of sizes {FLEET_SIZES}, "
            f"got {tuple(sorted(actual_sizes, reverse=True))}"
        )

    # Rules 2 and 3: walk over every cell of every ship.
    occupied = set()
    for ship in ships:
        for row, col in ship.cells():
            if not is_in_bounds(row, col):
                raise FleetError(
                    f"ship of length {ship.length} starting at ({ship.row}, {ship.col}) "
                    f"goes off the board at ({row}, {col})"
                )
            if (row, col) in occupied:
                raise FleetError(f"ships overlap at ({row}, {col})")
            occupied.add((row, col))


def random_fleet(seed: int | None = None) -> list[Ship]:
    """Place the whole fleet at random positions that follow the rules.

    seed=None  -> real game: uses the operating system's secure randomness,
                  so nobody can predict where the ships are.
    seed=<int> -> tests: the same seed always gives the same fleet.
    """
    if seed is None:
        rng = random.SystemRandom()
    else:
        rng = random.Random(seed)

    ships = []
    occupied = set()
    for length in FLEET_SIZES:
        # Keep trying random spots until this ship fits without overlapping.
        while True:
            horizontal = rng.choice([True, False])
            # Only pick start cells where the whole ship stays on the board.
            if horizontal:
                row = rng.randrange(BOARD_SIZE)
                col = rng.randrange(BOARD_SIZE - length + 1)
            else:
                row = rng.randrange(BOARD_SIZE - length + 1)
                col = rng.randrange(BOARD_SIZE)

            ship = Ship(row, col, length, horizontal)
            overlaps = any(cell in occupied for cell in ship.cells())
            if not overlaps:
                break

        ships.append(ship)
        occupied.update(ship.cells())

    validate_fleet(ships)  # Double-check: a bug here should fail loudly, not silently.
    return ships


class Board:
    """One player's plaintext board: the fleet plus a 10x10 grid of 0s and 1s.

    grid[row][col] is 1 if a ship covers that cell, otherwise 0.
    This 0/1 grid is exactly what gets encrypted, cell by cell (see he_board.py).
    """

    def __init__(self, ships: list[Ship]):
        validate_fleet(ships)
        self.ships = list(ships)

        self.grid = [[0] * BOARD_SIZE for _ in range(BOARD_SIZE)]
        for ship in self.ships:
            for row, col in ship.cells():
                self.grid[row][col] = 1

    @classmethod
    def random(cls, seed: int | None = None) -> "Board":
        """Build a board with a randomly placed, valid fleet."""
        return cls(random_fleet(seed))

    def has_ship_at(self, row: int, col: int) -> bool:
        """Return True if a ship covers (row, col)."""
        return self.grid[row][col] == 1
