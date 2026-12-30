import pytest
import yaml

from coursework_mcp.catalog import Catalog, parse_slides


def test_parse_slides():
    assert parse_slides("1-2,16-18") == [1, 2, 16, 17, 18]
    assert parse_slides(7) == [7]


@pytest.mark.parametrize("name", ["kettle_method", "Kettle Method", "kettle-method", " HEAT "])
def test_find_by_id_name_or_alias(catalog, name):
    assert catalog.find(name)["id"] == "kettle_method"


def test_find_needs_the_whole_name(catalog):
    assert catalog.find("heat the room") is None


def test_shared_name_is_rejected(catalog, tmp_path):
    copy = {**catalog.entries["paper_folding"], "id": "other", "name": "Other", "aliases": ["Heat"]}
    (tmp_path / "other.yaml").write_text(yaml.safe_dump(copy), encoding="utf-8")
    with pytest.raises(ValueError, match="names both"):
        Catalog(tmp_path, tmp_path / "chunks.jsonl")


def test_chunk_covering_two_slides_is_cited_once(catalog):
    assert list(catalog.cited_slides(catalog.entries["kettle_method"])) == ["X1/L01_heat:1", "X1/L01_heat:3"]
