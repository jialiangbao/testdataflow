from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from testdataflow.config import Settings
from testdataflow.main import create_app

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "adminpw"

SAMPLE_JUNIT = """<?xml version="1.0" encoding="utf-8"?>
<testsuites>
  <testsuite name="pytest" tests="4" failures="1" errors="0" skipped="1">
    <testcase classname="src.testcase.events_test.EventsTest" name="test_total_events" time="0.25">
      <properties>
        <property name="pytest_nodeid" value="src/testcase/events_test.py::EventsTest::test_total_events"/>
      </properties>
    </testcase>
    <testcase classname="src.testcase.events_test.EventsTest" name="test_failure" time="1.5">
      <failure message="assert 1 == 2">Traceback line 1</failure>
      <system-err>原始错误与截图链接</system-err>
    </testcase>
    <testcase classname="src.testcase.other.OtherTest" name="test_param[1]" time="0.1">
      <properties>
        <property name="iteration" value="1"/>
      </properties>
    </testcase>
    <testcase classname="src.testcase.other.OtherTest" name="test_skip" time="0">
      <skipped message="not ready"/>
    </testcase>
  </testsuite>
</testsuites>
"""


@pytest.fixture()
def app(tmp_path):
    settings = Settings(
        database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
        secret_key="test-secret-key-at-least-32-bytes-long!",
        admin_username=ADMIN_USERNAME,
        admin_password=ADMIN_PASSWORD,
    )
    return create_app(settings)


@pytest.fixture()
def client(app):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def session_client(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD},
    )
    assert response.status_code == 200, response.text
    return client


@pytest.fixture()
def api_headers(session_client):
    response = session_client.post(
        "/api/v1/tokens", json={"name": "pytest", "scopes": ["read", "write"]}
    )
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['token']}"}


@pytest.fixture()
def project(session_client):
    response = session_client.post(
        "/api/v1/projects",
        json={"name": "HyperFileLens", "key": "hfl", "description": "demo"},
    )
    assert response.status_code == 201, response.text
    return response.json()
