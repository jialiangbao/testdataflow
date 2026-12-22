<div align="center">

# TestDataFlow

**简体中文** · [English](README.en.md)

**轻量级测试数据中心**

集中管理测试用例、测试运行与执行结果，让人工测试和自动化测试的数据清晰可查。

Python 3.12+ · FastAPI · SQLite · Docker Compose

[功能一览](#功能一览) · [界面预览](#界面预览) · [快速开始](#快速开始) · [Docker 部署](#docker-部署) · [自动化集成](#自动化集成) · [API 文档](#api-文档)

</div>

---

## 简介

TestDataFlow 将项目、用例库、测试运行和结果汇总整合到一个简洁的工作区中。既可以维护带步骤和预期结果的手工用例，也可以接收 Jenkins、pytest 等工具生成的 JUnit 报告。

用例库用于组织和描述测试内容；执行结果可直接导入测试运行，无需先建立用例映射。适合希望统一收集测试数据、查看执行情况，同时保持部署和维护简单的团队。

```text
人工维护用例 ────────────────→ 项目与模块化用例库
                                       │
                                       └→ 手动创建运行，选择全部或部分用例

pytest / Jenkins / 其他测试工具
        │
        └── JUnit XML / JSON ──→ 测试运行 ──→ 结果明细、通过率与执行日志
```

## 功能一览

| 能力 | 说明 |
| --- | --- |
| 项目工作区 | 项目创建、编辑、删除，展示用例总数、自动化与手工用例细分、运行数量 |
| 模块化用例库 | 多级模块树、展开与收起、模块增删，按模块、标签、执行类型和关键词组合筛选 |
| 用例编辑 | 右侧抽屉式编辑，维护前置条件、步骤、预期结果、优先级与标签，关闭前提示未保存修改 |
| 执行类型 | 手工与自动化独立管理，普通标签不会改变执行类型 |
| 手动测试运行 | 默认选择项目全部用例，也可搜索并勾选子集，运行保留所选用例 ID 快照 |
| 结果接入 | 上传一份或多份 JUnit XML，或通过 API 批量写入 JSON 结果 |
| 幂等更新 | 同一运行中的相同结果按标识与迭代次数更新，支持重复导入和追加结果 |
| 结果分析 | 通过、失败、错误、跳过统计，以及耗时、按类分布和结果搜索 |
| 执行证据 | 保留失败信息、堆栈、标准输出、标准错误、JUnit properties 与 Allure 报告链接 |
| 访问管理 | 用户登录、会话认证、带 `read` / `write` 权限范围的 API Key，支持复制与撤销 |
| 中英双语 | 登录页与工作区可切换简体中文、English，覆盖页面、弹窗、动态提示和校验消息，自动保存语言偏好 |
| 部署与运维 | Docker Compose、持久化数据卷、健康检查接口与管理员命令行工具 |

### 统计口径

- **用例总数 = 自动化用例数 + 手工用例数**。
- **通过率 = 通过数 ÷（结果总数 − 跳过数）× 100%**，失败与错误均计入分母。
- 没有执行结果或全部跳过时，通过率显示为 `0%`，不视为全部通过。
- 删除模块及其子模块会保留用例，将它们移到“未分配模块”。

## 界面预览

> 以下截图来自本地独立演示环境，项目、用例与执行结果均为虚构数据，不包含实际业务数据或完整 API Key。点击图片可查看原图。

### 项目概览

集中查看用例总量、手工与自动化占比、最近测试运行及通过率。

![项目概览：用例统计、最近运行与最近更新用例](assets/screenshots/project-overview.png)

<details>
<summary><strong>项目工作区</strong> · 多项目管理与用例数量统计</summary>

维护不同产品的独立项目，快速了解每个项目的用例与运行规模。

![项目工作区：项目卡片及手工、自动化用例统计](assets/screenshots/projects.png)

</details>

<details>
<summary><strong>模块化用例库</strong> · 多级模块树与组合筛选</summary>

按业务模块组织用例，结合关键词、标签与执行类型筛选；模块层级支持展开和收起。

![用例库：可折叠模块树、标签与执行类型筛选](assets/screenshots/case-library.png)

</details>

<details>
<summary><strong>抽屉式用例编辑</strong> · 步骤与预期结果</summary>

在右侧抽屉中编辑用例，保留列表上下文；支持维护前置条件，以及添加、调整和删除执行步骤。

![用例编辑抽屉：前置条件、操作步骤与预期结果](assets/screenshots/case-editor.png)

</details>

<details>
<summary><strong>手动创建运行</strong> · 默认全选，也可搜索并选择用例</summary>

直接从项目用例库中选取本次测试范围，无需逐条添加。

![新建测试运行：用例搜索、全选与选择数量](assets/screenshots/manual-run.png)

</details>

<details>
<summary><strong>测试运行列表</strong> · 执行状态、通过率与分页</summary>

查看历史运行的结果分布，通过率计算排除跳过结果，默认每页展示 5 次运行。

![测试运行列表：状态统计、通过率与每页条数选择](assets/screenshots/test-runs.png)

</details>

<details>
<summary><strong>执行结果明细</strong> · 状态筛选与失败定位</summary>

查看结果总数、执行耗时、失败信息和按类分布，并按状态或关键词定位结果。

![运行详情：结果统计、失败信息、运行元数据与按类分布](assets/screenshots/run-detail.png)

</details>

<details>
<summary><strong>API Key 管理</strong> · 权限范围、复制与撤销</summary>

为 Jenkins、自动化脚本和报表服务分别配置访问密钥；列表仅展示前缀，完整密钥需主动复制。

![API Key 管理：权限范围、最近使用时间及复制和撤销操作](assets/screenshots/api-keys.png)

</details>

## 快速开始

### 环境要求

- Python **3.12 或更高版本**
- [uv](https://docs.astral.sh/uv/) 包管理工具
- Git

### 本地启动

```bash
git clone https://github.com/jialiangbao/testdataflow.git
cd testdataflow

cp .env.example .env
uv sync --locked
```

启动前编辑 `.env`，至少修改以下配置：

```dotenv
TDF_SECRET_KEY=replace-with-a-long-random-secret
TDF_ADMIN_USERNAME=admin
TDF_ADMIN_PASSWORD=replace-with-a-strong-password
```

可用下面的命令生成随机密钥，再写入 `TDF_SECRET_KEY`：

```bash
uv run python -c "import secrets; print(secrets.token_urlsafe(48))"
```

```bash
uv run tdf run
```

打开 **http://127.0.0.1:8000**，使用 `.env` 中配置的管理员账号登录。

> 管理员仅在用户表为空时自动创建。已有用户后，修改环境变量不会重置其密码。Windows 用户可用 `Copy-Item .env.example .env` 代替 `cp`。

### 第一次使用

1. **创建项目**，将不同产品或测试范围的数据分开管理。
2. **建立模块**，按业务层级组织手工与自动化用例。
3. **维护用例**，填写执行类型、步骤和预期结果。
4. **创建运行或导入报告**，手动运行可选择用例，自动化运行可直接接收结果。
5. **查看结果**，按状态筛选，检查失败信息、日志和报告链接。

### 界面语言

登录页右上角、工作区侧栏底部均可切换 **简体中文 / English**。首次访问按浏览器语言选择，不支持的语言回退到中文；手动选择后通过 Cookie 保存一年，刷新、登录和退出后仍然有效。切换语言会保留当前页面及筛选参数，不会翻译或修改项目名称、用例内容、标签和执行日志。

API 的状态值、权限范围及原有错误 `detail` 保持不变，错误响应额外提供随界面语言变化的 `message`。英文翻译表位于 `src/testdataflow/locales/en/`，由服务端模板与前端脚本共享。

## Docker 部署

需要 Docker Engine 与 Docker Compose。

```bash
git clone https://github.com/jialiangbao/testdataflow.git
cd testdataflow
cp .env.example .env

# 编辑 .env，设置强密码和随机 TDF_SECRET_KEY 后启动
docker compose up -d --build
```

默认访问地址为 **http://127.0.0.1:8000**。

```bash
# 查看服务状态
docker compose ps

# 查看日志
docker compose logs -f testdataflow

# 检查健康状态
curl --fail http://127.0.0.1:8000/health

# 更新代码后重新构建
docker compose up -d --build
```

### 数据持久化

Compose 使用 `tdf_data` 命名卷挂载容器内的 `/app/data`，SQLite 数据库位于 `/app/data/testdataflow.db`。Docker 通常会为卷名添加 Compose 项目前缀。

- 重建或替换容器不会删除命名卷。
- **不要执行 `docker compose down -v`，除非确定要删除持久化数据。**
- 升级前备份数据库与部署配置；备份运行中的 SQLite 数据库时，应使用 SQLite backup API，或停服后复制数据库文件。
- 网络受限时，可在 `.env` 中设置 `PYTHON_IMAGE` 和 `PIP_INDEX_URL`，使用可访问的镜像源。

## 自动化集成

### 1. 准备 API Key

登录 Web 页面，在 **API Keys** 中创建密钥，按需选择 `read` / `write` 权限。创建后自动保存，可在列表中复制；不再使用时可立即撤销。

新密钥以加密副本保存供登录用户复制，认证仍使用哈希校验。旧版仅保存哈希的密钥仍可用于认证，但无法恢复原文；需要复制时请创建新密钥替换。

在本地环境或 CI 凭据中设置：

```bash
export TDF_URL="http://127.0.0.1:8000"
export TDF_TOKEN="<your-api-key>"
```

> 不要把实际密钥写入代码或提交到仓库。下方示例假设项目 ID 为 `1`，请替换为实际项目 ID。

### 2. 生成并导入 JUnit 报告

以 pytest 为例：

```bash
python -m pytest --junitxml=test-results/junit.xml

curl --fail-with-body \
  "$TDF_URL/api/v1/projects/1/runs/import" \
  -H "Authorization: Bearer $TDF_TOKEN" \
  --form-string "name=nightly-main" \
  --form "files=@test-results/junit.xml;type=application/xml"
```

也可以追加到已有运行：

```bash
curl --fail-with-body \
  "$TDF_URL/api/v1/projects/1/runs/import" \
  -H "Authorization: Bearer $TDF_TOKEN" \
  --form-string "run_id=3" \
  --form "files=@test-results/junit.xml;type=application/xml"
```

同名运行已存在时，结果会更新到该运行。响应包含运行 ID、新增数量、更新数量和汇总信息。`files` 字段可以重复传入，以导入多份报告。

在 Jenkins 中，将密钥保存为凭据并注入环境变量，即可在测试完成后的流水线步骤中调用相同接口。即使测试失败，也应安排执行报告上传步骤。

### 3. 按需同步用例库

自动化结果可以直接导入；如果还需要在用例库中维护测试说明，可按 `identifier` 批量新增或更新：

```bash
curl --fail-with-body \
  "$TDF_URL/api/v1/projects/1/cases/bulk" \
  -H "Authorization: Bearer $TDF_TOKEN" \
  -H "Content-Type: application/json" \
  --data '{
    "cases": [
      {
        "identifier": "events::test_total_events",
        "name": "校验事件总数",
        "class_name": "EventsTest",
        "folder": "Operations/Events",
        "automated": true,
        "tags": ["smoke"],
        "steps": [
          {"order": 1, "action": "打开事件页面", "expected": "显示事件列表"},
          {"order": 2, "action": "检查事件总数", "expected": "总数与查询结果一致"}
        ]
      }
    ]
  }'
```

API 中的 `folder` / `folder_id` 对应界面上的**所属模块**。

### 结果标识规则

同一运行中，结果按 `(result_key, iteration)` 更新：

1. 优先使用 JUnit properties 中的 `pytest_nodeid`。
2. 没有该属性时，使用 `classname::name`。
3. `iteration` 用于区分同一结果的不同迭代，默认值为 `0`。

## API 文档

服务启动后可访问：

| 入口 | 路径 |
| --- | --- |
| Swagger UI | `/docs` |
| ReDoc | `/redoc` |
| OpenAPI Schema | `/openapi.json` |
| 健康检查 | `/health` |

业务接口统一使用 `/api/v1` 前缀。Web 会话通过 Cookie 认证，脚本通过 `Authorization: Bearer <key>` 认证。

<details>
<summary><strong>展开常用接口</strong></summary>

| 方法 | 路径（省略 `/api/v1`） | 用途 |
| --- | --- | --- |
| `POST` | `/auth/login`、`/auth/logout` | 登录、退出 |
| `GET` | `/auth/me` | 查询当前用户与权限 |
| `GET` / `POST` | `/tokens` | 列出、创建 API Key |
| `GET` | `/tokens/{id}/secret` | 登录后获取可复制的密钥，仅会话认证可用 |
| `DELETE` | `/tokens/{id}` | 撤销 API Key |
| `GET` / `POST` | `/projects` | 查询、创建项目 |
| `GET` / `PATCH` / `DELETE` | `/projects/{id}` | 查询、修改、删除项目 |
| `GET` / `POST` | `/projects/{id}/folders` | 查询、创建模块 |
| `DELETE` | `/projects/{id}/folders/{folder_id}` | 删除模块，保留用例 |
| `GET` / `POST` | `/projects/{id}/cases` | 筛选、创建用例 |
| `POST` | `/projects/{id}/cases/bulk` | 批量同步用例 |
| `GET` / `PATCH` / `DELETE` | `/cases/{id}` | 查询、修改、删除用例 |
| `GET` / `POST` | `/projects/{id}/runs` | 查询、创建运行 |
| `GET` / `PATCH` / `DELETE` | `/runs/{id}` | 查询、修改、删除运行 |
| `POST` | `/projects/{id}/runs/import` | 导入 JUnit 报告 |
| `GET` / `POST` | `/runs/{id}/results` | 查询、批量写入结果 |
| `GET` | `/runs/{id}/summary` | 查询运行汇总 |
| `POST` | `/runs/{id}/complete` | 标记运行完成 |

</details>

## 配置说明

以 `.env.example` 为配置起点：

| 变量 | 示例值 | 说明 |
| --- | --- | --- |
| `TDF_DATABASE_URL` | `sqlite:///./data/testdataflow.db` | 本地数据库地址；Compose 使用卷内的 SQLite 数据库 |
| `TDF_SECRET_KEY` | **必须替换为随机长密钥** | 用于会话签名与 API Key 加密，部署后应妥善保存并保持稳定 |
| `TDF_ADMIN_USERNAME` | `admin` | 首次启动时创建的管理员用户名 |
| `TDF_ADMIN_PASSWORD` | **必须设置强密码** | 首次启动时创建的管理员密码 |
| `TDF_SESSION_COOKIE` | `tdf_session` | 会话 Cookie 名称 |
| `TDF_SESSION_TTL_SECONDS` | `604800` | 会话有效期，单位为秒 |
| `TDF_COOKIE_SECURE` | `false` | HTTPS 部署时设为 `true` |
| `TDF_HOST` / `TDF_PORT` | `127.0.0.1` / `8000` | 本地监听地址与端口 |
| `TDF_PUBLISH_PORT` | `8000` | Compose 对外映射端口 |
| `PYTHON_IMAGE` | `python:3.12-slim` | Docker 构建基础镜像 |
| `PIP_INDEX_URL` | `https://pypi.org/simple` | Docker 构建使用的 Python 包索引 |

### 管理员命令

```bash
# 创建用户；将示例密码替换为实际强密码
uv run tdf create-user alice '<strong-password>' --role member --display-name Alice

# 重置已有用户密码
uv run tdf reset-password admin '<new-strong-password>'
```

命令中的密码是位置参数。请避免在共享终端中运行，并注意终端历史与进程参数的可见性。

### 部署安全

- 对外提供服务时，使用 HTTPS 反向代理，并限制不必要的网络访问。
- 启用 HTTPS 后，设置 `TDF_COOKIE_SECURE=true`。
- 不要提交 `.env`、数据库、备份或实际 API Key。
- **不要随意更改 `TDF_SECRET_KEY`**：更改会使已有会话失效，旧密钥的加密副本也将无法解密；API Key 哈希认证仍然有效。
- API Key 权限范围不是项目级权限隔离，不应将当前实现视为多租户访问控制系统。
- 修改与升级前备份持久化数据和必要配置。

## 开发与测试

```bash
uv sync --locked
uv run tdf run --reload
```

运行回归测试：

```bash
uv run pytest -q
```

### 项目结构

```text
.
├── src/testdataflow/
│   ├── api/          # 认证、密钥、项目、用例、运行接口
│   ├── services/     # 用例管理、结果导入与统计
│   ├── templates/    # Jinja2 页面模板
│   ├── static/       # 样式与前端交互
│   ├── locales/en/   # 共享英文翻译表
│   ├── i18n.py       # 语言选择与消息翻译
│   ├── models.py     # 数据模型
│   ├── junit.py      # JUnit XML 解析
│   ├── security.py   # 密码、会话与 API Key 处理
│   ├── web.py        # 页面路由
│   └── cli.py        # 命令行入口
├── tests/            # 回归测试
├── docker-compose.yml
├── Dockerfile
├── pyproject.toml
└── .env.example
```

欢迎通过 Issues 反馈使用问题，或提交 Pull Request 改进功能、交互与文档。提交前请运行测试，并确认没有包含实际凭据或测试业务数据。
