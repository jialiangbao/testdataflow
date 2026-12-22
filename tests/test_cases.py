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
    for automated in (True, False):
        created_case = session_client.post(
            f"/api/v1/projects/{project['id']}/cases",
            json={"name": f"Case {automated}", "automated": automated},
        )
        assert created_case.status_code == 201
    counts = session_client.get(f"/api/v1/projects/{project['id']}").json()
    assert counts["case_count"] == counts["automated_case_count"] + counts["manual_case_count"] == 2
    assert counts["manual_case_count"] == counts["automated_case_count"] == 1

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


def test_folder_create_validation_and_project_boundaries(session_client, project):
    url = f"/api/v1/projects/{project['id']}/folders"
    root = session_client.post(url, json={"name": " Operations "})
    assert root.status_code == 201
    root = root.json()
    assert root["path"] == "Operations"
    child = session_client.post(url, json={"name": "Events", "parent_id": root["id"]})
    assert child.status_code == 201
    assert child.json()["path"] == "Operations/Events"
    assert session_client.post(url, json={"name": "Operations"}).status_code == 409
    for name in ("", "   ", "A/B", "A\\B", "x" * 256):
        assert session_client.post(url, json={"name": name}).status_code == 422
    assert session_client.post(url, json={"name": "Bad", "parent_id": 99999}).status_code == 400

    other = session_client.post("/api/v1/projects", json={"name": "Other"}).json()
    other_url = f"/api/v1/projects/{other['id']}/folders"
    assert session_client.post(other_url, json={"name": "Bad", "parent_id": root["id"]}).status_code == 400
    assert session_client.delete(f"{other_url}/{root['id']}").status_code == 404
    assert len(session_client.get(url).json()) == 2


def test_folder_delete_subtree_keeps_cases_and_other_folders(session_client, project):
    base = f"/api/v1/projects/{project['id']}"
    cases = []
    for path in ("Area", "Area/Sub/Deep", "AreaOther/Sub"):
        response = session_client.post(f"{base}/cases", json={
            "name": path, "folder": path,
            "steps": [{"order": 1, "action": "Do", "expected": "OK"}],
        })
        assert response.status_code == 201
        cases.append(response.json())
    root = next(f for f in session_client.get(f"{base}/folders").json() if f["path"] == "Area")
    assert session_client.delete(f"{base}/folders/{root['id']}").status_code == 200
    assert session_client.delete(f"{base}/folders/{root['id']}").status_code == 404
    assert {f["path"] for f in session_client.get(f"{base}/folders").json()} == {"AreaOther", "AreaOther/Sub"}
    for index, case in enumerate(cases):
        saved = session_client.get(f"/api/v1/cases/{case['id']}").json()
        assert saved["folder_path"] == (None if index < 2 else "AreaOther/Sub")
        assert saved["steps"] == case["steps"]
    assert session_client.get(f"{base}/cases").json()["total"] == 3
    assert session_client.get(f"/projects/{project['id']}/cases?folder=__none__").context["total"] == 2


def test_folder_writes_require_write_scope(session_client, project):
    base = f"/api/v1/projects/{project['id']}/folders"
    folder = session_client.post(base, json={"name": "Protected"}).json()
    token = session_client.post("/api/v1/tokens", json={"name": "reader", "scopes": ["read"]}).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert session_client.get(base, headers=headers).status_code == 200
    assert session_client.post(base, headers=headers, json={"name": "Denied"}).status_code == 403
    assert session_client.delete(f"{base}/{folder['id']}", headers=headers).status_code == 403


def test_execution_type_and_tags_are_independent(session_client, project):
    base = f"/api/v1/projects/{project['id']}/cases"
    manual = session_client.post(base, json={
        "name": "Manual with autotest tag", "tags": ["autotest"], "automated": False,
    }).json()
    automated = session_client.post(base, json={
        "name": "Automated without tags", "tags": [], "automated": True,
    }).json()
    assert manual["automated"] is False
    assert automated["tags"] == []
    updated = session_client.patch(f"/api/v1/cases/{manual['id']}", json={"automated": True}).json()
    assert updated["tags"] == ["autotest"]
    assert updated["automated"] is True
    updated = session_client.patch(f"/api/v1/cases/{automated['id']}", json={"tags": ["smoke"]}).json()
    assert updated["automated"] is True
    assert updated["tags"] == ["smoke"]
    tagged = session_client.get(base, params={"tag": "autotest", "automated": True}).json()
    assert [case["id"] for case in tagged["items"]] == [manual["id"]]
