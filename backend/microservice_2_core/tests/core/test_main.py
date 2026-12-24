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


def test_regression_every_endpoint_documents_its_response_and_session():
    public = {"/", "/api/v1/auth/login", "/api/v1/auth/logout"}
    schema = main.app.openapi()

    assert set(schema["components"]["securitySchemes"]) == {"SessionCookie", "BearerToken"}
    for path, operations in schema["paths"].items():
        for method, operation in operations.items():
            route = f"{method} {path}"
            assert operation["summary"], route
            assert operation["responses"]["200"]["content"]["application/json"]["schema"], route
            assert ("security" in operation) == (path not in public), route
            assert path in public or "401" in operation["responses"], route


def test_regression_swagger_loads_its_definition_behind_the_gateway():
    client = TestClient(main.app)

    assert "url: '/core/openapi.json'" in client.get("/docs").text
    for address in ("/openapi.json", "/core/openapi.json"):
        assert client.get(address).json()["servers"] == [{"url": "/core"}]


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
