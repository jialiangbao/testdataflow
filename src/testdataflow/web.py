from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .api import projects as projects_api
from .api.deps import get_db, resolve_auth
from .api.runs import _run_out
from .models import ApiToken, Case, Folder, Project, TestResult, TestRun
from .services.cases import serialize_case
from .services.ingest import summarize_run

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

router = APIRouter(include_in_schema=False)


def _current_user(request: Request, db: Session):
    context = resolve_auth(request, db)
    return context.user if context else None


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request, db: Session = Depends(get_db)):
    if _current_user(request, db) is not None:
        return RedirectResponse("/", status_code=303)
    return templates.TemplateResponse(request, "login.html", {"user": None})


@router.get("/", response_class=HTMLResponse)
def index_page(request: Request, db: Session = Depends(get_db)):
    user = _current_user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    projects = db.scalars(select(Project).order_by(Project.id)).all()
    return templates.TemplateResponse(
        request,
        "index.html",
        {"user": user, "projects": [projects_api._project_out(db, p) for p in projects]},
    )


@router.get("/projects/{project_id}", response_class=HTMLResponse)
def project_page(project_id: int, request: Request, db: Session = Depends(get_db)):
    user = _current_user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    folders = {
        folder.id: folder.path
        for folder in db.scalars(select(Folder).where(Folder.project_id == project_id))
    }
    case_rows = db.scalars(
        select(Case).where(Case.project_id == project_id).order_by(Case.id).limit(300)
    ).all()
    run_rows = db.scalars(
        select(TestRun).where(TestRun.project_id == project_id).order_by(TestRun.id.desc()).limit(100)
    ).all()
    return templates.TemplateResponse(
        request,
        "project.html",
        {
            "user": user,
            "project": project,
            "folders": sorted(folders.values()),
            "cases": [serialize_case(c, folders.get(c.folder_id)) for c in case_rows],
            "case_total": db.query(Case).filter(Case.project_id == project_id).count(),
            "runs": [_run_out(db, run) for run in run_rows],
        },
    )


@router.get("/runs/{run_id}", response_class=HTMLResponse)
def run_page(
    run_id: int,
    request: Request,
    status: str | None = Query(default=None),
    q: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    user = _current_user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    run = db.get(TestRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Test run not found")
    project = db.get(Project, run.project_id)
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
    results = db.scalars(
        select(TestResult).where(*conditions).order_by(TestResult.id).limit(500)
    ).all()
    return templates.TemplateResponse(
        request,
        "run.html",
        {
            "user": user,
            "run": run,
            "project": project,
            "summary": summarize_run(db, run_id),
            "results": results,
            "filter_status": status or "",
            "filter_q": q or "",
        },
    )


@router.get("/tokens", response_class=HTMLResponse)
def tokens_page(request: Request, db: Session = Depends(get_db)):
    user = _current_user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    query = select(ApiToken).where(ApiToken.revoked_at.is_(None))
    if user.role != "admin":
        query = query.where(ApiToken.user_id == user.id)
    tokens = db.scalars(query.order_by(ApiToken.id.desc())).all()
    return templates.TemplateResponse(
        request, "tokens.html", {"user": user, "tokens": tokens}
    )
