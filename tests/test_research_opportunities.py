from fastapi.testclient import TestClient
from postgrest.exceptions import APIError

import main


client = TestClient(main.app)


def test_opportunities_reports_missing_supabase_table(monkeypatch):
    def fail_to_connect():
        raise APIError(
            {
                "code": "PGRST205",
                "message": "Could not find the table in the schema cache",
            }
        )

    monkeypatch.setattr(main, "get_supabase", fail_to_connect)

    response = client.get("/api/research/opportunities")

    assert response.status_code == 503
    assert "migrations/001_initial.sql" in response.json()["detail"]
    assert "reload schema" in response.json()["detail"]
