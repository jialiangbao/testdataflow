from __future__ import annotations

from fastapi.testclient import TestClient

from .conftest import SAMPLE_JUNIT


def test_new_layout_pages_render_with_data(session_client: TestClient, project):
    project_id = project["id"]
    created_case = session_client.post(
        f"/api/v1/projects/{project_id}/cases",
        json={
            "name": "Total Events count check",
            "class_name": "EventsTest",
            "folder": "Operations/Events",
            "tags": ["autotest", "smoke"],
            "automated": True,
            "priority": "high",
            "steps": [
                {"order": 1, "action": "Open Events page", "expected": "Events visible"},
                {"order": 2, "action": "Compare totals", "expected": "Values match"},
            ],
        },
    )
    assert created_case.status_code == 201, created_case.text
    case = created_case.json()

    imported = session_client.post(
        f"/api/v1/projects/{project_id}/runs/import",
        data={"name": "Enterprise--0.3.26-Scheduled-20261221"},
        files=[("files", ("junit.xml", SAMPLE_JUNIT.encode(), "application/xml"))],
    )
    assert imported.status_code == 200, imported.text
    run_id = imported.json()["run_id"]

    pages = [
        "/",
        f"/projects/{project_id}",
        f"/projects/{project_id}/cases",
        f"/projects/{project_id}/cases?folder=Operations%2FEvents",
        f"/projects/{project_id}/cases?case={case['id']}",
        f"/projects/{project_id}/cases?new=1",
        f"/projects/{project_id}/cases?tag=autotest&automated=true&q=Total",
        f"/projects/{project_id}/runs",
        f"/runs/{run_id}",
        f"/runs/{run_id}?status=failed",
        "/tokens",
    ]
    for url in pages:
        response = session_client.get(url)
        assert response.status_code == 200, f"{url}: {response.text[:300]}"

    overview = session_client.get(f"/projects/{project_id}").text
    assert "Enterprise--0.3.26-Scheduled-20261221" in overview
    assert "Total Events count check" in overview

    cases_page = session_client.get(f"/projects/{project_id}/cases").text
    assert "Operations" in cases_page
    assert "Total Events count check" in cases_page
    assert "添加步骤" in cases_page

    runs_page = session_client.get(f"/projects/{project_id}/runs").text
    assert "Enterprise--0.3.26-Scheduled-20261221" in runs_page
    assert "50.0%" in runs_page

    run_page = session_client.get(f"/runs/{run_id}").text
    assert "test_failure" in run_page
    assert "按类分布" in run_page
    assert "EventsTest" in run_page


def test_case_update_steps_and_empty_identifier(session_client: TestClient, project):
    created = session_client.post(
        f"/api/v1/projects/{project['id']}/cases",
        json={"name": "Step case", "class_name": "StepTest"},
    ).json()
    original_identifier = created["identifier"]

    updated = session_client.patch(
        f"/api/v1/cases/{created['id']}",
        json={
            "identifier": "",
            "folder": "Area/Sub",
            "steps": [
                {"order": 1, "action": "Do A", "expected": "A done"},
                {"order": 2, "action": "Do B", "expected": "B done"},
            ],
        },
    )
    assert updated.status_code == 200, updated.text
    data = updated.json()
    assert data["identifier"] == original_identifier
    assert data["folder_path"] == "Area/Sub"
    assert [step["action"] for step in data["steps"]] == ["Do A", "Do B"]
    assert data["steps"][1]["expected"] == "B done"

    cleared = session_client.patch(
        f"/api/v1/cases/{created['id']}", json={"folder": ""}
    )
    assert cleared.status_code == 200
    assert cleared.json()["folder_path"] is None
