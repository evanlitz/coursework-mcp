import json

import numpy as np
import pytest
import yaml

from coursework_mcp.catalog import Catalog
from coursework_mcp.search import Search

WORDS = ["boil", "kettle", "fold", "paper", "water"]


def fake_embedder():
    """One dimension per known word, plus one that stands for "none of them"."""

    def embed(texts):
        rows = np.array([[text.lower().count(w) for w in WORDS] + [0.01] for text in texts], dtype=float)
        return rows / np.linalg.norm(rows, axis=1, keepdims=True)

    return embed


def entry(id, name, aliases, solves, lectures, homework=()):
    return dict(id=id, name=name, aliases=aliases, kind="technique", category="made_up", solves=solves,
                use_when="", avoid_when="", related=[], sources=dict(lectures=lectures, homework=list(homework)),
                courses=["X1"], coverage="taught", evidence="lecture", known=True, status="reviewed")


@pytest.fixture
def catalog_files(tmp_path):
    entries = [
        entry("kettle_method", "Kettle method", ["heat"], ["boil the kettle", "fold nothing"],
              [dict(file="processed/X1/L01_heat.md", slides="1-3")],
              [dict(file="processed/X1/hw1.md", section="tea.py / brew", problem="the perfect cup"),
               dict(file="processed/X1/hw1.md", section="tea_readme.md / intro", problem="the perfect cup")]),
        entry("paper_folding", "Paper folding", ["origami"], ["fold the paper", "fold it again"],
              [dict(file="processed/X1/L02_paper.md", slides=1)]),
    ]
    for e in entries:
        (tmp_path / f"{e['id']}.yaml").write_text(yaml.safe_dump(e), encoding="utf-8")
    chunks = [("L01_heat", [1, 2], "a" * 5000), ("L01_heat", [3], "b" * 5000), ("L02_paper", [1], "c")]
    rows = [json.dumps(dict(kind="slide", course="X1", lecture_file=f, slides=s, text=t)) for f, s, t in chunks]
    (tmp_path / "chunks.jsonl").write_text("\n".join(rows), encoding="utf-8")
    return tmp_path


@pytest.fixture
def catalog(catalog_files):
    return Catalog(catalog_files, catalog_files / "chunks.jsonl")


@pytest.fixture
def search(catalog):
    return Search(catalog.entries, fake_embedder)
