from __future__ import annotations

from fastapi.testclient import TestClient


def test_project_lifecycle(session_client: TestClient):
    created = session_client.post(
        "/api/v1/projects", json={"name": "SourceLens"}
    )
    assert created.status_code == 201
    project = created.json()
    assert project["key"] == "SOURCELENS"
    assert project["case_count"] == 0

    duplicate = session_client.post(
        "/api/v1/projects", json={"name": "Other", "key": project["key"]}
    )
    assert duplicate.status_code == 409

    updated = session_client.patch(
        f"/api/v1/projects/{project['id']}", json={"description": "updated"}
    )
    assert updated.status_code == 200
    assert updated.json()["description"] == "updated"

    assert session_client.delete(f"/api/v1/projects/{project['id']}").status_code == 200
    assert session_client.get(f"/api/v1/projects/{project['id']}").status_code == 404


def test_case_create_update_list_delete(session_client: TestClient, project):
    payload = {
        "name": "Total Events count check",
        "class_name": "EventsTest",
        "folder": "Operations/Events",
        "tags": ["autotest", "smoke"],
        "automated": True,
        "steps": [
            {"order": 1, "action": "Open Events page", "expected": "Events list visible"},
            {"order": 2, "action": "Compare totals", "expected": "Values match"},
        ],
        "description": "desc",
    }
    created = session_client.post(
        f"/api/v1/projects/{project['id']}/cases", json=payload
    )
    assert created.status_code == 201, created.text
    case = created.json()
    assert case["identifier"] == "EventsTest::Total Events count check"
    assert case["folder_path"] == "Operations/Events"
    assert len(case["steps"]) == 2
    assert case["tags"] == ["autotest", "smoke"]

    duplicate = session_client.post(
        f"/api/v1/projects/{project['id']}/cases", json=payload
    )
    assert duplicate.status_code == 409

    updated = session_client.patch(
        f"/api/v1/cases/{case['id']}",
        json={"priority": "high", "folder": "Operations/Alerts", "tags": ["autotest"]},
    )
    assert updated.status_code == 200
    assert updated.json()["priority"] == "high"
    assert updated.json()["folder_path"] == "Operations/Alerts"
    assert updated.json()["tags"] == ["autotest"]

    folders = session_client.get(f"/api/v1/projects/{project['id']}/folders").json()
    assert "Operations/Events" in [row["path"] for row in folders]
    assert "Operations/Alerts" in [row["path"] for row in folders]

    listed = session_client.get(
        f"/api/v1/projects/{project['id']}/cases",
        params={"q": "Total", "tag": "autotest", "automated": "true"},
    ).json()
    assert listed["total"] == 1
    assert listed["items"][0]["id"] == case["id"]

    missing = session_client.get(
        f"/api/v1/projects/{project['id']}/cases",
        params={"folder": "Operations/Events"},
    ).json()
    assert missing["total"] == 0

    deleted = session_client.delete(f"/api/v1/cases/{case['id']}")
    assert deleted.status_code == 200
    assert session_client.get(f"/api/v1/cases/{case['id']}").status_code == 404


def test_case_bulk_upsert(session_client: TestClient, project):
    body = {
        "cases": [
            {
                "identifier": "events_test.py::EventsTest::test_total_events",
                "name": "Total events",
                "class_name": "EventsTest",
                "folder": "Operations/Events",
                "tags": ["autotest"],
                "automated": True,
                "steps": [{"order": 1, "action": "Query", "expected": "OK"}],
            },
            {
                "identifier": "alerts_test.py::AlertsTest::test_critical",
                "name": "Critical alerts",
                "class_name": "AlertsTest",
                "automated": True,
            },
        ]
    }
    first = session_client.post(
        f"/api/v1/projects/{project['id']}/cases/bulk", json=body
    )
    assert first.status_code == 200, first.text
    assert first.json()["created"] == 2
    assert first.json()["updated"] == 0

    body["cases"][0]["name"] = "Total events renamed"
    second = session_client.post(
        f"/api/v1/projects/{project['id']}/cases/bulk", json=body
    )
    assert second.json()["created"] == 0
    assert second.json()["updated"] == 2

    cases = session_client.get(f"/api/v1/projects/{project['id']}/cases").json()
    assert cases["total"] == 2
    first_case = next(
        item for item in cases["items"] if item["identifier"].endswith("test_total_events")
    )
    assert first_case["name"] == "Total events renamed"
    assert first_case["folder_path"] == "Operations/Events"
