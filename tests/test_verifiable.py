"""Tests for verifiable decryption: honest owners pass, lying owners are caught."""

import pytest

from battleship.board import TOTAL_SHIP_CELLS, Board
from battleship.he_board import encrypt_board, generate_keypair
from battleship.verifiable import (
    DecryptionProof,
    encrypt_with_randomness,
    prove_decryption,
    verify_decryption,
)

TEST_KEY_BITS = 512


@pytest.fixture(scope="module")
def keys():
    return generate_keypair(TEST_KEY_BITS)


@pytest.fixture(scope="module")
def board():
    return Board.random(seed=7)


@pytest.fixture(scope="module")
def encrypted(board, keys):
    public_key, _ = keys
    return encrypt_board(board, public_key)


# ---------- the building blocks ----------


def test_encrypt_with_randomness_matches_phe(keys):
    public_key, _ = keys

    # phe's own raw_encrypt with a fixed r must give the same number as our formula.
    assert encrypt_with_randomness(public_key, 1, 12345) == public_key.raw_encrypt(1, r_value=12345)


def test_owner_recovers_the_exact_randomness(keys):
    public_key, private_key = keys
    known_r = 987654321
    ciphertext = encrypt_with_randomness(public_key, 1, known_r)

    proof = prove_decryption(private_key, ciphertext)

    assert proof == DecryptionProof(value=1, randomness=known_r)


# ---------- honest owner ----------


@pytest.mark.parametrize("row, col", [(1, 6), (0, 0)])  # a ship cell and a water cell
def test_honest_guess_result_is_accepted(board, keys, encrypted, row, col):
    public_key, private_key = keys
    ciphertext = encrypted.evaluate_guess(row, col).ciphertext()  # the number the Referee sends

    proof = prove_decryption(private_key, ciphertext)

    assert proof.value == board.grid[row][col]
    assert verify_decryption(public_key, ciphertext, proof)


def test_honest_sum_check_is_accepted(keys, encrypted):
    public_key, private_key = keys
    ciphertext = encrypted.encrypted_sum().ciphertext()

    proof = prove_decryption(private_key, ciphertext)

    assert proof.value == TOTAL_SHIP_CELLS
    assert verify_decryption(public_key, ciphertext, proof)


# ---------- lying owner ----------


def test_owner_claiming_miss_on_a_hit_is_caught(keys, encrypted):
    public_key, private_key = keys
    ciphertext = encrypted.evaluate_guess(1, 6).ciphertext()  # a HIT
    honest = prove_decryption(private_key, ciphertext)

    lie = DecryptionProof(value=0, randomness=honest.randomness)

    assert not verify_decryption(public_key, ciphertext, lie)


def test_lying_owner_cannot_find_another_randomness(keys, encrypted):
    public_key, _ = keys
    ciphertext = encrypted.evaluate_guess(1, 6).ciphertext()  # a HIT

    # Try many different r values for the lie "MISS": none can rebuild c.
    for fake_r in range(2, 200):
        lie = DecryptionProof(value=0, randomness=fake_r)
        assert not verify_decryption(public_key, ciphertext, lie)


def test_owner_hiding_a_tampered_board_is_caught(board, keys):
    public_key, private_key = keys
    tampered = encrypt_board(board, public_key)
    tampered.cells[0][0] = public_key.encrypt(1)  # 17 ship cells now
    ciphertext = tampered.encrypted_sum().ciphertext()
    honest = prove_decryption(private_key, ciphertext)
    assert honest.value == TOTAL_SHIP_CELLS + 1

    lie = DecryptionProof(value=TOTAL_SHIP_CELLS, randomness=honest.randomness)

    assert not verify_decryption(public_key, ciphertext, lie)


# ---------- malformed proofs ----------


@pytest.mark.parametrize(
    "bad_proof_maker",
    [
        lambda n: DecryptionProof(value=-1, randomness=5),  # value below range
        lambda n: DecryptionProof(value=n, randomness=5),  # value above range
        lambda n: DecryptionProof(value=1, randomness=0),  # r must be at least 1
        lambda n: DecryptionProof(value=1, randomness=n),  # r must be below n
    ],
)
def test_malformed_proofs_are_rejected(keys, encrypted, bad_proof_maker):
    public_key, _ = keys
    ciphertext = encrypted.evaluate_guess(1, 6).ciphertext()

    assert not verify_decryption(public_key, ciphertext, bad_proof_maker(public_key.n))
