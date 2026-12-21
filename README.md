# Homomorphic Battleship

A two-player, console-based Battleship game where each player's board is protected
with **Paillier homomorphic encryption** (via the [`phe`](https://pypi.org/project/phe/) library).
A Referee checks every guess on the *encrypted* board, so it never sees where the ships are.

> 🚧 Work in progress. Sections marked _TODO_ are filled in as milestones land.

## Installation

Requires [uv](https://docs.astral.sh/uv/) and Python 3.11+.

```bash
git clone https://github.com/Amarmandal/he-based-battleship-game.git
cd he-based-battleship-game
uv sync
```

`uv sync` creates `.venv/` and installs the exact versions pinned in `uv.lock`.

## Running the tests

```bash
uv run pytest
```

## Playing the game

_TODO (milestone 5): start the Referee and two players in three terminals._

## Game rules

_TODO (milestone 1): board size, fleet, placement rules, turns, winning._

## Design

_TODO: components (Referee, Player), message flow for one turn._

## Cryptographic protocol

_TODO (milestones 2–3): encryption of the board, sum check, hit evaluation,
rerandomization, verifiable decryption._

## Who holds what

_TODO: table of keys and ciphertexts per party._

## Trust assumptions

_TODO: honest-but-curious model, what the Referee is trusted for._

## Limitations

_TODO._

## Example game transcript

_TODO (milestone 7)._
