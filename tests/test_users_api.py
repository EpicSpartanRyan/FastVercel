# --- archivo: tests/test_users_api.py ---
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.dependencies.database import init_db

# Create a test client
client = TestClient(app)

def test_root():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Hello World"}

# Additional tests would be added here as specified in the requirements