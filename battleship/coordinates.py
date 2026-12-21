"""Human-friendly cell names: rows A-J, columns 1-10. "A1" is the top-left cell.

Inside the program a cell is (row, col) counted from 0, so "A1" = (0, 0)
and "J10" = (9, 9).
"""

from battleship.board import BOARD_SIZE

ROW_LETTERS = "ABCDEFGHIJ"[:BOARD_SIZE]


def parse_coordinate(text: str) -> tuple[int, int]:
    """Turn text like "D8" or "d 8" into (row, col) = (3, 7). Raise ValueError if invalid."""
    cleaned = text.strip().upper().replace(" ", "")
    if len(cleaned) < 2:
        raise ValueError(f"'{text}' is not a cell; type a letter and a number, like D8")

    letter, number = cleaned[0], cleaned[1:]
    if letter not in ROW_LETTERS:
        raise ValueError(f"row must be a letter from A to {ROW_LETTERS[-1]}")
    if not number.isdigit() or not 1 <= int(number) <= BOARD_SIZE:
        raise ValueError(f"column must be a number from 1 to {BOARD_SIZE}")

    return ROW_LETTERS.index(letter), int(number) - 1


def format_coordinate(row: int, col: int) -> str:
    """Turn (3, 7) into "D8"."""
    return f"{ROW_LETTERS[row]}{col + 1}"
