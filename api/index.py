import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
from mangum import Mangum

from main import app

# lifespan="auto" (Mangum's default): the lifespan protocol runs around
# every invocation, so the lifespan-scoped dependencies resolve and the
# tables are created at startup. With lifespan="off" FastAPI never
# resolves them and every route that depends on one raises
# DependencyScopeError — that is why this cannot be "off" while the app
# uses lifespan dependencies. On Lambda the lifespan runs per invocation
# (one request each); on a long-running server the engine is created once
# at startup and shared.
handler = Mangum(app, lifespan="auto")
