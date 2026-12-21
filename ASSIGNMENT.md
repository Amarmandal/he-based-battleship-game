# Homework: Two-player homomorphic Battleship

Extend the classroom demo to a playable, two-player Battleship game using homomorphic encryption to protect the board information.

## Required functionality

- Each player has a separate 10×10 board, with exactly five ships occupying 5, 4, 3, 2 and 2 cells (16 occupied cells total). This is the fleet for this assignment, not the standard commercial fleet.
- Ships must be straight, horizontal or vertical, entirely in bounds, and must not overlap. Touching ships are allowed.
- Players take alternating turns, making one valid guess at a time. A guess against the opponent's board reveals only HIT or MISS. Reject invalid or repeated guesses without consuming a turn.
- The game keeps a record of unique hits and misses and declares a winner immediately when one player has hit all 16 occupied cells on the opponent's board.
- A console interface is acceptable. Networking is optional; in a local simulation, explain that it is not a secure boundary.

## Cryptographic requirements

- Represent the protected board using homomorphic ciphertexts. Use a library such as `phe` rather than implementing your own cryptosystem.
- Evaluate a guess on encrypted board information; do not decrypt the entire board to determine the result. The evaluator may know the guessed coordinate, but must not have the secret decryption key or access to the plaintext board.
- Each player must receive only the information permitted by game rules, rather than the opponent's board, numeric ship distances, secret keys or masks. Keep private information out of shared logs.
- Document who generates and holds each key, who sees each ciphertext, which HE operations are used, and whether a trusted evaluator or honest player is required. Assume honest-but-curious parties; adversarial security is optional extra credit.

## Evidence and submission

Submit a **public GitHub repository URL** containing:

1. Complete playable source code and reproducible installation/run instructions.
2. A README describing your design, protocol, trust assumptions and limitations.
3. Automated tests for valid/invalid fleet placement, hit and miss results, repeated and out-of-bounds guesses, turn alternation, and the winning condition. Include at least one test that checks a cryptographic result against the equivalent plaintext result.
4. A short example game transcript or screenshots showing both players taking turns and the winner, without exposing hidden boards or keys.

Suggested development milestones: validate boards and turns; implement encrypted hit testing; integrate the game loop; add tests and document the privacy model.
