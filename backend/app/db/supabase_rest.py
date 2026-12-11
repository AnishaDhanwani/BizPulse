"""Lightweight Supabase PostgREST client that forwards the verified user JWT (RLS-enforced)."""

from __future__ import annotations

import os
from typing import Any

import httpx
from fastapi import HTTPException, status


class SupabaseRestClient:
    """Calls Supabase PostgREST & RPC endpoints using the caller's verified JWT."""

    def __init__(self, supabase_url: str, api_key: str) -> None:
        self.base_url = supabase_url.rstrip("/")
        self.api_key = api_key

    def _headers(self, user_token: str, prefer: str | None = None) -> dict[str, str]:
        headers = {
            "apikey": self.api_key,
            "Authorization": f"Bearer {user_token}",
            "Content-Type": "application/json",
        }
        if prefer:
            headers["Prefer"] = prefer
        return headers

    def _handle_response(self, res: httpx.Response) -> Any:
        if res.status_code >= 400:
            detail = "Supabase database request failed."
            try:
                body = res.json()
                detail = body.get("message") or body.get("detail") or body.get("hint") or detail
            except Exception:
                if res.text:
                    detail = res.text
            if res.status_code in (401, 403):
                raise HTTPException(status_code=res.status_code, detail=detail)
            if res.status_code == 404:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)
        if not res.content:
            return None
        return res.json()

    def select(
        self,
        table: str,
        user_token: str,
        params: dict[str, str] | None = None,
    ) -> list[dict[str, Any]]:
        url = f"{self.base_url}/rest/v1/{table}"
        with httpx.Client(timeout=15.0) as client:
            res = client.get(url, headers=self._headers(user_token), params=params or {})
        data = self._handle_response(res)
        return data if isinstance(data, list) else []

    def insert(
        self,
        table: str,
        user_token: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        url = f"{self.base_url}/rest/v1/{table}"
        with httpx.Client(timeout=15.0) as client:
            res = client.post(
                url,
                headers=self._headers(user_token, prefer="return=representation"),
                json=payload,
            )
        data = self._handle_response(res)
        if isinstance(data, list) and data:
            return data[0]
        return data if isinstance(data, dict) else {}

    def update(
        self,
        table: str,
        user_token: str,
        filters: dict[str, str],
        payload: dict[str, Any],
    ) -> list[dict[str, Any]]:
        url = f"{self.base_url}/rest/v1/{table}"
        with httpx.Client(timeout=15.0) as client:
            res = client.patch(
                url,
                headers=self._headers(user_token, prefer="return=representation"),
                params=filters,
                json=payload,
            )
        data = self._handle_response(res)
        return data if isinstance(data, list) else []

    def delete(
        self,
        table: str,
        user_token: str,
        filters: dict[str, str],
    ) -> list[dict[str, Any]]:
        url = f"{self.base_url}/rest/v1/{table}"
        with httpx.Client(timeout=15.0) as client:
            res = client.delete(
                url,
                headers=self._headers(user_token, prefer="return=representation"),
                params=filters,
            )
        data = self._handle_response(res)
        return data if isinstance(data, list) else []

    def rpc(
        self,
        fn_name: str,
        user_token: str,
        payload: dict[str, Any],
    ) -> Any:
        url = f"{self.base_url}/rest/v1/rpc/{fn_name}"
        with httpx.Client(timeout=15.0) as client:
            res = client.post(
                url,
                headers=self._headers(user_token),
                json=payload,
            )
        return self._handle_response(res)

    def upload_storage_object(
        self,
        bucket: str,
        object_path: str,
        content: bytes,
        content_type: str,
        user_token: str,
    ) -> dict[str, Any]:
        url = f"{self.base_url}/storage/v1/object/{bucket}/{object_path}"
        headers = {
            "apikey": self.api_key,
            "Authorization": f"Bearer {user_token}",
            "Content-Type": content_type or "application/octet-stream",
            "x-upsert": "false",
        }
        with httpx.Client(timeout=30.0) as client:
            res = client.post(url, headers=headers, content=content)
        return self._handle_response(res) or {"Key": f"{bucket}/{object_path}"}

    def delete_storage_object(
        self,
        bucket: str,
        object_path: str,
        user_token: str,
    ) -> None:
        url = f"{self.base_url}/storage/v1/object/{bucket}/{object_path}"
        headers = {
            "apikey": self.api_key,
            "Authorization": f"Bearer {user_token}",
        }
        with httpx.Client(timeout=15.0) as client:
            res = client.delete(url, headers=headers)
        if res.status_code not in (200, 204, 404):
            self._handle_response(res)

    def download_storage_object(
        self,
        bucket: str,
        object_path: str,
        user_token: str,
    ) -> bytes:
        url = f"{self.base_url}/storage/v1/object/{bucket}/{object_path}"
        headers = {
            "apikey": self.api_key,
            "Authorization": f"Bearer {user_token}",
        }
        with httpx.Client(timeout=30.0) as client:
            res = client.get(url, headers=headers)
        if res.status_code >= 400:
            self._handle_response(res)
        return res.content


def get_supabase_rest_client() -> SupabaseRestClient:
    supabase_url = os.getenv("SUPABASE_URL", "").strip()
    api_key = (
        os.getenv("SUPABASE_PUBLISHABLE_KEY", "").strip()
        or os.getenv("SUPABASE_ANON_KEY", "").strip()
    )
    if not supabase_url or not api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Backend Supabase REST configuration missing (set SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY).",
        )
    return SupabaseRestClient(supabase_url=supabase_url, api_key=api_key)
