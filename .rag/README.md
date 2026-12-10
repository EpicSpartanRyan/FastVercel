# Docs RAG — FastVercel

A local Qdrant index of the FastAPI/SQLModel stack docs, queryable from
Cline through the `docs-rag` MCP server (`query_docs` + `get_doc`) and
from the terminal (`query-rag.py`). Framework and library documentation
only — it never contains this repo's own code.

## First run (on your machine)

The pipeline was **not** executed end-to-end before this commit — no
Qdrant run, no ingest, no embeddings happened in the VM, by instruction,
because the full build takes a long time. The first real run happens
here, on your machine, in the devcontainer:

```sh
bash .rag/build-rag.sh
```

Or Terminal → Run Task → **RAG: Build**. Run it in the background
(`nohup bash .rag/build-rag.sh > /tmp/build-rag.out 2>&1 &`) — it
downloads Qdrant (~35 MB), all 23 sources, and pulls the Ollama
embedding model if missing (~274 MB), then embeds everything. Ollama
must be running on the host (`nomic-embed-text`).

What the build does, in order: installs the pinned Qdrant 1.20.2
binary (sha256-verified) to `$HOME/.fastvercel-rag/bin/`; starts it
as a warm server on http://localhost:6333 with storage at
`.rag/docs/qdrant/`; creates the uv-managed venv at
`$HOME/.fastvercel-rag/venv` (`qdrant-client`, `mcp`); fetches each
source in `.rag/docs/sources.json` at its pinned tag/commit and
stages only `.md`/`.rst`/`.txt` into `.rag/docs/sources/<slug>/`;
chunks (ATX-header sections, max 2000 chars), embeds with Ollama
(`nomic-embed-text`, 768-dim) and upserts into the `fastvercel-docs`
collection (hybrid BM25+RRF + int8 quantization); ends with three
verification searches (top score ≥ 0.3).

The staged docs live in `.rag/docs/sources/` — build output, gitignored;
the build re-downloads them deterministically from the pinned refs in
`.rag/docs/sources.json`, and `get_doc` reads them from disk. Nothing
after the build needs a manual command: the sources are never committed.

## Rebuilds

- `bash .rag/build-rag.sh --resume` — keep the collection, skip
  sources already done (re-run after a failure).
- `bash .rag/build-rag.sh --only mangum` — re-ingest one source.
- A plain run recreates the collection from scratch (fresh
  deterministic build).
- `RAG_EMBEDDER=onnx bash .rag/build-rag.sh --only mangum` — the
  testing path: local MiniLM ONNX embeddings (384-dim, CPU), no
  Ollama needed. Testing only, not the production path.

## Qdrant

Qdrant stays running after the build (warm server, queries ~0.1s).
Stop it with `kill $(cat $HOME/.fastvercel-rag/qdrant.pid)` — only
if the build started it; if a Qdrant was already listening on 6333
the build leaves it alone. Start it again with Terminal → Run Task →
**RAG: Start Qdrant** (or `bash .rag/build-rag.sh --resume`, which
also re-starts it). Storage is `.rag/docs/qdrant/` — gitignored,
never committed; delete it and re-run the build to rebuild from
scratch.

## Query

```sh
$HOME/.fastvercel-rag/venv/bin/python .rag/query-rag.py "how do I define a POST endpoint with a Pydantic model?"
```

Or Terminal → Run Task → **RAG: Query**. In Cline, the `docs-rag`
MCP server (`query_docs`, then `get_doc` with `offset` paging) is
the way in — see `.clinerules/rag.md` for the rule: query the RAG
first for stack questions, never answer from memory or grep when the
RAG is available.

## Measure the search

```sh
$HOME/.fastvercel-rag/venv/bin/python .rag/eval-rag-hybrid.py --mode both
```

20 queries (10 exact-name, 10 semantic); Recall@10/MRR dense vs
hybrid. Revert criterion: if Recall@10 on the 10 exact-name queries
does not rise, revert the hybrid and keep dense-only.

## Sources

23 sources, pinned in `.rag/docs/sources.json` (the single source of
truth — the build reads it, nothing is hardcoded in the script):

| slug | what | pinned to |
| --- | --- | --- |
| fastapi | FastAPI docs | 0.166.0 |
| sqlmodel | SQLModel docs | 0.0.50 |
| sqlalchemy | SQLAlchemy docs | 2.1.10 |
| pydantic | Pydantic docs | v2.14.4 |
| starlette | Starlette docs | 1.10.0 |
| mangum | Mangum docs + README | 0.22.0 |
| uvicorn | Uvicorn docs + README | 0.56.0 |
| jinja | Jinja2 docs | 3.1.6 |
| python-multipart | python-multipart docs + README | 0.0.34 |
| python-jose | python-jose docs + README | 3.5.0 |
| authlib | Authlib docs | v1.9.11 |
| httpx2 | httpx2 docs | v2.18.1 |
| pytest | pytest docs | 9.2.0 |
| testcontainers-python | testcontainers-python docs + README | testcontainers-v4.15.0 |
| ty | ty docs | 1.3.0 |
| ruff | Ruff docs | 0.17.6 |
| uv | uv docs | 0.13.13 |
| anime | anime.js docs (fetched from animejs.com) | v4.5.0 |
| motion | Motion docs (fetched from motion.dev) | v15.0.1 |
| lottie-web | lottie-web README | v5.13.0 |
| htmx | htmx docs | v2.0.11 |
| vercel | Vercel docs (fetched as `.md`) | — (web-only) |
| semgrep | Semgrep README + docs pages (fetched) | v1.189.0 |

Notes:

- **httpx2, not httpx.** The repo's dev extra is httpx2 2.18.1
  (Starlette 1.10 requires it for the TestClient). httpx2 is the
  Pydantic team's fork/successor of httpx with the same API, and its
  repo carries a `docs/` folder, so it is pinned directly.
- **GSAP is excluded.** gsap.com/docs pages are client-rendered
  (curl returns ~81 bytes) and the greensock/GSAP repo has no
  `docs/` folder. The 8 GSAP skills (`gsap-*`) are already installed
  in this repo and cover GSAP for the agent.
- **Vercel is fetched, not cloned.** There is no public docs repo.
  Plain curl to vercel.com/docs is bot-blocked, but appending `.md`
  returns clean Markdown (verified live for the Python runtime page
  and the FastAPI guide).
- **anime.js and Motion are fetched, not cloned.** Their repos have
  no `docs/` folder; the docs live on animejs.com / motion.dev.
- **Semgrep's `/docs/cli-reference/` is skipped** — ~698 KB of
  auto-generated reference (~350 chunks for one page).
- A single fetched page failing does not fail the source — it is
  skipped with a warning; the source fails only if nothing staged.

## Files

- `build-rag.sh` — the build (see above).
- `rag_sources.py` — reads/validates `docs/sources.json`
  (`check` / `list` / `show <slug>`).
- `rag-ingest.py` — chunk + embed + upsert one staged dir.
- `rag_embed.py` — the embedder (Ollama / ONNX).
- `rag_search.py` — shared hybrid (dense + BM25, RRF) search.
- `query-rag.py` — CLI query.
- `query-rag-mcp.py` — the `docs-rag` MCP server (stdio,
  `query_docs` + `get_doc`).
- `ensure-bm25-index.py` — create the BM25 text index.
- `eval-rag-hybrid.py` — Recall@10/MRR, dense vs hybrid.
- `docs/sources.json` — the source registry.
- `docs/sources/` — staged docs (build output, gitignored; the build
  re-downloads them from the pinned refs).
- `docs/qdrant/` — Qdrant storage (gitignored, never committed).
- `requirements-rag.txt` — Python deps for the venv.
