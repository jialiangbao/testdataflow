from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Case, Folder
from ..schemas import CaseOut, CaseUpdate, StepIn


def derive_identifier(identifier: str | None, class_name: str | None, name: str) -> str:
    if identifier and identifier.strip():
        return identifier.strip()
    if class_name and class_name.strip():
        return f"{class_name.strip()}::{name.strip()}"
    return name.strip()


def ensure_folder(db: Session, project_id: int, path: str | None) -> Folder | None:
    if not path or not path.strip():
        return None
    segments = [segment.strip() for segment in path.strip("/").split("/") if segment.strip()]
    if not segments:
        return None
    parent_id: int | None = None
    current_path = ""
    folder: Folder | None = None
    for segment in segments:
        current_path = f"{current_path}/{segment}" if current_path else segment
        folder = db.scalar(
            select(Folder).where(
                Folder.project_id == project_id, Folder.path == current_path
            )
        )
        if folder is None:
            folder = Folder(
                project_id=project_id,
                parent_id=parent_id,
                name=segment,
                path=current_path,
            )
            db.add(folder)
            db.flush()
        parent_id = folder.id
    return folder


def serialize_case(case: Case, folder_path: str | None = None) -> CaseOut:
    return CaseOut(
        id=case.id,
        project_id=case.project_id,
        folder_id=case.folder_id,
        folder_path=folder_path,
        identifier=case.identifier,
        name=case.name,
        class_name=case.class_name,
        module=case.module,
        description=case.description,
        preconditions=case.preconditions,
        steps=[StepIn(**(step or {})) for step in (case.steps or [])],
        tags=list(case.tags or []),
        automated=case.automated,
        priority=case.priority,
        source=case.source,
        created_at=case.created_at,
        updated_at=case.updated_at,
    )


def apply_case_update(
    db: Session,
    case: Case,
    payload: CaseUpdate,
    *,
    project_id: int | None = None,
) -> None:
    data = payload.model_dump(exclude_unset=True)
    for field in ("identifier", "name", "automated", "steps", "tags"):
        if field in data and data[field] is None:
            data.pop(field)
    if "steps" in data and data["steps"] is not None:
        data["steps"] = [
            step.model_dump() if isinstance(step, StepIn) else step
            for step in payload.steps
        ]
    if "folder" in data:
        folder_path = data.pop("folder")
        folder = ensure_folder(db, project_id or case.project_id, folder_path)
        case.folder_id = folder.id if folder else None
    elif "folder_id" in data:
        case.folder_id = data.pop("folder_id")
    data.pop("folder_id", None)
    for field, value in data.items():
        setattr(case, field, value)
