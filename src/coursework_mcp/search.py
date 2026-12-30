from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "
MODEL = "BAAI/bge-small-en-v1.5"
CACHE = Path.home() / ".cache" / "coursework-mcp"

# Set on the dev questions for this score_entry: change that rule and this number has to be set again.
# It only catches problems that match nothing. Higher values refuse many problems the courses do cover.
CUTOFF = 0.93


@dataclass
class Match:
    id: str
    score: float
    line: str


def score_entry(line_scores):
    best, second = sorted(line_scores, reverse=True)[:2]
    return best + 0.5 * second


def is_clear_match(ranked):
    return ranked[0].score >= CUTOFF


def load_embedder():
    # Imported here because it takes seconds, and the server has to start quickly.
    import numpy as np
    from fastembed import TextEmbedding

    # Downloads the model the first time. FastEmbed's own default is a temporary folder.
    try:
        model = TextEmbedding(MODEL, cache_dir=str(CACHE))
    except ValueError as error:
        raise RuntimeError("The search model couldn't be downloaded. The first search needs internet; try again once you're online.") from error

    def embed(texts):
        # The model would silently drop everything past its limit.
        if any(encoding.overflowing for encoding in model.model.tokenizer.encode_batch(texts)):
            raise ValueError("The text has more tokens than the search model can read. Shorten it.")
        return np.array(list(model.embed(texts)))

    return embed


class Search:
    def __init__(self, entries, load_embedder=load_embedder):
        self.lines = [(id, line) for id, entry in entries.items() for line in entry["solves"]]
        self.load_embedder = load_embedder

    @cached_property
    def embed(self):
        return self.load_embedder()

    @cached_property
    def vectors(self):
        return self.embed([line for _, line in self.lines])

    def rank(self, problem):
        # Every vector has length 1, so the dot product is the cosine similarity.
        scores = self.vectors @ self.embed([QUERY_INSTRUCTION + problem])[0]

        by_entry = {}
        for (id, line), score in zip(self.lines, scores):
            by_entry.setdefault(id, []).append((float(score), line))

        matches = [Match(id, score_entry([s for s, _ in scored]), max(scored)[1]) for id, scored in by_entry.items()]
        return sorted(matches, key=lambda m: (-m.score, m.id))
