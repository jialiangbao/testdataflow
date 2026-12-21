from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import xml.etree.ElementTree as ET


@dataclass
class ParsedResult:
    suite_name: str
    class_name: str
    name: str
    node_id: str | None
    status: str
    duration_ms: int
    message: str | None = None
    content: str | None = None
    system_out: str | None = None
    system_err: str | None = None
    iteration: int = 0
    properties: dict[str, str] = field(default_factory=dict)
    executed_at: datetime | None = None

    @property
    def result_key(self) -> str:
        return self.node_id or f"{self.class_name}::{self.name}"


def _text(element: ET.Element | None) -> str | None:
    if element is None:
        return None
    value = (element.text or "").strip()
    return value or None


def _duration_ms(raw: str | None) -> int:
    if not raw:
        return 0
    try:
        return max(0, int(round(float(raw) * 1000)))
    except (TypeError, ValueError):
        return 0


def _properties(testcase: ET.Element) -> dict[str, str]:
    props: dict[str, str] = {}
    container = testcase.find("properties")
    if container is None:
        return props
    for prop in container.findall("property"):
        name = prop.get("name")
        if name:
            props[name] = prop.get("value") or ""
    return props


def _parse_time(raw: str | None) -> datetime | None:
    if not raw:
        return None
    normalized = raw.strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


def _parse_case(testcase: ET.Element, suite_name: str) -> ParsedResult:
    props = _properties(testcase)
    class_name = testcase.get("classname") or suite_name
    name = testcase.get("name") or "(unnamed)"

    failure = testcase.find("failure")
    error = testcase.find("error")
    skipped = testcase.find("skipped")

    if failure is not None:
        status = "failed"
        message = failure.get("message")
        content = _text(failure)
    elif error is not None:
        status = "error"
        message = error.get("message")
        content = _text(error)
    elif skipped is not None:
        status = "skipped"
        message = skipped.get("message")
        content = _text(skipped)
    else:
        status = "passed"
        message = None
        content = None

    node_id = props.get("pytest_nodeid") or props.get("nodeid") or props.get("node_id")
    iteration = 0
    raw_iteration = props.get("iteration")
    if raw_iteration and raw_iteration.strip().isdigit():
        iteration = int(raw_iteration.strip())

    return ParsedResult(
        suite_name=suite_name,
        class_name=class_name,
        name=name,
        node_id=node_id or None,
        status=status,
        duration_ms=_duration_ms(testcase.get("time")),
        message=message,
        content=content,
        system_out=_text(testcase.find("system-out")),
        system_err=_text(testcase.find("system-err")),
        iteration=iteration,
        properties=props,
        executed_at=_parse_time(testcase.get("timestamp")),
    )


def _walk_suite(suite: ET.Element, parent_name: str | None = None):
    suite_name = suite.get("name") or parent_name or "Test Suite"
    for child in suite:
        if child.tag == "testsuite":
            yield from _walk_suite(child, suite_name)
        elif child.tag == "testcase":
            yield _parse_case(child, suite_name)


def parse_junit(content: bytes | str) -> list[ParsedResult]:
    """Parse JUnit XML into flat results, keeping all identities untouched."""
    if isinstance(content, str):
        content = content.encode("utf-8")
    content = content.lstrip(b"\xef\xbb\xbf")
    try:
        root = ET.fromstring(content)
    except ET.ParseError as exc:
        raise ValueError(f"Invalid JUnit XML: {exc}") from exc

    if root.tag == "testsuite":
        return list(_walk_suite(root))
    if root.tag == "testsuites":
        results: list[ParsedResult] = []
        for suite in root.findall("testsuite"):
            results.extend(_walk_suite(suite))
        if results:
            return results
        # Some exporters emit <testsuites><testcase .../></testsuites>
        fallback = root.get("name") or "Test Suite"
        return [_parse_case(case, fallback) for case in root.findall("testcase")]
    if root.tag == "testcase":
        return [_parse_case(root, root.get("classname") or "Test Suite")]
    raise ValueError(f"Unsupported JUnit root element: {root.tag}")
