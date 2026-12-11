"""FastAPI application for BizPulse Business Insight Generator."""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials

from app.analytics.engine import run_analytics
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


def _persist_workspace_analysis(
    response: AnalysisResponse,
    workspace_id: str,
    credentials: HTTPAuthorizationCredentials | None,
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
        },
    )
    dataset_id = dataset_row.get("id")
    if not dataset_id:
        raise HTTPException(status_code=500, detail="Failed to record dataset in workspace.")

    run_row = db.insert(
        "analysis_runs",
        token,
        {
            "dataset_id": dataset_id,
            "workspace_id": workspace_id,
            "status": "completed",
            "findings": {
                "dataset_name": response.dataset_name,
                "llm_mode": response.llm_mode,
                "profile": response.profile.model_dump(),
                "findings": [f.model_dump() for f in response.findings],
                "insights": [i.model_dump() for i in response.insights],
            },
        },
    )
    response.workspace_id = workspace_id
    response.dataset_id = dataset_id
    response.analysis_run_id = run_row.get("id")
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
    insights, llm_mode = generate_insights(profile, findings, business_context=business_context)

    return AnalysisResponse(
        dataset_name=dataset_name,
        llm_mode=llm_mode,
        profile=profile,
        findings=findings,
        insights=insights,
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
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
) -> AnalysisResponse:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename.")
    content = await file.read()
    try:
        df = load_dataframe_from_bytes(content, file.filename)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to parse file: {exc}") from exc

    response = _run_pipeline(df, dataset_name=file.filename, business_context=business_context)
    if workspace_id.strip():
        return _persist_workspace_analysis(response, workspace_id.strip(), credentials)
    return response
