"""Tests for the game engine: turns, invalid guesses, hit/miss records, winning, cheating."""

import pytest

from battleship.board import BOARD_SIZE, TOTAL_SHIP_CELLS, Board
from battleship.player import Player
from battleship.referee import HIT, MISS, CheatingDetected, InvalidGuess, Referee
from battleship.simulate import play_random_game
from battleship.verifiable import DecryptionProof

TEST_KEY_BITS = 512


def ship_cells(board: Board) -> list[tuple[int, int]]:
    return [(r, c) for r in range(BOARD_SIZE) for c in range(BOARD_SIZE) if board.grid[r][c] == 1]


def water_cells(board: Board) -> list[tuple[int, int]]:
    return [(r, c) for r in range(BOARD_SIZE) for c in range(BOARD_SIZE) if board.grid[r][c] == 0]


class LyingPlayer(Player):
    """A cheater: always reports a wrong value, reusing the real randomness."""

    def prove_decryption(self, ciphertext: int) -> DecryptionProof:
        honest = super().prove_decryption(ciphertext)
        if honest.value in (0, 1):
            fake_value = 1 - honest.value  # HIT <-> MISS
        else:
            fake_value = honest.value + 1  # a wrong sum
        return DecryptionProof(value=fake_value, randomness=honest.randomness)


@pytest.fixture
def alice():
    return Player("Alice", Board.random(seed=1), TEST_KEY_BITS)


@pytest.fixture
def bob():
    return Player("Bob", Board.random(seed=2), TEST_KEY_BITS)


@pytest.fixture
def referee(alice, bob):
    referee = Referee(alice, bob)
    referee.check_boards()
    return referee


# ---------- game start ----------


def test_honest_boards_pass_the_sum_check(referee):
    assert "Alice's encrypted board passed the sum check" in referee.log
    assert "Bob's encrypted board passed the sum check" in referee.log


def test_encrypted_board_with_wrong_ship_count_is_rejected(alice, bob):
    bob.encrypted_board.cells[0][0] = bob.public_key.encrypt(5)  # sum is no longer 16
    referee = Referee(alice, bob)

    with pytest.raises(CheatingDetected, match="ship cells"):
        referee.check_boards()


def test_owner_lying_about_the_sum_is_caught(alice):
    liar = LyingPlayer("Mallory", Board.random(seed=3), TEST_KEY_BITS)
    referee = Referee(alice, liar)

    with pytest.raises(CheatingDetected, match="Mallory"):
        referee.check_boards()


# ---------- turn order ----------


def test_first_player_starts(referee):
    assert referee.current_player.name == "Alice"


def test_turns_alternate_after_each_valid_guess(referee):
    referee.guess("Alice", 0, 0)
    assert referee.current_player.name == "Bob"

    referee.guess("Bob", 0, 0)
    assert referee.current_player.name == "Alice"


def test_guessing_out_of_turn_is_rejected_and_turn_is_kept(referee):
    with pytest.raises(InvalidGuess, match="turn"):
        referee.guess("Bob", 0, 0)

    assert referee.current_player.name == "Alice"


# ---------- invalid guesses ----------


@pytest.mark.parametrize("row, col", [(-1, 0), (0, -1), (10, 0), (0, 10)])
def test_out_of_bounds_guess_is_rejected_and_turn_is_kept(referee, row, col):
    with pytest.raises(InvalidGuess, match="not on the board"):
        referee.guess("Alice", row, col)

    assert referee.current_player.name == "Alice"
    assert referee.guessed["Alice"] == set()


def test_repeated_guess_is_rejected_and_turn_is_kept(referee):
    referee.guess("Alice", 4, 4)
    referee.guess("Bob", 0, 0)

    with pytest.raises(InvalidGuess, match="already guessed"):
        referee.guess("Alice", 4, 4)

    assert referee.current_player.name == "Alice"
    referee.guess("Alice", 4, 5)  # a fresh guess still works


# ---------- hits and misses ----------


def test_hit_and_miss_match_the_plaintext_board(referee, bob):
    hit_cell = ship_cells(bob.board)[0]
    miss_cell = water_cells(bob.board)[0]

    first = referee.guess("Alice", *hit_cell)
    referee.guess("Bob", 0, 0)
    second = referee.guess("Alice", *miss_cell)

    assert first.outcome == HIT
    assert second.outcome == MISS
    assert referee.hits["Alice"] == {hit_cell}
    assert referee.misses["Alice"] == {miss_cell}


def test_public_log_contains_no_secrets(referee):
    referee.guess("Alice", 0, 0)

    for line in referee.log:
        assert "randomness" not in line.lower()
        assert "key" not in line.lower()
        # Ciphertexts and keys are hundreds of digits long; no log word may be that long.
        longest_word = max(len(word) for word in line.split())
        assert longest_word < 30


# ---------- winning ----------


def test_sixteenth_hit_wins_immediately(referee, alice, bob):
    alice_targets = ship_cells(bob.board)  # all 16 of Bob's ship cells
    bob_targets = water_cells(alice.board)  # Bob only ever misses

    for turn in range(TOTAL_SHIP_CELLS):
        result = referee.guess("Alice", *alice_targets[turn])
        if turn < TOTAL_SHIP_CELLS - 1:
            assert result.winner is None
            referee.guess("Bob", *bob_targets[turn])

    assert result.winner == "Alice"
    assert referee.winner == "Alice"
    assert len(referee.hits["Alice"]) == TOTAL_SHIP_CELLS


def test_no_guesses_after_the_game_is_won(referee, alice, bob):
    alice_targets = ship_cells(bob.board)
    bob_targets = water_cells(alice.board)
    for turn in range(TOTAL_SHIP_CELLS):
        referee.guess("Alice", *alice_targets[turn])
        if referee.winner is None:
            referee.guess("Bob", *bob_targets[turn])

    with pytest.raises(InvalidGuess, match="game is over"):
        referee.guess("Bob", 9, 9)


# ---------- cheating mid-game ----------


def test_defender_lying_about_a_hit_is_caught(alice):
    liar = LyingPlayer("Mallory", Board.random(seed=3), TEST_KEY_BITS)
    referee = Referee(alice, liar)  # skip check_boards: catch the lie during play

    with pytest.raises(CheatingDetected, match="Mallory"):
        referee.guess("Alice", *ship_cells(liar.board)[0])


# ---------- full game ----------


def test_a_full_random_game_ends_with_a_winner():
    referee = play_random_game(key_bits=TEST_KEY_BITS, seed=0)

    assert referee.winner in ("Alice", "Bob")
    assert len(referee.hits[referee.winner]) == TOTAL_SHIP_CELLS
