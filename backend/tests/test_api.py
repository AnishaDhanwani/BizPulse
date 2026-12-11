"""End-to-end API tests using FastAPI TestClient."""

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health_endpoint():
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"


def test_analyze_sample_endpoint():
    res = client.post("/api/analyze/sample", data={"business_context": "SaaS demo"})
    assert res.status_code == 200
    data = res.json()
    assert data["dataset_name"] == "business_sample.csv"
    assert len(data["findings"]) > 0
    assert len(data["insights"]) == len(data["findings"])
    for insight in data["insights"]:
        assert insight["validation"]["passed"] is True


def test_analyze_upload_csv():
    csv_bytes = (
        b"date,region,revenue\n"
        b"2026-10-01,West,1000\n"
        b"2026-10-08,West,1200\n"
        b"2026-10-15,West,700\n"
    )
    res = client.post(
        "/api/analyze/upload",
        files={"file": ("test.csv", csv_bytes, "text/csv")},
        data={"business_context": "Test upload"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["dataset_name"] == "test.csv"
    assert data["profile"]["row_count"] == 3
