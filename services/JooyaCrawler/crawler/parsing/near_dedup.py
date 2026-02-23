from __future__ import annotations

import hashlib
import re
from typing import Iterable

_WORD_RE = re.compile(r"\w+", flags=re.UNICODE)


def canonicalize_text(text: str) -> str:
    tokens = _WORD_RE.findall((text or "").lower())
    return " ".join(tokens)


def hash_canonical_text(text: str) -> str:
    canonical = canonicalize_text(text)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _shingles(tokens: list[str], size: int = 3) -> Iterable[str]:
    if not tokens:
        return []
    if len(tokens) < size:
        return [" ".join(tokens)]
    return [" ".join(tokens[idx: idx + size]) for idx in range(len(tokens) - size + 1)]


def simhash64(text: str, shingle_size: int = 3) -> int:
    tokens = _WORD_RE.findall((text or "").lower())
    shingles = _shingles(tokens, size=shingle_size)
    vector = [0] * 64

    for shingle in shingles:
        digest = hashlib.blake2b(shingle.encode("utf-8"), digest_size=8).digest()
        value = int.from_bytes(digest, byteorder="big", signed=False)
        for bit in range(64):
            vector[bit] += 1 if (value >> bit) & 1 else -1

    fingerprint = 0
    for bit, score in enumerate(vector):
        if score >= 0:
            fingerprint |= 1 << bit
    return fingerprint


def simhash_hex(text: str, shingle_size: int = 3) -> str:
    return f"{simhash64(text, shingle_size=shingle_size):016x}"


def simhash_similarity(left: int, right: int) -> float:
    hamming_distance = (left ^ right).bit_count()
    return max(0.0, 1.0 - (hamming_distance / 64.0))
