"""FastAPI application for BizPulse Business Insight Generator."""

from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials

from app.analytics.engine import run_analytics
from app.analytics.metrics import compute_bi_dashboard
from app.auth import AuthenticatedUser, get_current_user, verify_supabase_token
from app.auth.supabase import security
from app.auth.workspace import require_workspace_member
from app.db.supabase_rest import get_supabase_rest_client
from app.ingestion.loader import load_dataframe_from_bytes, load_sample_dataframe
from app.insights.generator import generate_insights
from app.models import AnalysisResponse
from app.processing.cleaner import clean_dataframe
from app.processing.profiler import profile_dataframe
from app.routes.workspaces import router as workspaces_router

load_dotenv()

app = FastAPI(
    title="BizPulse API",
    description="Deterministic business analytics + validated LLM narrative insights",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(workspaces_router)


ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls"}
MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # 50 MB


def _safe_filename(name: str) -> str:
    base = Path(name).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return cleaned or "dataset.csv"


def _persist_workspace_analysis(
    response: AnalysisResponse,
    workspace_id: str,
    credentials: HTTPAuthorizationCredentials | None,
    raw_bytes: bytes | None = None,
    content_type: str = "text/csv",
    parent_dataset_id: str = "",
) -> AnalysisResponse:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=401,
            detail="Authentication required when analyzing within a workspace.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = credentials.credentials
    current_user = verify_supabase_token(token)
    db = get_supabase_rest_client()
    require_workspace_member(
        workspace_id,
        current_user,
        token,
        db=db,
        allowed_roles={"owner", "admin", "analyst"},
    )

    ext = Path(response.dataset_name).suffix.lstrip(".").lower() or "csv"
    logical_dataset_id = str(uuid4())
    version_number = 1
    resolved_parent_id: str | None = None

    if parent_dataset_id.strip():
        parent_rows = db.select(
            "datasets",
            token,
            params={
                "select": "id,workspace_id,logical_dataset_id,version_number",
                "id": f"eq.{parent_dataset_id.strip()}",
                "workspace_id": f"eq.{workspace_id}",
                "limit": "1",
            },
        )
        if not parent_rows:
            raise HTTPException(
                status_code=404,
                detail="Target parent dataset not found in this workspace.",
            )
        parent = parent_rows[0]
        resolved_parent_id = parent["id"]
        logical_dataset_id = parent.get("logical_dataset_id") or parent["id"]

        siblings = db.select(
            "datasets",
            token,
            params={
                "select": "version_number",
                "workspace_id": f"eq.{workspace_id}",
                "logical_dataset_id": f"eq.{logical_dataset_id}",
            },
        )
        max_ver = max((int(s.get("version_number", 1)) for s in siblings), default=1)
        version_number = max_ver + 1

    storage_path: str | None = None
    file_size = len(raw_bytes) if raw_bytes is not None else 0
    if raw_bytes is not None and len(raw_bytes) > 0:
        safe_name = _safe_filename(response.dataset_name)
        storage_path = f"{workspace_id}/{logical_dataset_id}/v{version_number}_{uuid4().hex[:8]}_{safe_name}"
        db.upload_storage_object(
            bucket="bizpulse-datasets",
            object_path=storage_path,
            content=raw_bytes,
            content_type=content_type,
            user_token=token,
        )

    dataset_row = db.insert(
        "datasets",
        token,
        {
            "workspace_id": workspace_id,
            "name": response.dataset_name,
            "file_type": ext,
            "record_count": response.profile.row_count,
            "column_count": response.profile.column_count,
            "uploaded_by": current_user.id,
            "version_number": version_number,
            "parent_dataset_id": resolved_parent_id,
            "logical_dataset_id": logical_dataset_id,
            "storage_path": storage_path,
            "file_size": file_size,
            "status": "analyzed",
        },
    )
    dataset_id = dataset_row.get("id")
    if not dataset_id:
        raise HTTPException(status_code=500, detail="Failed to record dataset in workspace.")

    summary_text = (
        response.insights[0].headline
        if response.insights
        else (response.findings[0].summary_fact if response.findings else "No significant findings detected.")
    )
    metrics_snapshot = {
        "row_count": response.profile.row_count,
        "column_count": response.profile.column_count,
        "metrics": response.profile.metrics,
        "dimensions": response.profile.dimensions,
        "findings_count": len(response.findings),
        "insights_count": len(response.insights),
    }
    completed_at = datetime.now(timezone.utc).isoformat()

    run_row = db.insert(
        "analysis_runs",
        token,
        {
            "dataset_id": dataset_id,
            "workspace_id": workspace_id,
            "status": "completed",
            "completed_at": completed_at,
            "analysis_summary": summary_text,
            "metrics_snapshot": metrics_snapshot,
            "findings": {
                "dataset_name": response.dataset_name,
                "llm_mode": response.llm_mode,
                "profile": response.profile.model_dump(),
                "findings": [f.model_dump() for f in response.findings],
                "insights": [i.model_dump() for i in response.insights],
                "bi": response.bi.model_dump() if response.bi else None,
            },
        },
    )
    response.workspace_id = workspace_id
    response.dataset_id = dataset_id
    response.analysis_run_id = run_row.get("id")
    response.version_number = version_number
    response.logical_dataset_id = logical_dataset_id
    response.storage_path = storage_path
    return response


def _run_pipeline(df, dataset_name: str, business_context: str = "") -> AnalysisResponse:
    if df.empty:
        raise HTTPException(status_code=400, detail="Uploaded dataset has 0 rows.")

    profile = profile_dataframe(df)
    if not profile.metrics:
        raise HTTPException(
            status_code=400,
            detail="No numeric metric columns detected in this dataset.",
        )

    cleaned = clean_dataframe(df, profile)
    findings = run_analytics(cleaned, profile)
    bi = compute_bi_dashboard(cleaned, profile)
    insights, llm_mode = generate_insights(profile, findings, business_context=business_context)

    return AnalysisResponse(
        dataset_name=dataset_name,
        llm_mode=llm_mode,
        profile=profile,
        findings=findings,
        insights=insights,
        bi=bi,
    )


@app.get("/api/health")
def health_check() -> dict[str, str | bool]:
    has_key = bool(os.getenv("OPENAI_API_KEY", "").strip())
    return {
        "status": "ok",
        "openai_configured": has_key,
        "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini") if has_key else "deterministic_fallback",
    }


@app.get("/api/auth/me", response_model=AuthenticatedUser)
def auth_me(current_user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
    """Return the authenticated user's verified ID and email from the Supabase JWT."""
    return current_user


@app.post("/api/analyze/sample", response_model=AnalysisResponse)
def analyze_sample(
    business_context: str = Form(default=""),
    workspace_id: str = Form(default=""),
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
) -> AnalysisResponse:
    df, name = load_sample_dataframe()
    response = _run_pipeline(df, dataset_name=name, business_context=business_context)
    if workspace_id.strip():
        return _persist_workspace_analysis(response, workspace_id.strip(), credentials)
    return response


@app.post("/api/analyze/upload", response_model=AnalysisResponse)
async def analyze_upload(
    file: UploadFile = File(...),
    business_context: str = Form(default=""),
    workspace_id: str = Form(default=""),
    parent_dataset_id: str = Form(default=""),
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
) -> AnalysisResponse:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename.")

    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file extension '{ext}'. Allowed formats: .csv, .xlsx, .xls.",
        )

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty (0 bytes).")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="File exceeds maximum allowed size of 50 MB.")

    try:
        df = load_dataframe_from_bytes(content, file.filename)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to parse file: {exc}") from exc

    response = _run_pipeline(df, dataset_name=file.filename, business_context=business_context)
    if workspace_id.strip():
        return _persist_workspace_analysis(
            response,
            workspace_id.strip(),
            credentials,
            raw_bytes=content,
            content_type=file.content_type or "application/octet-stream",
            parent_dataset_id=parent_dataset_id,
        )
    return response
