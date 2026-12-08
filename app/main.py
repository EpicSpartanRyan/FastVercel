from contextlib import asynccontextmanager
from fastapi import FastAPI
from routes.users import router as users_router
from dependencies.database import init_db

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

app = FastAPI(lifespan=lifespan)
app.include_router(users_router)

@app.get("/")
async def root():
    return {"message": "Hello World"}

