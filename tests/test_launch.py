"""Starts the installed command the way a chat app does: real entries, another folder, HTTP proxied to a dead port."""
import json
import shutil
import sys
from pathlib import Path

import anyio
import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from coursework_mcp.catalog import Catalog, parse_slides, short
from coursework_mcp.search import load_embedder

COMMAND = shutil.which("coursework-mcp", path=Path(sys.executable).parent)
DEAD_PROXY = {"HTTP_PROXY": "http://127.0.0.1:9", "HTTPS_PROXY": "http://127.0.0.1:9"}


@pytest.fixture
def ask(tmp_path):
    load_embedder()  # Downloads the model if this PC doesn't have it yet.

    def ask(*calls, **env):
        async def run():
            params = StdioServerParameters(command=COMMAND, cwd=tmp_path, env=DEAD_PROXY | env)
            async with stdio_client(params) as streams, ClientSession(*streams) as client:
                await client.initialize()
                with anyio.fail_after(40):
                    return [await client.call_tool(tool, arguments) for tool, arguments in calls]

        return anyio.run(run)

    return ask


def test_real_server(ask):
    *answers, too_long = ask(
        ("find_techniques", {"problem": "UCS"}),
        ("find_techniques", {"problem": "cheapest route between two warehouses on a road network"}),
        ("find_techniques", {"problem": "center a div inside a flexbox container"}),
        ("get_technique", {"id": "dijkstra"}),
        # 500 characters, but 763 tokens.
        ("find_techniques", {"problem": "각 " * 249 + "각각"}),
    )
    named, route, css, full = [json.loads(a.content[0].text) for a in answers]
    assert named["techniques"][0]["id"] == "dijkstra"
    assert route["techniques"][0]["id"] == "dijkstra"
    assert css["no_clear_match"] is True
    assert full["lectures"][0] == "B505 Lecture 13, slides 1-2,16-19"
    assert too_long.isError and "tokens" in too_long.content[0].text


def test_slide_text_is_read_from_the_file_named_in_the_setting(ask, tmp_path):
    source = Catalog().find("dijkstra")["sources"]["lectures"]
    chunks = [dict(kind="slide", course=short(s["file"]).split("/")[0], lecture_file=short(s["file"]).split("/")[1],
                   slides=parse_slides(s["slides"]), text="made-up slide") for s in source]
    file = tmp_path / "chunks.jsonl"
    file.write_text("\n".join(map(json.dumps, chunks)), encoding="utf-8")
    [answer] = ask(("read_slides", {"id": "dijkstra"}), COURSEWORK_SLIDES=str(file))
    assert json.loads(answer.content[0].text)["slides"][0]["text"] == "made-up slide"
