"""Console display for a player: colored grids, fog of war and the fleet prompt.

The player sees two grids side by side:
  - left:  their own fleet, with the opponent's shots marked on it
  - right: the opponent's waters under "fog of war": unknown (~) except
           the cells this player has already fired at (X = hit, o = miss)

The right grid is built ONLY from public RESULT messages, so it can never show
more than the game rules allow.
"""

import os
import sys

from battleship.board import BOARD_SIZE, TOTAL_SHIP_CELLS, Board
from battleship.coordinates import ROW_LETTERS, format_coordinate
from battleship.protocol import ERROR, GAME_OVER, RESULT, WAIT, WELCOME

# ---------- colors ----------

# ANSI escape codes: special character sequences most terminals turn into colors.
RESET = "\033[0m"
RED = "\033[1;31m"  # bold red
GREY = "\033[90m"
BLUE = "\033[34m"
BOLD = "\033[1m"

HIT_MARK = "X"
MISS_MARK = "o"
SHIP_MARK = "#"
WATER_MARK = "~"

GRID_WIDTH = 4 + 3 * BOARD_SIZE  # row label + 10 cells of width 3, used to line grids up


def colors_wanted() -> bool:
    """Use colors only in a real terminal, and never if the user set NO_COLOR."""
    return sys.stdout.isatty() and "NO_COLOR" not in os.environ


def paint(text: str, color: str, use_color: bool) -> str:
    if not use_color:
        return text
    return f"{color}{text}{RESET}"


# ---------- the game view ----------


class GameView:
    """Everything one player knows, and how to draw it."""

    def __init__(self, my_name: str, board: Board, use_color: bool | None = None):
        self.my_name = my_name
        self.board = board
        self.use_color = colors_wanted() if use_color is None else use_color

        self.my_hits = set()  # cells I fired at on the opponent's board: ship
        self.my_misses = set()  # cells I fired at on the opponent's board: water
        self.hits_on_me = set()  # cells the opponent fired at on my board: ship
        self.misses_on_me = set()  # cells the opponent fired at on my board: water

    def record_result(self, message: dict) -> None:
        """Update the view from one public RESULT message."""
        cell = (message["row"], message["col"])
        was_hit = message["outcome"] == "HIT"
        if message["attacker"] == self.my_name:
            (self.my_hits if was_hit else self.my_misses).add(cell)
        else:
            (self.hits_on_me if was_hit else self.misses_on_me).add(cell)

    # ----- one cell -----

    def own_cell(self, row: int, col: int) -> str:
        cell = (row, col)
        if cell in self.hits_on_me:
            return paint(HIT_MARK, RED, self.use_color)
        if cell in self.misses_on_me:
            return paint(MISS_MARK, GREY, self.use_color)
        if self.board.has_ship_at(row, col):
            return paint(SHIP_MARK, BOLD, self.use_color)
        return paint(WATER_MARK, BLUE, self.use_color)

    def target_cell(self, row: int, col: int) -> str:
        cell = (row, col)
        if cell in self.my_hits:
            return paint(HIT_MARK, RED, self.use_color)
        if cell in self.my_misses:
            return paint(MISS_MARK, GREY, self.use_color)
        return paint(WATER_MARK, BLUE, self.use_color)  # fog: we simply do not know

    # ----- whole grids -----

    def grid_lines(self, cell_function) -> list[str]:
        """Draw a 10x10 grid using cell_function(row, col) for every cell."""
        lines = ["    " + "".join(f"{col + 1:>3}" for col in range(BOARD_SIZE))]
        for row in range(BOARD_SIZE):
            cells = "".join("  " + cell_function(row, col) for col in range(BOARD_SIZE))
            lines.append(f" {ROW_LETTERS[row]}  {cells}")
        return lines

    def render_own_board(self) -> str:
        return "\n".join(self.grid_lines(self.own_cell))

    def render(self) -> str:
        """Both grids side by side, with titles and a score line."""
        left = self.grid_lines(self.own_cell)
        right = self.grid_lines(self.target_cell)
        gap = "      "

        # Pad plain titles only; colored grid lines already have equal visible width.
        lines = [f"{'Your fleet':<{GRID_WIDTH}}{gap}Opponent's waters (fog of war)"]
        for left_line, right_line in zip(left, right):
            lines.append(left_line + gap + right_line)

        score_left = f"Your hits: {len(self.my_hits)}/{TOTAL_SHIP_CELLS}"
        score_right = f"Hits on you: {len(self.hits_on_me)}/{TOTAL_SHIP_CELLS}"
        lines.append(f"{score_left:<{GRID_WIDTH}}{gap}{score_right}")
        return "\n".join(lines)


def legend(use_color: bool) -> str:
    return (
        f"{paint(SHIP_MARK, BOLD, use_color)} ship   "
        f"{paint(HIT_MARK, RED, use_color)} hit   "
        f"{paint(MISS_MARK, GREY, use_color)} miss   "
        f"{paint(WATER_MARK, BLUE, use_color)} water / unknown"
    )


# ---------- fleet choice ----------


def choose_fleet(name: str, ask=input, show=print, use_color: bool | None = None) -> Board:
    """Show random fleets until the player keeps one. Enter or 'y' keeps, 'r' reshuffles."""
    while True:
        board = Board.random()
        show(f"\nYour fleet, {name} (only you can see this):")
        show(GameView(name, board, use_color).render_own_board())

        while True:
            answer = ask("Keep this fleet? [y = keep, r = reshuffle]: ").strip().lower()
            if answer in ("", "y", "yes"):
                return board
            if answer in ("r", "reshuffle"):
                break
            show("Please type y to keep or r to reshuffle.")


# ---------- one-line descriptions of Referee messages ----------


def describe(message: dict, my_name: str) -> str:
    """Turn a Referee message into one line of text for the console."""
    kind = message["type"]
    if kind == WELCOME:
        return "Registered with the Referee. Waiting for the game to start..."
    if kind == WAIT:
        return f"Waiting for {message['attacker']} to fire..."
    if kind == ERROR:
        return f"Not accepted: {message['reason']} (still your turn)"
    if kind == RESULT:
        cell = format_coordinate(message["row"], message["col"])
        who = "You" if message["attacker"] == my_name else message["attacker"]
        return f"{who} fired at {cell}: {message['outcome']}"
    if kind == GAME_OVER:
        if message["winner"] is None:
            return f"Game over: {message['reason']}"
        if message["winner"] == my_name:
            return "Game over: you sank the whole fleet. You win!"
        return f"Game over: {message['winner']} wins."
    return str(message)
