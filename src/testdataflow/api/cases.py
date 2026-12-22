from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models import Case, Folder, Project
from ..schemas import (
    CaseBulkIn,
    CaseBulkOut,
    CaseCreate,
    CaseListOut,
    CaseOut,
    CaseUpdate,
    FolderCreate,
    FolderOut,
)
from ..services.cases import (
    apply_case_update,
    derive_identifier,
    ensure_folder,
    serialize_case,
)
from .deps import AuthContext, get_db, require_scope

router = APIRouter(tags=["cases"])


def _get_project(db: Session, project_id: int) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def _get_case(db: Session, case_id: int) -> Case:
    case = db.get(Case, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found")
    return case


def _folder_path(db: Session, folder_id: int | None) -> str | None:
    if folder_id is None:
        return None
    folder = db.get(Folder, folder_id)
    return folder.path if folder else None


def _resolve_folder_id(
    db: Session, project_id: int, folder: str | None, folder_id: int | None
) -> tuple[bool, int | None]:
    """Return (explicitly_set, folder_id)."""
    if folder is not None:
        folder_row = ensure_folder(db, project_id, folder)
        return True, folder_row.id if folder_row else None
    if folder_id is not None:
        folder_row = db.get(Folder, folder_id)
        if folder_row is None or folder_row.project_id != project_id:
            raise HTTPException(status_code=400, detail="Folder does not belong to project")
        return True, folder_id
    return False, None


@router.get("/projects/{project_id}/cases", response_model=CaseListOut)
def list_cases(
    project_id: int,
    q: str | None = Query(default=None, max_length=256),
    tag: str | None = Query(default=None, max_length=128),
    automated: bool | None = Query(default=None),
    folder: str | None = Query(default=None, max_length=1024),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _context: AuthContext = Depends(require_scope("read")),
) -> CaseListOut:
    _get_project(db, project_id)
    conditions = [Case.project_id == project_id]
    if q:
        pattern = f"%{q.strip()}%"
        conditions.append(
            or_(
                Case.name.ilike(pattern),
                Case.identifier.ilike(pattern),
                Case.class_name.ilike(pattern),
            )
        )
    if tag:
        conditions.append(cast(Case.tags, String).like(f'%"{tag.strip()}"%'))
    if automated is not None:
        conditions.append(Case.automated.is_(automated))
    if folder:
        folder_row = db.scalar(
            select(Folder).where(
                Folder.project_id == project_id, Folder.path == folder.strip("/")
            )
        )
        if folder_row is None:
            return CaseListOut(total=0, items=[])
        conditions.append(Case.folder_id == folder_row.id)

    total = db.scalar(select(func.count(Case.id)).where(*conditions)) or 0
    rows = db.scalars(
        select(Case)
        .where(*conditions)
        .order_by(Case.id)
        .limit(limit)
        .offset(offset)
    ).all()
    folder_paths = {
        folder_row.id: folder_row.path
        for folder_row in db.scalars(
            select(Folder).where(Folder.project_id == project_id)
        )
    }
    items = [serialize_case(row, folder_paths.get(row.folder_id)) for row in rows]
    return CaseListOut(total=total, items=items)


@router.post("/projects/{project_id}/cases", response_model=CaseOut, status_code=201)
def create_case(
    project_id: int,
    payload: CaseCreate,
    db: Session = Depends(get_db),
    context: AuthContext = Depends(require_scope("write")),
) -> CaseOut:
    _get_project(db, project_id)
    identifier = derive_identifier(payload.identifier, payload.class_name, payload.name)
    if db.scalar(
        select(Case.id).where(
            Case.project_id == project_id, Case.identifier == identifier
        )
    ) is not None:
        raise HTTPException(status_code=409, detail="A case with this identifier already exists")
    explicit, folder_id = _resolve_folder_id(db, project_id, payload.folder, payload.folder_id)
    case = Case(
        project_id=project_id,
        folder_id=folder_id if explicit else None,
        identifier=identifier,
        name=payload.name.strip(),
        class_name=payload.class_name,
        module=payload.module,
        description=payload.description,
        preconditions=payload.preconditions,
        steps=[step.model_dump() for step in payload.steps],
        tags=list(payload.tags),
        automated=payload.automated,
        priority=payload.priority,
        source=payload.source,
        created_by_id=context.user.id,
    )
    db.add(case)
    db.commit()
    db.refresh(case)
    return serialize_case(case, _folder_path(db, case.folder_id))


@router.post("/projects/{project_id}/cases/bulk", response_model=CaseBulkOut)
def bulk_upsert_cases(
    project_id: int,
    payload: CaseBulkIn,
    db: Session = Depends(get_db),
    context: AuthContext = Depends(require_scope("write")),
) -> CaseBulkOut:
    """Upsert cases by (project, identifier). Useful for syncing from code."""
    _get_project(db, project_id)
    created = 0
    updated = 0
    ids: list[int] = []
    for item in payload.cases:
        identifier = derive_identifier(item.identifier, item.class_name, item.name)
        case = db.scalar(
            select(Case).where(
                Case.project_id == project_id, Case.identifier == identifier
            )
        )
        explicit, folder_id = _resolve_folder_id(db, project_id, item.folder, item.folder_id)
        fields = dict(
            name=item.name.strip(),
            class_name=item.class_name,
            module=item.module,
            description=item.description,
            preconditions=item.preconditions,
            steps=[step.model_dump() for step in item.steps],
            tags=list(item.tags),
            automated=item.automated,
            priority=item.priority,
            source=item.source,
        )
        if case is None:
            case = Case(
                project_id=project_id,
                folder_id=folder_id if explicit else None,
                identifier=identifier,
                created_by_id=context.user.id,
                **fields,
            )
            db.add(case)
            created += 1
        else:
            for field, value in fields.items():
                setattr(case, field, value)
            if explicit:
                case.folder_id = folder_id
            updated += 1
        db.flush()
        ids.append(case.id)
    db.commit()
    return CaseBulkOut(created=created, updated=updated, total=len(ids), ids=ids)


@router.get("/projects/{project_id}/folders", response_model=list[FolderOut])
def list_folders(
    project_id: int,
    db: Session = Depends(get_db),
    _context: AuthContext = Depends(require_scope("read")),
) -> list[Folder]:
    _get_project(db, project_id)
    return list(
        db.scalars(
            select(Folder)
            .where(Folder.project_id == project_id)
            .order_by(Folder.path)
        )
    )


@router.post("/projects/{project_id}/folders", response_model=FolderOut, status_code=201)
def create_folder(
    project_id: int,
    payload: FolderCreate,
    db: Session = Depends(get_db),
    _context: AuthContext = Depends(require_scope("write")),
) -> Folder:
    _get_project(db, project_id)
    parent = None
    if payload.parent_id is not None:
        parent = db.get(Folder, payload.parent_id)
        if parent is None or parent.project_id != project_id:
            raise HTTPException(status_code=400, detail="父分类不属于当前项目")
    path = f"{parent.path}/{payload.name}" if parent else payload.name
    if len(path) > 1024:
        raise HTTPException(status_code=422, detail="分类路径不能超过 1024 个字符")
    folder = Folder(
        project_id=project_id, parent_id=payload.parent_id, name=payload.name, path=path
    )
    db.add(folder)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="同一层级已存在此分类") from None
    db.refresh(folder)
    return folder


@router.delete("/projects/{project_id}/folders/{folder_id}")
def delete_folder(
    project_id: int,
    folder_id: int,
    db: Session = Depends(get_db),
    _context: AuthContext = Depends(require_scope("write")),
) -> dict:
    _get_project(db, project_id)
    folder = db.get(Folder, folder_id)
    if folder is None or folder.project_id != project_id:
        raise HTTPException(status_code=404, detail="分类不存在")
    db.delete(folder)
    db.commit()
    return {"ok": True}


@router.get("/cases/{case_id}", response_model=CaseOut)
def get_case(
    case_id: int,
    db: Session = Depends(get_db),
    _context: AuthContext = Depends(require_scope("read")),
) -> CaseOut:
    case = _get_case(db, case_id)
    return serialize_case(case, _folder_path(db, case.folder_id))


@router.patch("/cases/{case_id}", response_model=CaseOut)
def update_case(
    case_id: int,
    payload: CaseUpdate,
    db: Session = Depends(get_db),
    _context: AuthContext = Depends(require_scope("write")),
) -> CaseOut:
    case = _get_case(db, case_id)
    if payload.identifier is not None:
        identifier = payload.identifier.strip()
        if not identifier:
            payload.identifier = None
        else:
            payload.identifier = identifier
            if identifier != case.identifier:
                conflict = db.scalar(
                    select(Case.id).where(
                        Case.project_id == case.project_id,
                        Case.identifier == identifier,
                        Case.id != case.id,
                    )
                )
                if conflict is not None:
                    raise HTTPException(
                        status_code=409, detail="A case with this identifier already exists"
                    )
    apply_case_update(db, case, payload)
    db.commit()
    db.refresh(case)
    return serialize_case(case, _folder_path(db, case.folder_id))


@router.delete("/cases/{case_id}")
def delete_case(
    case_id: int,
    db: Session = Depends(get_db),
    _context: AuthContext = Depends(require_scope("write")),
) -> dict:
    case = _get_case(db, case_id)
    db.delete(case)
    db.commit()
    return {"ok": True}
