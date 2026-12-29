from __future__ import annotations

from fastapi.testclient import TestClient

from .conftest import SAMPLE_JUNIT


def _upload(client: TestClient, project_id: int, *, xml: str = SAMPLE_JUNIT, **data):
    return client.post(
        f"/api/v1/projects/{project_id}/runs/import",
        data=data,
        files=[("files", ("junit.xml", xml.encode("utf-8"), "application/xml"))],
    )


def test_junit_import_without_case_mapping(session_client: TestClient, project):
    project_id = project["id"]
    first = _upload(
        session_client,
        project_id,
        name="Enterprise--0.3.26-Scheduled-20261221",
        product_version="0.3.26",
    )
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["imported"] == 4
    assert body["updated"] == 0
    summary = body["summary"]
    assert summary == {
        "run_id": body["run_id"],
        "total": 4,
        "passed": 2,
        "failed": 1,
        "error": 0,
        "skipped": 1,
        "pass_rate": 66.67,
        "duration_ms": 1850,
        "by_class": summary["by_class"],
    }
    run_id = body["run_id"]
    assert session_client.get(f"/api/v1/runs/{run_id}").json()["product_version"] == "0.3.26"

    # No cases are needed or created: runs are independent from the case library.
    assert session_client.get(f"/api/v1/projects/{project_id}/cases").json()["total"] == 0

    results = session_client.get(f"/api/v1/runs/{run_id}/results").json()
    assert results["total"] == 4
    by_name = {item["name"]: item for item in results["items"]}
    assert by_name["test_total_events"]["node_id"] == (
        "src/testcase/events_test.py::EventsTest::test_total_events"
    )
    assert by_name["test_total_events"]["status"] == "passed"
    assert by_name["test_failure"]["status"] == "failed"
    assert by_name["test_failure"]["message"] == "assert 1 == 2"
    assert by_name["test_failure"]["content"] == "Traceback line 1"
    assert by_name["test_failure"]["system_err"] == "原始错误与截图链接"
    assert by_name["test_param[1]"]["iteration"] == 1
    assert by_name["test_skip"]["status"] == "skipped"

    # Re-importing the same run name updates by identity instead of duplicating.
    second = _upload(session_client, project_id, name="Enterprise--0.3.26-Scheduled-20261221")
    assert second.status_code == 200
    assert second.json()["run_id"] == run_id
    assert session_client.get(f"/api/v1/runs/{run_id}").json()["product_version"] == "0.3.26"
    assert second.json()["imported"] == 0
    assert second.json()["updated"] == 4
    assert session_client.get(f"/api/v1/runs/{run_id}/summary").json()["total"] == 4

    # Appending to an existing run via run_id.
    extra_xml = (
        '<testsuite name="extra"><testcase classname="ExtraTest" name="test_extra" time="0.1"/>'
        "</testsuite>"
    )
    appended = _upload(session_client, project_id, run_id=str(run_id), xml=extra_xml)
    assert appended.status_code == 200, appended.text
    assert appended.json()["imported"] == 1
    assert appended.json()["summary"]["total"] == 5

    filtered = session_client.get(
        f"/api/v1/runs/{run_id}/results", params={"status": "failed"}
    ).json()
    assert filtered["total"] == 1
    assert filtered["items"][0]["name"] == "test_failure"

    patched = session_client.patch(
        f"/api/v1/runs/{run_id}",
        json={
            "allure_url": "http://jenkins/job/demo/1/allure/",
            "note": "daily run",
            "metadata": {"edition": "Enterprise", "version": "0.3.26"},
        },
    )
    assert patched.status_code == 200
    assert patched.json()["allure_url"] == "http://jenkins/job/demo/1/allure/"
    assert patched.json()["note"] == "daily run"
    assert patched.json()["metadata"] == {"edition": "Enterprise", "version": "0.3.26"}
    assert patched.json()["product_version"] == "0.3.26"
    assert patched.json()["result_count"] == 5


def test_junit_import_deduplicates_identical_results_and_reports_diagnostics(
    session_client: TestClient, project
):
    xml = '<testsuite name="suite"><testcase classname="AuthTest" name="test_login" time="0.1"/></testsuite>'
    response = session_client.post(
        f"/api/v1/projects/{project['id']}/runs/import",
        data={"name": "identical-duplicates"},
        files=[
            ("files", ("part-a.xml", xml.encode(), "application/xml")),
            ("files", ("part-b.xml", xml.encode(), "application/xml")),
        ],
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["imported"] == 1
    assert body["updated"] == 0
    assert body["diagnostics"] == {
        "received": 2,
        "unique_identities": 1,
        "duplicate_identical": 1,
        "collisions": 0,
        "identity_fallbacks": 2,
    }
    assert session_client.get(f"/api/v1/runs/{body['run_id']}/results").json()["total"] == 1


def test_junit_import_rejects_conflicting_identity_without_creating_run(
    session_client: TestClient, project
):
    passed = '<testsuite name="suite"><testcase classname="AuthTest" name="test_login" time="0.1"/></testsuite>'
    failed = '<testsuite name="suite"><testcase classname="AuthTest" name="test_login" time="0.2"><failure message="bad">trace</failure></testcase></testsuite>'
    response = session_client.post(
        f"/api/v1/projects/{project['id']}/runs/import",
        data={"name": "conflicting-duplicates"},
        files=[
            ("files", ("part-a.xml", passed.encode(), "application/xml")),
            ("files", ("part-b.xml", failed.encode(), "application/xml")),
        ],
    )

    assert response.status_code == 409
    body = response.json()
    assert body["code"] == "result_identity_collision"
    assert body["message"] == "测试结果导入包含冲突的测试标识"
    assert body["diagnostics"]["received"] == 2
    assert body["diagnostics"]["collisions"] == 1
    collision = body["collisions"][0]
    assert collision["result_key"] == "AuthTest::test_login"
    assert collision["iteration"] == 0
    assert "status" in collision["differing_fields"]
    assert {source for variant in collision["variants"] for source in variant["sources"]} == {
        "part-a.xml",
        "part-b.xml",
    }
    assert session_client.get(f"/api/v1/projects/{project['id']}/runs").json()["total"] == 0


def test_json_result_push_rejects_conflict_without_writing_results(
    session_client: TestClient, project
):
    run = session_client.post(
        f"/api/v1/projects/{project['id']}/runs", json={"name": "json-collision"}
    ).json()
    payload = [
        {
            "name": "test_login",
            "class_name": "AuthTest",
            "node_id": "auth::test_login",
            "status": "passed",
        },
        {
            "name": "test_login",
            "class_name": "AuthTest",
            "node_id": "auth::test_login",
            "status": "failed",
            "message": "bad",
        },
    ]

    response = session_client.post(f"/api/v1/runs/{run['id']}/results", json=payload)

    assert response.status_code == 409
    body = response.json()
    assert body["code"] == "result_identity_collision"
    assert body["collisions"][0]["result_key"] == "auth::test_login"
    assert body["collisions"][0]["variants"][0]["sources"] == ["results[0]"]
    assert body["collisions"][0]["variants"][1]["sources"] == ["results[1]"]
    assert session_client.get(f"/api/v1/runs/{run['id']}/results").json()["total"] == 0
    assert session_client.get(f"/api/v1/runs/{run['id']}").json()["status"] == "OPEN"


def test_json_result_push_keeps_distinct_iterations(
    session_client: TestClient, project
):
    run = session_client.post(
        f"/api/v1/projects/{project['id']}/runs", json={"name": "distinct-iterations"}
    ).json()
    payload = [
        {
            "name": "test_retry",
            "class_name": "AuthTest",
            "node_id": "auth::test_retry",
            "status": "failed",
            "iteration": 0,
        },
        {
            "name": "test_retry",
            "class_name": "AuthTest",
            "node_id": "auth::test_retry",
            "status": "passed",
            "iteration": 1,
        },
    ]

    response = session_client.post(f"/api/v1/runs/{run['id']}/results", json=payload)

    assert response.status_code == 200, response.text
    assert response.json()["diagnostics"]["unique_identities"] == 2
    assert response.json()["diagnostics"]["collisions"] == 0
    assert session_client.get(f"/api/v1/runs/{run['id']}/results").json()["total"] == 2


def test_pass_rate_excludes_skipped_consistently(session_client, project):
    empty = session_client.post(f"/api/v1/projects/{project['id']}/runs", json={"name": "empty"}).json()
    assert session_client.get(f"/api/v1/runs/{empty['id']}/summary").json()["pass_rate"] == 0.0
    samples = [
        ('<testcase name="pass"/><testcase name="skip"><skipped/></testcase>', 100.0),
        ('<testcase name="skip"><skipped/></testcase>', 0.0),
        ('<testcase name="pass"/><testcase name="error"><error/></testcase><testcase name="skip"><skipped/></testcase>', 50.0),
    ]
    for index, (cases, expected) in enumerate(samples):
        imported = _upload(session_client, project["id"], xml=f'<testsuite name="suite">{cases}</testsuite>', name=f"rate-{index}")
        assert imported.status_code == 200, imported.text
        run_id = imported.json()["run_id"]
        assert imported.json()["summary"]["pass_rate"] == expected
        assert session_client.get(f"/api/v1/runs/{run_id}/summary").json()["pass_rate"] == expected
        listing = session_client.get(f"/projects/{project['id']}/runs")
        assert next(item["pass_rate"] for item in listing.context["runs"] if item["run"].id == run_id) == expected
        assert session_client.get(f"/runs/{run_id}").context["summary"].pass_rate == expected


def test_json_result_push_and_run_crud(session_client: TestClient, project):
    created = session_client.post(
        f"/api/v1/projects/{project['id']}/runs",
        json={"name": "manual-run", "product_version": " 0.4.0 ", "metadata": {"source": "api"}},
    )
    assert created.status_code == 201
    assert created.json()["product_version"] == "0.4.0"
    run_id = created.json()["id"]
    assert created.json()["status"] == "OPEN"
    version_updated = session_client.patch(
        f"/api/v1/runs/{run_id}", json={"product_version": "0.4.1"}
    )
    assert version_updated.status_code == 200
    assert version_updated.json()["product_version"] == "0.4.1"

    payload = [
        {
            "name": "test_api_ok",
            "status": "passed",
            "class_name": "ApiTest",
            "node_id": "api::ApiTest::test_api_ok",
            "duration_ms": 120,
        },
        {
            "name": "test_api_fail",
            "status": "failed",
            "class_name": "ApiTest",
            "message": "boom",
            "system_err": "stack",
        },
    ]
    pushed = session_client.post(f"/api/v1/runs/{run_id}/results", json=payload)
    assert pushed.status_code == 200, pushed.text
    assert pushed.json()["imported"] == 2

    pushed_again = session_client.post(f"/api/v1/runs/{run_id}/results", json=payload[:1] + [{**payload[1], "status": "passed", "message": None}])
    assert pushed_again.json()["updated"] == 2
    summary = session_client.get(f"/api/v1/runs/{run_id}/summary").json()
    assert summary["total"] == 2
    assert summary["passed"] == 2
    assert summary["failed"] == 0

    completed = session_client.post(f"/api/v1/runs/{run_id}/complete")
    assert completed.status_code == 200
    assert completed.json()["status"] == "COMPLETED"

    runs = session_client.get(f"/api/v1/projects/{project['id']}/runs").json()
    assert runs["total"] == 1
    assert runs["items"][0]["id"] == run_id

    assert session_client.delete(f"/api/v1/runs/{run_id}").status_code == 200
    assert session_client.get(f"/api/v1/runs/{run_id}").status_code == 404



def test_manual_run_case_snapshot_defaults_to_all_and_supports_selection(
    session_client: TestClient, project
):
    project_id = project["id"]
    created_ids = []
    for name in ("Case A", "Case B", "Case C"):
        response = session_client.post(
            f"/api/v1/projects/{project_id}/cases",
            json={"name": name, "class_name": "ManualTest"},
        )
        assert response.status_code == 201, response.text
        created_ids.append(response.json()["id"])

    default_run = session_client.post(
        f"/api/v1/projects/{project_id}/runs", json={"name": "all-cases-run"}
    )
    assert default_run.status_code == 201, default_run.text
    default_metadata = default_run.json()["metadata"]
    assert default_metadata["selected_case_ids"] == created_ids

    selected_run = session_client.post(
        f"/api/v1/projects/{project_id}/runs",
        json={"name": "selected-cases-run", "selected_case_ids": [created_ids[2], created_ids[0]]},
    )
    assert selected_run.status_code == 201, selected_run.text
    assert selected_run.json()["metadata"]["selected_case_ids"] == [created_ids[2], created_ids[0]]

    invalid = session_client.post(
        f"/api/v1/projects/{project_id}/runs",
        json={"name": "invalid-selection", "selected_case_ids": [999999]},
    )
    assert invalid.status_code == 400

    updated = session_client.patch(
        f"/api/v1/runs/{selected_run.json()['id']}",
        json={"selected_case_ids": [created_ids[1]]},
    )
    assert updated.status_code == 200
    assert updated.json()["metadata"]["selected_case_ids"] == [created_ids[1]]

    detail = session_client.get(f"/runs/{selected_run.json()['id']}")
    assert detail.status_code == 200
    assert "Case B" in detail.text
    assert "已选择用例" in detail.text

    missing_name = _upload(session_client, project["id"])
    assert missing_name.status_code == 400

    bad_xml = _upload(session_client, project["id"], name="bad", xml="<not-xml")
    assert bad_xml.status_code == 400

    empty = _upload(
        session_client, project["id"], name="empty", xml='<testsuite name="s"></testsuite>'
    )
    assert empty.status_code == 400


def test_web_pages_and_login_flow(app, session_client: TestClient, project):
    home = session_client.get("/")
    assert home.status_code == 200
    assert "HyperFileLens" in home.text

    project_page = session_client.get(f"/projects/{project['id']}")
    assert project_page.status_code == 200
    assert "导入 JUnit 结果" in project_page.text

    imported = _upload(session_client, project["id"], name="page-run")
    run_id = imported.json()["run_id"]
    run_page = session_client.get(f"/runs/{run_id}")
    assert run_page.status_code == 200
    assert "page-run" in run_page.text
    assert "test_failure" in run_page.text

    tokens_page = session_client.get("/tokens")
    assert tokens_page.status_code == 200

    anonymous = TestClient(app)
    assert anonymous.get("/", follow_redirects=False).status_code == 303
    login_page = anonymous.get("/login")
    assert login_page.status_code == 200
    assert "登录" in login_page.text
