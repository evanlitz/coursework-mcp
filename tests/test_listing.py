"""The registry rejects a listing whose name isn't in the README, and a version can't be changed once it's published."""
import json
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_listing_matches_the_package():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    listing = json.loads((ROOT / "server.json").read_text(encoding="utf-8"))
    [package] = listing["packages"]
    assert package["identifier"] == project["name"]
    assert package["version"] == listing["version"] == project["version"]
    assert listing["repository"]["url"] == project["urls"]["Repository"]
    assert f"<!-- mcp-name: {listing['name']} -->" in (ROOT / "README.md").read_text(encoding="utf-8")
    assert len(listing["description"]) <= 100
