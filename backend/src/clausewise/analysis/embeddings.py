import hashlib
import itertools
import math
from collections import Counter
from typing import Protocol

from clausewise.analysis.text import tokens
from clausewise.models import EMBEDDING_DIMENSIONS


class Embedder(Protocol):
    def embed(self, text: str) -> list[float]: ...


class HashingEmbedder:
    def __init__(self, dimensions: int = EMBEDDING_DIMENSIONS) -> None:
        self.dimensions = dimensions

    def embed(self, text: str) -> list[float]:
        words = tokens(text)
        features = Counter(words + [f"{left}_{right}" for left, right in itertools.pairwise(words)])
        vector = [0.0] * self.dimensions

        for feature, count in features.items():
            digest = hashlib.blake2b(feature.encode(), digest_size=8).digest()
            bucket = int.from_bytes(digest[:4], "little") % self.dimensions
            sign = 1.0 if digest[4] & 1 else -1.0
            vector[bucket] += sign * (1.0 + math.log(count))

        norm = math.sqrt(sum(value * value for value in vector))
        return [value / norm for value in vector] if norm else vector
