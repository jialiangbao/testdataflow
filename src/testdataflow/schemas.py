from __future__ import annotations

from datetime import datetime
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

RESULT_STATUSES = ("passed", "failed", "error", "skipped")


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str | None = None
    display_name: str | None = None
    role: str
    is_active: bool
    created_at: datetime


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(max_length=128)
    email: str = Field(max_length=255)

    @field_validator("display_name", "email")
    @classmethod
    def strip_profile_field(cls, value: str) -> str:
        return value.strip()

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        if value and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("请输入有效的邮箱地址")
        return value


class PasswordChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(min_length=1, max_length=256, repr=False)
    new_password: str = Field(min_length=8, max_length=256, repr=False)
    confirm_password: str = Field(min_length=8, max_length=256, repr=False)


class AuthMe(BaseModel):
    user: UserOut
    scopes: list[str]
    source: Literal["session", "token"]


class TokenCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    scopes: list[Literal["read", "write"]] = ["read", "write"]


class TokenOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    name: str
    token_prefix: str
    scopes: list[str]
    created_at: datetime
    last_used_at: datetime | None = None
    revoked_at: datetime | None = None


class TokenCreated(TokenOut):
    token: str


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    key: str | None = Field(default=None, max_length=32)
    description: str | None = None


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    description: str | None = None


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    key: str
    name: str
    description: str | None = None
    created_at: datetime
    case_count: int = 0
    automated_case_count: int = 0
    manual_case_count: int = 0
    run_count: int = 0
    latest_run_at: datetime | None = None
    updated_at: datetime | None = None


class FolderCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    parent_id: int | None = Field(default=None, ge=1)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if not value or "/" in value or "\\" in value or value == "__none__":
            raise ValueError("分类名称不能为空，不能包含斜杠或使用保留名称 __none__")
        return value


class FolderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    parent_id: int | None = None
    name: str
    path: str


class StepIn(BaseModel):
    order: int = 0
    action: str = ""
    expected: str | None = None


class CaseBase(BaseModel):
    identifier: str | None = Field(default=None, max_length=512)
    name: str = Field(min_length=1, max_length=512)
    class_name: str | None = Field(default=None, max_length=512)
    module: str | None = Field(default=None, max_length=512)
    description: str | None = None
    preconditions: str | None = None
    steps: list[StepIn] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    automated: bool = False
    priority: str | None = Field(default=None, max_length=32)
    source: str | None = Field(default="manual", max_length=64)
    folder: str | None = Field(default=None, max_length=1024)
    folder_id: int | None = None

    @field_validator("tags")
    @classmethod
    def _clean_tags(cls, value: list[str]) -> list[str]:
        return [tag.strip() for tag in value if tag and tag.strip()]


class CaseCreate(CaseBase):
    pass


class CaseUpdate(BaseModel):
    identifier: str | None = Field(default=None, max_length=512)
    name: str | None = Field(default=None, min_length=1, max_length=512)
    class_name: str | None = Field(default=None, max_length=512)
    module: str | None = Field(default=None, max_length=512)
    description: str | None = None
    preconditions: str | None = None
    steps: list[StepIn] | None = None
    tags: list[str] | None = None
    automated: bool | None = None
    priority: str | None = Field(default=None, max_length=32)
    source: str | None = Field(default=None, max_length=64)
    folder: str | None = Field(default=None, max_length=1024)
    folder_id: int | None = None

    @field_validator("tags")
    @classmethod
    def _clean_tags(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return [tag.strip() for tag in value if tag and tag.strip()]


class CaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    folder_id: int | None = None
    folder_path: str | None = None
    identifier: str
    name: str
    class_name: str | None = None
    module: str | None = None
    description: str | None = None
    preconditions: str | None = None
    steps: list[StepIn] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    automated: bool
    priority: str | None = None
    source: str | None = None
    created_at: datetime
    updated_at: datetime


class CaseListOut(BaseModel):
    total: int
    items: list[CaseOut]


class CaseBulkIn(BaseModel):
    cases: list[CaseCreate]


class CaseBulkOut(BaseModel):
    created: int
    updated: int
    total: int
    ids: list[int]


class RunCreate(BaseModel):
    name: str = Field(min_length=1, max_length=512)
    run_type: str = Field(default="MANUAL", max_length=32)
    product_version: str | None = Field(default=None, max_length=128)
    note: str | None = None
    allure_url: str | None = Field(default=None, max_length=1024)
    metadata: dict = Field(default_factory=dict)
    selected_case_ids: list[int] | None = None

    @field_validator("product_version", mode="before")
    @classmethod
    def clean_product_version(cls, value: object) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("产品版本必须是文本")
        return value.strip() or None


class RunUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=512)
    product_version: str | None = Field(default=None, max_length=128)
    note: str | None = None
    allure_url: str | None = Field(default=None, max_length=1024)
    metadata: dict | None = None
    selected_case_ids: list[int] | None = None

    @field_validator("product_version", mode="before")
    @classmethod
    def clean_product_version(cls, value: object) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("产品版本必须是文本")
        return value.strip() or None


class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int
    project_id: int
    name: str
    run_type: str
    status: str
    product_version: str | None = None
    note: str | None = None
    allure_url: str | None = None
    metadata: dict = Field(
        default_factory=dict,
        validation_alias="run_metadata",
        serialization_alias="metadata",
    )
    created_at: datetime
    completed_at: datetime | None = None
    result_count: int = 0


class RunListOut(BaseModel):
    total: int
    items: list[RunOut]


class ResultOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    run_id: int
    suite_name: str | None = None
    class_name: str | None = None
    name: str
    node_id: str | None = None
    result_key: str
    status: str
    duration_ms: int
    message: str | None = None
    content: str | None = None
    system_out: str | None = None
    system_err: str | None = None
    iteration: int
    properties: dict = Field(default_factory=dict)
    executed_at: datetime | None = None


class ResultListOut(BaseModel):
    total: int
    items: list[ResultOut]


class ResultIn(BaseModel):
    name: str = Field(min_length=1, max_length=1024)
    status: Literal["passed", "failed", "error", "skipped"]
    suite_name: str | None = Field(default=None, max_length=512)
    class_name: str | None = Field(default=None, max_length=512)
    node_id: str | None = Field(default=None, max_length=1024)
    duration_ms: int = 0
    message: str | None = None
    content: str | None = None
    system_out: str | None = None
    system_err: str | None = None
    iteration: int = 0
    properties: dict[str, str] = Field(default_factory=dict)


class ClassSummary(BaseModel):
    class_name: str
    total: int
    passed: int
    failed: int
    error: int
    skipped: int


class RunSummaryOut(BaseModel):
    run_id: int
    total: int
    passed: int
    failed: int
    error: int
    skipped: int
    pass_rate: float
    duration_ms: int
    by_class: list[ClassSummary]


class ImportDiagnostics(BaseModel):
    received: int
    unique_identities: int
    duplicate_identical: int
    collisions: int
    identity_fallbacks: int


class ImportResponse(BaseModel):
    run_id: int
    run_name: str
    total: int
    imported: int
    updated: int
    summary: RunSummaryOut
    diagnostics: ImportDiagnostics
