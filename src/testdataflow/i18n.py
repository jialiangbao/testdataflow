from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from fastapi import HTTPException, Request
from fastapi.exception_handlers import http_exception_handler, request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

LOCALES_DIR = Path(__file__).resolve().parent / "locales" / "en"
LANGUAGE_COOKIE = "tdf_language"
ZH_LABELS = {
    "passed": "通过", "failed": "失败", "error": "错误", "skipped": "跳过",
    "OPEN": "待执行", "COMPLETED": "已完成", "RUNNING": "执行中",
    "MANUAL": "手工", "JUNIT": "JUnit", "JSON": "JSON",
}


@lru_cache(maxsize=1)
def english_messages() -> dict[str, str]:
    messages: dict[str, str] = {}
    for path in sorted(LOCALES_DIR.glob("*.json")):
        for key, value in json.loads(path.read_text(encoding="utf-8")).items():
            if key in messages and messages[key] != value:
                raise ValueError(f"Conflicting translation: {key}")
            messages[key] = value
    return messages


def get_language(request: Request) -> str:
    preference = request.cookies.get(LANGUAGE_COOKIE)
    if preference in ("zh", "en"):
        return preference
    candidates = []
    for index, part in enumerate(request.headers.get("accept-language", "").split(",")):
        tag, *parameters = part.strip().lower().split(";")
        language = tag.split("-")[0]
        quality = 1.0
        try:
            for parameter in parameters:
                if parameter.strip().startswith("q="):
                    quality = float(parameter.strip()[2:])
        except ValueError:
            continue
        if language in ("zh", "en") and 0 < quality <= 1:
            candidates.append((quality, -index, language))
    return max(candidates)[2] if candidates else "zh"


def translate(message: str, language: str = "zh", **parameters) -> str:
    if language == "en":
        text = english_messages().get(message, message)
    else:
        text = ZH_LABELS.get(message, message)
    return text.format_map(parameters) if parameters else text


def template_context(request: Request) -> dict:
    language = get_language(request)
    return {
        "_": lambda message, **parameters: translate(message, language, **parameters),
        "language": language,
        "locale": "zh-CN" if language == "zh" else "en",
        "i18n_messages": english_messages() if language == "en" else ZH_LABELS,
    }


class LocalizedHTTPException(HTTPException):
    def __init__(
        self,
        status_code: int,
        detail: str,
        headers=None,
        *,
        message: str | None = None,
        parameters: dict | None = None,
        extra: dict | None = None,
    ):
        super().__init__(status_code=status_code, detail=detail, headers=headers)
        self.message = message or detail
        self.parameters = parameters or {}
        self.extra = extra or {}


async def localized_http_error(request: Request, exc: StarletteHTTPException):
    response = await http_exception_handler(request, exc)
    if isinstance(exc.detail, str):
        message = getattr(exc, "message", exc.detail)
        parameters = getattr(exc, "parameters", {})
        language = get_language(request)
        message = API_MESSAGES.get(message, message)
        payload = json.loads(response.body)
        payload["message"] = translate(message, language, **parameters)
        response.body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        response.headers["content-length"] = str(len(response.body))
    extra = getattr(exc, "extra", {})
    if extra:
        payload = json.loads(response.body)
        payload.update(extra)
        response.body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        response.headers["content-length"] = str(len(response.body))
    return response


VALIDATION_MESSAGES = {
    "missing": "此字段为必填项",
    "string_too_short": "至少需要 {min_length} 个字符",
    "string_too_long": "最多允许 {max_length} 个字符",
    "greater_than_equal": "数值不能小于 {ge}",
    "less_than_equal": "数值不能大于 {le}",
    "int_parsing": "请输入整数",
    "bool_parsing": "请选择有效的布尔值",
    "literal_error": "请选择有效选项",
    "json_invalid": "请求内容不是有效的 JSON",
}


async def localized_validation_error(request: Request, exc: RequestValidationError):
    response = await request_validation_exception_handler(request, exc)
    language = get_language(request)
    messages = []
    for error in exc.errors():
        if error["type"] == "value_error":
            message = error["msg"].removeprefix("Value error, ")
        else:
            message = VALIDATION_MESSAGES.get(error["type"], "请检查输入内容")
        text = translate(message, language, **error.get("ctx", {}))
        field = ".".join(str(part) for part in error["loc"] if part not in ("body", "query", "path"))
        messages.append(f"{field}: {text}" if field else text)
    payload = json.loads(response.body)
    for detail in payload.get("detail", []):
        if any("password" in str(part).lower() for part in detail.get("loc", [])):
            detail.pop("input", None)
    payload["message"] = "; ".join(messages)
    response.body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    response.headers["content-length"] = str(len(response.body))
    return response


API_MESSAGES = {
    "Invalid username or password": "用户名或密码错误",
    "Project not found": "项目不存在",
    "Case not found": "用例不存在",
    "Folder does not belong to project": "模块不属于当前项目",
    "A case with this identifier already exists": "已存在相同标识的用例",
    "父分类不属于当前项目": "父模块不属于当前项目",
    "分类路径不能超过 1024 个字符": "模块路径不能超过 1024 个字符",
    "同一层级已存在此分类": "同一层级已存在此模块",
    "分类不存在": "模块不存在",
    "Not authenticated": "请先登录",
    "Project key may only contain letters, digits, - and _": "项目标识只能包含字母、数字、连字符和下划线",
    "Only the creator or an admin can delete a project": "只有创建者或管理员可以删除项目",
    "Test run not found": "测试运行不存在",
    "metadata must be a JSON object": "元数据必须为 JSON 对象",
    "No test results found in uploaded files": "上传文件中未找到测试结果",
    "Run does not belong to this project": "测试运行不属于当前项目",
    "Provide either run_id or name for a new run": "请选择现有运行或填写新运行名称",
    "No results provided": "未提供测试结果",
    "At least one scope is required": "至少选择一项权限",
    "Token not found": "密钥不存在",
    "Cannot revoke another user's token": "不能撤销其他用户的密钥",
    "Unsupported page size": "不支持此每页条数",
    "Not Found": "页面不存在",
    "Method Not Allowed": "不支持此请求方法",
}
