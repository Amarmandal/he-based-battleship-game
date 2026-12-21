# Homomorphic Battleship

Two-player console Battleship where each board is encrypted with **Paillier** homomorphic
encryption ([`phe`](https://pypi.org/project/phe/), 2048-bit keys). A Referee answers every
guess using only ciphertexts, so it never learns where the ships are.

## Install

Requires [uv](https://docs.astral.sh/uv/) and Python 3.11+.

```bash
git clone https://github.com/Amarmandal/he-based-battleship-game.git
cd he-based-battleship-game
uv sync
```

## Test

```bash
uv run pytest
```

## Play

Three terminals, three processes:

```bash
uv run python -m battleship.referee_server              # terminal 1 (add --xray to see what it holds)
uv run python -m battleship.player_client --name Alice  # terminal 2, moves first
uv run python -m battleship.player_client --name Bob    # terminal 3
```

Each player keeps (`y`) or reshuffles (`r`) a random fleet, then types targets like `D8`.
Defaults: `127.0.0.1:5050` (`--host`, `--port`); `--key-bits 512` gives a quick demo game.

A single-process demo is also available: `uv run python -m battleship.simulate --key-bits 512`.

## Rules

- 10×10 board per player; fleet of 5, 4, 3, 2, 2 (16 ship cells).
- Ships are straight, fully on the board and never overlap (touching is allowed).
- Fleets are placed with secure randomness (`random.SystemRandom`) and validated before encryption.
- Players alternate turns. A guess reveals only HIT or MISS.
- Off-board and repeated guesses are rejected without using up the turn.
- The first player to hit all 16 opponent ship cells wins immediately.

## Design

| Module | Role |
|---|---|
| `board.py` | Plaintext board, fleet validation, random placement |
| `he_board.py` | Keys, encrypted board, sum check, rerandomized hit evaluation |
| `verifiable.py` | Decryption proofs `(m, r)` and their public-key check |
| `player.py` | A player's plaintext board and private key |
| `referee.py` | Game engine: turns, validation, records, winner (ciphertexts only) |
| `protocol.py` | JSON-lines messages and serialization |
| `referee_server.py`, `player_client.py` | The three networked processes |
| `console_ui.py`, `xray.py` | Player grids (fog of war) and the Referee's x-ray view |

**One turn (Alice attacks Bob):** the Referee validates the guess, computes
`c = EncBob[cell] · EncBob(0)`, Bob decrypts `c` and returns `(m, r)`, the Referee verifies
`Enc(m, r) = c`, then announces HIT (`m = 1`) or MISS (`m = 0`).

## Cryptographic protocol

| HE operation | Effect | Used for |
|---|---|---|
| `Enc(a) · Enc(b) mod n²` | `Enc(a + b)` | sum check, rerandomization |

1. **Board encryption (owner).** Each of the 100 cells (0 = water, 1 = ship) is encrypted
   separately with fresh randomness, so all ciphertexts look unrelated.
2. **Sum check (Referee).** The product of all 100 ciphertexts is `Enc(Σ cells)`. The owner
   decrypts it with a proof, and the Referee checks that the result is 16.
3. **Hit evaluation (Referee).** `Enc(b) · Enc(0)` is a fresh-looking `Enc(b)`. Only this
   rerandomized ciphertext is decrypted. The board is never decrypted as a whole.
4. **Verifiable decryption.** The owner returns `m` and the randomness `r` inside `c`,
   recovered with the private key (`r = (c · (1+n)^(−m) mod n)^(n⁻¹ mod φ(n)) mod n`,
   the same idea as RSA decryption with `e = n`). The Referee recomputes
   `(1+n)^m · rⁿ mod n²` with the public key. Paillier encryption is one-to-one,
   so a false `m` is always detected.

## Network protocol

One JSON object per line over TCP. Big numbers are sent as decimal strings.

| Direction | Message | Contents |
|---|---|---|
| player → Referee | `HELLO` | name, public key `n`, 100 ciphertexts |
| Referee → player | `WELCOME` | registration confirmed |
| Referee → player | `DECRYPT_REQUEST` | one ciphertext |
| player → Referee | `DECRYPTION_PROOF` | `m`, `r` |
| Referee → player | `YOUR_TURN` / `WAIT` | whose turn it is |
| player → Referee | `GUESS` | row, col |
| Referee → player | `ERROR` | reason a guess was rejected (turn kept) |
| Referee → both | `RESULT` | attacker, cell, HIT/MISS, winner |
| Referee → both | `GAME_OVER` | winner or reason |

The Referee identifies the guesser by the connection a message arrives on, not by a name in the message.

## Who holds what

| Party | Generates | Holds | Sees |
|---|---|---|---|
| Alice | her key pair, her fleet | her private key, her plaintext board | her own board; public results |
| Bob | his key pair, his fleet | his private key, his plaintext board | his own board; public results |
| Referee | nothing secret | both public keys, both encrypted boards | ciphertexts, guesses, HIT/MISS, proofs `(m, r)` |
| Network / logs | — | — | public keys, ciphertexts, guesses, HIT/MISS, proofs |

Each player decrypts only ciphertexts derived from their own board: their fleet sum (16)
and the cells guessed by the opponent. No private key, plaintext board, or unrevealed cell value ever leaves a player's process.

## Trust assumptions

- **Honest-but-curious Referee:** follows the protocol and only sends the owner the
  ciphertext of the announced guess. It needs no key and is not trusted with any board.
- **Players need not be trusted to report honestly:** every decryption is verified, so a
  false HIT/MISS or a wrong fleet sum stops the game with "cheating detected".
- Each player validates their own fleet in plaintext before encrypting it.

## Limitations

- A malicious Referee could send the owner a different cell's ciphertext and learn that
  cell from the proof (the owner acts as a decryption oracle).
- The sum check proves 16 ship cells in total, not that each cell is 0 or 1 or that ships
  are straight. Guessed cells are checked to be 0 or 1 when revealed.
- No TLS or authentication: the connection can be read or altered on the network. The default bind is `127.0.0.1`.
- `simulate.py` runs all parties in one process and is not a secure boundary. Security
  relies on the three separate processes.
- Encrypting a board takes a few seconds with 2048-bit keys (pure-Python `phe`).

## Example game

The full Referee transcript of a real 2048-bit game, recorded with `--xray`, is in
[`docs/example-transcript.txt`](docs/example-transcript.txt). It contains only public information (no fleets or keys):

```text
Alice joined
Bob joined
Alice's encrypted board   sum check: 16 ✔ verified
          1      2      3      4      5      6      7      8      9     10
  A  469141 745570 388473 407611 510683 412138 356234 376187 281778 813122
  ...
Alice's encrypted board passed the sum check
Bob's encrypted board passed the sum check
Last shot   Alice → I3   stored 362914… × Enc(0) = sent 317415…   proof ✔
Alice fires at I3: MISS
Last shot   Bob → E8   stored 532517… × Enc(0) = sent 445871…   proof ✔
Bob fires at E8: MISS
Last shot   Alice → H3   stored 272289… × Enc(0) = sent 256071…   proof ✔
Alice fires at H3: HIT
...
Bob fires at I7: HIT
Bob sank the whole fleet and wins!
```

### Screenshots (live 2048-bit game, three terminals)

**Start:** the Referee verifies both sum checks; each player sees only their own fleet.

![Referee at the start](docs/screenshots/1-start-referee.jpg)
![Alice at the start](docs/screenshots/1-start-alice.jpg)
![Bob at the start](docs/screenshots/1-start-bob.jpg)

**Mid-game:** the Referee's x-ray marks fired cells (last shot G2 highlighted) while the
stored ciphertexts stay unchanged. Each player sees their own fleet and a fog-of-war view of
the opponent.

![Referee mid-game](docs/screenshots/2-midgame-referee.jpg)
![Alice mid-game](docs/screenshots/2-midgame-alice.jpg)
![Bob mid-game](docs/screenshots/2-midgame-bob.jpg)
