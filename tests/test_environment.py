"""Smoke tests: prove the environment works before we build anything on top of it.

These check the three Paillier facts the whole game relies on:
  1. decrypt(encrypt(m)) == m
  2. adding two ciphertexts adds the plaintexts behind them
  3. multiplying a ciphertext by a plain number multiplies the plaintext
"""

from phe import paillier

# A small key keeps tests fast. Real games will use 2048 bits.
TEST_KEY_BITS = 512


def test_encrypt_then_decrypt_gives_back_the_message():
    public_key, private_key = paillier.generate_paillier_keypair(n_length=TEST_KEY_BITS)

    ciphertext = public_key.encrypt(1)

    assert private_key.decrypt(ciphertext) == 1


def test_same_message_encrypts_to_different_ciphertexts():
    public_key, _ = paillier.generate_paillier_keypair(n_length=TEST_KEY_BITS)

    first = public_key.encrypt(1)
    second = public_key.encrypt(1)

    # Fresh randomness every time, so an observer cannot spot equal cells.
    assert first.ciphertext() != second.ciphertext()


def test_adding_ciphertexts_adds_plaintexts():
    public_key, private_key = paillier.generate_paillier_keypair(n_length=TEST_KEY_BITS)

    encrypted_sum = public_key.encrypt(2) + public_key.encrypt(3)

    assert private_key.decrypt(encrypted_sum) == 5


def test_multiplying_by_plain_number_scales_plaintext():
    public_key, private_key = paillier.generate_paillier_keypair(n_length=TEST_KEY_BITS)

    encrypted_product = public_key.encrypt(4) * 3

    assert private_key.decrypt(encrypted_product) == 12
