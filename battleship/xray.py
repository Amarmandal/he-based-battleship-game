"""The Referee's "crypto x-ray": a live view of exactly what the Referee holds.

Turned on with `referee_server --xray`. It shows both encrypted boards as the
Referee stores them (the first digits of every ciphertext), marks the cells that
have been fired at, and summarizes the last shot.

It reveals nothing new: ciphertexts are unreadable without the private key, and
which cells were fired at (and HIT/MISS) is public by the rules anyway.

A guess never changes a stored ciphertext. The Referee builds a NEW ciphertext
(stored x fresh Enc(0)) to send, so on the boards a shot is shown by
highlighting the cell, not by changing its number.

In a real terminal the view is redrawn in place after every turn. When output
goes to a file, the full view is printed at the start and the end, with one
short line per turn in between.
"""

from phe.paillier import EncryptedNumber

from battleship.board import BOARD_SIZE
from battleship.console_ui import BOLD, GREY, RED, RESET, colors_wanted, paint
from battleship.coordinates import ROW_LETTERS, format_coordinate
from battleship.referee import GUESS, SUM_CHECK

FINGERPRINT_DIGITS = 6
REVERSE = "\033[7m"  # swap text and background colors
# The last shot gets a solid, high-contrast highlight (no blinking):
LAST_HIT = RED + REVERSE  # red background, dark bold text
LAST_MISS = "\033[1;30;47m"  # bold black text on a light background
CLEAR_SCREEN = "\033[2J\033[H"  # wipe the terminal and move the cursor to the top


def stored_number(cell: EncryptedNumber) -> int:
    """The raw ciphertext integer exactly as stored.

    be_secure=False matters: with the default, phe would re-obfuscate a cell it
    received over the network and CHANGE its stored number just because we looked.
    """
    return cell.ciphertext(be_secure=False)


def fingerprint(number: int) -> str:
    """The first digits of a big number, e.g. 557301."""
    return str(number)[:FINGERPRINT_DIGITS]


class XrayView:
    def __init__(self, referee, use_color: bool | None = None):
        self.referee = referee
        self.live = colors_wanted() if use_color is None else use_color
        self.full_view_printed = False

    # ---------- small helpers ----------

    def other_name(self, name: str) -> str:
        return next(player.name for player in self.referee.players if player.name != name)

    def player_named(self, name: str):
        return next(player for player in self.referee.players if player.name == name)

    def sum_check_status(self, name: str) -> str:
        records = [d for d in self.referee.decryptions if d.owner == name and d.purpose == SUM_CHECK]
        if not records:
            return "sum check: pending"
        if records[-1].verified:
            return f"sum check: {records[-1].proof.value} ✔ verified"
        return paint("sum check: ✘ proof FAILED", RED, self.live)

    # ---------- the boards ----------

    def cell_text(self, owner, row: int, col: int) -> str:
        """One cell: a space (or a plain-text marker) and the 6-digit fingerprint."""
        number = fingerprint(stored_number(owner.encrypted_board.cells[row][col]))
        attacker = self.other_name(owner.name)
        cell = (row, col)

        if cell in self.referee.hits[attacker]:
            marker, color = "X", RED
        elif cell in self.referee.misses[attacker]:
            marker, color = "o", GREY
        else:
            return " " + number

        if not self.live:
            return marker + number  # e.g. X843247, readable without colors

        last = self.referee.turns[-1] if self.referee.turns else None
        is_last_shot = last is not None and last.attacker == attacker and (last.row, last.col) == cell
        if is_last_shot:
            style = LAST_HIT if marker == "X" else LAST_MISS
        else:
            style = color
        return f" {style}{number}{RESET}"

    def board_lines(self, owner) -> list[str]:
        title = paint(f"{owner.name}'s encrypted board", BOLD, self.live)
        lines = [f"{title}   {self.sum_check_status(owner.name)}"]
        lines.append("    " + "".join(f"{col + 1:>7}" for col in range(BOARD_SIZE)))
        for row in range(BOARD_SIZE):
            cells = "".join(self.cell_text(owner, row, col) for col in range(BOARD_SIZE))
            lines.append(f"  {ROW_LETTERS[row]} {cells}")
        return lines

    # ---------- the last shot ----------

    def last_shot_line(self) -> str | None:
        """stored ciphertext x fresh Enc(0) = sent ciphertext, and the proof check."""
        guesses = [d for d in self.referee.decryptions if d.purpose == GUESS]
        if not guesses:
            return None
        record = guesses[-1]
        if not record.verified:
            return paint(f"Last shot   {record.owner}'s proof FAILED: game stopped", RED, self.live)

        turn = self.referee.turns[-1]
        defender = self.player_named(self.other_name(turn.attacker))
        stored = fingerprint(stored_number(defender.encrypted_board.cells[turn.row][turn.col]))
        sent = fingerprint(record.ciphertext)
        return (
            f"{paint('Last shot', BOLD, self.live)}   {turn.attacker} → {format_coordinate(turn.row, turn.col)}"
            f"   stored {stored}… × Enc(0) = sent {sent}…   proof ✔"
        )

    # ---------- the whole view ----------

    def legend(self) -> str:
        if self.live:
            return f"{paint('hit', RED, True)} · {paint('miss', GREY, True)} · last shot: {paint('hit', LAST_HIT, True)} {paint('miss', LAST_MISS, True)}"
        return "X = hit · o = miss"

    def render(self) -> str:
        lines = [
            f"{paint('CRYPTO X-RAY', BOLD, self.live)} · what the Referee holds "
            f"(first {FINGERPRINT_DIGITS} digits of each ciphertext)",
            "",
        ]
        for player in self.referee.players:
            lines.extend(self.board_lines(player))
            lines.append("")
        last = self.last_shot_line()
        if last:
            lines.append(last)
        lines.append(self.legend())
        return "\n".join(lines)

    def show(self, show=print, game_over: bool = False) -> None:
        """Live terminal: redraw in place. File: full view at start and end, one line per turn."""
        if self.live:
            show(CLEAR_SCREEN + self.render())
        elif not self.full_view_printed or game_over:
            show(self.render())
            self.full_view_printed = True
        else:
            line = self.last_shot_line()
            if line:
                show(line)
