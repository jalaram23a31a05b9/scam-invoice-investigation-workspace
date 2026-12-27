def test_sessions(client, new_user):
    body, h, u = new_user()
    assert client.get("/api/v1/me").status_code == 401
    assert client.get("/api/v1/me", headers=h).json()["role"] == "owner"
    assert client.post("/api/v1/auth/register", json=body).status_code == 409
    assert client.post("/api/v1/auth/logout", headers=h).is_success
    assert client.get("/api/v1/me", headers=h).status_code == 401
    assert client.post("/api/v1/auth/login", json=body).status_code == 200
    for _ in range(5):
        assert (
            client.post(
                "/api/v1/auth/login", json=body | {"password": "a" * 14}
            ).status_code
            == 401
        )
    assert client.post("/api/v1/auth/login", json=body).status_code == 429


def test_workspace_roles(client, new_user):
    _, owner, w = new_user()
    body, h, _ = new_user()
    h["X-Workspace"] = w["workspace_id"]
    assert client.get("/api/v1/me", headers=h).status_code == 404
    assert client.post(
        "/api/v1/members",
        headers=owner,
        json={"email": body["email"], "role": "viewer"},
    ).is_success
    assert client.get("/api/v1/members", headers=h).status_code == 403
    mid = next(
        m["id"]
        for m in client.get("/api/v1/members", headers=owner).json()
        if m["role"] == "viewer"
    )
    assert client.delete("/api/v1/members/" + mid, headers=owner).is_success
    assert client.get("/api/v1/me", headers=h).status_code == 404
