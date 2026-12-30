import os
import sys
from typing import Annotated, Any

from anyio import CapacityLimiter, to_thread
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field, StringConstraints

from coursework_mcp.catalog import Catalog
from coursework_mcp.search import Search, is_clear_match

EXCERPT_CHARS = 8000

INSTRUCTIONS = """\
Techniques Evan covered in his graduate algorithms (B505), AI (B551) and machine learning (P556) courses. Evan is whose courses these are. The user is whoever you are helping, who may not be Evan.

Before choosing an algorithm, data structure or ML method for the user's code, call find_techniques, then get_technique on the one you plan to use.
- Cite the lecture slides or homework the entry lists. Some entries have only homework; never invent a slide citation.
- Prefer techniques with known: true. It means the courses covered it, not that anyone has mastered it.
- Results are candidates. Check use_when and avoid_when against the real problem. An empty avoid_when means no limit was recorded, not that the technique is always safe.
- If no_clear_match is true, or nothing returned really fits, the method is outside the coursework, even for a plain how-to question. Reply with only this: the method's name and that it is outside Evan's coursework, one sentence on why it fits, and a question asking the user whether to use it. Keep how it works, comparisons, limits, setup and code until they agree; then explain it through a technique from the coursework.
- Using a technique from the coursework on a new problem still counts as coursework, even if that problem isn't listed. A different algorithm that only builds on one does not.
- That rule is only for algorithms, data structures and ML methods. Answer questions about tools, databases, security or general programming normally, without asking.
"""

READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=False)

# Keeps problems short. The model's own limit is in tokens, and search.py checks that.
Problem = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


def build_server(catalog, search):
    mcp = FastMCP("coursework", instructions=INSTRUCTIONS, log_level="WARNING")
    # The first search loads the model, which takes seconds. A thread keeps the server answering meanwhile,
    # and one search at a time means the model is loaded once.
    one_search = CapacityLimiter(1)

    def find(name):
        entry = catalog.find(name)
        if not entry:
            raise ToolError(f"No technique is named {name!r}. Describe the problem to find_techniques instead.")
        return entry

    def summary(entry, matched):
        lectures, homework = catalog.sources(entry)
        fields = ("id", "name", "use_when", "avoid_when", "known", "coverage")
        return {**{f: entry[f] for f in fields}, "matched": matched, "sources": lectures + homework}

    @mcp.tool(
        annotations=READ_ONLY,
        description="Find an algorithm, data structure or ML technique from Evan's coursework that fits a problem. "
        "Describe the problem in one or two plain sentences (500 characters at most). "
        "techniques are ranked candidates; matched is the catalog line that matched. "
        "When no_clear_match is true, techniques is empty and candidates_for_inspection holds weak matches: "
        "do not recommend those as coursework answers. "
        "If nothing fits and the problem needs an algorithm, data structure or ML method, name it, say it is outside Evan's coursework, "
        "give one sentence on why it fits, and ask the user before explaining it.",
    )
    async def find_techniques(problem: Problem, limit: Annotated[int, Field(ge=1, le=10)] = 5) -> dict[str, Any]:
        named = catalog.find(problem)
        if named:
            return {"no_clear_match": False, "techniques": [summary(named, "exact name")]}

        ranked = await to_thread.run_sync(search.rank, problem, limiter=one_search)
        results = [summary(catalog.entries[m.id], m.line) for m in ranked[:limit]]
        if is_clear_match(ranked):
            return {"no_clear_match": False, "techniques": results}
        return {"no_clear_match": True, "techniques": [], "candidates_for_inspection": results}

    @mcp.tool(
        annotations=READ_ONLY,
        description="Get one coursework technique by id, name or alias: when to use it, its limits, "
        "and the lecture slides and homework that cover it. "
        "Cite the slides by number; their text isn't included, so don't guess what they say.",
    )
    def get_technique(id: Name) -> dict[str, Any]:
        entry = find(id)
        lectures, homework = catalog.sources(entry)
        details = {k: v for k, v in entry.items() if k not in ("sources", "status")}
        return {**details, "lectures": lectures, "homework": homework}

    if not catalog.slides:
        return mcp

    @mcp.tool(
        annotations=READ_ONLY,
        description="Read the lecture slides that get_technique cites for one technique. "
        "Long entries list the rest in omitted_slides; pass one as source_ref to read it.",
    )
    def read_slides(id: Name, source_ref: Name | None = None) -> dict[str, Any]:
        entry = find(id)
        cited = catalog.cited_slides(entry)
        if source_ref:
            if source_ref not in cited:
                raise ToolError(f"{entry['id']} has no slide {source_ref!r}. Its slides: {', '.join(cited) or 'none'}")
            cited = {source_ref: cited[source_ref]}

        slides, omitted, used = [], [], 0
        for ref, chunk in cited.items():
            used += len(chunk["text"])
            if used > EXCERPT_CHARS:
                omitted.append(ref)
            else:
                slides.append({"ref": ref, "text": chunk["text"]})
        return {"slides": slides, "omitted_slides": omitted}

    return mcp


def detach_stdin():
    # On Windows, loading NumPy's DLLs hangs while the server is waiting to read stdin.
    # Keep a private copy for the protocol and leave the libraries an empty one.
    sys.stdin = open(os.dup(0), encoding="utf-8")
    empty = os.open(os.devnull, os.O_RDONLY)
    os.dup2(empty, 0)
    os.close(empty)


def main():
    detach_stdin()
    # Slide text is private, so it's only read from a file named here, never looked for.
    catalog = Catalog(chunks_file=os.environ.get("COURSEWORK_SLIDES"))
    build_server(catalog, Search(catalog.entries)).run()
