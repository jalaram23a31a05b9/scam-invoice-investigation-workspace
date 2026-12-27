from test_extraction import pdf


def test_upload(client, new_user):
    _, h, _ = new_user()
    h["Idempotency-Key"] = "one-upload"

    def send(content, name="doc.pdf"):
        return client.post(
            "/api/v1/invoices",
            headers=h,
            files={"file": (name, content, "application/pdf")},
        )

    assert send(b"hello").status_code == 422
    assert send(b"hello", "doc.png").status_code == 415
    assert send(b"a" * (10 * 1024**2 + 1)).status_code == 413
    data = pdf("Invoice 4826", "Total INR 3750.00")
    result = send(data)
    assert result.status_code == 202, result.text
    uid = result.json()["id"]
    assert send(data).json()["id"] == uid
    assert send(pdf("Another invoice")).status_code == 409
    url = "/api/v1/invoices/" + uid + "/preview"
    assert client.get(url, headers=h).content.startswith(b"\x89PNG")
    _, other, _ = new_user()
    assert client.get(url, headers=other).status_code == 404
