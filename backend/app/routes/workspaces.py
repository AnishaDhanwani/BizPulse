"""Multi-tenant workspace management, membership, and dataset/analysis-run endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.analytics.metrics import compute_bi_dashboard
from app.auth.supabase import AuthenticatedUser, get_current_user
from app.auth.workspace import (
    AnalysisRunOut,
    DatasetOut,
    WorkspaceCreate,
    WorkspaceMemberInvite,
    WorkspaceMemberOut,
    WorkspaceMemberRoleUpdate,
    WorkspaceOut,
    WorkspaceUpdate,
    get_bearer_token,
    require_workspace_member,
)
from app.db.supabase_rest import SupabaseRestClient, get_supabase_rest_client
from app.ingestion.loader import load_dataframe_from_bytes, load_sample_dataframe
from app.models import BiDashboardData
from app.processing.cleaner import clean_dataframe
from app.processing.profiler import profile_dataframe

router = APIRouter(prefix="/api/workspaces", tags=["workspaces"])


class BiQueryRequest(BaseModel):
    date_from: str | None = None
    date_to: str | None = None
    dimension_filters: dict[str, list[str]] = Field(default_factory=dict)


@router.get("", response_model=list[WorkspaceOut])
def list_workspaces(
    current_user: AuthenticatedUser = Depends(get_current_user),
    token: str = Depends(get_bearer_token),
    db: SupabaseRestClient = Depends(get_supabase_rest_client),
) -> list[WorkspaceOut]:
    memberships = db.select(
        "workspace_members",
        token,
        params={
            "select": "role,workspaces(id,name,industry,currency,timezone,created_by,created_at)",
            "user_id": f"eq.{current_user.id}",
            "order": "created_at.asc",
        },
    )
    results: list[WorkspaceOut] = []
    for row in memberships:
        ws = row.get("workspaces")
        if isinstance(ws, dict):
            results.append(WorkspaceOut(**ws, role=row.get("role")))
    return results


@router.post("", response_model=WorkspaceOut, status_code=status.HTTP_201_CREATED)
def create_workspace(
    payload: WorkspaceCreate,
    current_user: AuthenticatedUser = Depends(get_current_user),
    token: str = Depends(get_bearer_token),
    db: SupabaseRestClient = Depends(get_supabase_rest_client),
) -> WorkspaceOut:
    # Always derive created_by from the verified JWT — never trust frontend user_id.
    ws = db.insert(
        "workspaces",
        token,
        {
            "name": payload.name.strip(),
            "industry": payload.industry.strip() or "General",
            "currency": payload.currency.strip().upper() or "USD",
            "timezone": payload.timezone.strip() or "UTC",
            "created_by": current_user.id,
        },
    )
    if not ws or "id" not in ws:
        raise HTTPException(status_code=500, detail="Failed to create workspace.")
    return WorkspaceOut(**ws, role="owner")


@router.get("/{workspace_id}", response_model=WorkspaceOut)
def get_workspace(
    workspace_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    token: str = Depends(get_bearer_token),
    db: SupabaseRestClient = Depends(get_supabase_rest_client),
) -> WorkspaceOut:
    member = require_workspace_member(workspace_id, current_user, token, db=db)
    rows = db.select(
        "workspaces",
        token,
        params={"select": "*", "id": f"eq.{workspace_id}", "limit": "1"},
    )
    if not rows:
        raise HTTPException(status_code=404, detail="Workspace not found.")
    return WorkspaceOut(**rows[0], role=member.role)


@router.patch("/{workspace_id}", response_model=WorkspaceOut)
def update_workspace(
    workspace_id: str,
    payload: WorkspaceUpdate,
    current_user: AuthenticatedUser = Depends(get_current_user),
    token: str = Depends(get_bearer_token),
    db: SupabaseRestClient = Depends(get_supabase_rest_client),
) -> WorkspaceOut:
    member = require_workspace_member(
        workspace_id,
        current_user,
        token,
        db=db,
        allowed_roles={"owner", "admin"},
    )
    updates = payload.model_dump(exclude_none=True)
    if not updates:
        raise HTTPException(status_code=400, detail="No fields provided to update.")
    if "name" in updates:
        updates["name"] = updates["name"].strip()
    if "currency" in updates:
        updates["currency"] = updates["currency"].strip().upper()

    rows = db.update("workspaces", token, filters={"id": f"eq.{workspace_id}"}, payload=updates)
    if not rows:
        raise HTTPException(status_code=404, detail="Workspace not found.")
    return WorkspaceOut(**rows[0], role=member.role)


@router.delete("/{workspace_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_workspace(
    workspace_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    token: str = Depends(get_bearer_token),
    db: SupabaseRestClient = Depends(get_supabase_rest_client),
) -> None:
    require_workspace_member(
        workspace_id,
        current_user,
        token,
        db=db,
        allowed_roles={"owner"},
    )
    deleted = db.delete("workspaces", token, filters={"id": f"eq.{workspace_id}"})
    if not deleted:
        raise HTTPException(status_code=404, detail="Workspace not found.")


@router.get("/{workspace_id}/members", response_model=list[WorkspaceMemberOut])
def list_workspace_members(
    workspace_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    token: str = Depends(get_bearer_token),
    db: SupabaseRestClient = Depends(get_supabase_rest_client),
) -> list[WorkspaceMemberOut]:
    require_workspace_member(workspace_id, current_user, token, db=db)
    rows = db.rpc("get_workspace_members_with_email", token, {"ws_id": workspace_id})
    return [WorkspaceMemberOut(**row) for row in (rows or [])]


@router.post("/{workspace_id}/members", response_model=WorkspaceMemberOut, status_code=status.HTTP_201_CREATED)
def invite_member(
    workspace_id: str,
    payload: WorkspaceMemberInvite,
    current_user: AuthenticatedUser = Depends(get_current_user),
    token: str = Depends(get_bearer_token),
    db: SupabaseRestClient = Depends(get_supabase_rest_client),
) -> WorkspaceMemberOut:
    require_workspace_member(
        workspace_id,
        current_user,
        token,
        db=db,
        allowed_roles={"owner", "admin"},
    )
    rows = db.rpc(
        "invite_workspace_member",
        token,
        {
            "ws_id": workspace_id,
            "member_email": payload.email.strip(),
            "member_role": payload.role,
        },
    )
    if isinstance(rows, list) and rows:
        return WorkspaceMemberOut(**rows[0])
    raise HTTPException(status_code=400, detail="Failed to add workspace member.")


@router.patch("/{workspace_id}/members/{member_id}", response_model=WorkspaceMemberOut)
def update_member_role(
    workspace_id: str,
    member_id: str,
    payload: WorkspaceMemberRoleUpdate,
    current_user: AuthenticatedUser = Depends(get_current_user),
    token: str = Depends(get_bearer_token),
    db: SupabaseRestClient = Depends(get_supabase_rest_client),
) -> WorkspaceMemberOut:
    require_workspace_member(
        workspace_id,
        current_user,
        token,
        db=db,
        allowed_roles={"owner", "admin"},
    )
    rows = db.update(
        "workspace_members",
        token,
        filters={"id": f"eq.{member_id}", "workspace_id": f"eq.{workspace_id}"},
        payload={"role": payload.role},
    )
    if not rows:
        raise HTTPException(status_code=404, detail="Workspace member not found or cannot modify owner.")
    return WorkspaceMemberOut(**rows[0])


@router.delete("/{workspace_id}/members/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(
    workspace_id: str,
    member_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    token: str = Depends(get_bearer_token),
    db: SupabaseRestClient = Depends(get_supabase_rest_client),
) -> None:
    require_workspace_member(
        workspace_id,
        current_user,
        token,
        db=db,
        allowed_roles={"owner", "admin"},
    )
    deleted = db.delete(
        "workspace_members",
        token,
        filters={"id": f"eq.{member_id}", "workspace_id": f"eq.{workspace_id}"},
    )
    if not deleted:
        raise HTTPException(status_code=404, detail="Workspace member not found or cannot remove owner.")


@router.get("/{workspace_id}/datasets", response_model=list[DatasetOut])
def list_workspace_datasets(
    workspace_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    token: str = Depends(get_bearer_token),
    db: SupabaseRestClient = Depends(get_supabase_rest_client),
) -> list[DatasetOut]:
    require_workspace_member(workspace_id, current_user, token, db=db)
    rows = db.select(
        "datasets",
        token,
        params={
            "select": "*",
            "workspace_id": f"eq.{workspace_id}",
            "order": "created_at.desc",
        },
    )
    return [DatasetOut(**row) for row in rows]


@router.delete("/{workspace_id}/datasets/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_workspace_dataset(
    workspace_id: str,
    dataset_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    token: str = Depends(get_bearer_token),
    db: SupabaseRestClient = Depends(get_supabase_rest_client),
) -> None:
    require_workspace_member(
        workspace_id,
        current_user,
        token,
        db=db,
        allowed_roles={"owner", "admin"},
    )
    existing = db.select(
        "datasets",
        token,
        params={
            "select": "id,storage_path",
            "id": f"eq.{dataset_id}",
            "workspace_id": f"eq.{workspace_id}",
            "limit": "1",
        },
    )
    if not existing:
        raise HTTPException(status_code=404, detail="Dataset not found in this workspace.")

    storage_path = existing[0].get("storage_path")
    if storage_path:
        try:
            db.delete_storage_object("bizpulse-datasets", storage_path, token)
        except Exception:
            # Do not block metadata cleanup if storage object was already removed
            pass

    deleted = db.delete(
        "datasets",
        token,
        filters={"id": f"eq.{dataset_id}", "workspace_id": f"eq.{workspace_id}"},
    )
    if not deleted:
        raise HTTPException(status_code=404, detail="Dataset not found.")


@router.get("/{workspace_id}/analysis-runs", response_model=list[AnalysisRunOut])
def list_workspace_analysis_runs(
    workspace_id: str,
    dataset_id: str | None = None,
    status_filter: str | None = None,
    current_user: AuthenticatedUser = Depends(get_current_user),
    token: str = Depends(get_bearer_token),
    db: SupabaseRestClient = Depends(get_supabase_rest_client),
) -> list[AnalysisRunOut]:
    require_workspace_member(workspace_id, current_user, token, db=db)
    params: dict[str, str] = {
        "select": "*",
        "workspace_id": f"eq.{workspace_id}",
        "order": "created_at.desc",
    }
    if dataset_id:
        params["dataset_id"] = f"eq.{dataset_id}"
    if status_filter:
        params["status"] = f"eq.{status_filter}"
    rows = db.select("analysis_runs", token, params=params)
    return [AnalysisRunOut(**row) for row in rows]


@router.get("/{workspace_id}/analysis-runs/{run_id}", response_model=AnalysisRunOut)
def get_workspace_analysis_run(
    workspace_id: str,
    run_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    token: str = Depends(get_bearer_token),
    db: SupabaseRestClient = Depends(get_supabase_rest_client),
) -> AnalysisRunOut:
    require_workspace_member(workspace_id, current_user, token, db=db)
    rows = db.select(
        "analysis_runs",
        token,
        params={
            "select": "*",
            "id": f"eq.{run_id}",
            "workspace_id": f"eq.{workspace_id}",
            "limit": "1",
        },
    )
    if not rows:
        raise HTTPException(status_code=404, detail="Analysis run not found in this workspace.")
    return AnalysisRunOut(**rows[0])


@router.delete("/{workspace_id}/analysis-runs/{run_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_workspace_analysis_run(
    workspace_id: str,
    run_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    token: str = Depends(get_bearer_token),
    db: SupabaseRestClient = Depends(get_supabase_rest_client),
) -> None:
    require_workspace_member(
        workspace_id,
        current_user,
        token,
        db=db,
        allowed_roles={"owner", "admin"},
    )
    deleted = db.delete(
        "analysis_runs",
        token,
        filters={"id": f"eq.{run_id}", "workspace_id": f"eq.{workspace_id}"},
    )
    if not deleted:
        raise HTTPException(status_code=404, detail="Analysis run not found.")


@router.post("/{workspace_id}/datasets/{dataset_id}/bi", response_model=BiDashboardData)
def query_workspace_dataset_bi(
    workspace_id: str,
    dataset_id: str,
    payload: BiQueryRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    token: str = Depends(get_bearer_token),
    db: SupabaseRestClient = Depends(get_supabase_rest_client),
) -> BiDashboardData:
    """Dynamically filter a workspace dataset and recompute BI KPIs, series, and breakdowns."""
    require_workspace_member(workspace_id, current_user, token, db=db)
    rows = db.select(
        "datasets",
        token,
        params={
            "select": "id,name,storage_path",
            "id": f"eq.{dataset_id}",
            "workspace_id": f"eq.{workspace_id}",
            "limit": "1",
        },
    )
    if not rows:
        raise HTTPException(status_code=404, detail="Dataset not found in this workspace.")

    ds = rows[0]
    storage_path = ds.get("storage_path")
    if storage_path:
        raw_bytes = db.download_storage_object("bizpulse-datasets", storage_path, token)
        df = load_dataframe_from_bytes(raw_bytes, ds["name"])
    elif ds.get("name") == "business_sample.csv":
        df, _ = load_sample_dataframe()
    else:
        raise HTTPException(
            status_code=400,
            detail="Dataset source file is not stored in Supabase Storage; re-upload to enable dynamic filtering.",
        )

    profile = profile_dataframe(df)
    cleaned = clean_dataframe(df, profile)
    return compute_bi_dashboard(
        cleaned,
        profile,
        date_from=payload.date_from or None,
        date_to=payload.date_to or None,
        dimension_filters=payload.dimension_filters or None,
    )
