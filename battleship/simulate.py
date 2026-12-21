"""Local simulation: two computer players play a full game against each other.

Run with:
    uv run python -m battleship.simulate                 # real 2048-bit keys (slower)
    uv run python -m battleship.simulate --key-bits 512  # quick demo

IMPORTANT: everything here runs in ONE Python process, so this is NOT a secure
boundary: the Referee and both players share memory. It only proves the game
logic and the crypto work together. referee_server.py and player_client.py
separate them into three processes that talk over sockets.
"""

import argparse
import random

from battleship.board import BOARD_SIZE, Board
from battleship.he_board import DEFAULT_KEY_BITS
from battleship.player import Player
from battleship.referee import Referee


def play_random_game(key_bits: int, seed: int | None = None) -> Referee:
    """Play until someone wins, each side guessing random cells it has not tried yet."""
    alice = Player("Alice", Board.random(), key_bits)
    bob = Player("Bob", Board.random(), key_bits)
    referee = Referee(alice, bob)
    referee.check_boards()

    rng = random.Random(seed)
    untried = {}
    for player in (alice, bob):
        cells = [(row, col) for row in range(BOARD_SIZE) for col in range(BOARD_SIZE)]
        rng.shuffle(cells)
        untried[player.name] = cells

    while referee.winner is None:
        attacker = referee.current_player.name
        row, col = untried[attacker].pop()
        referee.guess(attacker, row, col)

    return referee


def main() -> None:
    parser = argparse.ArgumentParser(description="Simulate a full homomorphic Battleship game locally.")
    parser.add_argument("--key-bits", type=int, default=DEFAULT_KEY_BITS)
    parser.add_argument("--seed", type=int, default=None, help="seed for the guess order only")
    args = parser.parse_args()

    referee = play_random_game(args.key_bits, args.seed)

    for line in referee.log:
        print(line)
    for name in referee.hits:
        print(f"{name}: {len(referee.hits[name])} hits, {len(referee.misses[name])} misses")


if __name__ == "__main__":
    main()
