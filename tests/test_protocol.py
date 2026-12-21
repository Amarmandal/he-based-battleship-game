"""Tests for cell names, message framing and crypto serialization."""

import socket

import pytest

from battleship.board import Board
from battleship.coordinates import format_coordinate, parse_coordinate
from battleship.he_board import decrypt_value, encrypt_board, generate_keypair
from battleship.protocol import (
    Connection,
    ConnectionClosed,
    encrypted_board_from_json,
    encrypted_board_to_json,
    public_key_from_json,
    public_key_to_json,
)

TEST_KEY_BITS = 512


# ---------- cell names ----------


@pytest.mark.parametrize(
    "text, expected",
    [("A1", (0, 0)), ("D8", (3, 7)), ("j10", (9, 9)), (" b 3 ", (1, 2))],
)
def test_parse_valid_cell_names(text, expected):
    assert parse_coordinate(text) == expected


@pytest.mark.parametrize("text", ["", "A", "K1", "A0", "A11", "1A", "AA"])
def test_parse_rejects_invalid_cell_names(text):
    with pytest.raises(ValueError):
        parse_coordinate(text)


def test_format_is_the_reverse_of_parse():
    for row in range(10):
        for col in range(10):
            assert parse_coordinate(format_coordinate(row, col)) == (row, col)


# ---------- framing ----------


def test_messages_arrive_whole_and_in_order():
    left, right = socket.socketpair()  # two connected sockets, no network needed
    sender, receiver = Connection(left), Connection(right)

    sender.send({"type": "PING", "number": "1"})
    sender.send({"type": "PING", "number": "2"})

    assert receiver.receive() == {"type": "PING", "number": "1"}
    assert receiver.receive() == {"type": "PING", "number": "2"}
    sender.close()
    receiver.close()


def test_receive_reports_a_closed_connection():
    left, right = socket.socketpair()
    sender, receiver = Connection(left), Connection(right)
    sender.close()

    with pytest.raises(ConnectionClosed):
        receiver.receive()
    receiver.close()


# ---------- crypto serialization ----------


def test_public_key_survives_the_round_trip():
    public_key, _ = generate_keypair(TEST_KEY_BITS)

    assert public_key_from_json(public_key_to_json(public_key)) == public_key


def test_encrypted_board_survives_the_round_trip():
    public_key, private_key = generate_keypair(TEST_KEY_BITS)
    board = Board.random(seed=7)
    data = encrypted_board_to_json(encrypt_board(board, public_key))

    # What the Referee rebuilds from the JSON must still decrypt to the original board.
    rebuilt = encrypted_board_from_json(public_key_from_json(public_key_to_json(public_key)), data)

    for row in range(10):
        for col in range(10):
            assert decrypt_value(private_key, rebuilt.cells[row][col]) == board.grid[row][col]


def test_serialized_board_is_plain_strings():
    public_key, _ = generate_keypair(TEST_KEY_BITS)
    data = encrypted_board_to_json(encrypt_board(Board.random(seed=7), public_key))

    assert all(isinstance(text, str) and text.isdigit() for row in data for text in row)
