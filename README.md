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

Open **three terminals** in the project folder.

```bash
# Terminal 1: the Referee (holds no private keys)
uv run python -m battleship.referee_server

# Terminal 2: the first player (moves first)
uv run python -m battleship.player_client --name Alice

# Terminal 3: the second player
uv run python -m battleship.player_client --name Bob
```

Each player is shown a randomly placed fleet and can keep it (`y` / Enter) or reshuffle
(`r`). Only then is the board encrypted (a few seconds with 2048-bit keys) and sent to
the Referee. Players then type targets such as `D8` (rows A–J, columns 1–10).

After every shot each player sees two grids side by side:

- **Your fleet:** `#` your ships, `X` your ships that were hit, `o` the opponent's misses.
- **Opponent's waters (fog of war):** `~` unknown, `X` your hits, `o` your misses.
  This grid is built only from the public HIT/MISS results, so it never shows more than
  the rules allow.

Colors are used in a real terminal and switched off automatically when output is
redirected to a file or the `NO_COLOR` environment variable is set.

### Crypto x-ray (what the Referee actually sees)

Start the Referee with `--xray` to see both encrypted boards exactly as the Referee
stores them (the first 6 digits of every ciphertext), redrawn after every turn:

```bash
uv run python -m battleship.referee_server --xray
```

```text
CRYPTO X-RAY · what the Referee holds (first 6 digits of each ciphertext)

Bob's encrypted board   sum check: 16 ✔ verified
          1      2      3      4      5      6      7      8      9     10
  A  800076 826646 263651 905879 435746 228782 863156 595186 250378 821012
  B X706442 631574 185993 772271 348056 436275 411218 896655 267483 689145
  ...
Last shot   Alice → B1   stored 706442… × Enc(0) = sent 805152…   proof ✔
```

- Ship cells (`Enc(1)`) and water cells (`Enc(0)`) look alike: without the private key
  there is no way to tell them apart.
- A guess never changes a stored ciphertext. The Referee sends a **new**, rerandomized
  ciphertext (`stored × Enc(0)`), so fired cells are only **highlighted** (red = hit,
  grey = miss; the last shot gets a solid highlight: red for a hit, light for a miss). In plain-text output they are marked `X` / `o`.
- Every decryption proof is checked (`proof ✔`).

The x-ray shows only what the Referee already holds, plus the public guesses and results,
so it reveals nothing new. When the output is redirected to a file it prints the full
view at the start and the end, and one "Last shot" line per turn in between.

### Network protocol

TCP carries one JSON object per line. Big numbers (keys, ciphertexts, proofs) are sent
as decimal strings.

| Direction | Message | Contents |
|---|---|---|
| player → Referee | `HELLO` | name, public key `n`, 100 ciphertexts |
| Referee → player | `WELCOME` | registration confirmed |
| Referee → player | `DECRYPT_REQUEST` | one ciphertext (sum check or a guess on this player's board) |
| player → Referee | `DECRYPTION_PROOF` | value `m`, randomness `r` |
| Referee → player | `YOUR_TURN` / `WAIT` | whose turn it is |
| player → Referee | `GUESS` | row, col |
| Referee → player | `ERROR` | why a guess was rejected (the turn is kept) |
| Referee → both | `RESULT` | attacker, cell, HIT/MISS, winner |
| Referee → both | `GAME_OVER` | winner, or why the game stopped |

The Referee identifies a guesser by **which connection** a message arrives on, not by a
name inside the message, and only reads a guess from the player whose turn it is.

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

| Module | Role |
|---|---|
| `board.py` | Plaintext board, fleet rules, secure random placement |
| `he_board.py` | Paillier keys, encrypted board, sum check, rerandomized hit evaluation |
| `verifiable.py` | Owner proves a decryption `(m, r)`; Referee checks it with the public key |
| `player.py` | Holds one player's plaintext board and private key; answers decryption requests |
| `referee.py` | Game engine: turns, guess validation, hit/miss records, winner; public keys and ciphertexts only |
| `simulate.py` | Local, single-process simulation of a full game |

**One turn (Alice attacks Bob):**

1. The Referee rejects the guess, *without consuming the turn*, if the game is over,
   it is not Alice's turn, the cell is off the board, or Alice already guessed it.
2. The Referee computes `c = EncBob[row][col] · EncBob(0)` (rerandomized).
3. Bob decrypts `c` and returns `(m, r)`; the Referee verifies `Enc(m, r) == c`.
4. The Referee records HIT (`m = 1`) or MISS (`m = 0`) and announces only that.
5. On Alice's 16th unique hit she wins immediately; otherwise the turn passes to Bob.

**Local simulation.** `uv run python -m battleship.simulate` plays a full game between
two computer players (add `--key-bits 512` for a fast demo). All parties run in one
Python process and share memory, so the simulation is **not a secure boundary**; it only
demonstrates that the game logic and cryptography work together.

## Cryptographic protocol

We use the **Paillier** cryptosystem (`phe`, 2048-bit keys). Each player generates
their own key pair; the private key never leaves that player's process.

Paillier is **additively homomorphic**:

| Operation on ciphertexts | Effect on plaintexts | Used for |
|---|---|---|
| `Enc(a) · Enc(b) mod n²` | `a + b` | sum check, rerandomization |
| `Enc(a)^k mod n²` | `k · a` | (not needed by the core protocol) |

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

**4. Verifiable decryption (owner proves, Referee checks).** Only the owner can decrypt,
so without extra care the Referee would have to trust the owner's word. Instead, every
decryption (each guess result and the sum check) comes with a proof:

1. The owner decrypts `c` to get `m`, then recovers the randomness `r` inside `c`:
   - strip the message: `c · ((1+n)^m)⁻¹ mod n² = rⁿ mod n²`
   - reduce mod `n` and take the n-th root with `d = n⁻¹ mod φ(n)`: `r = (rⁿ)ᵈ mod n`
     (the same idea as RSA decryption with exponent `e = n`; it needs the secret `φ(n)`).
2. The owner sends `(m, r)` to the Referee.
3. The Referee recomputes `(1+n)^m · rⁿ mod n²` with the **public key** and accepts only
   if it equals `c`.

Paillier encryption is a one-to-one map from `(m, r)` to `c`, so no other pair can
rebuild `c`: an owner who answers "MISS" for a hit, or "16" for a board with 17 ship
cells, is always caught. Revealing `r` leaks nothing new: it only opens this one
ciphertext, whose value (HIT/MISS or 16) is public anyway, and every cell was encrypted
with its own independent randomness.

## Who holds what

_TODO: table of keys and ciphertexts per party._

## Trust assumptions

_TODO: honest-but-curious model, what the Referee is trusted for._

## Limitations

_TODO._

## Example game transcript

_TODO (milestone 7)._
