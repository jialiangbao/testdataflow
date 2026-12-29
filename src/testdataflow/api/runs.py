from __future__ import annotations

import json

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..i18n import LocalizedHTTPException as HTTPException
from ..junit import ParsedResult, parse_junit
from ..models import Case, Project, TestResult, TestRun, utcnow
from ..schemas import (
    ImportDiagnostics,
    ImportResponse,
    ResultIn,
    ResultListOut,
    ResultOut,
    RunCreate,
    RunListOut,
    RunOut,
    RunSummaryOut,
    RunUpdate,
)
from ..services.ingest import analyze_import_batch, summarize_run, upsert_results
from .deps import AuthContext, get_db, require_scope

router = APIRouter(tags=["runs"])


def _get_project(db: Session, project_id: int) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def _get_run(db: Session, run_id: int) -> TestRun:
    run = db.get(TestRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Test run not found")
    return run


def _run_out(db: Session, run: TestRun) -> RunOut:
    count = db.scalar(
        select(func.count(TestResult.id)).where(TestResult.run_id == run.id)
    )
    out = RunOut.model_validate(run)
    out.result_count = count or 0
    return out


def _parse_metadata(raw: str | None) -> dict:
    if not raw or not raw.strip():
        return {}
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=400, detail=f"metadata is not valid JSON: {exc}",
            message="元数据不是有效的 JSON：{reason}", parameters={"reason": str(exc)},
        ) from exc
    if not isinstance(value, dict):
        raise HTTPException(status_code=400, detail="metadata must be a JSON object")
    return value


def _validated_case_ids(
    db: Session, project_id: int, selected_case_ids: list[int] | None
) -> list[int]:
    if selected_case_ids is None:
        rows = db.scalars(
            select(Case.id).where(Case.project_id == project_id).order_by(Case.id)
        ).all()
        return list(rows)
    ids = list(dict.fromkeys(selected_case_ids))
    if not ids:
        return []
    rows = db.scalars(
        select(Case.id).where(Case.project_id == project_id, Case.id.in_(ids))
    ).all()
    valid = set(rows)
    invalid = [case_id for case_id in ids if case_id not in valid]
    if invalid:
        raise HTTPException(
            status_code=400,
            detail=f"Selected cases do not belong to project: {invalid[:10]}",
            message="所选用例不属于当前项目：{ids}", parameters={"ids": invalid[:10]},
        )
    return ids


def _import_response(
    db: Session,
    run: TestRun,
    imported: int,
    updated: int,
    diagnostics: ImportDiagnostics,
) -> ImportResponse:
    summary = summarize_run(db, run.id)
    return ImportResponse(
        run_id=run.id,
        run_name=run.name,
        total=imported + updated,
        imported=imported,
        updated=updated,
        summary=summary,
        diagnostics=diagnostics,
    )


@router.get("/projects/{project_id}/runs", response_model=RunListOut)
def list_runs(
    project_id: int,
    q: str | None = Query(default=None, max_length=256),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _context: AuthContext = Depends(require_scope("read")),
) -> RunListOut:
    _get_project(db, project_id)
    conditions = [TestRun.project_id == project_id]
    if q:
        conditions.append(TestRun.name.ilike(f"%{q.strip()}%"))
    total = db.scalar(select(func.count(TestRun.id)).where(*conditions)) or 0
    rows = db.scalars(
        select(TestRun)
        .where(*conditions)
        .order_by(TestRun.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return RunListOut(total=total, items=[_run_out(db, run) for run in rows])


@router.post("/projects/{project_id}/runs", response_model=RunOut, status_code=201)
def create_run(
    project_id: int,
    payload: RunCreate,
    db: Session = Depends(get_db),
    context: AuthContext = Depends(require_scope("write")),
) -> RunOut:
    _get_project(db, project_id)
    metadata = dict(payload.metadata)
    product_version = payload.product_version
    if product_version is None:
        legacy_version = metadata.get("product_version")
        if isinstance(legacy_version, str):
            product_version = legacy_version.strip() or None
    metadata["selected_case_ids"] = _validated_case_ids(
        db, project_id, payload.selected_case_ids
    )
    run = TestRun(
        project_id=project_id,
        name=payload.name.strip(),
        run_type=payload.run_type,
        product_version=product_version,
        status="OPEN",
        note=payload.note,
        allure_url=payload.allure_url,
        run_metadata=metadata,
        created_by_id=context.user.id,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return _run_out(db, run)


@router.get("/runs/{run_id}", response_model=RunOut)
def get_run(
    run_id: int,
    db: Session = Depends(get_db),
    _context: AuthContext = Depends(require_scope("read")),
) -> RunOut:
    return _run_out(db, _get_run(db, run_id))


@router.patch("/runs/{run_id}", response_model=RunOut)
def update_run(
    run_id: int,
    payload: RunUpdate,
    db: Session = Depends(get_db),
    _context: AuthContext = Depends(require_scope("write")),
) -> RunOut:
    run = _get_run(db, run_id)
    data = payload.model_dump(exclude_unset=True)
    selected_case_ids = data.pop("selected_case_ids", None)
    if "name" in data and data["name"] is not None:
        run.name = data["name"].strip()
    if "product_version" in data:
        run.product_version = data["product_version"]
    if "note" in data:
        run.note = data["note"]
    if "allure_url" in data:
        run.allure_url = data["allure_url"]
    if "metadata" in data and data["metadata"] is not None:
        run.run_metadata = data["metadata"]
        if "product_version" not in data and "product_version" in data["metadata"]:
            legacy_version = data["metadata"]["product_version"]
            if legacy_version is None or isinstance(legacy_version, str):
                run.product_version = (legacy_version or "").strip() or None
    if selected_case_ids is not None:
        metadata = dict(run.run_metadata or {})
        metadata["selected_case_ids"] = _validated_case_ids(
            db, run.project_id, selected_case_ids
        )
        run.run_metadata = metadata
    db.commit()
    db.refresh(run)
    return _run_out(db, run)


@router.delete("/runs/{run_id}")
def delete_run(
    run_id: int,
    db: Session = Depends(get_db),
    _context: AuthContext = Depends(require_scope("write")),
) -> dict:
    run = _get_run(db, run_id)
    db.delete(run)
    db.commit()
    return {"ok": True}


@router.post("/runs/{run_id}/complete", response_model=RunOut)
def complete_run(
    run_id: int,
    db: Session = Depends(get_db),
    _context: AuthContext = Depends(require_scope("write")),
) -> RunOut:
    run = _get_run(db, run_id)
    run.status = "COMPLETED"
    run.completed_at = utcnow()
    db.commit()
    db.refresh(run)
    return _run_out(db, run)


@router.post("/projects/{project_id}/runs/import", response_model=ImportResponse)
async def import_junit(
    project_id: int,
    files: list[UploadFile] = File(..., description="One or more JUnit XML files"),
    name: str | None = Form(default=None),
    run_id: int | None = Form(default=None),
    run_type: str = Form(default="JUNIT"),
    product_version: str | None = Form(default=None, max_length=128),
    metadata: str | None = Form(default=None),
    db: Session = Depends(get_db),
    context: AuthContext = Depends(require_scope("write")),
) -> ImportResponse:
    """Import JUnit XML straight into a run. No case registration or ID mapping."""
    _get_project(db, project_id)
    metadata_dict = _parse_metadata(metadata) if metadata else {}
    resolved_version = (product_version or "").strip() or None
    if resolved_version is None:
        legacy_version = metadata_dict.get("product_version")
        if isinstance(legacy_version, str):
            resolved_version = legacy_version.strip() or None
    parsed: list[ParsedResult] = []
    sources: list[str] = []
    for upload in files:
        data = await upload.read()
        if not data.strip():
            continue
        try:
            file_results = parse_junit(data)
            parsed.extend(file_results)
            sources.extend([upload.filename or "uploaded file"] * len(file_results))
        except ValueError as exc:
            raise HTTPException(
                status_code=400, detail=f"{upload.filename or 'file'}: {exc}",
                message="无法导入文件 {filename}，请检查 JUnit XML 格式",
                parameters={"filename": upload.filename or "file"},
            ) from exc
    if not parsed:
        raise HTTPException(status_code=400, detail="No test results found in uploaded files")

    analysis = analyze_import_batch(parsed, sources)
    if analysis.collisions:
        raise HTTPException(
            status_code=409,
            detail="Import contains conflicting test identities",
            message="测试结果导入包含冲突的测试标识",
            extra={
                "code": "result_identity_collision",
                "collisions": analysis.collisions,
                "diagnostics": analysis.diagnostics.model_dump(),
            },
        )
    parsed = analysis.results

    if run_id is not None:
        run = _get_run(db, run_id)
        if run.project_id != project_id:
            raise HTTPException(status_code=400, detail="Run does not belong to this project")
    else:
        run_name = (name or "").strip()
        if not run_name:
            raise HTTPException(
                status_code=400, detail="Provide either run_id or name for a new run"
            )
        run = db.scalar(
            select(TestRun).where(
                TestRun.project_id == project_id, TestRun.name == run_name
            )
        )
        if run is None:
            run = TestRun(
                project_id=project_id,
                name=run_name,
                run_type=run_type,
                product_version=resolved_version,
                status="OPEN",
                run_metadata=metadata_dict,
                created_by_id=context.user.id,
            )
            db.add(run)
            db.flush()
        elif metadata_dict and run.run_metadata in (None, {}):
            run.run_metadata = metadata_dict

    if resolved_version is not None:
        run.product_version = resolved_version
    imported, updated = upsert_results(db, run, parsed)
    return _import_response(db, run, imported, updated, analysis.diagnostics)


@router.post("/runs/{run_id}/results", response_model=ImportResponse)
def push_results(
    run_id: int,
    payload: list[ResultIn],
    db: Session = Depends(get_db),
    _context: AuthContext = Depends(require_scope("write")),
) -> ImportResponse:
    run = _get_run(db, run_id)
    if not payload:
        raise HTTPException(status_code=400, detail="No results provided")
    parsed = [
        ParsedResult(
            suite_name=item.suite_name or "API",
            class_name=item.class_name or "API",
            name=item.name,
            node_id=item.node_id,
            status=item.status,
            duration_ms=item.duration_ms,
            message=item.message,
            content=item.content,
            system_out=item.system_out,
            system_err=item.system_err,
            iteration=item.iteration,
            properties=dict(item.properties),
        )
        for item in payload
    ]
    analysis = analyze_import_batch(parsed)
    if analysis.collisions:
        raise HTTPException(
            status_code=409,
            detail="Import contains conflicting test identities",
            message="测试结果导入包含冲突的测试标识",
            extra={
                "code": "result_identity_collision",
                "collisions": analysis.collisions,
                "diagnostics": analysis.diagnostics.model_dump(),
            },
        )
    imported, updated = upsert_results(db, run, analysis.results)
    return _import_response(db, run, imported, updated, analysis.diagnostics)


@router.get("/runs/{run_id}/results", response_model=ResultListOut)
def list_results(
    run_id: int,
    status: str | None = Query(default=None, max_length=32),
    q: str | None = Query(default=None, max_length=256),
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _context: AuthContext = Depends(require_scope("read")),
) -> ResultListOut:
    _get_run(db, run_id)
    conditions = [TestResult.run_id == run_id]
    if status:
        conditions.append(TestResult.status == status)
    if q:
        pattern = f"%{q.strip()}%"
        conditions.append(
            or_(
                TestResult.name.ilike(pattern),
                TestResult.class_name.ilike(pattern),
                TestResult.node_id.ilike(pattern),
            )
        )
    total = db.scalar(select(func.count(TestResult.id)).where(*conditions)) or 0
    rows = db.scalars(
        select(TestResult)
        .where(*conditions)
        .order_by(TestResult.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return ResultListOut(
        total=total, items=[ResultOut.model_validate(row) for row in rows]
    )


@router.get("/runs/{run_id}/summary", response_model=RunSummaryOut)
def run_summary(
    run_id: int,
    db: Session = Depends(get_db),
    _context: AuthContext = Depends(require_scope("read")),
) -> RunSummaryOut:
    _get_run(db, run_id)
    return summarize_run(db, run_id)
