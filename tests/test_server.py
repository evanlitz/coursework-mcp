import json
import threading

import anyio
import pytest
from conftest import fake_embedder
from mcp.shared.memory import create_connected_server_and_client_session

from coursework_mcp.catalog import Catalog
from coursework_mcp.search import Search
from coursework_mcp.server import build_server


@pytest.fixture
def call(catalog, search):
    def call(tool, **arguments):
        async def run():
            async with create_connected_server_and_client_session(build_server(catalog, search)) as client:
                return await client.call_tool(tool, arguments)

        result = anyio.run(run)
        text = result.content[0].text
        return text if result.isError else json.loads(text)

    return call


def test_find_returns_ranked_techniques(call):
    result = call("find_techniques", problem="boil a kettle", limit=1)
    assert result["no_clear_match"] is False
    assert [t["id"] for t in result["techniques"]] == ["kettle_method"]
    assert result["techniques"][0]["sources"] == ["X1 Lecture 1, slides 1-3", "X1 Homework 1: the perfect cup"]


def test_weak_matches_are_not_techniques(call):
    result = call("find_techniques", problem="water")
    assert result["no_clear_match"] is True
    assert result["techniques"] == []
    assert len(result["candidates_for_inspection"]) == 2


def test_exact_name_needs_the_whole_query(call):
    assert call("find_techniques", problem="Heat")["techniques"][0]["matched"] == "exact name"
    assert call("find_techniques", problem="heat and fold the paper")["techniques"][0]["id"] == "paper_folding"


@pytest.mark.parametrize("bad", [{"problem": "  "}, {"problem": "x" * 501}, {"problem": "x", "limit": 0},
                                 {"problem": "x", "limit": 11}])
def test_bad_input_is_an_error(call, bad):
    assert "validation error" in call("find_techniques", **bad)


def test_get_technique_cites_its_sources(call):
    result = call("get_technique", id="heat")
    assert result["lectures"] == ["X1 Lecture 1, slides 1-3"]
    assert result["homework"] == ["X1 Homework 1: the perfect cup"]


def test_long_entry_lists_omitted_slides_that_can_be_fetched(call):
    result = call("read_slides", id="heat")
    assert [s["ref"] for s in result["slides"]] == ["X1/L01_heat:1"]
    assert result["omitted_slides"] == ["X1/L01_heat:3"]

    rest = call("read_slides", id="heat", source_ref="X1/L01_heat:3")
    assert rest["slides"] == [{"ref": "X1/L01_heat:3", "text": "b" * 5000}]


def test_slides_can_only_be_read_when_a_file_is_named(catalog_files, search, monkeypatch):
    # The file sits in the working folder and is still not read.
    monkeypatch.chdir(catalog_files)
    tools = anyio.run(build_server(Catalog(catalog_files), search).list_tools)
    assert [t.name for t in tools] == ["find_techniques", "get_technique"]


def test_a_slide_missing_from_the_file_is_named(call, catalog):
    del catalog.slides["X1/L01_heat:3"]
    assert "no text for X1/L01_heat:3" in call("read_slides", id="heat")


def test_server_answers_while_the_model_loads_once(catalog):
    loads, ready = [], threading.Event()

    def slow_embedder():
        loads.append(1)
        ready.wait(10)
        return fake_embedder()

    async def run():
        async with create_connected_server_and_client_session(build_server(catalog, Search(catalog.entries, slow_embedder))) as client:
            async with anyio.create_task_group() as searches:
                for _ in range(2):
                    searches.start_soon(client.call_tool, "find_techniques", {"problem": "boil water"})
                with anyio.fail_after(5):
                    while not loads:
                        await anyio.sleep(0.01)
                    await client.send_ping()
                ready.set()

    anyio.run(run)
    assert len(loads) == 1


def test_unknown_names_explain_what_to_do(call):
    assert "find_techniques" in call("get_technique", id="nope")
    assert "X1/L01_heat:1" in call("read_slides", id="heat", source_ref="X1/L09:1")


def test_homework_only_entry_has_no_slides(call, catalog):
    catalog.entries["paper_folding"]["sources"] = {
        "lectures": [], "homework": [{"file": "processed/X1/hw2.md", "section": "crane.py / fold", "problem": "a paper crane"}]}
    assert call("read_slides", id="paper_folding")["slides"] == []
    result = call("get_technique", id="paper_folding")
    assert (result["lectures"], result["homework"]) == ([], ["X1 Homework 2: a paper crane"])
