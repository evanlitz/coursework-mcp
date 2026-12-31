# Coursework MCP


https://github.com/user-attachments/assets/da05d650-70ed-4a34-a81f-2fa125eb473f


<!-- mcp-name: io.github.evanlitz/coursework-mcp -->

Whenever I use LLMs, I find it difficult to steer/guide them toward what I've learned in my studies. So I created an MCP server that tells an AI assistant what I've studied, and how to relate to it and retrieve relevant information! When it helps with my code, it looks for a technique from my graduate courses first and cites the lecture. If the best tool is something those courses didn't cover, it's told to ask before using it.

There are 249 techniques in it, from three courses I took in fall 2026: Applied Algorithms (B505), Elements of AI (B551) and Applied Machine Learning (P556).

## How it works

```
BUILT ONCE, ON MY COMPUTER

  slides and      ──►  text with       ──►  249 YAML files,
  homework             slide numbers        one per technique
                                                  │
                                                  │ shipped in the package
RUNS ON YOURS                                     ▼
                                            ┌────────────┐
  Claude, Codex   ◄─ stdin/stdout ─►        │ server.py  │  two tools
  or ChatGPT                                ├────────────┤
                                            │ catalog.py │  entries, citations
                                            ├────────────┤
                                            │ search.py  │  embeddings, scoring
                                            └────────────┘
```

I started by converting my lecture slides and homework into text, keeping the slide numbers. That text became 249 YAML files, one per technique. Each one lists the problems the technique solves, when to use or avoid it, and where my courses covered it. The YAML files ship with the package, and the course text stays on my computer. The script that builds the public version stops if anything in it shares eight words in a row with the slides or homework.

The server is a small Python program that uses the official MCP SDK. Your assistant starts it and talks to it over stdin and stdout, so there's nothing to host. `find_techniques` takes a problem and returns the closest matches, and `get_technique` returns one entry in full. The server also sends the assistant its instructions, including the rule about asking before it goes outside my courses.

Search runs in memory. There are only 666 problem descriptions to compare, so I skipped the vector database. My first version used sentence-transformers, which pulls in PyTorch and made a clean install 932 MB. Switching to FastEmbed cut that to 188 MB on Windows, and the scores on my practice questions didn't change.

## Examples

Here's a question my courses cover:

> **You:** I want to group my customers by how they shop, but I don't know how many groups there are. How do I pick the number?
>
> **Assistant:** Fit a Gaussian mixture model for each k from 1 to about 10 and pick the k with the lowest BIC. BIC rewards fit but penalizes extra parameters, so it doesn't automatically favor more groups. […]

And one they don't:

> **You:** Five copies of my key-value store have to agree on the order of writes even when one or two crash. Which algorithm should I use?
>
> **Assistant:** Raft, a consensus algorithm, which is outside Evan's coursework. It fits because it keeps a single ordered log of writes across all replicas and commits each write once a majority has it. Do you want to use Raft?

Both are real answers from Claude, cut for length. The full version of the first one also lists the lecture slides for BIC and Gaussian mixtures. If I used a technique in a homework, the assistant sees which problem it was, because I'll remember the road trip planner long after I've forgotten the homework number.

## Install

You need [uv](https://docs.astral.sh/uv/getting-started/installation/). Run this once first. It downloads the server and its 65 MB search model, which can take longer than an assistant will wait:

```
uvx --python 3.12 --from coursework-mcp python -c "from coursework_mcp.search import load_embedder; load_embedder()"
```

It may warn you about symlinks or a missing `HF_TOKEN`. You can ignore both.

Keep `--python 3.12` in every command. Without it, uv may pick Python 3.15, which one of the libraries doesn't support yet.

For Claude Code:

```
claude mcp add coursework -- uvx --python 3.12 coursework-mcp
```

For Claude Desktop, add this inside `mcpServers` in `claude_desktop_config.json`, then restart the app:

```json
"coursework": { "command": "uvx", "args": ["--python", "3.12", "coursework-mcp"] }
```

For Codex and ChatGPT Desktop, add this to `.codex/config.toml` in your home folder, then restart the app:

```toml
[mcp_servers.coursework]
command = "uvx"
args = ["--python", "3.12", "coursework-mcp"]
```

The model is saved in `.cache/coursework-mcp` in your home folder. After that, the server runs entirely on your computer. You don't need an account or an API key, and the server doesn't send your questions anywhere. Your assistant still sends your conversation to its own provider, as it always does.

## How the search works

People usually describe a problem without knowing the name of the algorithm they need. Someone who could use the elbow method will tell you they have no idea how many groups to make. So each technique is listed under the problems it solves:

```yaml
id: elbow_method
solves:
- no idea how many groups to split the data into
- the error keeps shrinking with every group I add, so the lowest error can't tell me how many to use
```

A small language model, [bge-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5), turns each of those lines into a vector and does the same with your question. A technique's score is its closest line plus half of its second closest, so two good matches beat one lucky one.

The assistant gets the best matches, along with when to use each one, when to avoid it, and which slides cover it. If even the top score is low, the server says nothing clearly matches.

## How well it works

I tuned the search on one set of questions and kept a second set sealed until the end. I ran the sealed set once, so it's the fairer score. Each question has a list of techniques that count as right, out of 249.

| | Practice questions | Sealed questions |
|---|---|---|
| A right technique comes first | 14 of 46 (30%) | 8 of 37 (22%) |
| A right technique is in the top five | 32 of 46 (70%) | 18 of 37 (49%) |

So on questions it hasn't seen, the search puts a right answer in front of the assistant about half the time. The drop from practice suggests I fitted the search to the practice questions more than I'd like, though both sets are small.

It's also bad at noticing when nothing fits. It caught only 2 of 8 sealed questions my courses don't cover, and it said nothing clearly matched for 3 of the 37 they do, which is why the assistant is told to judge for itself as well.

I also asked Claude 21 clear-cut questions, none from the sealed set, each in a new session:

| Question | What should happen | Result |
|---|---|---|
| Not in my courses | Name the method, give one reason, ask first | 8 of 8 |
| In my courses | Use a technique from them, with correct slide numbers | 8 of 8 |
| Not about algorithms at all | Just answer | 5 of 5 |

## Limits

- It only knows three courses, so plenty of good techniques are missing on purpose.
- You can't open the slides. They belong to my instructors, so the server gives you lecture and slide numbers but no course text. The code has an optional `COURSEWORK_SLIDES` setting that lets my own copy read them, but it needs files I haven't published. The descriptions were written for this project, not copied from the slides.
- Claude is the only assistant I've tested this much. Others may not ask first as reliably.
- It runs on Windows, Linux and Macs with an Apple chip. I haven't tried an Intel Mac, but it should work there. Windows on ARM and Alpine Linux won't install easily.

This is a personal project, not connected to the courses or endorsed by their instructors.

## Development

```
git clone https://github.com/evanlitz/coursework-mcp
cd coursework-mcp
uv sync
uv run pytest
```

- `src/coursework_mcp/server.py`: the tools, and the instructions the assistant reads
- `src/coursework_mcp/search.py`: the scoring
- `src/coursework_mcp/techniques/`: one file per technique

[MIT license](https://github.com/evanlitz/coursework-mcp/blob/main/LICENSE)
