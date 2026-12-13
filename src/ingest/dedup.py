"""Near-duplicate detection, written from scratch: shingles -> Jaccard -> MinHash -> LSH.

1. SHINGLES. A text becomes the SET of its overlapping k-word sequences (k = 5):
     "net sales increased due to higher" -> {"net sales increased due to", "sales increased due to higher"}
   Two texts that share most 5-word sequences are near-duplicates, even if a few words changed.

2. JACCARD SIMILARITY of two sets A, B:   J(A, B) = |A ∩ B| / |A ∪ B|    (0 = disjoint, 1 = identical)
   Exact, but comparing every pair of n chunks costs n(n-1)/2 set intersections.

3. MINHASH. Apply a random hash function h to every shingle of A and keep the minimum.
   Key fact:   P[ min h(A) == min h(B) ] = J(A, B)
   Why: over the union A ∪ B, each element is equally likely to have the smallest hash. The two
   minima are equal exactly when that smallest element lies in A ∩ B, which happens with
   probability |A ∩ B| / |A ∪ B| = J.
   With num_perm = 128 independent hash functions we get a SIGNATURE of 128 minima per text, and
       estimated J = (number of positions where the two signatures agree) / 128.
   A 128-number signature replaces a set of hundreds of shingles.

4. LSH (locality-sensitive hashing). Cut each signature into b bands of r rows (16 x 8 = 128).
   Two texts become CANDIDATES if all r values of at least one band are identical.
       P[candidate] = 1 - (1 - J^r)^b        (an S-shaped curve)
   With b=16, r=8 the curve is steep around (1/b)^(1/r) = 0.71: pairs with J = 0.9 are found with
   probability ~1.00, pairs with J = 0.3 almost never. We only compare candidates, not all pairs.
   Candidates are then confirmed with the estimated Jaccard >= jaccard_threshold (0.8).

Hash functions (universal hashing): h_i(x) = (a_i * x + b_i) mod p, with p = 2^31 - 1 (a prime),
x = a stable integer id of the shingle reduced below p, and a_i in [1, p), b_i in [0, p) drawn
at random (seeded -> reproducible). a_i * x < 2^62, so the arithmetic never overflows 64 bits,
and the modulo wraps around many times, which makes the 128 functions behave independently.
(A first version used p = 2^61 - 1 with a_i < 2^32: the modulo hardly ever wrapped, the
functions were correlated, and the measured estimation error was ~3x the theoretical value.)
Python's built-in hash() is NOT used: it changes between program runs.
"""
from __future__ import annotations

import hashlib
import re
from collections import defaultdict

import numpy as np

from src.utils.config import load_config

cfg = load_config()
D = cfg["dedup"]

PRIME = (1 << 31) - 1                       # 2^31 - 1, a Mersenne prime
WORD_RE = re.compile(r"\w+")


# ----------------------------------------------------------------------------- 1. shingles

def shingles(text: str, k: int = D["shingle_size_words"]) -> set[str]:
    """Set of overlapping k-word sequences (lowercased). Short texts give one shingle."""
    words = WORD_RE.findall(text.lower())
    if len(words) <= k:
        return {" ".join(words)} if words else set()
    return {" ".join(words[i:i + k]) for i in range(len(words) - k + 1)}


# ----------------------------------------------------------------------------- 2. Jaccard

def jaccard(a: set, b: set) -> float:
    """Exact Jaccard similarity |A ∩ B| / |A ∪ B| (used to check the MinHash estimate)."""
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


# ----------------------------------------------------------------------------- 3. MinHash

def _shingle_ids(shingle_set: set[str]) -> np.ndarray:
    """Stable integer id below PRIME per shingle (from the first 4 bytes of its SHA-1)."""
    return np.array([int.from_bytes(hashlib.sha1(s.encode("utf-8")).digest()[:4], "little") % PRIME
                     for s in shingle_set], dtype=np.int64)


class MinHasher:
    """num_perm random hash functions h_i(x) = (a_i * x + b_i) mod p."""

    def __init__(self, num_perm: int = D["minhash_num_perm"], seed: int = cfg["project"]["seed"]):
        rng = np.random.default_rng(seed)
        # a_i, b_i, x < 2^31, so a_i * x + b_i < 2^62 + 2^31: fits in int64 without overflow
        self.a = rng.integers(1, PRIME, size=num_perm, dtype=np.int64)
        self.b = rng.integers(0, PRIME, size=num_perm, dtype=np.int64)
        self.num_perm = num_perm

    def signature(self, shingle_set: set[str]) -> np.ndarray:
        """MinHash signature: for each hash function, the minimum hash over all shingles."""
        if not shingle_set:
            return np.full(self.num_perm, PRIME, dtype=np.int64)
        x = _shingle_ids(shingle_set)                                   # shape (n_shingles,)
        # hashes[i, j] = h_i(shingle j); one row per hash function
        hashes = (self.a[:, None] * x[None, :] + self.b[:, None]) % PRIME
        return hashes.min(axis=1)                                      # shape (num_perm,)


def estimated_jaccard(sig_a: np.ndarray, sig_b: np.ndarray) -> float:
    """Share of signature positions that agree = unbiased estimate of J(A, B)."""
    return float(np.mean(sig_a == sig_b))


# ----------------------------------------------------------------------------- 4. LSH

class LSHIndex:
    """Banded LSH over MinHash signatures; supports adding items one at a time (incremental)."""

    def __init__(self, num_perm: int = D["minhash_num_perm"], bands: int = D["lsh_bands"]):
        if num_perm % bands:
            raise ValueError("num_perm must be divisible by the number of bands")
        self.bands = bands
        self.rows = num_perm // bands
        self.buckets: list[dict[bytes, list]] = [defaultdict(list) for _ in range(bands)]
        self.signatures: dict = {}

    def _band_keys(self, signature: np.ndarray):
        for band in range(self.bands):
            yield band, signature[band * self.rows:(band + 1) * self.rows].tobytes()

    def candidates(self, signature: np.ndarray) -> set:
        """IDs already in the index that share at least one whole band with this signature."""
        found = set()
        for band, key in self._band_keys(signature):
            found.update(self.buckets[band].get(key, ()))
        return found

    def add(self, item_id, signature: np.ndarray) -> None:
        self.signatures[item_id] = signature
        for band, key in self._band_keys(signature):
            self.buckets[band][key].append(item_id)

    def find_duplicate(self, signature: np.ndarray,
                       threshold: float = D["jaccard_threshold"]) -> tuple[object, float] | None:
        """Best existing match with estimated Jaccard >= threshold, or None."""
        best = None
        for candidate in self.candidates(signature):
            similarity = estimated_jaccard(signature, self.signatures[candidate])
            if similarity >= threshold and (best is None or similarity > best[1]):
                best = (candidate, similarity)
        return best


def candidate_probability(j: float, bands: int = D["lsh_bands"],
                          rows: int = D["minhash_num_perm"] // D["lsh_bands"]) -> float:
    """P[a pair with Jaccard j becomes an LSH candidate] = 1 - (1 - j^r)^b."""
    return 1 - (1 - j ** rows) ** bands
