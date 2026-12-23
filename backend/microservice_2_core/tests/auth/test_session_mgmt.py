def _cookie_attributes(response):
    return {part.strip().lower() for part in response.headers["set-cookie"].split(";")[1:]}


def test_logout_clears_secure_session_cookie(test_client):
    response = test_client.post("/auth/logout")

    assert response.status_code == 200
    assert response.headers["set-cookie"].startswith("rag_token=")
    assert {"httponly", "secure", "samesite=none", "path=/", "max-age=0"} <= _cookie_attributes(response)
