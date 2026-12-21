"""The encrypted board: Paillier keys, board encryption, sum check and hit testing.

Who calls what:
  Owner   (has the private key) -> generate_keypair, encrypt_board, decrypt_value
  Referee (public key only)     -> EncryptedBoard.encrypted_sum, EncryptedBoard.evaluate_guess

The two homomorphic operations we use (phe overloads + and * for them):
  Enc(a) + Enc(b) = Enc(a + b)   inside phe: multiply the ciphertexts mod n^2
  Enc(a) * k      = Enc(k * a)   inside phe: raise the ciphertext to the power k mod n^2
"""

from phe import paillier
from phe.paillier import EncryptedNumber, PaillierPrivateKey, PaillierPublicKey

from battleship.board import BOARD_SIZE, Board, is_in_bounds

# Real games use 2048-bit keys. Tests pass a smaller size to stay fast.
DEFAULT_KEY_BITS = 2048


def generate_keypair(key_bits: int = DEFAULT_KEY_BITS) -> tuple[PaillierPublicKey, PaillierPrivateKey]:
    """Owner: create a fresh Paillier key pair. The private key never leaves the owner."""
    return paillier.generate_paillier_keypair(n_length=key_bits)


class EncryptedBoard:
    """What the Referee holds: one player's public key and 100 ciphertexts.

    There is deliberately no private key in here. Everything this class does
    works on ciphertexts only, so the Referee never learns where the ships are.
    """

    def __init__(self, public_key: PaillierPublicKey, cells: list[list[EncryptedNumber]]):
        if len(cells) != BOARD_SIZE or any(len(row) != BOARD_SIZE for row in cells):
            raise ValueError(f"an encrypted board must be {BOARD_SIZE}x{BOARD_SIZE} ciphertexts")
        self.public_key = public_key
        self.cells = cells

    def encrypted_sum(self) -> EncryptedNumber:
        """Referee: add up all 100 encrypted cells without decrypting any of them.

        Returns Enc(number of ship cells). The owner decrypts it and the
        Referee checks the answer is 16.
        """
        total = self.public_key.encrypt(0)
        for row in self.cells:
            for cell in row:
                total = total + cell  # Enc(total) + Enc(cell) = Enc(total + cell)
        return total

    def evaluate_guess(self, row: int, col: int) -> EncryptedNumber:
        """Referee: produce the encrypted answer (1 = ship, 0 = water) for one guess.

        We return the stored cell plus a fresh Enc(0). The value is unchanged,
        but the ciphertext looks brand new (rerandomization), so what is sent out
        cannot be matched against the stored board.
        """
        if not is_in_bounds(row, col):
            raise ValueError(f"guess ({row}, {col}) is not on the board")

        stored_cell = self.cells[row][col]
        fresh_zero = self.public_key.encrypt(0)
        return stored_cell + fresh_zero  # Enc(b) + Enc(0) = Enc(b), new randomness


def encrypt_board(board: Board, public_key: PaillierPublicKey) -> EncryptedBoard:
    """Owner: encrypt every cell of the 0/1 grid.

    public_key.encrypt picks a fresh random r for every call, so two cells with
    the same value still get completely different ciphertexts.
    """
    cells = []
    for row in board.grid:
        encrypted_row = []
        for value in row:
            encrypted_row.append(public_key.encrypt(value))
        cells.append(encrypted_row)
    return EncryptedBoard(public_key, cells)


def decrypt_value(private_key: PaillierPrivateKey, ciphertext: EncryptedNumber) -> int:
    """Owner: decrypt one ciphertext (a guess result or the fleet sum)."""
    return private_key.decrypt(ciphertext)
