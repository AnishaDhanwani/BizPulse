"""Workspace authorization dependencies and Pydantic schemas."""

from __future__ import annotations

from typing import Any, Literal
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, Field

from app.auth.supabase import AuthenticatedUser, get_current_user, security
from app.db.supabase_rest import SupabaseRestClient, get_supabase_rest_client

WorkspaceRole = Literal["owner", "admin", "analyst", "viewer"]


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    industry: str = Field(default="General", max_length=80)
    currency: str = Field(default="USD", max_length=12)
    timezone: str = Field(default="UTC", max_length=80)


class WorkspaceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    industry: str | None = Field(default=None, max_length=80)
    currency: str | None = Field(default=None, max_length=12)
    timezone: str | None = Field(default=None, max_length=80)


class WorkspaceOut(BaseModel):
    id: str
    name: str
    industry: str
    currency: str
    timezone: str
    created_by: str
    created_at: str
    role: WorkspaceRole | None = None


class WorkspaceMemberOut(BaseModel):
    id: str
    workspace_id: str
    user_id: str
    role: WorkspaceRole
    created_at: str
    email: str | None = None
    full_name: str | None = None


class WorkspaceMemberInvite(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    role: Literal["admin", "analyst", "viewer"] = "analyst"


class WorkspaceMemberRoleUpdate(BaseModel):
    role: Literal["admin", "analyst", "viewer"]


class DatasetOut(BaseModel):
    id: str
    workspace_id: str
    name: str
    file_type: str
    record_count: int
    column_count: int
    uploaded_by: str
    created_at: str
    version_number: int = 1
    parent_dataset_id: str | None = None
    logical_dataset_id: str | None = None
    storage_path: str | None = None
    file_size: int = 0
    status: str = "analyzed"


class AnalysisRunOut(BaseModel):
    id: str
    dataset_id: str
    workspace_id: str
    status: str
    findings: dict[str, Any]
    created_at: str
    completed_at: str | None = None
    analysis_summary: str | None = None
    metrics_snapshot: dict[str, Any] = Field(default_factory=dict)


def get_bearer_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
) -> str:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return credentials.credentials


def require_workspace_member(
    workspace_id: str,
    current_user: AuthenticatedUser,
    token: str,
    db: SupabaseRestClient | None = None,
    allowed_roles: set[str] | None = None,
) -> WorkspaceMemberOut:
    """Verify that the authenticated user belongs to workspace_id with an allowed role."""
    client = db or get_supabase_rest_client()
    rows = client.select(
        "workspace_members",
        token,
        params={
            "select": "id,workspace_id,user_id,role,created_at",
            "workspace_id": f"eq.{workspace_id}",
            "user_id": f"eq.{current_user.id}",
            "limit": "1",
        },
    )
    if not rows:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this workspace.",
        )

    member = WorkspaceMemberOut(**rows[0])
    if allowed_roles and member.role not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Requires one of roles: {', '.join(sorted(allowed_roles))}.",
        )
    return member
