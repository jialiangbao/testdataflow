from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..junit import ParsedResult
from ..models import TestResult, TestRun, utcnow
from ..schemas import ClassSummary, RunSummaryOut


def compute_pass_rate(passed: int, total: int, skipped: int = 0) -> float:
    executed = total - skipped
    if executed <= 0:
        return 0.0
    return round(passed / executed * 100, 2)


def _result_fields(result: ParsedResult) -> dict:
    return {
        "suite_name": result.suite_name,
        "class_name": result.class_name,
        "name": result.name,
        "node_id": result.node_id,
        "result_key": result.result_key,
        "status": result.status,
        "duration_ms": result.duration_ms,
        "message": result.message,
        "content": result.content,
        "system_out": result.system_out,
        "system_err": result.system_err,
        "iteration": result.iteration,
        "properties": result.properties,
        "executed_at": result.executed_at,
    }


def upsert_results(
    db: Session, run: TestRun, results: list[ParsedResult]
) -> tuple[int, int]:
    """Insert or update results in a run by (result_key, iteration).

    Results are stored directly against the run. There is no case mapping or
    pre-registration step: the identity comes from the JUnit output itself.
    """
    existing = {
        (row.result_key, row.iteration): row
        for row in db.scalars(select(TestResult).where(TestResult.run_id == run.id))
    }
    imported = 0
    updated = 0
    for result in results:
        key = (result.result_key, result.iteration)
        row = existing.get(key)
        if row is None:
            row = TestResult(run_id=run.id, **_result_fields(result))
            db.add(row)
            existing[key] = row
            imported += 1
        else:
            for field, value in _result_fields(result).items():
                setattr(row, field, value)
            updated += 1

    run.status = "COMPLETED"
    run.completed_at = utcnow()
    db.commit()
    return imported, updated


def summarize_run(db: Session, run_id: int) -> RunSummaryOut:
    rows = db.execute(
        select(
            TestResult.status,
            func.count(TestResult.id),
            func.coalesce(func.sum(TestResult.duration_ms), 0),
        )
        .where(TestResult.run_id == run_id)
        .group_by(TestResult.status)
    ).all()
    counts = {status: count for status, count, _ in rows}
    total = sum(counts.values())
    duration_ms = sum(int(duration or 0) for _, _, duration in rows)

    by_class_rows = db.execute(
        select(
            TestResult.class_name,
            TestResult.status,
            func.count(TestResult.id),
        )
        .where(TestResult.run_id == run_id)
        .group_by(TestResult.class_name, TestResult.status)
    ).all()
    grouped: dict[str, dict[str, int]] = {}
    for class_name, status, count in by_class_rows:
        bucket = grouped.setdefault(class_name or "", {})
        bucket[status] = bucket.get(status, 0) + count

    by_class = [
        ClassSummary(
            class_name=class_name or "(unknown)",
            total=sum(bucket.values()),
            passed=bucket.get("passed", 0),
            failed=bucket.get("failed", 0),
            error=bucket.get("error", 0),
            skipped=bucket.get("skipped", 0),
        )
        for class_name, bucket in sorted(grouped.items())
    ]
    passed = counts.get("passed", 0)
    skipped = counts.get("skipped", 0)
    return RunSummaryOut(
        run_id=run_id,
        total=total,
        passed=passed,
        failed=counts.get("failed", 0),
        error=counts.get("error", 0),
        skipped=skipped,
        pass_rate=compute_pass_rate(passed, total, skipped),
        duration_ms=duration_ms,
        by_class=by_class,
    )
