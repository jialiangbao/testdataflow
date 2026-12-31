from __future__ import annotations

import hashlib
from collections import defaultdict
from math import ceil
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BeforeValidator
from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.orm import Session

from . import __version__
from .api import projects as projects_api
from .api.deps import get_db, resolve_auth
from .api.runs import _run_out
from .i18n import template_context
from .models import ApiToken, Case, Folder, Project, TestResult, TestRun
from .services.cases import serialize_case
from .services.ingest import compute_pass_rate, summarize_run

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR), context_processors=[template_context])
templates.env.globals["app_version"] = __version__
templates.env.globals["asset_version"] = hashlib.sha256(
    b"".join(
        (TEMPLATES_DIR.parent / "static" / name).read_bytes()
        for name in ("app.js", "style.css", "testdataflow-icon.png")
    )
).hexdigest()[:12]

router = APIRouter(include_in_schema=False)


def _current_user(request: Request, db: Session):
    context = resolve_auth(request, db)
    return context.user if context else None


def _project_or_404(db: Session, project_id: int) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def _build_folder_tree(folders: list[Folder], direct_counts: dict[int, int]) -> list[dict]:
    nodes: dict[int, dict] = {
        folder.id: {
            "id": folder.id,
            "name": folder.name,
            "path": folder.path,
            "parent_id": folder.parent_id,
            "children": [],
            "direct_count": direct_counts.get(folder.id, 0),
            "total_count": direct_counts.get(folder.id, 0),
        }
        for folder in folders
    }
    roots: list[dict] = []
    for folder in folders:
        node = nodes[folder.id]
        parent = nodes.get(folder.parent_id)
        if parent is not None:
            parent["children"].append(node)
        else:
            roots.append(node)

    def finalize(node: dict) -> int:
        node["children"].sort(key=lambda item: item["name"].lower())
        node["total_count"] = node["direct_count"] + sum(
            finalize(child) for child in node["children"]
        )
        return node["total_count"]

    for root in roots:
        finalize(root)
    roots.sort(key=lambda item: item["name"].lower())
    return roots


def _case_options(db: Session, project_id: int) -> list[dict]:
    folders = {
        folder.id: folder.path
        for folder in db.scalars(select(Folder).where(Folder.project_id == project_id))
    }
    cases = db.scalars(
        select(Case)
        .where(Case.project_id == project_id)
        .order_by(Case.name, Case.id)
    ).all()
    return [
        {
            "id": case.id,
            "name": case.name,
            "identifier": case.identifier,
            "folder_path": folders.get(case.folder_id),
            "automated": case.automated,
        }
        for case in cases
    ]


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request, db: Session = Depends(get_db)):
    if _current_user(request, db) is not None:
        return RedirectResponse("/", status_code=303)
    return templates.TemplateResponse(request, "login.html", {"user": None})


@router.get("/profile", response_class=HTMLResponse)
def profile_page(request: Request, db: Session = Depends(get_db)):
    user = _current_user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    response = templates.TemplateResponse(request, "profile.html", {"user": user, "nav_section": "profile"})
    response.headers["Cache-Control"] = "no-store"
    return response


@router.get("/", response_class=HTMLResponse)
def projects_page(request: Request, db: Session = Depends(get_db)):
    user = _current_user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    projects = db.scalars(select(Project).order_by(Project.id.desc())).all()
    items = []
    for project in projects:
        latest_run = db.scalar(
            select(TestRun).where(TestRun.project_id == project.id).order_by(TestRun.id.desc())
        )
        items.append(
            {
                "project": projects_api._project_out(db, project),
                "latest_run": _run_out(db, latest_run) if latest_run else None,
            }
        )
    return templates.TemplateResponse(
        request,
        "projects.html",
        {"user": user, "projects": items, "nav_section": "projects"},
    )


@router.get("/projects/{project_id}", response_class=HTMLResponse)
def project_overview_page(project_id: int, request: Request, db: Session = Depends(get_db)):
    user = _current_user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    project = _project_or_404(db, project_id)
    project_out = projects_api._project_out(db, project)
    folders = db.scalars(select(Folder).where(Folder.project_id == project_id)).all()
    folder_paths = {folder.id: folder.path for folder in folders}

    run_rows = db.scalars(
        select(TestRun)
        .where(TestRun.project_id == project_id)
        .order_by(TestRun.id.desc())
        .limit(5)
    ).all()
    recent_runs = [
        {"run": _run_out(db, run), "summary": summarize_run(db, run.id)} for run in run_rows
    ]

    case_rows = db.scalars(
        select(Case)
        .where(Case.project_id == project_id)
        .order_by(Case.updated_at.desc(), Case.id.desc())
        .limit(6)
    ).all()
    recent_cases = [serialize_case(case, folder_paths.get(case.folder_id)) for case in case_rows]

    all_cases = db.scalars(select(Case).where(Case.project_id == project_id)).all()
    tags = sorted({tag for case in all_cases for tag in (case.tags or [])})
    latest_summary = recent_runs[0]["summary"] if recent_runs else None
    run_options = [
        {"id": run_id, "name": run_name}
        for run_id, run_name in db.execute(
            select(TestRun.id, TestRun.name)
            .where(TestRun.project_id == project_id)
            .order_by(TestRun.id.desc())
            .limit(100)
        )
    ]
    case_options = _case_options(db, project_id)

    return templates.TemplateResponse(
        request,
        "project_overview.html",
        {
            "user": user,
            "active_project": project,
            "nav_section": "overview",
            "project": project_out,
            "recent_runs": recent_runs,
            "recent_cases": recent_cases,
            "folder_count": len(folders),
            "tag_count": len(tags),
            "tags": tags[:12],
            "latest_summary": latest_summary,
            "run_options": run_options,
            "case_options": case_options,
        },
    )


@router.get("/projects/{project_id}/quality", response_class=HTMLResponse)
def quality_dashboard_page(
    project_id: int,
    request: Request,
    product_version: str | None = Query(default=None, max_length=128),
    run_limit: int = Query(default=30, ge=5, le=100),
    metric: Literal["pass_rate", "failure_rate", "result_count"] = Query(default="pass_rate"),
    db: Session = Depends(get_db),
):
    user = _current_user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    project = _project_or_404(db, project_id)
    version_rows = db.execute(
        select(TestRun.product_version, func.count(TestRun.id))
        .where(TestRun.project_id == project_id, TestRun.product_version.is_not(None))
        .group_by(TestRun.product_version)
        .order_by(TestRun.product_version)
    ).all()
    versions = [version for version, _ in version_rows if version]
    latest_version = db.scalar(
        select(TestRun.product_version)
        .where(
            TestRun.project_id == project_id,
            TestRun.product_version.is_not(None),
            TestRun.product_version != "",
            TestRun.id.in_(
                select(TestResult.run_id).where(
                    TestResult.status.in_(("passed", "failed", "error"))
                )
            ),
        )
        .order_by(TestRun.id.desc())
        .limit(1)
    )
    selected_version = product_version or latest_version or "__all__"

    run_query = select(TestRun).where(TestRun.project_id == project_id)
    if selected_version == "__unversioned__":
        run_query = run_query.where(
            (TestRun.product_version.is_(None)) | (TestRun.product_version == "")
        )
    elif selected_version != "__all__":
        run_query = run_query.where(TestRun.product_version == selected_version)
    runs = db.scalars(run_query.order_by(TestRun.id.desc()).limit(run_limit)).all()
    run_records = []
    for run in reversed(runs):
        summary = summarize_run(db, run.id)
        pass_rate = (
            summary.pass_rate if summary.total > summary.skipped else None
        )
        run_records.append(
            {
                "run": _run_out(db, run),
                "summary": summary,
                "pass_rate": pass_rate,
                "label": (run.product_version or "未指定版本") + " · " + run.name,
            }
        )

    evaluated = [item for item in run_records if item["pass_rate"] is not None]
    latest = evaluated[-1] if evaluated else None
    latest_record = run_records[-1] if run_records else None
    previous = evaluated[-2] if len(evaluated) > 1 else None
    pass_rate_change = None
    if latest and previous and latest_record is latest:
        pass_rate_change = round(latest["pass_rate"] - previous["pass_rate"], 2)

    run_numbers: dict[str, int] = defaultdict(int)
    for item in run_records:
        version = item["run"].product_version or "未指定版本"
        run_numbers[version] += 1
        item["run_number"] = run_numbers[version]

    chart_width, chart_height = 1000, 260
    chart_padding = {"left": 56, "right": 22, "top": 20, "bottom": 38}
    chart_series = []
    chart_runs = (
        [item for item in run_records if item["summary"].total > 0]
        if metric == "result_count"
        else evaluated
    )
    grouped_chart_runs: dict[str, list[dict]] = defaultdict(list)
    for item in chart_runs:
        grouped_chart_runs[item["run"].product_version or "未指定版本"].append(item)

    chart_y_max = (
        100
        if metric in {"pass_rate", "failure_rate"}
        else max(
            1,
            ceil(max((item["summary"].total for item in chart_runs), default=1) / 10) * 10,
        )
    )
    if metric == "pass_rate":
        tick_values = [(100, False), (95, True), (50, False), (0, False)]
    elif metric == "failure_rate":
        tick_values = [(100, False), (50, False), (5, True), (0, False)]
    else:
        tick_values = [
            (chart_y_max, False),
            (round(chart_y_max / 2), False),
            (0, False),
        ]
    plot_width = chart_width - chart_padding["left"] - chart_padding["right"]
    plot_height = chart_height - chart_padding["top"] - chart_padding["bottom"]
    y_ticks = [
        {
            "value": value,
            "label": f"{value}%" if metric != "result_count" else str(value),
            "y": round(chart_padding["top"] + (chart_y_max - value) / chart_y_max * plot_height, 1),
            "threshold": threshold,
        }
        for value, threshold in tick_values
    ]
    for version, items in sorted(grouped_chart_runs.items(), key=lambda pair: pair[0]):
        chart_points = []
        tick_indices = {
            round(index * (len(items) - 1) / min(5, len(items) - 1))
            for index in range(min(5, len(items) - 1) + 1)
        } if len(items) > 1 else {0}
        for index, item in enumerate(items):
            summary = item["summary"]
            run = item["run"]
            if metric == "pass_rate":
                value = item["pass_rate"]
                denominator = summary.total - summary.skipped
                fraction = f"{summary.passed} / {denominator}"
                fraction_label = "通过数 / 有效结果数"
            elif metric == "failure_rate":
                denominator = summary.total - summary.skipped
                failed = summary.failed + summary.error
                value = round(failed / denominator * 100, 2)
                fraction = f"{failed} / {denominator}"
                fraction_label = "失败和错误数 / 有效结果数"
            else:
                value = summary.total
                denominator = summary.total
                fraction = ""
                fraction_label = ""
            x = (
                chart_padding["left"] + plot_width / 2
                if len(items) == 1
                else chart_padding["left"] + plot_width * index / (len(items) - 1)
            )
            y = chart_padding["top"] + (chart_y_max - value) / chart_y_max * plot_height
            run_time = run.completed_at or run.created_at
            chart_points.append(
                {
                    "x": round(x, 1),
                    "y": round(y, 1),
                    "value": value,
                    "fraction": fraction,
                    "fraction_label": fraction_label,
                    "denominator": denominator,
                    "run_number": item["run_number"],
                    "date_label": run_time.strftime("%m-%d"),
                    "show_tick": index in tick_indices,
                    "run_id": run.id,
                    "run_name": run.name,
                    "version": version,
                    "time": run_time.strftime("%Y-%m-%d %H:%M"),
                    "total": summary.total,
                    "passed": summary.passed,
                    "failed": summary.failed,
                    "error": summary.error,
                    "skipped": summary.skipped,
                }
            )
        chart_path = " ".join(
            ("M" if index == 0 else "L") + f"{point['x']},{point['y']}"
            for index, point in enumerate(chart_points)
        )
        chart_series.append(
            {
                "version": version,
                "points": chart_points,
                "path": chart_path,
                "latest_value": chart_points[-1]["value"],
                "count": len(chart_points),
                "recent_runs": list(reversed(chart_points[-5:])),
            }
        )

    grouped_versions: dict[str, list[dict]] = defaultdict(list)
    all_version_runs = db.scalars(
        select(TestRun)
        .where(TestRun.project_id == project_id)
        .order_by(TestRun.id.desc())
        .limit(200)
    ).all()
    for run in all_version_runs:
        summary = summarize_run(db, run.id)
        grouped_versions[run.product_version or "未指定版本"].append(
            {"run": run, "summary": summary}
        )

    failure_keys_by_version: dict[str, set[str]] = defaultdict(set)
    all_version_run_ids = [run.id for run in all_version_runs]
    if all_version_run_ids:
        version_failure_rows = db.execute(
            select(TestRun.product_version, TestResult.result_key)
            .join(TestRun, TestRun.id == TestResult.run_id)
            .where(
                TestRun.id.in_(all_version_run_ids),
                TestResult.status.in_(("failed", "error")),
            )
        ).all()
        for version, result_key in version_failure_rows:
            failure_keys_by_version[version or "未指定版本"].add(result_key)

    version_summaries = []
    for version, items in grouped_versions.items():
        rates = [
            item["summary"].pass_rate
            for item in items
            if item["summary"].total > item["summary"].skipped
        ]
        newest_evaluated = next(
            (item for item in items if item["summary"].total > item["summary"].skipped),
            None,
        )
        newest = items[0]
        sparkline_rates = list(reversed(rates))[-12:]
        sparkline_points = []
        for index, rate in enumerate(sparkline_rates):
            x = (
                55
                if len(sparkline_rates) == 1
                else 3 + 104 * index / (len(sparkline_rates) - 1)
            )
            y = 29 - rate / 100 * 26
            sparkline_points.append((round(x, 1), round(y, 1)))
        sparkline_path = " ".join(
            ("M" if index == 0 else "L") + f"{x},{y}"
            for index, (x, y) in enumerate(sparkline_points)
        )
        latest_at = newest["run"].completed_at or newest["run"].created_at
        version_summaries.append(
            {
                "version": version,
                "runs": len(items),
                "latest_rate": newest_evaluated["summary"].pass_rate if newest_evaluated else None,
                "average_rate": round(sum(rates) / len(rates), 2) if rates else None,
                "minimum_rate": min(rates) if rates else None,
                "latest_total": newest["summary"].total,
                "latest_evaluated_total": newest_evaluated["summary"].total if newest_evaluated else None,
                "failure_identities": len(failure_keys_by_version[version]),
                "sparkline_path": sparkline_path,
                "sparkline_count": len(sparkline_points),
                "latest_at": latest_at,
            }
        )
    version_summaries.sort(key=lambda item: item["latest_at"], reverse=True)

    run_ids = [item["run"].id for item in run_records]
    failure_groups: dict[str, dict] = {}
    if run_ids:
        result_rows = db.scalars(
            select(TestResult)
            .where(TestResult.run_id.in_(run_ids), TestResult.status.in_(("failed", "error")))
            .order_by(TestResult.id.desc())
        ).all()
        for result in result_rows:
            bucket = failure_groups.setdefault(
                result.result_key,
                {"result_key": result.result_key, "name": result.name, "count": 0, "runs": set(), "status": result.status, "message": result.message},
            )
            bucket["count"] += 1
            bucket["runs"].add(result.run_id)
            if not bucket["message"] and result.message:
                bucket["message"] = result.message
        failures = sorted(failure_groups.values(), key=lambda item: (-item["count"], item["result_key"]))[:8]
        for item in failures:
            item["run_count"] = len(item.pop("runs"))
    else:
        failures = []

    metric_label = {
        "pass_rate": "通过率",
        "failure_rate": "失败率",
        "result_count": "测试结果数",
    }[metric]
    return templates.TemplateResponse(
        request,
        "quality_dashboard.html",
        {
            "user": user,
            "active_project": project,
            "nav_section": "quality",
            "project": project,
            "versions": versions,
            "selected_version": selected_version,
            "run_limit": run_limit,
            "metric": metric,
            "metric_label": metric_label,
            "run_records": list(reversed(run_records)),
            "evaluated_count": len(evaluated),
            "latest": latest,
            "latest_record": latest_record,
            "previous": previous,
            "pass_rate_change": pass_rate_change,
            "version_summaries": version_summaries,
            "failures": failures,
            "chart_series": chart_series,
            "chart_width": chart_width,
            "chart_height": chart_height,
            "chart_padding": chart_padding,
            "chart_y_ticks": y_ticks,
        },
    )


@router.get("/projects/{project_id}/cases", response_class=HTMLResponse)
def cases_page(
    project_id: int,
    request: Request,
    q: str | None = Query(default=None, max_length=256),
    tag: str | None = Query(default=None, max_length=128),
    automated: Annotated[
        bool | None, Query(), BeforeValidator(lambda value: None if value == "" else value)
    ] = None,
    priority: str | None = Query(default=None, max_length=32),
    folder: str | None = Query(default=None, max_length=1024),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    case: int | None = Query(default=None),
    db: Session = Depends(get_db),
):
    user = _current_user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    project = _project_or_404(db, project_id)

    folders = db.scalars(
        select(Folder).where(Folder.project_id == project_id).order_by(Folder.path)
    ).all()
    folder_paths = {folder.id: folder.path for folder in folders}
    all_cases = db.scalars(select(Case).where(Case.project_id == project_id)).all()
    direct_counts: dict[int, int] = {}
    for case_row in all_cases:
        if case_row.folder_id is not None:
            direct_counts[case_row.folder_id] = direct_counts.get(case_row.folder_id, 0) + 1
    folder_tree = _build_folder_tree(folders, direct_counts)
    all_tags = sorted({item for case_row in all_cases for item in (case_row.tags or [])})
    unfiled_count = sum(1 for case_row in all_cases if case_row.folder_id is None)

    conditions = [Case.project_id == project_id]
    active_folder_label = None
    if folder == "__none__":
        conditions.append(Case.folder_id.is_(None))
        active_folder_label = "未分配模块"
    elif folder:
        target_path = folder.strip("/")
        match = next((item for item in folders if item.path == target_path), None)
        if match is not None:
            prefix = match.path + "/"
            folder_ids = [
                item.id
                for item in folders
                if item.path == match.path or item.path.startswith(prefix)
            ]
            conditions.append(Case.folder_id.in_(folder_ids))
            active_folder_label = match.path
        else:
            conditions.append(Case.id == -1)
            active_folder_label = folder
    if q and q.strip():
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
    if priority:
        conditions.append(Case.priority == priority.strip())

    if page_size not in (10, 20, 30, 50, 100):
        raise HTTPException(status_code=422, detail="Unsupported page size")
    total = db.scalar(select(func.count(Case.id)).where(*conditions)) or 0
    pages = max(1, (total + page_size - 1) // page_size)
    page = min(page, pages)
    rows = db.scalars(
        select(Case)
        .where(*conditions)
        .order_by(Case.updated_at.desc(), Case.id.desc())
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()
    case_items = [serialize_case(row, folder_paths.get(row.folder_id)) for row in rows]

    base_params = {
        key: value
        for key, value in {
            "folder": folder,
            "page_size": page_size,
            "q": q,
            "tag": tag,
            "automated": (
                None
                if automated is None
                else ("true" if automated else "false")
            ),
            "priority": priority,
        }.items()
        if value
    }

    def page_url(target_page: int) -> str:
        params = dict(base_params)
        params["page"] = target_page
        return f"/projects/{project_id}/cases?{urlencode(params)}"

    def folder_url(target_folder: str | None) -> str:
        params = dict(base_params)
        params.pop("folder", None)
        if target_folder:
            params["folder"] = target_folder
        return f"/projects/{project_id}/cases?{urlencode(params)}"

    return templates.TemplateResponse(
        request,
        "cases.html",
        {
            "user": user,
            "active_project": project,
            "nav_section": "cases",
            "project": project,
            "folder_tree": folder_tree,
            "folder_paths": [item.path for item in folders],
            "cases": case_items,
            "total": total,
            "total_all": len(all_cases),
            "unfiled_count": unfiled_count,
            "page": page,
            "pages": pages,
            "page_size": page_size,
            "active_folder": folder or "",
            "active_folder_label": active_folder_label,
            "filter_q": q or "",
            "filter_tag": tag or "",
            "filter_automated": (
                "" if automated is None else ("true" if automated else "false")
            ),
            "filter_priority": priority or "",
            "all_tags": all_tags,
            "base_params": base_params,
            "folder_url": folder_url,
            "prev_url": page_url(page - 1) if page > 1 else None,
            "next_url": page_url(page + 1) if page < pages else None,
            "initial_case_id": case,
        },
    )


@router.get("/projects/{project_id}/runs", response_class=HTMLResponse)
def runs_page(
    project_id: int,
    request: Request,
    q: str | None = Query(default=None, max_length=256),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=5, ge=1, le=100),
    db: Session = Depends(get_db),
):
    user = _current_user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    project = _project_or_404(db, project_id)
    conditions = [TestRun.project_id == project_id]
    if q and q.strip():
        conditions.append(TestRun.name.ilike(f"%{q.strip()}%"))
    if page_size not in (5, 10, 20, 30, 50, 100):
        raise HTTPException(status_code=422, detail="Unsupported page size")
    total = db.scalar(select(func.count(TestRun.id)).where(*conditions)) or 0
    pages = max(1, (total + page_size - 1) // page_size)
    page = min(page, pages)
    rows = db.scalars(
        select(TestRun)
        .where(*conditions)
        .order_by(TestRun.id.desc())
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()

    run_ids = [run.id for run in rows]
    stats: dict[int, dict[str, int]] = {
        run_id: {"passed": 0, "failed": 0, "error": 0, "skipped": 0, "total": 0}
        for run_id in run_ids
    }
    if run_ids:
        for run_id, status, count in db.execute(
            select(TestResult.run_id, TestResult.status, func.count(TestResult.id))
            .where(TestResult.run_id.in_(run_ids))
            .group_by(TestResult.run_id, TestResult.status)
        ):
            bucket = stats.setdefault(
                run_id, {"passed": 0, "failed": 0, "error": 0, "skipped": 0, "total": 0}
            )
            bucket[status] = int(count)
            bucket["total"] += int(count)

    items = []
    for run in rows:
        bucket = stats[run.id]
        run_total = bucket["total"]
        passed = bucket["passed"]
        items.append(
            {
                "run": _run_out(db, run),
                "stats": bucket,
                "pass_rate": compute_pass_rate(passed, run_total, bucket["skipped"]),
            }
        )

    run_options = [
        {"id": run_id, "name": run_name}
        for run_id, run_name in db.execute(
            select(TestRun.id, TestRun.name)
            .where(TestRun.project_id == project_id)
            .order_by(TestRun.id.desc())
            .limit(100)
        )
    ]
    case_options = _case_options(db, project_id)

    def page_url(target_page: int) -> str:
        params: dict[str, object] = {"page_size": page_size}
        if q and q.strip():
            params["q"] = q
        params["page"] = target_page
        return f"/projects/{project_id}/runs?{urlencode(params)}"

    return templates.TemplateResponse(
        request,
        "runs.html",
        {
            "user": user,
            "active_project": project,
            "nav_section": "runs",
            "project": project,
            "runs": items,
            "total": total,
            "page": page,
            "pages": pages,
            "page_size": page_size,
            "filter_q": q or "",
            "prev_url": page_url(page - 1) if page > 1 else None,
            "next_url": page_url(page + 1) if page < pages else None,
            "run_options": run_options,
            "case_options": case_options,
        },
    )


@router.get("/projects/{project_id}/integrations", response_class=HTMLResponse)
def integrations_page(project_id: int, request: Request, db: Session = Depends(get_db)):
    user = _current_user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    project = _project_or_404(db, project_id)
    return templates.TemplateResponse(
        request,
        "integrations.html",
        {
            "user": user,
            "active_project": project,
            "nav_section": "runs",
            "project": project,
        },
    )


@router.get("/runs/{run_id}", response_class=HTMLResponse)
def run_page(
    run_id: int,
    request: Request,
    status: str | None = Query(default=None, max_length=32),
    q: str | None = Query(default=None, max_length=256),
    page: int = Query(default=1, ge=1),
    db: Session = Depends(get_db),
):
    user = _current_user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    run = db.get(TestRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Test run not found")
    project = _project_or_404(db, run.project_id)
    summary = summarize_run(db, run_id)

    conditions = [TestResult.run_id == run_id]
    if status:
        conditions.append(TestResult.status == status)
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        conditions.append(
            or_(
                TestResult.name.ilike(pattern),
                TestResult.class_name.ilike(pattern),
                TestResult.node_id.ilike(pattern),
            )
        )
    total = db.scalar(select(func.count(TestResult.id)).where(*conditions)) or 0
    page_size = 100
    pages = max(1, (total + page_size - 1) // page_size)
    page = min(page, pages)
    results = db.scalars(
        select(TestResult)
        .where(*conditions)
        .order_by(TestResult.id)
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()

    def page_url(target_page: int, target_status: str | None = None, target_q: str | None = None) -> str:
        params: dict[str, object] = {}
        effective_status = status if target_status is None else target_status
        effective_q = q if target_q is None else target_q
        if effective_status:
            params["status"] = effective_status
        if effective_q and effective_q.strip():
            params["q"] = effective_q
        params["page"] = target_page
        return f"/runs/{run_id}?{urlencode(params)}"

    status_urls = {
        "all": page_url(1, target_status="") if not q else f"/runs/{run_id}",
        "passed": f"/runs/{run_id}?status=passed",
        "failed": f"/runs/{run_id}?status=failed",
        "error": f"/runs/{run_id}?status=error",
        "skipped": f"/runs/{run_id}?status=skipped",
    }
    status_counts = {
        "all": summary.total,
        "passed": summary.passed,
        "failed": summary.failed,
        "error": summary.error,
        "skipped": summary.skipped,
    }
    by_class = sorted(summary.by_class, key=lambda item: (-item.total, item.class_name))
    selected_case_ids = (run.run_metadata or {}).get("selected_case_ids", [])
    if not isinstance(selected_case_ids, list):
        selected_case_ids = []
    selected_case_rows = db.scalars(
        select(Case)
        .where(Case.project_id == run.project_id, Case.id.in_(selected_case_ids))
        .order_by(Case.name, Case.id)
    ).all() if selected_case_ids else []
    selected_cases = [serialize_case(case) for case in selected_case_rows]

    return templates.TemplateResponse(
        request,
        "run_detail.html",
        {
            "user": user,
            "active_project": project,
            "nav_section": "runs",
            "project": project,
            "run": _run_out(db, run),
            "summary": summary,
            "by_class": by_class,
            "results": results,
            "total": total,
            "page": page,
            "pages": pages,
            "filter_status": status or "",
            "filter_q": q or "",
            "status_urls": status_urls,
            "status_counts": status_counts,
            "selected_cases": selected_cases,
            "selected_case_count": len(selected_case_ids),
            "prev_url": page_url(page - 1) if page > 1 else None,
            "next_url": page_url(page + 1) if page < pages else None,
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
    projects = db.scalars(select(Project).order_by(Project.name)).all()
    return templates.TemplateResponse(
        request,
        "tokens.html",
        {
            "user": user,
            "nav_section": "tokens",
            "tokens": tokens,
            "projects": projects,
        },
    )
