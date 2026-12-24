import re
from pathlib import Path

from fastapi.testclient import TestClient
from main import app

client = TestClient(app)
BACKEND = Path(__file__).resolve().parents[2]


def test_read_root():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Microservicio Inference API funcionando"}


def test_health_reports_embedding_model():
    response = client.get("/health")
    assert response.json() == {"status": "ok", "embedding_model": "paraphrase-multilingual-MiniLM-L12-v2"}


def test_cors_allows_any_origin_without_credentials():
    response = client.options("/api/v1/search/", headers={
        "Origin": "https://tienda.ejemplo.com", "Access-Control-Request-Method": "POST"})
    assert response.headers["access-control-allow-origin"] == "*"
    assert "access-control-allow-credentials" not in response.headers


def _default(path, pattern):
    return re.search(pattern, (BACKEND / path).read_text(encoding="utf-8")).group(1)


def test_regression_embedding_model_defaults_match_everywhere():
    defaults = {
        _default("microservice_1_sync/Dockerfile", r"ARG EMBEDDING_MODEL=(\S+)"),
        _default("microservice_3_rag/Dockerfile", r"ARG EMBEDDING_MODEL=(\S+)"),
        _default("microservice_1_sync/config/settings.py", r'"EMBEDDING_MODEL",\s*"([^"]+)"'),
        _default("microservice_3_rag/config/settings.py", r'"EMBEDDING_MODEL",\s*"([^"]+)"'),
    }
    assert defaults == {"paraphrase-multilingual-MiniLM-L12-v2"}


def test_regression_every_endpoint_is_documented():
    schema = app.openapi()
    for path, operations in schema["paths"].items():
        for operation in operations.values():
            assert re.search("[a-z]", operation["summary"])
            if "204" not in operation["responses"]:
                assert operation["responses"]["200"]["content"]["application/json"]["schema"]
            if path.startswith("/api/") and "204" not in operation["responses"]:
                assert "$ref" in operation["responses"]["200"]["content"]["application/json"]["schema"]
                assert {"401", "404", "503"} <= set(operation["responses"])
                assert operation["security"] == [{"APIKeyHeader": []}]


def test_regression_swagger_loads_its_definition_behind_the_gateway():
    assert "url: '/rag/openapi.json'" in client.get("/docs").text
    for address in ("/openapi.json", "/rag/openapi.json"):
        assert client.get(address).json()["servers"] == [{"url": "/rag"}]


def test_regression_missing_api_key_is_unauthorized():
    assert client.get("/api/v1/chat/config?company_id=1").status_code == 401


def test_regression_image_excludes_tests_and_their_tools():
    service = BACKEND / "microservice_3_rag"
    requirements = (service / "requirements.txt").read_text(encoding="utf-8")
    assert "pytest" not in requirements and "pylint" not in requirements
    assert "tests/" in (service / ".dockerignore").read_text(encoding="utf-8").splitlines()
