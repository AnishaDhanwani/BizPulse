"""Sprint 3 tests for dataset versioning, storage, analysis history, and safe deletion."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

import jwt
from fastapi.testclient import TestClient

from app.db.supabase_rest import get_supabase_rest_client
from app.main import app

client = TestClient(app)

TEST_SECRET = "test-sprint3-secret-jwt-key-32-chars"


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


class InMemoryStorageAndDb:
    def __init__(self) -> None:
        self.workspaces: dict[str, dict[str, Any]] = {}
        self.members: list[dict[str, Any]] = []
        self.datasets: list[dict[str, Any]] = []
        self.analysis_runs: list[dict[str, Any]] = []
        self.storage: dict[str, bytes] = {}

    def select(self, table: str, user_token: str, params: dict[str, str] | None = None) -> list[dict[str, Any]]:
        params = params or {}
        uid = _decode_user_id(user_token)
        my_ws = {m["workspace_id"] for m in self.members if m["user_id"] == uid}

        if table == "workspace_members":
            ws_id = params.get("workspace_id", "").removeprefix("eq.")
            target_uid = params.get("user_id", "").removeprefix("eq.")
            return [
                m
                for m in self.members
                if m["workspace_id"] in my_ws
                and (not ws_id or m["workspace_id"] == ws_id)
                and (not target_uid or m["user_id"] == target_uid)
            ]

        if table == "datasets":
            ws_id = params.get("workspace_id", "").removeprefix("eq.")
            ds_id = params.get("id", "").removeprefix("eq.")
            logical_id = params.get("logical_dataset_id", "").removeprefix("eq.")
            return [
                d
                for d in self.datasets
                if d["workspace_id"] in my_ws
                and (not ws_id or d["workspace_id"] == ws_id)
                and (not ds_id or d["id"] == ds_id)
                and (not logical_id or d.get("logical_dataset_id") == logical_id)
            ]

        if table == "analysis_runs":
            ws_id = params.get("workspace_id", "").removeprefix("eq.")
            run_id = params.get("id", "").removeprefix("eq.")
            ds_id = params.get("dataset_id", "").removeprefix("eq.")
            return [
                r
                for r in self.analysis_runs
                if r["workspace_id"] in my_ws
                and (not ws_id or r["workspace_id"] == ws_id)
                and (not run_id or r["id"] == run_id)
                and (not ds_id or r["dataset_id"] == ds_id)
            ]

        return []

    def insert(self, table: str, user_token: str, payload: dict[str, Any]) -> dict[str, Any]:
        uid = _decode_user_id(user_token)
        now = datetime.now(timezone.utc).isoformat()
        if table == "workspaces":
            ws_id = str(uuid4())
            row = {"id": ws_id, **payload, "created_at": now}
            self.workspaces[ws_id] = row
            self.members.append(
                {"id": str(uuid4()), "workspace_id": ws_id, "user_id": uid, "role": "owner", "created_at": now}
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

    def delete(self, table: str, user_token: str, filters: dict[str, str]) -> list[dict[str, Any]]:
        if table == "datasets":
            ds_id = filters["id"].removeprefix("eq.")
            removed = [d for d in self.datasets if d["id"] == ds_id]
            self.datasets = [d for d in self.datasets if d["id"] != ds_id]
            self.analysis_runs = [r for r in self.analysis_runs if r["dataset_id"] != ds_id]
            return removed
        if table == "analysis_runs":
            run_id = filters["id"].removeprefix("eq.")
            removed = [r for r in self.analysis_runs if r["id"] == run_id]
            self.analysis_runs = [r for r in self.analysis_runs if r["id"] != run_id]
            return removed
        return []

    def upload_storage_object(
        self,
        bucket: str,
        object_path: str,
        content: bytes,
        content_type: str,
        user_token: str,
    ) -> dict[str, Any]:
        self.storage[f"{bucket}/{object_path}"] = content
        return {"Key": f"{bucket}/{object_path}"}

    def delete_storage_object(self, bucket: str, object_path: str, user_token: str) -> None:
        self.storage.pop(f"{bucket}/{object_path}", None)


def _setup_env(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_JWT_SECRET", TEST_SECRET)
    monkeypatch.setenv("SUPABASE_JWT_AUDIENCE", "authenticated")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "pk_test_anon")


def test_dataset_versioning_storage_and_history(monkeypatch):
    _setup_env(monkeypatch)
    fake_db = InMemoryStorageAndDb()
    app.dependency_overrides[get_supabase_rest_client] = lambda: fake_db
    monkeypatch.setattr("app.main.get_supabase_rest_client", lambda: fake_db)

    try:
        token_owner = _make_token("owner-1", "owner@example.com")
        token_other = _make_token("other-2", "other@example.com")

        ws_res = client.post(
            "/api/workspaces",
            json={"name": "Retail Pulse", "industry": "Retail", "currency": "USD", "timezone": "UTC"},
            headers={"Authorization": f"Bearer {token_owner}"},
        )
        assert ws_res.status_code == 201
        ws_id = ws_res.json()["id"]

        # Invalid extension and empty file validation
        bad_ext = client.post(
            "/api/analyze/upload",
            files={"file": ("notes.txt", b"hello", "text/plain")},
            data={"workspace_id": ws_id},
            headers={"Authorization": f"Bearer {token_owner}"},
        )
        assert bad_ext.status_code == 400

        empty_file = client.post(
            "/api/analyze/upload",
            files={"file": ("empty.csv", b"", "text/csv")},
            data={"workspace_id": ws_id},
            headers={"Authorization": f"Bearer {token_owner}"},
        )
        assert empty_file.status_code == 400

        # Upload v1
        csv_v1 = b"date,region,revenue\n2026-10-01,West,1000\n2026-10-08,West,1200\n"
        res_v1 = client.post(
            "/api/analyze/upload",
            files={"file": ("revenue.csv", csv_v1, "text/csv")},
            data={"workspace_id": ws_id},
            headers={"Authorization": f"Bearer {token_owner}"},
        )
        assert res_v1.status_code == 200
        d1 = res_v1.json()
        assert d1["version_number"] == 1
        assert d1["storage_path"].startswith(f"{ws_id}/{d1['logical_dataset_id']}/v1_")
        assert f"bizpulse-datasets/{d1['storage_path']}" in fake_db.storage

        # Upload v2 explicitly linked via parent_dataset_id
        csv_v2 = b"date,region,revenue\n2026-10-01,West,1000\n2026-10-08,West,1200\n2026-10-15,West,1500\n"
        res_v2 = client.post(
            "/api/analyze/upload",
            files={"file": ("revenue_oct.csv", csv_v2, "text/csv")},
            data={"workspace_id": ws_id, "parent_dataset_id": d1["dataset_id"]},
            headers={"Authorization": f"Bearer {token_owner}"},
        )
        assert res_v2.status_code == 200
        d2 = res_v2.json()
        assert d2["version_number"] == 2
        assert d2["logical_dataset_id"] == d1["logical_dataset_id"]
        assert d2["storage_path"] != d1["storage_path"]
        assert len(fake_db.storage) == 2  # v1 was NOT overwritten

        # Reopen specific previous analysis run (v1)
        run1_res = client.get(
            f"/api/workspaces/{ws_id}/analysis-runs/{d1['analysis_run_id']}",
            headers={"Authorization": f"Bearer {token_owner}"},
        )
        assert run1_res.status_code == 200
        assert run1_res.json()["dataset_id"] == d1["dataset_id"]
        assert run1_res.json()["metrics_snapshot"]["row_count"] == 2

        # Other user cannot access runs or delete dataset
        assert client.get(
            f"/api/workspaces/{ws_id}/analysis-runs/{d1['analysis_run_id']}",
            headers={"Authorization": f"Bearer {token_other}"},
        ).status_code == 403
        assert client.delete(
            f"/api/workspaces/{ws_id}/datasets/{d1['dataset_id']}",
            headers={"Authorization": f"Bearer {token_other}"},
        ).status_code == 403

        # Owner deletes v1 dataset -> removes storage object + v1 run, preserves v2
        del_v1 = client.delete(
            f"/api/workspaces/{ws_id}/datasets/{d1['dataset_id']}",
            headers={"Authorization": f"Bearer {token_owner}"},
        )
        assert del_v1.status_code == 204
        assert f"bizpulse-datasets/{d1['storage_path']}" not in fake_db.storage
        assert f"bizpulse-datasets/{d2['storage_path']}" in fake_db.storage

        remaining_ds = client.get(
            f"/api/workspaces/{ws_id}/datasets",
            headers={"Authorization": f"Bearer {token_owner}"},
        ).json()
        assert len(remaining_ds) == 1
        assert remaining_ds[0]["id"] == d2["dataset_id"]
    finally:
        app.dependency_overrides.clear()
