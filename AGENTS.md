# AGENTS.md — FastVercel

FastAPI + SQLite, listo para Vercel. Minimal: the app is one service, one
database file, and nothing the user did not ask for.

## Environment

- VS Code in the devcontainer (Python 3.12, uv, Node 22, Starship). The
  container user is `vscode` (non-root); on creation the postCreateCommand
  fixes bind-mount ownership (Windows hosts show files as root), sets
  `core.fileMode false` (Windows mounts everything executable, which
  otherwise dirties git with phantom changes) and installs dependencies,
  so the working tree starts clean. `.gitattributes` forces LF and the
  editor is set to `files.eol: "\n"` for the same reason. Everything else
  runs through VS Code tasks — no manual commands for the user.
- Named volumes keep `/home/vscode/.fastvercel-rag` (RAG venv, Qdrant
  binary, logs) and `/home/vscode/.cline` (Cline provider and MCP
  settings) across container rebuilds; postCreate chowns them to `vscode`
  because fresh volumes mount root-owned.
- Cline (`saoudrizwan.claude-dev`) is the coding agent.
- Cline talks to local Ollama at `http://host.docker.internal:11434` inside
  the container, not `localhost`.
- Plan and Act model: `mellum-cline`.
- Node 22 is installed as a devcontainer feature: `npx skills install` and
  the Blackbox MCP server need it.

## Agent skills

- Skills live in `./.agents/skills/`, installed from the committed
  `skills-lock.json` (12 skills). `.agents/` is gitignored. Restore with
  `npx skills install`, or the "Skills and MCP Servers: Install" task.
- The 12 skills: `functional-core-imperative-shell` (the architecture skill,
  see below); `tdd`, `diagnosing-bugs`, `code-review`, `implement`;
  `verification-before-completion`, `writing-plans`; `investigate-first`,
  `safe-refactor`, `surgical-patch`, `caveman-commit`, `caveman-review`.
- Read a skill's `SKILL.md` before using it. The skill file is the
  instruction.

## Architecture: functional core, imperative shell

- The pure core computes the next state as a pure value; the shell performs
  effects and commits atomically.
- Parse at the boundary: Pydantic models validate every input; the core
  never sees raw dicts.
- SQLite access, HTTP, and the filesystem live in the shell, never in the
  core.
- Atomicity lives in the shell: one atomic step covers one value;
  multi-value changes need a transaction.
- See the skill: `skills/functional-core-imperative-shell/SKILL.md`
  (58 concepts).

## Templates

- Jinja2 renders the pages, from `app/templates/`; the routes live in
  `app/routes/pages.py`.
- `GET /` is the welcome page: it shows the stack (backend and frontend
  libraries) Django-style, with the frontend libraries loaded from
  their CDNs and each driving one visible effect.
- The welcome page has light and dark palettes as CSS variables in
  `app/templates/index.html` (light: rose `#FAF6F6` / `#EFE0E3` /
  `#9D4E5E` / `#C98A96` / `#332326`; dark: violet `#0B0A14` / `#1C1A2E` /
  `#8B7CF6` / `#5B5BD6` / `#EDEDF7`), a toggle in the top bar that shows
  the active mode and persists it in `localStorage`, and FastAPI Cloud /
  Vercel deploy buttons below the stack. Backend and Frontend sit side
  by side in two columns (one column on narrow screens); every stack
  card links to its library's GitHub repo (the `repo` field in
  `app/routes/pages.py`); the Lottie check is recolored to the active
  theme (greens to primary, orange stars to secondary) and plays once,
  replaying on theme change.
- The frontend versions are pinned in `app/routes/pages.py`; the backend
  versions are read from the installed packages at runtime.
- htmx (2.0.11, CDN) drives the interactive users demo at `GET /usuarios`:
  the page and its row fragments live in `app/routes/users_pages.py` and
  `app/templates/usuarios.html` plus the `_user_row*.html` partials. The
  JSON API at `/users` is a separate presentation over the same store.

## Auth

- Social login (Google, Facebook) + JWT, in `app/core/auth.py` (pure:
  claims, expiry, profile mapping, state check; the `TokenService` and
  `OAuthProvider` ports), `app/services/tokens.py` (python-jose HS256),
  `app/services/oauth_providers.py` (Authlib adapter + provider registry),
  `app/services/auth_graph.py` (composition root, built in `main.py` at
  import time), `app/services/auth_users.py` (one-transaction link/create),
  `app/dependencies/auth.py` (the `TokenServiceDep` / `ProvidersDep` /
  `CurrentUserDep` seams) and `app/routes/auth.py` (`/auth/login`,
  `/auth/callback`, `/auth/me`, `/auth/logout`). Full setup in
  `AUTH_SETUP.md`.
- The token service receives its secret by constructor; the OAuth clients
  arrive injected and are never built inside a handler. A provider is a
  config entry, not code.
- Access tokens live 60 minutes; no refresh tokens in v1. The session
  travels in the httpOnly `fastvercel_session` cookie, with the
  `Authorization: Bearer` header as fallback.
- The `users` table carries nullable `provider` and `provider_subject`;
  `init_db()` adds the columns to an existing dev database. Password
  handling is untouched: social accounts store a random placeholder
  password, and the app has no password-login route.
- Without `FASTVERCEL_JWT_SECRET`, auth stays off and the auth routes
  answer 503/404; the rest of the app works as before.

## MCP servers

- Five servers, in the versioned `.vscode/cline_mcp_settings.json`,
  installed by the "MCP: Install Servers" task (it merges the repo's
  servers into the existing file, adding only the missing ones —
  never overwriting or removing — so no manual merge is ever needed).
- `blackbox`: diagnostics and debugging. The extension
  (`akash-cx.blackbox-debug`) keeps a launcher at
  `~/.blackbox/blackbox-mcp.js` once it has run in a window — the MCP
  server needs that file, so open the workspace in VS Code first.
- `semgrep`: static analysis and security scanning.
- `code-review-graph`: the code graph — minimal context, callers, impact
  radius, change detection.
- `semble`: semantic code search.
- `docs-rag`: the docs RAG — `query_docs` + `get_doc` (see "Docs (RAG)"
  below). Read-only, stdio, `.rag/query-rag-mcp.py` under the RAG venv
  python (`/home/vscode/.fastvercel-rag/venv/bin/python`).
- DebugMCP is deliberately absent: the user dropped it (it always reported
  errors). Blackbox covers diagnostics and debugging.

## Docs (RAG)

- Answer FastAPI, SQLModel, and 21-library questions from the docs RAG in
  Qdrant. Query it first, before writing code with those libraries, and
  ground every answer in the returned hits. See `.clinerules/rag.md`.
- Web search comes second: for FastAPI, SQLModel, and indexed-source
  questions, check the RAG first (`query_docs`, then `get_doc` with
  `offset` paging) — empty RAG means web time. For questions outside
  the indexed docs, go straight to the web.
- Scope boundary: the RAG holds framework and library documentation,
  and that alone (FastAPI docs, Vercel docs, the 21 pinned libraries).
  The project's own code, files, routes, and identifiers live outside
  the collection. Query the RAG with framework concepts only. For the
  project's own code, read the repo files directly (or grep the repo).
  To learn how a framework concept works, query the RAG with the
  framework concept, using the framework's own names for it.
- A `query_docs` call with zero useful hits gets one reformulation,
  toward the framework/library concept. After that, read the repo
  code.
- Build it with the reproducible script:
  `bash .rag/build-rag.sh` (or the "RAG: Build" task, which
  runs right after "Skills and MCP Servers: Install" in the first-time
  setup sequence).
- `query_docs` searches hybrid: dense vectors + BM25 on the `text`
  payload, fused with RRF — exact class/API names now match. Measure
  it with `python .rag/eval-rag-hybrid.py --mode both` (20 queries:
  10 exact-name, 10 semantic; Recall@10/MRR dense vs hybrid).
- Vectors are stored int8-quantized (Scalar, quantile 0.99,
  always_ram) with rescore in the query path (oversampling 2.0,
  hnsw_ef 128) — Recall@10 stays ~1.00 while RAM drops 4x. Re-run
  `python .rag/eval-rag-hybrid.py --mode both` after enabling it on
  the live collection to confirm the recall holds.
- The script downloads a pinned Qdrant 1.20.2 binary
  (sha256-verified), starts it as a warm server on
  http://localhost:6333, downloads the FastAPI docs plus the 21
  libraries at pinned commits (anime.js, Motion, Vercel and Semgrep
  pages are fetched from their doc sites instead — see
  `.rag/docs/sources.json`), stages only .md/.rst/.txt files,
  chunks them, embeds them with Ollama (`nomic-embed-text`,
  768-dim, GPU) and upserts them into the `fastvercel-docs`
  collection, one source at a time.
- Qdrant storage lives at `.rag/docs/qdrant/` (gitignored, never
  committed). The staged docs live at `.rag/docs/sources/`
  (build output, gitignored — the build re-downloads them from the
  pinned refs; they are the `get_doc` source). A plain run recreates the collection first (fresh
  deterministic build, no partial state); pass `--resume` to keep the
  existing collection and skip sources already done, or
  `--only <slug>` to re-ingest a single source.
- Ingest prints live progress to the terminal and the log
  (chunks embedded / total + elapsed, at most one line every 5s) —
  embedding a big source like fastapi takes a while; that is
  normal, not a hang.
- Python deps (`qdrant-client`, `mcp`) live in a uv-managed venv at
  `$HOME/.fastvercel-rag/venv`. uv comes from the devcontainer
  feature (`ghcr.io/jsburckhardt/devcontainer-features/uv:1`); the
  script requires it and does not install it — if uv
  is missing, rebuild the devcontainer and re-run the build.
- Qdrant stays running after the build — queries hit the warm
  server (~0.1s). Stop it with
  `kill $(cat $HOME/.fastvercel-rag/qdrant.pid)` (only if the
  script started it; if a Qdrant was already listening on 6333
  the script leaves it alone).
- Do not assume the collection exists — it is only built after
  running the script; if a query finds nothing, say so instead
  of guessing APIs. Query it with
  `$HOME/.fastvercel-rag/venv/bin/python .rag/query-rag.py "<question>"` (Ollama embeddings)
  or with the `query_docs` tool of the `docs-rag` MCP server
  (`.rag/query-rag-mcp.py`, stdio, read-only). The server is
  installed by the "MCP: Install Servers" task, next to the other
  servers — the task merges it into existing settings automatically.
  The same server's `get_doc` tool returns one source document (source +
  file from a `query_docs` hit), read from `.rag/docs/sources/`,
  in ~12000-character pages — pass `offset` to keep reading past the
  first page.
- It ends with three verification searches (FastAPI POST endpoint
  with a Pydantic model, SQLModel session select, Mangum lifespan).

## Diagnostics and debugging

- `workspace_get_diagnostics` (blackbox) is the source for errors in the
  code. Call it before running code, running tests, or starting the server,
  and again after editing. See `.clinerules/diagnostics.md`.
- Debug logic errors under the debugger with Blackbox (`debug_start`,
  breakpoints, variables, expressions). See `.clinerules/debugging.md`.

## Testing

- Tests run with pytest: the "FastVercel: Test" task (`pytest tests/ -v`).
- Seams (public interfaces where tests observe behavior): `GET /` and the
  users CRUD endpoints (`POST /users`, `GET /users`, `GET /users/{id}`,
  `PATCH /users/{id}`, `DELETE /users/{id}`). Test at the public endpoint,
  never at internals. New public entry points become seams automatically.
- Before a build, test, or run task, call `workspace_get_diagnostics`
  first and fix what it reports.
- Verify a change against the live server: start it with the
  "FastVercel: Start Server" task (uvicorn on port 8000) and curl the
  endpoint — show the response. A passing test suite alone is not the
  verification; the running server is.

## Verification

- Before finishing work: `ty check` in `app/`, the test task, and a
  `semgrep_scan` of the changed files. Fix what they report; hand over
  work with no known errors.
- Measure before claiming: run the command and quote its output; label
  unmeasured numbers as estimates and say how to measure them.

## Tasks

- Work matching a VS Code task goes through the task (Terminal → Run
  Task), not by retyping the command. See `.clinerules/tasks.md`.
- Find code with the code graph (`get_minimal_context_tool`,
  `query_graph_tool`) and Semble (`search`) instead of grepping the tree
  by hand.

## Rules for rules

- Keep rules general; do not hardcode over-specific cases. When a rule
  fails, fix the rule; do not add a case-level patch.
- Use aggressive, positive wording; avoid "no" and negatives where
  possible.
- Write "the user", never a name.
