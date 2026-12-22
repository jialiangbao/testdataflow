from __future__ import annotations

import re

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..i18n import LocalizedHTTPException as HTTPException
from ..models import Case, Project, TestRun
from ..schemas import ProjectCreate, ProjectOut, ProjectUpdate
from .deps import AuthContext, get_db, require_scope

router = APIRouter(prefix="/projects", tags=["projects"])

_KEY_RE = re.compile(r"^[A-Za-z0-9_-]+$")


def _project_out(db: Session, project: Project) -> ProjectOut:
    case_count = db.scalar(
        select(func.count(Case.id)).where(Case.project_id == project.id)
    )
    automated_case_count = db.scalar(
        select(func.count(Case.id)).where(
            Case.project_id == project.id, Case.automated.is_(True)
        )
    )
    manual_case_count = db.scalar(
        select(func.count(Case.id)).where(
            Case.project_id == project.id, Case.automated.is_(False)
        )
    )
    run_count = db.scalar(
        select(func.count(TestRun.id)).where(TestRun.project_id == project.id)
    )
    latest_run_at = db.scalar(
        select(func.max(TestRun.created_at)).where(TestRun.project_id == project.id)
    )
    updated_at = db.scalar(
        select(func.max(Case.updated_at)).where(Case.project_id == project.id)
    )
    return ProjectOut(
        id=project.id,
        key=project.key,
        name=project.name,
        description=project.description,
        created_at=project.created_at,
        case_count=case_count or 0,
        automated_case_count=automated_case_count or 0,
        manual_case_count=manual_case_count or 0,
        run_count=run_count or 0,
        latest_run_at=latest_run_at,
        updated_at=updated_at,
    )


def _unique_key(db: Session, base: str) -> str:
    candidate = base
    suffix = 2
    while db.scalar(select(Project.id).where(Project.key == candidate)) is not None:
        candidate = f"{base}{suffix}"
        suffix += 1
    return candidate


@router.get("", response_model=list[ProjectOut])
def list_projects(
    db: Session = Depends(get_db),
    _context: AuthContext = Depends(require_scope("read")),
) -> list[ProjectOut]:
    projects = db.scalars(select(Project).order_by(Project.id)).all()
    return [_project_out(db, project) for project in projects]


@router.post("", response_model=ProjectOut, status_code=201)
def create_project(
    payload: ProjectCreate,
    db: Session = Depends(get_db),
    context: AuthContext = Depends(require_scope("write")),
) -> ProjectOut:
    if payload.key and payload.key.strip():
        key = payload.key.strip()
        if not _KEY_RE.fullmatch(key):
            raise HTTPException(
                status_code=400, detail="Project key may only contain letters, digits, - and _"
            )
        key = key.upper()
        if db.scalar(select(Project.id).where(Project.key == key)) is not None:
            raise HTTPException(
                status_code=409, detail=f"Project key '{key}' already exists",
                message="项目标识 {key} 已存在", parameters={"key": key},
            )
    else:
        base = re.sub(r"[^A-Za-z0-9]+", "", payload.name).upper()[:16] or "P"
        key = _unique_key(db, base)
    project = Project(
        key=key,
        name=payload.name.strip(),
        description=payload.description,
        created_by_id=context.user.id,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return _project_out(db, project)


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(
    project_id: int,
    db: Session = Depends(get_db),
    _context: AuthContext = Depends(require_scope("read")),
) -> ProjectOut:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return _project_out(db, project)


@router.patch("/{project_id}", response_model=ProjectOut)
def update_project(
    project_id: int,
    payload: ProjectUpdate,
    db: Session = Depends(get_db),
    _context: AuthContext = Depends(require_scope("write")),
) -> ProjectOut:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    data = payload.model_dump(exclude_unset=True)
    if "name" in data and data["name"] is not None:
        project.name = data["name"].strip()
    if "description" in data:
        project.description = data["description"]
    db.commit()
    db.refresh(project)
    return _project_out(db, project)


@router.delete("/{project_id}")
def delete_project(
    project_id: int,
    db: Session = Depends(get_db),
    context: AuthContext = Depends(require_scope("write")),
) -> dict:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    if (
        project.created_by_id != context.user.id
        and context.user.role != "admin"
    ):
        raise HTTPException(status_code=403, detail="Only the creator or an admin can delete a project")
    db.delete(project)
    db.commit()
    return {"ok": True}
