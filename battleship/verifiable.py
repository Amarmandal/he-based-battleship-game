"""Verifiable decryption: the owner proves a decryption, the Referee checks it.

The problem: only the owner can decrypt, so the Referee would have to trust
whatever the owner says ("MISS!", "the sum is 16"). A cheating owner could lie.

The fix: Paillier encryption is one-to-one. Every ciphertext c comes from exactly
one pair (m, r):
    c = (1+n)^m * r^n  mod n^2
The owner, who knows the private key, can recover both m and r. They send both.
The Referee re-encrypts Enc(m, r) using only the PUBLIC key and compares it with c.
  match    -> the owner told the truth
  mismatch -> the owner lied (no other (m, r) can produce the same c)

Here we work with raw integers (the ciphertext number itself) so that every step
of the maths is visible.
"""

from dataclasses import dataclass
from math import gcd

from phe.paillier import PaillierPrivateKey, PaillierPublicKey


@dataclass(frozen=True)
class DecryptionProof:
    """What the owner sends back: the decrypted value and the randomness inside c."""

    value: int
    randomness: int


def encrypt_with_randomness(public_key: PaillierPublicKey, value: int, randomness: int) -> int:
    """Paillier encryption with a GIVEN r instead of a fresh random one.

    Enc(m, r) = (1+n)^m * r^n  mod n^2

    Normally r must be random and secret. Here r comes from the owner's proof,
    so the result is fully determined and the Referee can recompute it.
    """
    n = public_key.n
    n_squared = public_key.nsquare
    message_part = pow(n + 1, value, n_squared)
    noise_part = pow(randomness, n, n_squared)
    return (message_part * noise_part) % n_squared


def prove_decryption(private_key: PaillierPrivateKey, ciphertext: int) -> DecryptionProof:
    """Owner: decrypt c and recover the randomness r hidden inside it.

    Step 1  strip the message:  c * ((1+n)^m)^-1  mod n^2  =  r^n mod n^2
    Step 2  reduce mod n:                                  =  r^n mod n
    Step 3  take the n-th root mod n, like RSA decryption with exponent e = n:
            d = n^-1 mod phi(n),  then  (r^n)^d = r  mod n
    Only the owner can do step 3, because phi(n) = (p-1)(q-1) needs the secret primes.
    """
    public_key = private_key.public_key
    n = public_key.n
    n_squared = public_key.nsquare

    value = private_key.raw_decrypt(ciphertext)

    # Step 1: remove the message part, leaving only the noise r^n.
    message_part = pow(n + 1, value, n_squared)
    noise = (ciphertext * pow(message_part, -1, n_squared)) % n_squared

    # Step 2 and 3: n-th root modulo n, using the secret phi(n).
    phi = (private_key.p - 1) * (private_key.q - 1)
    d = pow(n, -1, phi)
    randomness = pow(noise % n, d, n)

    return DecryptionProof(value=value, randomness=randomness)


def verify_decryption(public_key: PaillierPublicKey, ciphertext: int, proof: DecryptionProof) -> bool:
    """Referee: check the owner's proof using only the public key.

    Returns True only if Enc(value, randomness) rebuilds exactly this ciphertext.
    """
    n = public_key.n

    # Reject values that are not even valid Paillier inputs.
    if not 0 <= proof.value < n:
        return False
    if not 0 < proof.randomness < n or gcd(proof.randomness, n) != 1:
        return False

    rebuilt = encrypt_with_randomness(public_key, proof.value, proof.randomness)
    return rebuilt == ciphertext
