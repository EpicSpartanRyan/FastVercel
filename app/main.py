from contextlib import asynccontextmanager

from fastapi import FastAPI

from dependencies.database import init_db
from routes.auth import router as auth_router
from routes.pages import router as pages_router
from routes.users import router as users_router
from routes.users_pages import router as users_pages_router
from services.auth_graph import AuthSettings, build_auth_graph


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

app = FastAPI(lifespan=lifespan)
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

