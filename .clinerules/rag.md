# Docs RAG

When answering questions about FastAPI, SQLModel, or any of the 21
libraries — or before writing code with them — query the docs RAG in
Qdrant first, and ground the answer in the returned hits.

- Prefer the `query_docs` tool of the `docs-rag` MCP server (read-only).
- Or run: `$HOME/.fastvercel-rag/venv/bin/python .rag/query-rag.py "<question>"`
- The collection is `fastvercel-docs` (23 sources). If a query finds
  nothing, say so instead of guessing APIs.
- Never answer FastAPI/SQLModel/library questions from memory or by
  grepping the repo when the RAG is available.
