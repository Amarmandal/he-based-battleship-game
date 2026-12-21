"""Tests for the Referee's x-ray view: it shows evidence, changes nothing, and leaks nothing."""

import pytest

from battleship.board import BOARD_SIZE, Board
from battleship.player import Player
from battleship.referee import GUESS, SUM_CHECK, CheatingDetected, Referee
from battleship.verifiable import DecryptionProof
from battleship.xray import CLEAR_SCREEN, FINGERPRINT_DIGITS, REVERSE, XrayView, fingerprint, stored_number

TEST_KEY_BITS = 512


class LyingPlayer(Player):
    def prove_decryption(self, ciphertext):
        honest = super().prove_decryption(ciphertext)
        return DecryptionProof(value=honest.value + 1, randomness=honest.randomness)


def ship_cell(board):
    return next((r, c) for r in range(BOARD_SIZE) for c in range(BOARD_SIZE) if board.grid[r][c] == 1)


def water_cell(board):
    return next((r, c) for r in range(BOARD_SIZE) for c in range(BOARD_SIZE) if board.grid[r][c] == 0)


@pytest.fixture
def game():
    alice = Player("Alice", Board.random(seed=1), TEST_KEY_BITS)
    bob = Player("Bob", Board.random(seed=2), TEST_KEY_BITS)
    referee = Referee(alice, bob)
    referee.check_boards()
    return referee, alice, bob


def board_rows(text: str, owner_name: str) -> list[list[str]]:
    """The 10 grid rows under one board's title, split into cells (row letter dropped)."""
    lines = text.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(f"{owner_name}'s encrypted board"))
    return [line.split()[1:] for line in lines[start + 2 : start + 2 + BOARD_SIZE]]


# ---------- the audit trail it draws from ----------


def test_referee_records_every_checked_decryption(game):
    referee, alice, bob = game
    referee.guess("Alice", *ship_cell(bob.board))

    purposes = [record.purpose for record in referee.decryptions]
    assert purposes == [SUM_CHECK, SUM_CHECK, GUESS]
    assert all(record.verified for record in referee.decryptions)
    assert len(referee.turns) == 1


# ---------- what the view shows ----------


def test_view_shows_both_boards_with_one_fingerprint_per_cell(game):
    referee, _, _ = game
    text = XrayView(referee, use_color=False).render()

    for name in ("Alice", "Bob"):
        rows = board_rows(text, name)
        assert len(rows) == BOARD_SIZE
        for cells in rows:
            assert len(cells) == BOARD_SIZE
            assert all(len(cell) == FINGERPRINT_DIGITS and cell.isdigit() for cell in cells)
    assert text.count("sum check: 16 ✔ verified") == 2


def test_fired_cells_are_marked_but_their_numbers_do_not_change(game):
    referee, alice, bob = game
    view = XrayView(referee, use_color=False)
    hit_row, hit_col = ship_cell(bob.board)
    miss_row, miss_col = water_cell(alice.board)
    hit_number = fingerprint(stored_number(bob.encrypted_board.cells[hit_row][hit_col]))

    referee.guess("Alice", hit_row, hit_col)
    referee.guess("Bob", miss_row, miss_col)
    text = view.render()

    assert board_rows(text, "Bob")[hit_row][hit_col] == "X" + hit_number  # same number, marked
    assert board_rows(text, "Alice")[miss_row][miss_col].startswith("o")
    marked = [cell for cells in board_rows(text, "Bob") for cell in cells if not cell.isdigit()]
    assert len(marked) == 1  # only the fired cell is marked


def test_last_shot_line_shows_stored_and_sent_ciphertexts(game):
    referee, alice, bob = game
    row, col = ship_cell(bob.board)
    referee.guess("Alice", row, col)

    line = XrayView(referee, use_color=False).last_shot_line()

    stored = fingerprint(stored_number(bob.encrypted_board.cells[row][col]))
    sent = fingerprint(referee.decryptions[-1].ciphertext)
    assert f"stored {stored}… × Enc(0) = sent {sent}…" in line
    assert "proof ✔" in line


def test_live_view_redraws_in_place_and_highlights_the_last_shot(game):
    referee, _, bob = game
    referee.guess("Alice", *ship_cell(bob.board))
    shown = []

    XrayView(referee, use_color=True).show(shown.append)

    assert shown[0].startswith(CLEAR_SCREEN)
    assert REVERSE in shown[0]


def test_file_output_prints_full_view_once_then_one_line_per_turn(game):
    referee, alice, bob = game
    view = XrayView(referee, use_color=False)
    shown = []

    view.show(shown.append)  # start: full view
    referee.guess("Alice", *ship_cell(bob.board))
    view.show(shown.append)  # a turn: one line

    assert "CRYPTO X-RAY" in shown[0]
    assert shown[1].startswith("Last shot")
    assert "\n" not in shown[1]
    assert not any("\033[" in text for text in shown)  # no color codes in files


# ---------- it changes nothing and leaks nothing ----------


def test_view_never_prints_a_whole_ciphertext(game):
    referee, alice, bob = game
    referee.guess("Alice", 0, 0)

    text = XrayView(referee, use_color=False).render()

    assert max(len(word) for word in text.split()) < 20  # ciphertexts are hundreds of digits


def test_view_does_not_change_the_stored_ciphertexts(game):
    referee, alice, bob = game
    before = [[stored_number(cell) for cell in row] for row in bob.encrypted_board.cells]

    referee.guess("Alice", 0, 0)
    XrayView(referee, use_color=False).render()

    after = [[stored_number(cell) for cell in row] for row in bob.encrypted_board.cells]
    assert after == before


def test_view_shows_a_failed_proof():
    alice = Player("Alice", Board.random(seed=1), TEST_KEY_BITS)
    liar = LyingPlayer("Mallory", Board.random(seed=2), TEST_KEY_BITS)
    referee = Referee(alice, liar)

    with pytest.raises(CheatingDetected):
        referee.check_boards()

    assert "proof FAILED" in XrayView(referee, use_color=False).render()
