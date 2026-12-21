"""The Referee: runs the game using only public keys and ciphertexts.

The Referee never holds a private key or a plaintext board. It:
  1. checks each player's encrypted board at the start (verified sum check = 16)
  2. enforces turn order and rejects invalid guesses WITHOUT consuming the turn
  3. evaluates each guess on the encrypted board and asks the owner to decrypt it
  4. verifies every decryption proof, so a lying owner is caught
  5. records unique hits and misses and declares the winner immediately

A "player" here is anything with: name, public_key, encrypted_board and
prove_decryption(ciphertext): a local Player object (simulate.py) or a
RemotePlayer network connection with the same methods (referee_server.py).

The Referee also keeps an audit trail (decryptions, turns) of
everything it checked. The --xray view draws from it; nothing in it is secret.
"""

from dataclasses import dataclass

from battleship.board import TOTAL_SHIP_CELLS, is_in_bounds
from battleship.coordinates import format_coordinate
from battleship.verifiable import DecryptionProof, verify_decryption

HIT = "HIT"
MISS = "MISS"

# Why the Referee asked for a decryption.
SUM_CHECK = "sum check"
GUESS = "guess"


class InvalidGuess(ValueError):
    """The guess breaks the rules. The turn is NOT consumed; the same player tries again."""


class CheatingDetected(Exception):
    """A player's decryption proof failed, or their board failed the sum check."""


@dataclass(frozen=True)
class DecryptionRecord:
    """One decryption the Referee asked for and checked."""

    owner: str
    purpose: str  # SUM_CHECK or GUESS
    ciphertext: int  # exactly what the Referee sent
    proof: DecryptionProof
    verified: bool


@dataclass(frozen=True)
class TurnResult:
    """The public outcome of one valid guess. Safe to show to both players."""

    attacker: str
    row: int
    col: int
    outcome: str  # HIT or MISS
    winner: str | None


class Referee:
    def __init__(self, first_player, second_player):
        self.players = [first_player, second_player]
        self.current_index = 0  # the first player starts
        self.winner = None

        # Per attacker name: the cells they have guessed, hit and missed.
        self.guessed = {player.name: set() for player in self.players}
        self.hits = {player.name: set() for player in self.players}
        self.misses = {player.name: set() for player in self.players}

        # Public log: coordinates and HIT/MISS only. Never keys, boards or randomness.
        self.log = []

        # Audit trail of what the Referee checked (used by the --xray view).
        self.decryptions = []  # every DecryptionRecord, in order
        self.turns = []  # every valid TurnResult, in order

    # ---------- helpers ----------

    @property
    def current_player(self):
        return self.players[self.current_index]

    @property
    def opponent(self):
        return self.players[1 - self.current_index]

    def _decrypt_with_proof(self, owner, ciphertext: int, purpose: str) -> int:
        """Ask the owner to decrypt, check their proof, and return the verified value."""
        proof = owner.prove_decryption(ciphertext)
        verified = verify_decryption(owner.public_key, ciphertext, proof)
        self.decryptions.append(DecryptionRecord(owner.name, purpose, ciphertext, proof, verified))
        if not verified:
            raise CheatingDetected(f"{owner.name} gave a false decryption proof")
        return proof.value

    # ---------- game start ----------

    def check_boards(self) -> None:
        """Verified sum check for both players: each encrypted board must hold 16 ship cells."""
        for player in self.players:
            encrypted_sum = player.encrypted_board.encrypted_sum().ciphertext()
            ship_cells = self._decrypt_with_proof(player, encrypted_sum, SUM_CHECK)
            if ship_cells != TOTAL_SHIP_CELLS:
                raise CheatingDetected(
                    f"{player.name}'s encrypted board has {ship_cells} ship cells, "
                    f"expected {TOTAL_SHIP_CELLS}"
                )
            self.log.append(f"{player.name}'s encrypted board passed the sum check")

    # ---------- one turn ----------

    def guess(self, attacker_name: str, row: int, col: int) -> TurnResult:
        """Process one guess. Raises InvalidGuess (turn not consumed) if it breaks a rule."""
        # 1. Validate everything BEFORE changing any state.
        if self.winner is not None:
            raise InvalidGuess(f"the game is over, {self.winner} won")
        if attacker_name != self.current_player.name:
            raise InvalidGuess(f"it is {self.current_player.name}'s turn, not {attacker_name}'s")
        if not is_in_bounds(row, col):
            raise InvalidGuess(f"({row}, {col}) is not on the board")
        if (row, col) in self.guessed[attacker_name]:
            raise InvalidGuess(f"you already fired at {format_coordinate(row, col)}")

        # 2. Evaluate the guess on the defender's ENCRYPTED board.
        defender = self.opponent
        ciphertext = defender.encrypted_board.evaluate_guess(row, col).ciphertext()

        # 3. The defender decrypts and proves; we verify.
        value = self._decrypt_with_proof(defender, ciphertext, GUESS)
        if value not in (0, 1):
            raise CheatingDetected(f"{defender.name}'s board cell decrypted to {value}, not 0 or 1")

        # 4. Record the result.
        self.guessed[attacker_name].add((row, col))
        if value == 1:
            outcome = HIT
            self.hits[attacker_name].add((row, col))
        else:
            outcome = MISS
            self.misses[attacker_name].add((row, col))
        self.log.append(f"{attacker_name} fires at {format_coordinate(row, col)}: {outcome}")

        # 5. Win immediately on the 16th unique hit; otherwise pass the turn.
        if len(self.hits[attacker_name]) == TOTAL_SHIP_CELLS:
            self.winner = attacker_name
            self.log.append(f"{attacker_name} sank the whole fleet and wins!")
        else:
            self.current_index = 1 - self.current_index

        result = TurnResult(attacker_name, row, col, outcome, self.winner)
        self.turns.append(result)
        return result
