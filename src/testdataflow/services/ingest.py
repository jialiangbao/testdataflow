from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..junit import ParsedResult
from ..models import TestResult, TestRun, utcnow
from ..schemas import ClassSummary, ImportDiagnostics, RunSummaryOut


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


@dataclass
class ImportBatchAnalysis:
    results: list[ParsedResult]
    diagnostics: ImportDiagnostics
    collisions: list[dict]


def analyze_import_batch(
    results: list[ParsedResult], sources: list[str] | None = None
) -> ImportBatchAnalysis:
    if sources is None:
        sources = [f"results[{index}]" for index in range(len(results))]
    if len(sources) != len(results):
        raise ValueError("sources must contain one label per result")

    grouped: dict[tuple[str, int], list[tuple[ParsedResult, str]]] = {}
    for result, source in zip(results, sources):
        key = (result.result_key, result.iteration)
        grouped.setdefault(key, []).append((result, (source or "unknown source")[:256]))

    unique_results: list[ParsedResult] = []
    collisions: list[dict] = []
    duplicate_identical = 0
    for (result_key, iteration), entries in grouped.items():
        variants: list[dict] = []
        for result, source in entries:
            fields = _result_fields(result)
            variant = next((item for item in variants if item["fields"] == fields), None)
            if variant is None:
                variant = {"fields": fields, "result": result, "sources": []}
                variants.append(variant)
            variant["sources"].append(source)

        duplicate_identical += sum(len(variant["sources"]) - 1 for variant in variants)
        if len(variants) == 1:
            unique_results.append(variants[0]["result"])
            continue

        differing_fields = [
            field
            for field in variants[0]["fields"]
            if any(variant["fields"][field] != variants[0]["fields"][field] for variant in variants[1:])
        ]
        collisions.append(
            {
                "result_key": result_key,
                "iteration": iteration,
                "differing_fields": differing_fields,
                "variants": [
                    {
                        "sources": variant["sources"],
                        "suite_name": variant["result"].suite_name,
                        "class_name": variant["result"].class_name,
                        "name": variant["result"].name,
                        "node_id": variant["result"].node_id,
                        "status": variant["result"].status,
                        "duration_ms": variant["result"].duration_ms,
                    }
                    for variant in variants
                ],
            }
        )

    diagnostics = ImportDiagnostics(
        received=len(results),
        unique_identities=len(grouped),
        duplicate_identical=duplicate_identical,
        collisions=len(collisions),
        identity_fallbacks=sum(result.node_id is None for result in results),
    )
    return ImportBatchAnalysis(
        results=unique_results,
        diagnostics=diagnostics,
        collisions=collisions,
    )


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
