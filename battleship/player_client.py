"""A player as a network client (terminals 2 and 3).

Run with:
    uv run python -m battleship.player_client --name Alice
    uv run python -m battleship.player_client --name Bob

This process is the ONLY place where this player's private key and plaintext
board exist. It sends the Referee only public information: the public key, the
encrypted board, guesses, and decryption proofs.
"""

import argparse
import socket

from battleship.board import BOARD_SIZE, Board
from battleship.coordinates import ROW_LETTERS, format_coordinate, parse_coordinate
from battleship.he_board import DEFAULT_KEY_BITS
from battleship.player import Player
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
    encrypted_board_to_json,
    public_key_to_json,
)


def play_game(connection: Connection, player: Player, choose_guess, show) -> dict:
    """Register with the Referee, then answer its messages until the game ends.

    choose_guess() -> (row, col)   asks for the next target (keyboard, or a script in tests)
    show(message)                  displays a message from the Referee
    Returns the final GAME_OVER message.
    """
    connection.send(
        {
            "type": HELLO,
            "name": player.name,
            "public_key": public_key_to_json(player.public_key),
            "encrypted_board": encrypted_board_to_json(player.encrypted_board),
        }
    )

    while True:
        message = connection.receive()
        kind = message["type"]

        if kind == DECRYPT_REQUEST:
            proof = player.prove_decryption(int(message["ciphertext"]))
            connection.send(
                {"type": DECRYPTION_PROOF, "value": str(proof.value), "randomness": str(proof.randomness)}
            )
        elif kind == YOUR_TURN:
            row, col = choose_guess()
            connection.send({"type": GUESS, "row": row, "col": col})
        elif kind == GAME_OVER:
            show(message)
            return message
        else:  # WELCOME, WAIT, ERROR, RESULT: just display them
            show(message)


# ---------- console input and output ----------


def ask_for_guess() -> tuple[int, int]:
    """Keep asking until the player types a cell name like D8."""
    while True:
        text = input("Your target (e.g. D8): ")
        try:
            return parse_coordinate(text)
        except ValueError as error:
            print(f"  {error}")


def describe(message: dict, my_name: str) -> str:
    """Turn a Referee message into one line of text for the console."""
    kind = message["type"]
    if kind == WELCOME:
        return "Registered with the Referee. Waiting for the game to start..."
    if kind == WAIT:
        return f"Waiting for {message['attacker']} to fire..."
    if kind == ERROR:
        return f"Not accepted: {message['reason']} (still your turn)"
    if kind == RESULT:
        cell = format_coordinate(message["row"], message["col"])
        who = "You" if message["attacker"] == my_name else message["attacker"]
        return f"{who} fired at {cell}: {message['outcome']}"
    if kind == GAME_OVER:
        if message["winner"] is None:
            return f"Game over: {message['reason']}"
        if message["winner"] == my_name:
            return "Game over: you sank the whole fleet. You win!"
        return f"Game over: {message['winner']} wins."
    return str(message)


def print_own_board(board: Board) -> None:
    print("   " + " ".join(f"{col + 1:>2}" for col in range(BOARD_SIZE)))
    for row in range(BOARD_SIZE):
        cells = " ".join(" #" if board.grid[row][col] else " ." for col in range(BOARD_SIZE))
        print(f" {ROW_LETTERS[row]} {cells}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Join a homomorphic Battleship game as a player.")
    parser.add_argument("--name", required=True)
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--key-bits", type=int, default=DEFAULT_KEY_BITS)
    args = parser.parse_args()

    board = Board.random()
    print(f"Your fleet, {args.name} (only you can see this):")
    print_own_board(board)

    print(f"Generating a {args.key_bits}-bit key and encrypting your board (a few seconds)...")
    player = Player(args.name, board, args.key_bits)

    sock = socket.create_connection((args.host, args.port))
    connection = Connection(sock)
    try:
        play_game(connection, player, ask_for_guess, lambda message: print(describe(message, args.name)))
    finally:
        connection.close()


if __name__ == "__main__":
    main()
