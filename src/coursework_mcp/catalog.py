import json
import re
from pathlib import Path

import yaml

TECHNIQUES = Path(__file__).parent / "techniques"

# The numbered part of a source file: "X1/L02" in "processed/X1/L02_kettles.md".
SOURCE = re.compile(r"(\w+)/(L|hw)(\d+)")


def normalize(name):
    return " ".join(name.lower().replace("-", " ").replace("_", " ").split())


def parse_slides(spec):
    numbers = []
    for part in str(spec).split(","):
        first, _, last = part.strip().partition("-")
        numbers += range(int(first), int(last or first) + 1)
    return numbers


def load_slides(chunks_file):
    """Slide reference, such as "X1/L02_kettles:3", to the chunk of lecture text that covers it."""
    slides = {}
    with open(chunks_file, encoding="utf-8") as lines:
        for chunk in map(json.loads, lines):
            if chunk["kind"] == "slide":
                for number in chunk["slides"]:
                    slides[f"{chunk['course']}/{chunk['lecture_file']}:{number}"] = chunk
    return slides


class Catalog:
    def __init__(self, techniques=TECHNIQUES, chunks_file=None):
        self.entries = {}
        self.ids_by_name = {}
        for path in sorted(techniques.glob("*.yaml")):
            entry = yaml.safe_load(path.read_text(encoding="utf-8"))
            self.entries[entry["id"]] = entry
            for name in [entry["id"], entry["name"], *entry["aliases"]]:
                owner = self.ids_by_name.setdefault(normalize(name), entry["id"])
                if owner != entry["id"]:
                    raise ValueError(f"{name!r} names both {owner} and {entry['id']}")

        self.slides = load_slides(chunks_file) if chunks_file else {}

    def find(self, name):
        return self.entries.get(self.ids_by_name.get(normalize(name)))

    def sources(self, entry):
        """Citations such as "B505 Lecture 13, slides 1-2,16-19" and "B551 Homework 1: US road trip planner"."""
        lectures = [f"{title(s['file'])}, slides {s['slides']}" for s in entry["sources"]["lectures"]]
        homework = [f"{title(s['file'])}: {s['problem']}" for s in entry["sources"]["homework"]]
        # Several files can belong to one problem, such as its code and its write-up.
        return lectures, list(dict.fromkeys(homework))

    def cited_slides(self, entry):
        """Slide reference -> chunk, in citation order. A chunk that covers several slides appears once."""
        cited = {}
        for source in entry["sources"]["lectures"]:
            for number in parse_slides(source["slides"]):
                ref = f"{short(source['file'])}:{number}"
                if ref not in self.slides:
                    raise ValueError(f"The slide file has no text for {ref}.")
                chunk = self.slides[ref]
                if all(chunk is not seen for seen in cited.values()):
                    cited[ref] = chunk
        return cited


def short(file):
    return file.removeprefix("processed/").removesuffix(".md")


def title(file):
    course, kind, number = SOURCE.search(file).groups()
    return f"{course} {'Lecture' if kind == 'L' else 'Homework'} {int(number)}"
