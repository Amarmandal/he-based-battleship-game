"""The Referee as a network server (terminal 1).

Run with:
    uv run python -m battleship.referee_server            # listens on 127.0.0.1:5050
    uv run python -m battleship.referee_server --xray     # also show what the Referee holds

The server waits for two players, checks their encrypted boards, then runs the
game. It reuses the milestone-4 Referee unchanged: each connected player is
wrapped in a RemotePlayer, which has the same name / public_key /
encrypted_board / prove_decryption as a local Player, but answers decryption
requests over the network.

This process never holds a private key or a plaintext board.
"""

import argparse
import socket

from battleship.protocol import (
    DEFAULT_HOST,
    DEFAULT_PORT,
    DECRYPT_REQUEST,
    DECRYPTION_PROOF,
    ERROR,
    GAME_OVER,
    GUESS,
    HELLO,
    RESULT,
    WAIT,
    WELCOME,
    YOUR_TURN,
    Connection,
    ConnectionClosed,
    encrypted_board_from_json,
    public_key_from_json,
)
from battleship.referee import CheatingDetected, InvalidGuess, Referee, TurnResult
from battleship.verifiable import DecryptionProof
from battleship.xray import XrayView

class RemotePlayer:
    """A player on the other end of a socket, seen through the Referee's eyes."""

    def __init__(self, name, public_key, encrypted_board, connection: Connection):
        self.name = name
        self.public_key = public_key
        self.encrypted_board = encrypted_board
        self.connection = connection

    def prove_decryption(self, ciphertext: int) -> DecryptionProof:
        """Send the ciphertext to the player and wait for their (value, randomness)."""
        self.connection.send({"type": DECRYPT_REQUEST, "ciphertext": str(ciphertext)})
        reply = self.connection.receive()
        if reply.get("type") != DECRYPTION_PROOF:
            raise CheatingDetected(f"{self.name} did not answer the decryption request")
        try:
            return DecryptionProof(value=int(reply["value"]), randomness=int(reply["randomness"]))
        except (KeyError, ValueError):
            raise CheatingDetected(f"{self.name} sent a malformed decryption proof")


def accept_player(listener: socket.socket, taken_names: set[str]) -> RemotePlayer | None:
    """Wait for one connection and register it. Return None if the HELLO is unusable."""
    sock, _address = listener.accept()
    connection = Connection(sock)
    try:
        hello = connection.receive()
        if hello.get("type") != HELLO:
            raise ValueError("the first message must be HELLO")

        name = str(hello["name"])
        if name in taken_names:
            raise ValueError(f"the name {name} is already taken")

        public_key = public_key_from_json(hello["public_key"])
        encrypted_board = encrypted_board_from_json(public_key, hello["encrypted_board"])
    except (ConnectionClosed, KeyError, ValueError, TypeError) as error:
        try:
            connection.send({"type": ERROR, "reason": f"registration refused: {error}"})
        except OSError:
            pass  # they already left; nothing more to say
        connection.close()
        return None

    connection.send({"type": WELCOME, "name": name})
    return RemotePlayer(name, public_key, encrypted_board, connection)


def broadcast(players: list[RemotePlayer], message: dict) -> None:
    """Send the same message to every player that is still connected."""
    for player in players:
        try:
            player.connection.send(message)
        except OSError:
            pass  # this player already disconnected


def result_message(result: TurnResult) -> dict:
    return {
        "type": RESULT,
        "attacker": result.attacker,
        "row": result.row,
        "col": result.col,
        "outcome": result.outcome,
        "winner": result.winner,
    }


def receive_valid_guess(referee: Referee, attacker: RemotePlayer) -> TurnResult:
    """Ask the attacker for guesses until one is valid. Invalid ones keep the turn."""
    while True:
        attacker.connection.send({"type": YOUR_TURN})
        message = attacker.connection.receive()
        if message.get("type") != GUESS:
            attacker.connection.send({"type": ERROR, "reason": "expected a GUESS message"})
            continue
        try:
            return referee.guess(attacker.name, int(message["row"]), int(message["col"]))
        except InvalidGuess as error:
            attacker.connection.send({"type": ERROR, "reason": str(error)})
        except (KeyError, ValueError, TypeError):
            attacker.connection.send({"type": ERROR, "reason": "malformed guess"})


def show_new_log_lines(referee: Referee, already_shown: int, show) -> int:
    """Print log lines added since last time. Returns how many lines are shown now."""
    for line in referee.log[already_shown:]:
        show(line)
    return len(referee.log)


def run_referee(listener: socket.socket, show=print, xray: bool = False) -> Referee | None:
    """Run one complete game on an already-listening socket."""
    players = []
    while len(players) < 2:
        player = accept_player(listener, {p.name for p in players})
        if player is not None:
            players.append(player)
            show(f"{player.name} joined")

    referee = Referee(players[0], players[1])
    xray_view = XrayView(referee) if xray else None
    shown = 0
    boards_checked = False
    try:
        show("Checking both encrypted boards (verified sum check)...")
        try:
            referee.check_boards()
        finally:
            if xray_view:
                xray_view.show(show)
        boards_checked = True
        shown = show_new_log_lines(referee, shown, show)

        while referee.winner is None:
            attacker, defender = referee.current_player, referee.opponent
            defender.connection.send({"type": WAIT, "attacker": attacker.name})
            result = receive_valid_guess(referee, attacker)
            broadcast(players, result_message(result))
            if xray_view:
                xray_view.show(show, game_over=referee.winner is not None)
            shown = show_new_log_lines(referee, shown, show)

        broadcast(players, {"type": GAME_OVER, "winner": referee.winner, "reason": "all ships sunk"})

    except CheatingDetected as error:
        if xray_view and boards_checked:
            xray_view.show(show, game_over=True)  # a lie during play: show the failed proof
        show(f"Game stopped: {error}")
        broadcast(players, {"type": GAME_OVER, "winner": None, "reason": f"cheating detected: {error}"})
    except (ConnectionClosed, ValueError):  # ValueError covers a line that is not valid JSON
        show("Game stopped: a player disconnected or sent unreadable data")
        broadcast(players, {"type": GAME_OVER, "winner": None, "reason": "a player disconnected"})
    finally:
        for player in players:
            player.connection.close()

    return referee


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the homomorphic Battleship Referee.")
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--xray", action="store_true", help="show the ciphertexts and proofs the Referee handles")
    args = parser.parse_args()

    with socket.create_server((args.host, args.port)) as listener:
        print(f"Referee listening on {args.host}:{args.port}. Waiting for two players...")
        run_referee(listener, xray=args.xray)


if __name__ == "__main__":
    main()
