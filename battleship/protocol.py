"""The network protocol: how messages travel between the Referee and the players.

Framing: TCP is a stream of bytes, so we need to know where one message ends.
We send ONE JSON object PER LINE ("JSON lines"). The receiver reads up to the
newline and parses that line.

Big numbers (public keys, ciphertexts, randomness) are sent as decimal STRINGS.
They are over 1,200 digits long; strings keep them exact in any JSON parser.

Only public information ever goes over the wire: public keys, ciphertexts,
guesses, HIT/MISS, and decryption proofs (m, r) for values the rules reveal anyway.
"""

import json
import socket

from phe.paillier import EncryptedNumber, PaillierPublicKey

from battleship.he_board import EncryptedBoard

DEFAULT_HOST = "127.0.0.1"  # this computer only; nothing outside can connect
DEFAULT_PORT = 5050

# ---------- message types ----------

HELLO = "HELLO"  # player -> referee: name, public key, encrypted board
WELCOME = "WELCOME"  # referee -> player: you are registered
DECRYPT_REQUEST = "DECRYPT_REQUEST"  # referee -> player: please decrypt and prove
DECRYPTION_PROOF = "DECRYPTION_PROOF"  # player -> referee: (value, randomness)
YOUR_TURN = "YOUR_TURN"  # referee -> player: send a guess
WAIT = "WAIT"  # referee -> player: the opponent is guessing
GUESS = "GUESS"  # player -> referee: row and col
ERROR = "ERROR"  # referee -> player: guess rejected, turn kept
RESULT = "RESULT"  # referee -> both: public outcome of one guess
GAME_OVER = "GAME_OVER"  # referee -> both: winner, or why the game stopped


class ConnectionClosed(Exception):
    """The other side closed the connection."""


class Connection:
    """A socket that sends and receives whole JSON messages, one per line."""

    def __init__(self, sock: socket.socket):
        self.sock = sock
        self.reader = sock.makefile("r", encoding="utf-8")
        self.writer = sock.makefile("w", encoding="utf-8")

    def send(self, message: dict) -> None:
        self.writer.write(json.dumps(message) + "\n")
        self.writer.flush()  # push it onto the network now, do not wait for more

    def receive(self) -> dict:
        line = self.reader.readline()
        if line == "":  # readline returns "" only when the other side has closed
            raise ConnectionClosed("the other side closed the connection")
        return json.loads(line)

    def close(self) -> None:
        self.reader.close()
        self.writer.close()
        self.sock.close()


# ---------- turning crypto objects into JSON and back ----------


def public_key_to_json(public_key: PaillierPublicKey) -> str:
    """A Paillier public key is just the number n."""
    return str(public_key.n)


def public_key_from_json(data: str) -> PaillierPublicKey:
    return PaillierPublicKey(int(data))


def encrypted_board_to_json(encrypted_board: EncryptedBoard) -> list[list[str]]:
    """10x10 ciphertexts -> 10x10 decimal strings."""
    rows = []
    for row in encrypted_board.cells:
        rows.append([str(cell.ciphertext()) for cell in row])
    return rows


def encrypted_board_from_json(public_key: PaillierPublicKey, data: list[list[str]]) -> EncryptedBoard:
    """10x10 decimal strings -> an EncryptedBoard the Referee can compute on."""
    cells = []
    for row in data:
        cells.append([EncryptedNumber(public_key, int(text)) for text in row])
    return EncryptedBoard(public_key, cells)
