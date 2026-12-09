from fastapi import Depends, FastAPI

from dependencies.database import create_db_and_tables
from routes.auth import router as auth_router
from routes.pages import router as pages_router
from routes.users import router as users_router
from routes.users_pages import router as users_pages_router
from services.auth_graph import AuthSettings, build_auth_graph

# Startup wiring: the database engine is created once at startup by the
# lifespan-scoped `get_engine` dependency, and the tables are created by
# `create_db_and_tables` (also lifespan-scoped, it consumes the engine).
# Registered at app level because it is startup-only work — no route
# depends on it directly; routes get their session through `SessionDep`.
# Lifespan-scoped dependencies only resolve when the application's
# lifespan runs; the Vercel entrypoint runs with lifespan="off", so
# requests there fall back to the lazy engine in dependencies.database.
app = FastAPI(dependencies=[Depends(create_db_and_tables, scope="lifespan")])
# Composition root: the auth graph is assembled once, at import time, from
# the environment — not in lifespan, because the Vercel entrypoint runs
# with lifespan="off" and would otherwise never build it. Without
# FASTVERCEL_JWT_SECRET the graph carries no token service and auth stays
# off; the rest of the app works as before.
app.state.auth_graph = build_auth_graph(AuthSettings.from_env())
app.include_router(pages_router)
app.include_router(users_router)
app.include_router(users_pages_router)
app.include_router(auth_router)
