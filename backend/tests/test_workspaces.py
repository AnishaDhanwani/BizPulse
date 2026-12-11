"""Multi-tenant workspace API & authorization tests."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

import jwt
from fastapi.testclient import TestClient

from app.db.supabase_rest import get_supabase_rest_client
from app.main import app

client = TestClient(app)

TEST_SECRET = "test-workspace-secret-jwt-key-32-chars"


def _make_token(user_id: str, email: str) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": user_id,
            "email": email,
            "role": "authenticated",
            "aud": "authenticated",
            "iss": "https://example.supabase.co/auth/v1",
            "exp": int((now + timedelta(minutes=15)).timestamp()),
        },
        TEST_SECRET,
        algorithm="HS256",
    )


def _decode_user_id(token: str) -> str:
    payload = jwt.decode(
        token,
        TEST_SECRET,
        algorithms=["HS256"],
        audience="authenticated",
        issuer="https://example.supabase.co/auth/v1",
    )
    return payload["sub"]


class InMemorySupabaseRest:
    """In-memory PostgREST simulator enforcing membership & role rules for tests."""

    def __init__(self) -> None:
        self.workspaces: dict[str, dict[str, Any]] = {}
        self.members: list[dict[str, Any]] = []
        self.datasets: list[dict[str, Any]] = []
        self.analysis_runs: list[dict[str, Any]] = []

    def select(self, table: str, user_token: str, params: dict[str, str] | None = None) -> list[dict[str, Any]]:
        params = params or {}
        uid = _decode_user_id(user_token)

        if table == "workspace_members":
            rows = list(self.members)
            if "workspace_id" in params:
                ws_id = params["workspace_id"].removeprefix("eq.")
                rows = [r for r in rows if r["workspace_id"] == ws_id]
            if "user_id" in params:
                target_uid = params["user_id"].removeprefix("eq.")
                rows = [r for r in rows if r["user_id"] == target_uid]
            # Simulate RLS: user can only see memberships for workspaces they belong to
            my_ws_ids = {r["workspace_id"] for r in self.members if r["user_id"] == uid}
            rows = [r for r in rows if r["workspace_id"] in my_ws_ids]
            if "workspaces(" in params.get("select", ""):
                return [
                    {"role": r["role"], "workspaces": self.workspaces[r["workspace_id"]]}
                    for r in rows
                    if r["workspace_id"] in self.workspaces
                ]
            return rows

        if table == "workspaces":
            ws_id = params.get("id", "").removeprefix("eq.")
            my_ws_ids = {r["workspace_id"] for r in self.members if r["user_id"] == uid}
            return [w for wid, w in self.workspaces.items() if wid in my_ws_ids and (not ws_id or wid == ws_id)]

        if table == "datasets":
            ws_id = params.get("workspace_id", "").removeprefix("eq.")
            my_ws_ids = {r["workspace_id"] for r in self.members if r["user_id"] == uid}
            return [d for d in self.datasets if d["workspace_id"] in my_ws_ids and (not ws_id or d["workspace_id"] == ws_id)]

        if table == "analysis_runs":
            ws_id = params.get("workspace_id", "").removeprefix("eq.")
            my_ws_ids = {r["workspace_id"] for r in self.members if r["user_id"] == uid}
            return [a for a in self.analysis_runs if a["workspace_id"] in my_ws_ids and (not ws_id or a["workspace_id"] == ws_id)]

        return []

    def insert(self, table: str, user_token: str, payload: dict[str, Any]) -> dict[str, Any]:
        uid = _decode_user_id(user_token)
        now = datetime.now(timezone.utc).isoformat()

        if table == "workspaces":
            ws_id = str(uuid4())
            row = {"id": ws_id, **payload, "created_at": now}
            self.workspaces[ws_id] = row
            self.members.append(
                {
                    "id": str(uuid4()),
                    "workspace_id": ws_id,
                    "user_id": uid,
                    "role": "owner",
                    "created_at": now,
                }
            )
            return row

        if table == "datasets":
            row = {"id": str(uuid4()), **payload, "created_at": now}
            self.datasets.append(row)
            return row

        if table == "analysis_runs":
            row = {"id": str(uuid4()), **payload, "created_at": now}
            self.analysis_runs.append(row)
            return row

        return {}

    def update(self, table: str, user_token: str, filters: dict[str, str], payload: dict[str, Any]) -> list[dict[str, Any]]:
        if table == "workspaces":
            ws_id = filters["id"].removeprefix("eq.")
            if ws_id in self.workspaces:
                self.workspaces[ws_id].update(payload)
                return [self.workspaces[ws_id]]
        return []

    def delete(self, table: str, user_token: str, filters: dict[str, str]) -> list[dict[str, Any]]:
        if table == "workspaces":
            ws_id = filters["id"].removeprefix("eq.")
            removed = self.workspaces.pop(ws_id, None)
            if removed:
                self.members = [m for m in self.members if m["workspace_id"] != ws_id]
                return [removed]
        return []

    def rpc(self, fn_name: str, user_token: str, payload: dict[str, Any]) -> Any:
        return []

    def upload_storage_object(
        self,
        bucket: str,
        object_path: str,
        content: bytes,
        content_type: str,
        user_token: str,
    ) -> dict[str, Any]:
        return {"Key": f"{bucket}/{object_path}"}

    def delete_storage_object(self, bucket: str, object_path: str, user_token: str) -> None:
        return None


def _setup_env(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_JWT_SECRET", TEST_SECRET)
    monkeypatch.setenv("SUPABASE_JWT_AUDIENCE", "authenticated")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "pk_test_anon")


def test_workspace_lifecycle_and_isolation(monkeypatch):
    _setup_env(monkeypatch)
    fake_db = InMemorySupabaseRest()
    app.dependency_overrides[get_supabase_rest_client] = lambda: fake_db
    monkeypatch.setattr("app.main.get_supabase_rest_client", lambda: fake_db)

    try:
        token_a = _make_token("user-a", "a@example.com")
        token_b = _make_token("user-b", "b@example.com")

        # 1. User A creates a workspace
        res = client.post(
            "/api/workspaces",
            json={"name": "Acme Corp", "industry": "SaaS", "currency": "USD", "timezone": "UTC"},
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert res.status_code == 201
        ws = res.json()
        assert ws["name"] == "Acme Corp"
        assert ws["role"] == "owner"
        assert ws["created_by"] == "user-a"
        ws_id = ws["id"]

        # 2. User A lists workspaces (persists)
        list_a = client.get("/api/workspaces", headers={"Authorization": f"Bearer {token_a}"})
        assert list_a.status_code == 200
        assert len(list_a.json()) == 1
        assert list_a.json()[0]["id"] == ws_id

        # 3. User B cannot access User A's workspace
        assert client.get(f"/api/workspaces/{ws_id}", headers={"Authorization": f"Bearer {token_b}"}).status_code == 403
        assert client.patch(
            f"/api/workspaces/{ws_id}",
            json={"name": "Hacked"},
            headers={"Authorization": f"Bearer {token_b}"},
        ).status_code == 403
        assert client.delete(f"/api/workspaces/{ws_id}", headers={"Authorization": f"Bearer {token_b}"}).status_code == 403

        # 4. Viewer cannot modify or delete workspace or upload datasets
        fake_db.members.append(
            {
                "id": str(uuid4()),
                "workspace_id": ws_id,
                "user_id": "user-b",
                "role": "viewer",
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
        )
        assert client.get(f"/api/workspaces/{ws_id}", headers={"Authorization": f"Bearer {token_b}"}).status_code == 200
        assert client.patch(
            f"/api/workspaces/{ws_id}",
            json={"name": "Viewer Edit"},
            headers={"Authorization": f"Bearer {token_b}"},
        ).status_code == 403
        assert client.delete(f"/api/workspaces/{ws_id}", headers={"Authorization": f"Bearer {token_b}"}).status_code == 403

        csv_bytes = b"date,region,revenue\n2026-10-01,West,1000\n2026-10-08,West,1200\n"
        viewer_upload = client.post(
            "/api/analyze/upload",
            files={"file": ("sales.csv", csv_bytes, "text/csv")},
            data={"workspace_id": ws_id},
            headers={"Authorization": f"Bearer {token_b}"},
        )
        assert viewer_upload.status_code == 403

        # 5. Owner can upload CSV into workspace and persist dataset + analysis_run
        owner_upload = client.post(
            "/api/analyze/upload",
            files={"file": ("sales.csv", csv_bytes, "text/csv")},
            data={"workspace_id": ws_id, "business_context": "Q4 review"},
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert owner_upload.status_code == 200
        upload_data = owner_upload.json()
        assert upload_data["workspace_id"] == ws_id
        assert upload_data["dataset_id"] is not None
        assert upload_data["analysis_run_id"] is not None

        ds_list = client.get(
            f"/api/workspaces/{ws_id}/datasets",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert ds_list.status_code == 200
        assert len(ds_list.json()) == 1
        assert ds_list.json()[0]["name"] == "sales.csv"

        # 6. Owner can update and delete workspace
        patch_res = client.patch(
            f"/api/workspaces/{ws_id}",
            json={"name": "Acme Analytics"},
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["name"] == "Acme Analytics"

        del_res = client.delete(f"/api/workspaces/{ws_id}", headers={"Authorization": f"Bearer {token_a}"})
        assert del_res.status_code == 204
        assert client.get("/api/workspaces", headers={"Authorization": f"Bearer {token_a}"}).json() == []
    finally:
        app.dependency_overrides.clear()
