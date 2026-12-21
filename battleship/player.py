"""A player: owns a plaintext board and a private key, and answers decryption requests.

Everything secret about a player lives in this object and never leaves it:
  - the plaintext board (where the ships are)
  - the private key

What the outside world (the Referee) may use:
  - name, public_key, encrypted_board
  - prove_decryption(ciphertext) -> DecryptionProof
"""

from battleship.board import Board
from battleship.he_board import DEFAULT_KEY_BITS, encrypt_board, generate_keypair
from battleship.verifiable import DecryptionProof, prove_decryption


class Player:
    def __init__(self, name: str, board: Board, key_bits: int = DEFAULT_KEY_BITS):
        self.name = name
        self.board = board

        # The leading underscore is a Python convention for "private: do not touch from outside".
        self.public_key, self._private_key = generate_keypair(key_bits)
        self.encrypted_board = encrypt_board(board, self.public_key)

    def prove_decryption(self, ciphertext: int) -> DecryptionProof:
        """Decrypt a ciphertext the Referee sent us and prove the answer is honest."""
        return prove_decryption(self._private_key, ciphertext)
