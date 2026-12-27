import os
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from api.main import app


@pytest.fixture
def client():
    if os.environ.get("ALLOW_TEST_DB") != "1":
        pytest.fail("Use a disposable database with ALLOW_TEST_DB=1")
    with TestClient(app, client=(f"test-{uuid4()}", 50000)) as browser:
        yield browser


@pytest.fixture
def new_user(client):
    def register():
        body = dict(
            name="Sample Reviewer", email=f"{uuid4()}@example.org", password=uuid4().hex
        )
        r = client.post("/api/v1/auth/register", json=body)
        assert r.status_code == 201, r.text
        data = r.json()
        return body, {"Authorization": "Bearer " + data["token"]}, data["user"]

    return register
