"""End-to-end tests over real sockets: a Referee server and two player clients.

Each party runs in its own thread and talks only through localhost sockets,
exactly like the three terminals (but inside one test process).
"""

import json
import socket
import threading

from battleship.board import BOARD_SIZE, Board
from battleship.player import Player
from battleship.player_client import play_game
from battleship.protocol import ERROR, GAME_OVER, HELLO, Connection
from battleship.referee_server import run_referee
from battleship.verifiable import DecryptionProof

TEST_KEY_BITS = 512
TIMEOUT_SECONDS = 60


def ship_cells(board):
    return [(r, c) for r in range(BOARD_SIZE) for c in range(BOARD_SIZE) if board.grid[r][c] == 1]


def water_cells(board):
    return [(r, c) for r in range(BOARD_SIZE) for c in range(BOARD_SIZE) if board.grid[r][c] == 0]


class LyingPlayer(Player):
    """Answers every decryption request with a wrong value."""

    def prove_decryption(self, ciphertext):
        honest = super().prove_decryption(ciphertext)
        return DecryptionProof(value=honest.value + 1, randomness=honest.randomness)


def run_network_game(first: Player, second: Player, first_targets, second_targets):
    """Start a Referee and two clients; return (referee, messages seen by each client)."""
    listener = socket.create_server(("127.0.0.1", 0))  # port 0 = any free port
    port = listener.getsockname()[1]
    outcome = {}

    referee_thread = threading.Thread(
        target=lambda: outcome.update(referee=run_referee(listener, show=lambda line: None))
    )
    referee_thread.start()

    # Connect in a fixed order so `first` is registered first and moves first.
    first_connection = Connection(socket.create_connection(("127.0.0.1", port)))
    second_connection = Connection(socket.create_connection(("127.0.0.1", port)))

    seen = {first.name: [], second.name: []}
    client_threads = []
    for player, connection, targets in [
        (first, first_connection, iter(first_targets)),
        (second, second_connection, iter(second_targets)),
    ]:
        thread = threading.Thread(
            target=play_game,
            args=(connection, player, lambda targets=targets: next(targets), seen[player.name].append),
        )
        thread.start()
        client_threads.append(thread)

    for thread in [referee_thread, *client_threads]:
        thread.join(TIMEOUT_SECONDS)
        assert not thread.is_alive(), "the network game did not finish in time"

    listener.close()
    return outcome["referee"], seen


def test_full_game_over_sockets_ends_with_the_right_winner():
    alice = Player("Alice", Board.random(seed=1), TEST_KEY_BITS)
    bob = Player("Bob", Board.random(seed=2), TEST_KEY_BITS)

    referee, seen = run_network_game(alice, bob, ship_cells(bob.board), water_cells(alice.board))

    assert referee.winner == "Alice"
    for messages in seen.values():
        final = messages[-1]
        assert final["type"] == GAME_OVER
        assert final["winner"] == "Alice"


def test_invalid_guesses_over_the_network_keep_the_turn():
    alice = Player("Alice", Board.random(seed=1), TEST_KEY_BITS)
    bob = Player("Bob", Board.random(seed=2), TEST_KEY_BITS)
    first_hit = ship_cells(bob.board)[0]
    # Off the board, then a real hit, then the same hit again, then the rest.
    alice_targets = [(10, 0), first_hit, first_hit] + ship_cells(bob.board)[1:]

    referee, seen = run_network_game(alice, bob, alice_targets, water_cells(alice.board))

    errors = [m for m in seen["Alice"] if m["type"] == ERROR]
    assert len(errors) == 2
    assert "not on the board" in errors[0]["reason"]
    assert "already fired" in errors[1]["reason"]
    assert referee.winner == "Alice"


def test_cheating_player_is_caught_and_both_sides_are_told():
    alice = Player("Alice", Board.random(seed=1), TEST_KEY_BITS)
    mallory = LyingPlayer("Mallory", Board.random(seed=2), TEST_KEY_BITS)

    referee, seen = run_network_game(alice, mallory, [], [])

    assert referee.winner is None
    for messages in seen.values():
        assert messages[-1]["type"] == GAME_OVER
        assert "cheating detected" in messages[-1]["reason"]


def test_hello_message_contains_no_secrets():
    player = Player("Alice", Board.random(seed=1), TEST_KEY_BITS)
    client_side, referee_side = socket.socketpair()
    client, referee = Connection(client_side), Connection(referee_side)

    thread = threading.Thread(target=play_game, args=(client, player, lambda: (0, 0), lambda m: None))
    thread.start()
    hello = referee.receive()
    referee.send({"type": GAME_OVER, "winner": None, "reason": "test finished"})
    thread.join(TIMEOUT_SECONDS)

    assert hello["type"] == HELLO
    text = json.dumps(hello)
    assert str(player._private_key.p) not in text
    assert str(player._private_key.q) not in text
    assert set(hello) == {"type", "name", "public_key", "encrypted_board"}  # no board, no key
    client.close()
    referee.close()
