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

- Each player has their own **10×10 board**.
- The fleet is **five ships of length 5, 4, 3, 2 and 2** (16 ship cells in total).
- Ships are **straight** (horizontal or vertical), **fully on the board** and **never overlap**.
  Ships may touch each other.
- Fleets are placed **randomly** using the operating system's secure randomness
  (`random.SystemRandom`), and checked against the rules before the board is encrypted.
  The player sees their own fleet; nobody else does.
- Players take turns guessing one cell of the opponent's board and learn only **HIT** or **MISS**.
- The first player to hit all **16** ship cells of the opponent wins.

## Design

_TODO: components (Referee, Player), message flow for one turn._

## Cryptographic protocol

We use the **Paillier** cryptosystem (`phe`, 2048-bit keys). Each player generates
their own key pair; the private key never leaves that player's process.

Paillier is **additively homomorphic**:

| Operation on ciphertexts | Effect on plaintexts | Used for |
|---|---|---|
| `Enc(a) · Enc(b) mod n²` | `a + b` | sum check, rerandomization |
| `Enc(a)^k mod n²` | `k · a` | (verifiable decryption, milestone 3) |

**1. Board encryption (owner).** The 10×10 board is a grid of 0 (water) and 1 (ship).
The owner encrypts every cell separately with a fresh random `r`, giving 100 ciphertexts.
Because encryption is randomized, all 100 ciphertexts look different and unrelated,
even though 84 of them encrypt 0.

**2. Sum check (Referee + owner).** The Referee multiplies all 100 ciphertexts,
which gives `Enc(Σ cells)` without decrypting anything. The owner decrypts it and the
Referee checks the result is **16**. This detects a corrupted or wrongly built encrypted
board. It cannot prove that every cell is 0 or 1 (that would need multiplying two
ciphertexts, which Paillier cannot do).

*Alternative considered:* a masked zero-test, `Enc(k · (Σ − 16))` with random `k`,
would reveal only "equal or not". We do not use it because the decryptor is the board
owner, who already knows the sum, so masking would hide nothing.

**3. Hit evaluation (Referee).** For a guess `(row, col)` the Referee takes the stored
ciphertext and adds a fresh `Enc(0)`:
`Enc(b) · Enc(0) = Enc(b)` with new randomness (**rerandomization**). The value is
unchanged but the ciphertext cannot be linked to the stored one. The owner decrypts
it: 1 = HIT, 0 = MISS. The whole board is never decrypted.

_TODO (milestone 3): verifiable decryption._

## Who holds what

_TODO: table of keys and ciphertexts per party._

## Trust assumptions

_TODO: honest-but-curious model, what the Referee is trusted for._

## Limitations

_TODO._

## Example game transcript

_TODO (milestone 7)._
