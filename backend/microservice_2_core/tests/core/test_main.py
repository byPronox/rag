from unittest.mock import patch

from fastapi.testclient import TestClient

import main


def test_startup_prepares_database_and_serves_healthcheck():
    with patch("main.init_db") as init_db, patch("main.seed_initial_data") as seed:
        with TestClient(main.app) as client:
            response = client.get("/")

    assert response.status_code == 200
    init_db.assert_called_once()
    seed.assert_called_once()


def test_every_route_except_public_ones_requires_a_session():
    public = {"/", "/api/v1/auth/login", "/api/v1/auth/logout"}
    client = TestClient(main.app)

    for path, operations in main.app.openapi()["paths"].items():
        if path in public:
            continue
        url = path.replace("{user_id}", "1").replace("{model_id}", "x").replace("{company_id}", "1").replace(
            "{platform_id}", "odoo")
        for method in operations:
            assert client.request(method, url, json={}).status_code == 401, f"{method} {path}"
