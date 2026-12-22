from __future__ import annotations

import ast
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from string import Formatter

import pytest
from jinja2 import nodes
from starlette.requests import Request

from testdataflow.i18n import (
    API_MESSAGES, LOCALES_DIR, VALIDATION_MESSAGES, english_messages,
    get_language, translate,
)
from testdataflow.web import templates

from .conftest import SAMPLE_JUNIT


class PageText(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.hidden = False
        self.text = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden = True

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.hidden = False

    def handle_data(self, data):
        if not self.hidden:
            self.text.append(data)


def test_catalogs_cover_messages_and_preserve_placeholders():
    messages = english_messages()
    assert len(messages) > 300
    formatter = Formatter()
    seen = {}
    for path in LOCALES_DIR.glob("*.json"):
        for key, value in json.loads(path.read_text(encoding="utf-8")).items():
            assert isinstance(value, str) and value
            assert key not in seen or seen[key] == value
            seen[key] = value
            fields = lambda text: {field for _, field, _, _ in formatter.parse(text) if field}
            assert fields(key) == fields(value), (path.name, key)
    sources = list(Path(templates.env.loader.searchpath[0]).glob("*.html"))
    sources.append(LOCALES_DIR.parents[1] / "static" / "app.js")
    for path in sources:
        source = path.read_text(encoding="utf-8")
        if path.suffix == ".html":
            for call in templates.env.parse(source).find_all(nodes.Call):
                if isinstance(call.node, nodes.Name) and call.node.name == "_" and call.args:
                    if isinstance(call.args[0], nodes.Const):
                        assert call.args[0].value in messages, (path.name, call.args[0].value)
        for match in re.finditer(r"TDF\.t\(\s*('(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\")", source):
            key = ast.literal_eval(match.group(1))
            assert key in messages, (path.name, key)
    assert set(API_MESSAGES.values()) <= messages.keys()
    assert set(VALIDATION_MESSAGES.values()) <= messages.keys()
    assert translate("共 {count} 条用例", "en", count=1) == "1 test cases"
    assert translate("用户内容 <script>{name}</script>", "en") == "用户内容 <script>{name}</script>"


@pytest.mark.parametrize("cookie,header,expected", [
    (None, "", "zh"), (None, "en-US,en;q=0.9", "en"),
    (None, "zh-TW,en;q=0.8", "zh"), (None, "fr,en;q=0.7,zh;q=0.9", "zh"),
    (None, "en;q=0,zh;q=0.5", "zh"), (None, "en;q=bad,zh", "zh"),
    (None, "fr,de;q=0.8", "zh"), ("zh", "en-US", "zh"),
    ("en", "zh-CN", "en"), ("../../invalid", "en", "en"),
    ("<script>", "xx", "zh"),
])
def test_language_negotiation(cookie, header, expected):
    headers = [(b"accept-language", header.encode())]
    if cookie:
        headers.append((b"cookie", f"tdf_language={cookie}".encode()))
    request = Request({"type": "http", "headers": headers})
    assert get_language(request) == expected


def test_login_language_and_safe_catalog(client):
    chinese = client.get("/login")
    assert '<html lang="zh-CN">' in chinese.text
    assert "欢迎回来" in "".join(PageText(chinese.text).text)
    client.cookies.set("tdf_language", "en")
    english = client.get("/login")
    assert '<html lang="en">' in english.text
    assert 'data-language-select aria-label="Language"' in english.text
    assert "Welcome back" in "".join(PageText(english.text).text)
    assert "欢迎回来" not in "".join(PageText(english.text).text)
    assert "Max-Age=31536000" in client.get("/static/app.js").text
    assert "SameSite=Lax" in client.get("/static/app.js").text
    version = templates.env.globals["asset_version"]
    assert re.fullmatch(r"[0-9a-f]{12}", version)
    assert f'/static/app.js?v={version}' in english.text
    assert f'/static/style.css?v={version}' in english.text
    client.cookies.set("tdf_language", "zh")
    assert '<html lang="zh-CN">' in client.get("/login").text


@pytest.mark.parametrize("language", ["zh", "en"])
def test_all_pages_are_localized_without_translating_user_data(session_client, project, language):
    session_client.cookies.set("tdf_language", language)
    project_id = project["id"]
    case = session_client.post(f"/api/v1/projects/{project_id}/cases", json={
        "name": "保留原始用例 <img src=x onerror=alert(1)>", "folder": "中文模块/登录",
        "tags": ["中文标签"], "steps": [{"order": 1, "action": "用户自己的步骤", "expected": "自己的预期"}],
    }).json()
    imported = session_client.post(f"/api/v1/projects/{project_id}/runs/import",
        data={"name": "保留运行名称"},
        files=[("files", ("junit.xml", SAMPLE_JUNIT.encode(), "application/xml"))],
    )
    assert imported.status_code == 200
    run_id = imported.json()["run_id"]
    pages = ["/", f"/projects/{project_id}", f"/projects/{project_id}/cases",
             f"/projects/{project_id}/cases?folder=__none__&automated=&q=missing",
             f"/projects/{project_id}/cases?case={case['id']}",
             f"/projects/{project_id}/cases?new=1", f"/projects/{project_id}/runs",
             f"/runs/{run_id}", f"/runs/{run_id}?status=failed", "/tokens"]
    for url in pages:
        response = session_client.get(url)
        assert response.status_code == 200, (url, response.text[:200])
        assert response.context["language"] == language
        assert f'<html lang="{"en" if language == "en" else "zh-CN"}">' in response.text
        visible = "".join(PageText(response.text).text)
        assert ("Workspace" if language == "en" else "工作区") in visible
        if language == "en":
            assert not re.search(r"[\u4e00-\u9fff]", visible.replace("简体中文", "").replace("中文模块", "").replace("登录", "").replace("中文标签", "").replace("保留原始用例", "").replace("保留运行名称", "").replace("原始错误与截图链接", "")), url
    html = session_client.get(f"/projects/{project_id}/cases").text
    assert "保留原始用例 &lt;img" in html
    assert "中文模块/登录" in html
    assert "<img src=x onerror=alert(1)>" not in html
    results = session_client.get(f"/api/v1/runs/{run_id}/results").json()
    assert {row["status"] for row in results["items"]} == {"passed", "failed", "skipped"}
    assert "原始错误与截图链接" in session_client.get(f"/runs/{run_id}").text
    session_client.post("/api/v1/auth/logout")
    assert session_client.get("/login").context["language"] == language


@pytest.mark.parametrize("language", ["zh", "en"])
def test_api_errors_keep_details_and_add_localized_messages(session_client, project, language):
    session_client.cookies.set("tdf_language", language)
    missing = session_client.get("/api/v1/projects/99999")
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Project not found"
    assert missing.json()["message"] == ("Project not found" if language == "en" else "项目不存在")
    duplicate = session_client.post("/api/v1/projects", json={"name": "Duplicate", "key": project["key"]})
    assert duplicate.status_code == 409
    assert project["key"] in duplicate.json()["message"]
    assert ("already exists" if language == "en" else "已存在") in duplicate.json()["message"]
    folder_url = f"/api/v1/projects/{project['id']}/folders"
    invalid = session_client.post(folder_url, json={"name": "bad/name"})
    assert invalid.status_code == 422
    assert ("Module name" if language == "en" else "分类名称") in invalid.json()["message"]
    required = session_client.post("/api/v1/projects", json={})
    assert required.status_code == 422
    assert ("This field is required" if language == "en" else "此字段为必填项") in required.json()["message"]
    bad_xml = session_client.post(f"/api/v1/projects/{project['id']}/runs/import",
        data={"name": "bad-xml"}, files=[("files", ("bad.xml", b"<broken", "application/xml"))])
    assert bad_xml.status_code == 400
    assert ("Unable to import bad.xml" if language == "en" else "无法导入文件 bad.xml") in bad_xml.json()["message"]
    key = session_client.post("/api/v1/tokens", json={"name": "read-only", "scopes": ["read"]}).json()["token"]
    forbidden = session_client.post("/api/v1/projects", json={"name": "Forbidden"}, headers={"Authorization": f"Bearer {key}"})
    assert forbidden.status_code == 403
    assert forbidden.json()["message"] == ("API key is missing the write scope" if language == "en" else "API Key 缺少 write 权限")
    session_client.post("/api/v1/auth/logout")
    anonymous = session_client.get("/api/v1/projects")
    assert anonymous.status_code == 401
    assert anonymous.headers["www-authenticate"] == "Bearer"
    assert anonymous.json()["detail"] == "Not authenticated"
    assert anonymous.json()["message"] == ("Please log in first" if language == "en" else "请先登录")


def test_language_selection_is_request_scoped(client):
    from fastapi.testclient import TestClient

    client.cookies.set("tdf_language", "en")
    with TestClient(client.app) as other:
        other.cookies.set("tdf_language", "zh")
        for _ in range(3):
            assert "Welcome back" in client.get("/login").text
            assert "欢迎回来" in other.get("/login").text
