"""Tests for the encrypted board: every crypto answer must match the plaintext answer."""

import pytest

from battleship.board import BOARD_SIZE, TOTAL_SHIP_CELLS, Board
from battleship.he_board import (
    DEFAULT_KEY_BITS,
    EncryptedBoard,
    decrypt_value,
    encrypt_board,
    generate_keypair,
)

# Small keys keep the tests fast; the maths is the same at 2048 bits.
TEST_KEY_BITS = 512


@pytest.fixture(scope="module")
def keys():
    """One key pair shared by every test in this file (key generation is the slow part)."""
    return generate_keypair(TEST_KEY_BITS)


@pytest.fixture(scope="module")
def board():
    return Board.random(seed=7)


@pytest.fixture(scope="module")
def encrypted(board, keys):
    public_key, _ = keys
    return encrypt_board(board, public_key)


# ---------- the required "crypto == plaintext" test ----------


def test_every_encrypted_guess_matches_the_plaintext_board(board, keys, encrypted):
    _, private_key = keys

    for row in range(BOARD_SIZE):
        for col in range(BOARD_SIZE):
            encrypted_answer = encrypted.evaluate_guess(row, col)
            plaintext_answer = board.grid[row][col]

            assert decrypt_value(private_key, encrypted_answer) == plaintext_answer


# ---------- what the Referee sees ----------


def test_all_stored_ciphertexts_are_different(encrypted):
    all_ciphertexts = [cell.ciphertext() for row in encrypted.cells for cell in row]

    # 84 cells hold 0 and 16 hold 1, yet no two ciphertexts are equal:
    # fresh randomness per cell means nobody can group "equal" cells.
    assert len(set(all_ciphertexts)) == BOARD_SIZE * BOARD_SIZE


def test_guess_result_is_rerandomized_but_keeps_its_value(board, keys, encrypted):
    _, private_key = keys
    row, col = 1, 6  # a ship cell on the seed-7 board

    stored = encrypted.cells[row][col]
    sent = encrypted.evaluate_guess(row, col)

    assert sent.ciphertext() != stored.ciphertext()
    assert decrypt_value(private_key, sent) == decrypt_value(private_key, stored) == 1


def test_guessing_the_same_cell_twice_gives_different_ciphertexts(encrypted):
    first = encrypted.evaluate_guess(0, 0)
    second = encrypted.evaluate_guess(0, 0)

    assert first.ciphertext() != second.ciphertext()


def test_out_of_bounds_guess_is_rejected(encrypted):
    with pytest.raises(ValueError):
        encrypted.evaluate_guess(10, 0)


# ---------- sum check ----------


def test_encrypted_sum_decrypts_to_sixteen(keys, encrypted):
    _, private_key = keys

    assert decrypt_value(private_key, encrypted.encrypted_sum()) == TOTAL_SHIP_CELLS


def test_sum_check_catches_a_tampered_board(board, keys):
    public_key, private_key = keys
    tampered = encrypt_board(board, public_key)

    # Secretly turn one water cell into a ship cell: 17 ship cells now.
    water_row, water_col = 0, 0
    assert board.grid[water_row][water_col] == 0
    tampered.cells[water_row][water_col] = public_key.encrypt(1)

    assert decrypt_value(private_key, tampered.encrypted_sum()) == TOTAL_SHIP_CELLS + 1


# ---------- construction ----------


def test_encrypted_board_must_be_ten_by_ten(keys):
    public_key, _ = keys
    one_row = [[public_key.encrypt(0)] * BOARD_SIZE]

    with pytest.raises(ValueError):
        EncryptedBoard(public_key, one_row)


def test_real_games_use_2048_bit_keys():
    assert DEFAULT_KEY_BITS == 2048
