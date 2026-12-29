from __future__ import annotations

from itertools import product
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient

from testdataflow.models import Case, TestRun as Run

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
        data={"name": "Enterprise--0.3.26-Scheduled-20261221", "product_version": "0.3.26"},
        files=[("files", ("junit.xml", SAMPLE_JUNIT.encode(), "application/xml"))],
    )
    assert imported.status_code == 200, imported.text
    run_id = imported.json()["run_id"]
    newer_import = session_client.post(
        f"/api/v1/projects/{project_id}/runs/import",
        data={"name": "Enterprise--0.3.27-Scheduled-20261222", "product_version": "0.3.27"},
        files=[("files", ("junit-latest.xml", SAMPLE_JUNIT.encode(), "application/xml"))],
    )
    assert newer_import.status_code == 200, newer_import.text
    newer_run_id = newer_import.json()["run_id"]

    pages = [
        "/",
        f"/projects/{project_id}",
        f"/projects/{project_id}/cases",
        f"/projects/{project_id}/cases?folder=Operations%2FEvents",
        f"/projects/{project_id}/cases?case={case['id']}",
        f"/projects/{project_id}/cases?new=1",
        f"/projects/{project_id}/cases?tag=autotest&automated=true&q=Total",
        f"/projects/{project_id}/runs",
        f"/projects/{project_id}/quality",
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
    assert '<select id="case-automated">' in cases_page
    assert "执行类型" in cases_page
    assert "仅用于分类和筛选，不影响执行类型" in cases_page
    assert "标记为自动化用例" not in cases_page
    assert '<dialog class="case-drawer" id="case-drawer"' in cases_page
    assert 'aria-labelledby="case-title" data-managed-close' in cases_page
    assert 'id="case-cancel-btn"' in cases_page
    assert 'id="detail-placeholder"' not in cases_page
    assert 'aria-label="新建模块"' in cases_page
    assert '<select id="case-folder">' in cases_page
    assert 'id="case-module"' not in cases_page
    assert '所属模块' in cases_page
    assert 'data-delete-folder=' in cases_page
    assert 'aria-expanded="false"' in cases_page
    assert 'id="folder-create-form"' in cases_page
    active_folder = session_client.get(
        f"/projects/{project_id}/cases", params={"folder": "Operations/Events"}
    )
    assert 'aria-expanded="true"' in active_folder.text
    assert active_folder.context["page_size"] == 10

    runs_page = session_client.get(f"/projects/{project_id}/runs").text
    assert "Enterprise--0.3.26-Scheduled-20261221" in runs_page
    assert "版本 0.3.26" in runs_page
    assert 'name="product_version"' in runs_page
    assert "66.67%" in runs_page

    quality_page = session_client.get(f"/projects/{project_id}/quality")
    assert quality_page.status_code == 200
    assert "质量看板" in quality_page.text
    assert "通过率趋势" in quality_page.text
    assert "版本质量汇总" in quality_page.text
    assert "0.3.26" in quality_page.text
    assert "0.3.27" in quality_page.text
    assert "66.67%" in quality_page.text
    assert quality_page.context["run_records"][0]["run"].id == newer_run_id
    assert len(quality_page.context["run_records"]) == 1
    assert quality_page.context["selected_version"] == "0.3.27"
    assert [series["version"] for series in quality_page.context["chart_series"]] == ["0.3.27"]
    assert 'class="quality-chart-crosshair"' in quality_page.text
    assert 'class="quality-chart-tooltip"' in quality_page.text
    assert 'data-run-url="/runs/' in quality_page.text
    assert 'class="quality-run-chip' in quality_page.text
    assert "chart-threshold-line" in quality_page.text
    assert 'class="run-number"' in quality_page.text
    assert "chart-date-label" in quality_page.text
    filtered_quality = session_client.get(
        f"/projects/{project_id}/quality", params={"product_version": "0.3.26"}
    )
    assert filtered_quality.status_code == 200
    assert filtered_quality.context["selected_version"] == "0.3.26"
    assert [series["version"] for series in filtered_quality.context["chart_series"]] == ["0.3.26"]
    all_versions_quality = session_client.get(
        f"/projects/{project_id}/quality", params={"product_version": "__all__"}
    )
    assert all_versions_quality.status_code == 200
    assert all_versions_quality.context["selected_version"] == "__all__"
    assert all_versions_quality.context["run_records"][0]["run"].id == newer_run_id
    assert all_versions_quality.context["run_records"][-1]["run"].id == run_id
    assert {series["version"] for series in all_versions_quality.context["chart_series"]} == {
        "0.3.26",
        "0.3.27",
    }

    run_page = session_client.get(f"/runs/{run_id}").text
    assert "test_failure" in run_page
    assert "版本 0.3.26" in run_page
    assert 'value="0.3.26"' in run_page
    assert "按类分布" in run_page
    assert "EventsTest" in run_page


def test_ci_integration_guide_is_project_scoped_and_linked(session_client: TestClient, project):
    project_id = project["id"]
    runs_page = session_client.get(f"/projects/{project_id}/runs")
    assert runs_page.status_code == 200
    assert f"/projects/{project_id}/integrations" in runs_page.text
    assert "手工新建、导入已有报告，或配置 CI 自动上报" in runs_page.text
    assert "CI 接入说明" in runs_page.text

    guide = session_client.get(f"/projects/{project_id}/integrations")
    assert guide.status_code == 200
    assert f"/api/v1/projects/{project_id}/runs/import" in guide.text
    assert f"data-copy-url=\"/api/v1/projects/{project_id}/runs/import\"" in guide.text
    assert 'class="integration-quickstart"' in guide.text
    assert 'class="integration-project-id"' in guide.text
    assert "window.location.origin" in guide.text
    assert "http://testserver/api/v1/projects/" not in guide.text
    for text in (
        "Jenkins",
        "GitLab CI",
        "GitHub Actions",
        "TDF_PROJECT_ID",
        "product_version",
        "files=@test-results/junit.xml",
        "after_script",
        "always()",
    ):
        assert text in guide.text

    tokens_page = session_client.get("/tokens")
    assert f"/projects/{project_id}/integrations" in tokens_page.text


def test_runs_without_product_version_are_marked_as_unspecified(
    session_client: TestClient, project
):
    run = session_client.post(
        f"/api/v1/projects/{project['id']}/runs", json={"name": "legacy-run"}
    ).json()
    listing = session_client.get(f"/projects/{project['id']}/runs").text
    detail = session_client.get(f"/runs/{run['id']}").text
    assert "未指定版本" in listing
    assert "未指定版本" in detail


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


@pytest.mark.parametrize("section,default_size", [("cases", 10), ("runs", 5)])
def test_page_size_options_and_pagination(session_client, project, section, default_size):
    project_id = project["id"]
    with session_client.app.state.db.SessionLocal() as db:
        db.add_all([
            Case(project_id=project_id, name=f"Pagination {i}", identifier=f"pagination-{i}")
            if section == "cases"
            else Run(project_id=project_id, name=f"Pagination {i}")
            for i in range(105)
        ])
        db.commit()

    url = f"/projects/{project_id}/{section}"
    default_page = session_client.get(url)
    assert default_page.context["page_size"] == default_size
    assert len(default_page.context[section]) == default_size
    sizes = (5, 10, 20, 30, 50, 100) if section == "runs" else (10, 20, 30, 50, 100)
    for size in sizes:
        response = session_client.get(url, params={"page_size": size, "q": "Pagination"})
        assert response.status_code == 200
        context = response.context
        assert len(context[section]) == size
        assert context["pages"] == (105 + size - 1) // size
        assert f"page_size={size}" in context["next_url"]
        assert "q=Pagination" in context["next_url"]
        assert f'value="{size}" selected' in response.text
        second = session_client.get(context["next_url"])
        assert len(second.context[section]) == min(size, 105 - size)
        assert f"page_size={size}" in second.context["prev_url"]

    last = session_client.get(url, params={"page_size": 100, "page": 99})
    assert last.context["page"] == 2
    assert len(last.context[section]) == 5
    empty = session_client.get(url, params={"page_size": 10, "q": "not-found"})
    assert empty.context["total"] == 0
    assert 'aria-label="每页条数"' in empty.text
    for invalid in (0, 25, 101, "bad"):
        assert session_client.get(url, params={"page_size": invalid}).status_code == 422


def test_case_page_size_preserves_filters(session_client, project):
    url = f"/projects/{project['id']}/cases"
    response = session_client.get(url, params={
        "page_size": 50, "q": "Events", "tag": "smoke",
        "automated": "false", "folder": "Operations/Events",
    })
    assert response.status_code == 200
    assert response.context["base_params"] == {
        "page_size": 50, "q": "Events", "tag": "smoke",
        "automated": "false", "folder": "Operations/Events",
    }
    for name, value in response.context["base_params"].items():
        assert f'name="{name}" value="{value}"' in response.text


def test_case_filter_combinations_accept_empty_type_and_preserve_navigation(session_client, project):
    project_id = project["id"]
    rows = []
    for index, (folder, automated, tag) in enumerate(product(
        (None, "Operations/Events", "Operations/Alerts"), (True, False), ("smoke", "regression")
    )):
        response = session_client.post(f"/api/v1/projects/{project_id}/cases", json={
            "name": f"Match {index}", "folder": folder, "automated": automated, "tags": [tag],
        })
        assert response.status_code == 201
        rows.append(response.json())

    url = f"/projects/{project_id}/cases"
    for folder, tag, automated, q in product(
        ("", "Operations", "Operations/Events", "__none__"),
        ("", "smoke", "regression"), ("", "true", "false"), ("", "Match", "missing"),
    ):
        params = {"folder": folder, "tag": tag, "automated": automated, "q": q, "page_size": 100}
        response = session_client.get(url, params=params)
        assert response.status_code == 200, (params, response.text)
        expected = [row for row in rows if
            (not folder or (row["folder_path"] is None if folder == "__none__" else
             row["folder_path"] and (row["folder_path"] == folder or row["folder_path"].startswith(folder + "/"))))
            and (not tag or tag in row["tags"])
            and (not automated or row["automated"] == (automated == "true"))
            and (not q or q in row["name"])
        ]
        assert response.context["total"] == len(expected), params
        assert {row.id for row in response.context["cases"]} == {row["id"] for row in expected}, params
        assert response.context["filter_automated"] == automated

    filtered = session_client.get(url, params={
        "folder": "Operations/Events", "tag": "smoke", "automated": "false", "q": "Match", "page": 2,
    })
    for folder in (None, "Operations", "Operations/Alerts", "__none__"):
        link = filtered.context["folder_url"](folder)
        values = parse_qs(urlparse(link).query)
        assert values["tag"] == ["smoke"]
        assert values["automated"] == ["false"]
        assert values["q"] == ["Match"]
        assert values.get("folder") == ([folder] if folder else None)
        assert "page" not in values
        assert session_client.get(link).status_code == 200
    assert session_client.get(url, params={"automated": "invalid"}).status_code == 422
