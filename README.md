<div align="center">

# TestDataFlow

**简体中文** · [English](README.en.md)

[![GitHub stars](https://img.shields.io/github/stars/jialiangbao/testdataflow?style=social)](https://github.com/jialiangbao/testdataflow/stargazers)
[![GitHub forks](https://img.shields.io/github/forks/jialiangbao/testdataflow?style=social)](https://github.com/jialiangbao/testdataflow/network/members)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/jialiangbao/testdataflow/pulls)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)
[![Latest release](https://img.shields.io/github/v/release/jialiangbao/testdataflow?display_name=tag)](https://github.com/jialiangbao/testdataflow/releases)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-embedded-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Docker Compose](https://img.shields.io/badge/Docker%20Compose-ready-2496ED?logo=docker&logoColor=white)](docker-compose.yml)

**可自托管的轻量级测试数据中心**

集中管理项目、模块化用例库、手工测试运行与自动化执行结果，让人工测试和 CI 数据在一个工作区里清晰可查。

Python 3.12+ · FastAPI · SQLAlchemy · SQLite · Docker Compose

[为什么选择](#为什么选择-testdataflow) · [功能一览](#功能一览) · [界面预览](#界面预览) · [快速开始](#快速开始) · [测试运行与 CI 集成](#自动化集成与-ci-测试运行) · [同类对比](#与同类项目对比) · [API 文档](#api-文档) · [参与贡献](#参与贡献)

</div>

---

## 简介

TestDataFlow 是一个面向测试团队和独立开发者的**轻量级测试数据中心**。它把项目、用例库、手动测试运行、JUnit/JSON 执行结果、通过率分析和 API Key 管理放进一个简洁的 Web 应用里。

- 手工测试人员可以维护带前置条件、操作步骤和预期结果的用例，并按模块、标签、执行类型筛选。
- 自动化测试和 CI 流水线可以通过 REST API 导入 JUnit XML 或批量写入 JSON 结果，无需先建立用例映射。
- 默认使用 **SQLite**，一个 Python 进程加一个 Docker Compose 文件即可启动，不需要 Elasticsearch、消息队列或其他外部中间件。

> 如果你正在寻找一个可以快速在内网或 CI 环境中落地的测试用例与结果中心，而不是一套需要专职运维的重型测试平台，TestDataFlow 就是为这个场景准备的。

![TestDataFlow 项目概览：用例统计、最近测试运行和最近更新用例](assets/screenshots/project-overview.png)

## 为什么选择 TestDataFlow

| 你关心的问题 | TestDataFlow 的做法 |
| --- | --- |
| **部署成本** | 单个 FastAPI 应用 + SQLite + Docker Compose，默认无外部服务依赖，适合内网、离线环境和轻量服务器 |
| **手工与自动化统一** | 用例库维护测试步骤和预期结果；JUnit XML / JSON 结果直接进入同一套测试运行与统计视图 |
| **结果可读性** | 通过率排除跳过结果；保留失败消息、堆栈、标准输出、标准错误、JUnit properties 和 Allure 报告链接 |
| **CI 集成** | 提供 REST API、Swagger UI、ReDoc，以及 `read` / `write` 权限范围的 API Key，方便 pytest、Jenkins、GitHub Actions 等工具接入 |
| **重复执行数据** | 同一运行内按结果标识和迭代次数幂等更新，支持重复导入、追加报告和手动筛选用例 |
| **访问安全** | Web 会话认证、个人资料与密码修改、修改密码后撤销旧会话、API Key 复制和撤销、产品版本展示 |
| **团队使用体验** | 简体中文 / English 持久化切换，桌面与移动端响应式布局，覆盖页面、弹窗、校验和动态提示 |
| **代码可维护性** | Python 3.12+、FastAPI、SQLAlchemy、Jinja2、Pydantic，结构清晰，附带回归测试 |

```mermaid
flowchart LR
    U["项目与模块化用例库"] --> R["手动测试运行"]
    T["pytest / Playwright / Jenkins"] --> J["JUnit XML / JSON"]
    J --> API["TestDataFlow REST API"]
    API --> E["测试运行与执行结果"]
    R --> E
    E --> D["通过率 / 失败定位 / 日志 / Allure 报告链接"]
```

## 功能一览

| 能力 | 说明 |
| --- | --- |
| 项目工作区 | 项目创建、编辑、删除，展示用例总数、自动化与手工用例细分、运行数量和最近运行 |
| 模块化用例库 | 多级模块树、展开与收起、模块增删，按模块、标签、执行类型和关键词组合筛选 |
| 用例编辑 | 右侧抽屉式编辑，维护前置条件、步骤、预期结果、优先级与标签，关闭前提示未保存修改 |
| 执行类型 | 手工与自动化独立管理，普通标签不会改变执行类型 |
| 手动测试运行 | 默认选择项目全部用例，也可搜索并勾选子集，运行保留所选用例 ID 快照 |
| 自动化结果接入 | 项目级 CI 接入说明，支持 Jenkins、GitLab CI、GitHub Actions 与通用 API；导入一份或多份 JUnit XML，或批量写入 JSON 结果，并将产品版本作为运行字段保存 |
| 质量看板 | 按产品版本筛选质量数据，查看通过率趋势、版本质量汇总、重复失败聚合和可核对的运行明细 |
| 幂等更新 | 同一运行中的相同结果按标识与迭代次数更新，支持重复导入和追加结果 |
| 结果分析 | 通过、失败、错误、跳过统计，支持耗时、按类分布、状态筛选和关键词搜索 |
| 执行证据 | 保留失败信息、堆栈、标准输出、标准错误、JUnit properties 与 Allure 报告链接 |
| 访问管理 | 用户登录、会话认证、带 `read` / `write` 权限范围的 API Key，支持复制与撤销 |
| 个人资料与安全 | 修改显示名称、邮箱和密码；修改密码后撤销已有登录会话；登录页和工作区展示产品版本 |
| 中英双语与响应式 | 登录页与工作区可切换简体中文、English；适配桌面和手机屏幕，自动保存语言偏好 |
| AI Agent 集成 | 内置只读 MCP Server（`tdf-mcp`），让 AI 客户端读取失败结果、日志、匹配用例和质量趋势 |
| 部署与运维 | Docker Compose、持久化数据卷、健康检查接口、管理员命令行工具 |

### 统计口径

- **用例总数 = 自动化用例数 + 手工用例数**。
- **通过率 = 通过数 ÷（结果总数 − 跳过数）× 100%**，失败与错误均计入分母。
- 没有执行结果或全部跳过时，通过率显示为 `0%`，不视为全部通过。
- 删除模块及其子模块会保留用例，将它们移到“未分配模块”。

## 界面预览

> 以下截图来自本地独立演示环境，项目、用例与执行结果均为虚构数据，不包含实际业务数据或完整 API Key。点击图片可查看原图。英文界面截图见 [English README](README.en.md#screenshots)。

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

### 方式一：预构建 Docker 镜像（最快）

需要 Docker Engine。镜像发布在 GitHub Container Registry：

```bash
git clone https://github.com/jialiangbao/testdataflow.git
cd testdataflow
cp .env.example .env
# 编辑 .env，至少设置 TDF_SECRET_KEY 和 TDF_ADMIN_PASSWORD

docker run -d --name testdataflow \
  --restart unless-stopped \
  --env-file .env \
  -p 8000:8000 \
  -e TDF_DATABASE_URL=sqlite:////app/data/testdataflow.db \
  -e TDF_HOST=0.0.0.0 \
  -e TDF_PORT=8000 \
  -v tdf_data:/app/data \
  ghcr.io/jialiangbao/testdataflow:0.3.0
```

打开 **http://127.0.0.1:8000**，使用 `.env` 中配置的管理员账号登录。

> 当前文档中的预构建镜像是最新发布的 `0.3.0`。要在新镜像发布前运行 `0.3.0` 源码，请使用下方“从源码 Docker Compose 部署”方式。
>
> 也可以先执行 `docker pull ghcr.io/jialiangbao/testdataflow:0.3.0` 单独拉取镜像。升级时替换镜像标签并保留 `tdf_data` 卷即可。

### 方式二：Docker Compose 从源码构建

需要 Docker Engine 与 Docker Compose。

```bash
git clone https://github.com/jialiangbao/testdataflow.git
cd testdataflow
cp .env.example .env
```

启动前编辑 `.env`，至少修改以下配置：

```dotenv
TDF_SECRET_KEY=replace-with-a-long-random-secret
TDF_ADMIN_USERNAME=admin
TDF_ADMIN_PASSWORD=replace-with-a-strong-password
```

可用下面的命令生成随机密钥，再写入 `TDF_SECRET_KEY`：

```bash
# macOS / Linux
openssl rand -hex 32

# 或使用 Python
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

启动服务：

```bash
docker compose up -d --build

# 查看状态
docker compose ps

# 检查健康状态
curl --fail http://127.0.0.1:8000/health
```

打开 **http://127.0.0.1:8000**，使用 `.env` 中配置的管理员账号登录。

> `.env.example` 中的默认密码只用于本地体验；部署到共享网络或公网前必须替换 `TDF_SECRET_KEY` 和管理员密码。Windows 用户可以用 `Copy-Item .env.example .env` 代替 `cp`。

### 方式三：本地运行

环境要求：Python **3.12 或更高版本**、[uv](https://docs.astral.sh/uv/)、Git。

```bash
cp .env.example .env
# 编辑 .env，至少设置 TDF_SECRET_KEY 和 TDF_ADMIN_PASSWORD
uv sync --locked
uv run tdf run
```

打开 **http://127.0.0.1:8000**，使用 `.env` 中配置的管理员账号登录。

> 管理员仅在用户表为空时自动创建。已有用户后，修改环境变量不会重置其密码。

### 第一次使用

1. **创建项目**，将不同产品或测试范围的数据分开管理。
2. **建立模块**，按业务层级组织手工与自动化用例。
3. **维护用例**，填写执行类型、步骤和预期结果。
4. **创建运行或导入报告**，手动运行可选择用例，自动化运行可直接接收结果。
5. **查看结果**，按状态筛选，检查失败信息、日志和报告链接。

### 界面语言

登录页右上角、工作区侧栏底部均可切换 **简体中文 / English**。首次访问按浏览器语言选择，不支持的语言回退到中文；手动选择后通过 Cookie 保存一年，刷新、登录和退出后仍然有效。切换语言会保留当前页面及筛选参数，不会翻译或修改项目名称、用例内容、标签和执行日志。

API 的状态值、权限范围及原有错误 `detail` 保持不变，错误响应额外提供随界面语言变化的 `message`。英文翻译表位于 `src/testdataflow/locales/en/`，由服务端模板与前端脚本共享。

## 部署与运维

### 更新、日志与持久化

```bash
# 更新代码后重新构建
docker compose up -d --build

# 查看日志
docker compose logs -f testdataflow

# 查看服务状态
docker compose ps
```

Compose 使用 `tdf_data` 命名卷挂载容器内的 `/app/data`，SQLite 数据库位于 `/app/data/testdataflow.db`。Docker 通常会为卷名添加 Compose 项目前缀。

- 重建或替换容器不会删除命名卷。
- **不要执行 `docker compose down -v`，除非确定要删除持久化数据。**
- 升级前备份数据库与部署配置；备份运行中的 SQLite 数据库时，应使用 SQLite backup API，或停服后复制数据库文件。
- 网络受限时，可在 `.env` 中设置 `PYTHON_IMAGE` 和 `PIP_INDEX_URL`，使用可访问的镜像源。

### 部署安全

- 对外提供服务时，使用 HTTPS 反向代理，并限制不必要的网络访问。
- 启用 HTTPS 后，设置 `TDF_COOKIE_SECURE=true`。
- 不要提交 `.env`、数据库、备份或实际 API Key。
- **不要随意更改 `TDF_SECRET_KEY`**：更改会使已有会话失效，旧密钥的加密副本也将无法解密；API Key 哈希认证仍然有效。
- API Key 权限范围不是项目级权限隔离，不应将当前实现视为多租户访问控制系统。
- 修改与升级前备份持久化数据和必要配置。

## 自动化集成与 CI 测试运行

TestDataFlow 将手工测试和自动化执行结果放在同一个**测试运行**视图中。手工运行从项目用例库选择范围；CI 运行则由流水线上传 JUnit XML（或通过 JSON API 写入结果），无需预先建立用例映射。每个运行都可以记录被测产品版本，CI 平台、构建号、提交和分支等信息放在运行元数据中。

在项目的 **测试运行 → CI 接入说明** 页面可以查看当前项目 ID、复制导入接口完整地址，并切换通用 API、Jenkins、GitLab CI 和 GitHub Actions 示例。页面中的接口路径是相对路径；CI 中请设置自己的 `TDF_URL`，不要照抄某个部署环境的地址。

### JUnit 导入的数据模型

导入接口：`POST /api/v1/projects/{project_id}/runs/import`，需要带 `write` 权限的 API Key。使用 multipart 表单提交：

| 字段 | 必需 | 含义与建议 |
| --- | --- | --- |
| `files` | 是 | 一个或多个 JUnit XML 文件，可重复传入此字段 |
| `name` | 新建运行时是 | 测试运行名称；建议包含流水线名和构建号。同项目同名运行会被继续更新，不会自动创建新运行 |
| `run_id` | 否 | 指定已有运行时使用；与 `name` 二选一，运行必须属于当前项目 |
| `product_version` | 否 | 本次被测产品版本，作为运行的一等字段单独保存，例如 `2.4.1` |
| `metadata` | 否 | JSON 对象字符串，适合保存 `ci_provider`、`build_number`、`commit`、`branch`、`environment` 等 CI 上下文 |

运行名称用于识别一次流水线运行；`product_version` 用于按产品版本查看和统计质量；`metadata` 保存构建上下文。不要把产品版本只塞进运行名称或 metadata，否则版本筛选和趋势统计无法直接使用该字段。

JUnit 结果按测试标识和迭代次数幂等写入：重复上传会更新匹配结果；不同构建应使用新的运行名称，或明确传入目标 `run_id`。同一批导入若出现相同测试标识和迭代次数但结果内容冲突，接口返回 HTTP 409 并拒绝整批写入；内容完全相同的重复项会去重。导入响应会返回运行 ID、新增和更新数量、汇总信息及诊断计数。

### 快速导入与 API Key

登录 Web 页面，在 **API Keys** 中创建带 `write` 权限的密钥。将 API Key 保存到 CI 的 Secret/Credentials；URL、项目 ID 和产品版本可作为普通 CI Variables 配置：

```text
TDF_URL=https://<your-testdataflow-host>
TDF_PROJECT_ID=<your-project-id>
TDF_API_KEY=<store-this-as-a-secret>
PRODUCT_VERSION=<version-under-test>
RUN_NAME=<pipeline-and-build-name>
BUILD_NUMBER=<ci-build-number>
```

不要把真实 API Key 写入代码、日志或提交到仓库。以下示例均假设 JUnit 报告路径为 `test-results/junit.xml`；请按实际测试框架调整。

### 通用 API

```bash
python -m pytest --junitxml=test-results/junit.xml

curl --fail-with-body \
  "$TDF_URL/api/v1/projects/$TDF_PROJECT_ID/runs/import" \
  -H "Authorization: Bearer $TDF_API_KEY" \
  --form-string "name=${RUN_NAME}" \
  --form-string "product_version=${PRODUCT_VERSION}" \
  --form-string "metadata={\"ci_provider\":\"generic\",\"build_number\":\"${BUILD_NUMBER}\"}" \
  --form "files=@test-results/junit.xml;type=application/xml"
```

一次导入多份报告时，重复添加 `files` 字段。追加到已有运行时可用 `run_id` 代替 `name`，两者不要同时传入。

### Jenkins

将 API Key 保存为 Secret Text Credential（例如 `testdataflow-api-key`），并设置 `TDF_URL`、`TDF_PROJECT_ID` 和 `PRODUCT_VERSION`。在流水线结束阶段上传，并用 `post { always { ... } }` 尽量保留失败构建的结果：

```groovy
post {
  always {
    withCredentials([string(credentialsId: 'testdataflow-api-key', variable: 'TDF_API_KEY')]) {
      sh '''
        if [ -f test-results/junit.xml ]; then
          curl --fail-with-body \
            "$TDF_URL/api/v1/projects/$TDF_PROJECT_ID/runs/import" \
            -H "Authorization: Bearer $TDF_API_KEY" \
            --form-string "name=${JOB_NAME} #${BUILD_NUMBER}" \
            --form-string "product_version=${PRODUCT_VERSION}" \
            --form-string "metadata={\"ci_provider\":\"jenkins\",\"build_number\":\"${BUILD_NUMBER}\",\"commit\":\"${GIT_COMMIT}\"}" \
            --form "files=@test-results/junit.xml;type=application/xml"
        fi
      '''
    }
  }
}
```

### GitLab CI

将 `TDF_API_KEY` 配置为 Masked CI/CD Variable；其余变量可在项目或群组 Variables 中配置。`after_script` 中先检查报告文件是否存在：

```yaml
after_script:
  - |
    if [ -f test-results/junit.xml ]; then
      curl --fail-with-body \
        "$TDF_URL/api/v1/projects/$TDF_PROJECT_ID/runs/import" \
        -H "Authorization: Bearer $TDF_API_KEY" \
        --form-string "name=${CI_PROJECT_NAME} #${CI_PIPELINE_ID}" \
        --form-string "product_version=${PRODUCT_VERSION}" \
        --form-string "metadata={\"ci_provider\":\"gitlab-ci\",\"build_number\":\"${CI_PIPELINE_ID}\",\"commit\":\"${CI_COMMIT_SHA}\",\"branch\":\"${CI_COMMIT_REF_NAME}\"}" \
        --form "files=@test-results/junit.xml;type=application/xml"
    fi
```

### GitHub Actions

将 `TDF_API_KEY` 添加为 Actions Secret；将 `TDF_URL`、`TDF_PROJECT_ID` 和 `PRODUCT_VERSION` 配置为 Variables。上传步骤使用 `if: always()`，并先检查报告是否已生成：

```yaml
- name: Upload report to TestDataFlow
  if: always()
  env:
    TDF_URL: ${{ vars.TDF_URL }}
    TDF_PROJECT_ID: ${{ vars.TDF_PROJECT_ID }}
    TDF_API_KEY: ${{ secrets.TDF_API_KEY }}
    PRODUCT_VERSION: ${{ vars.PRODUCT_VERSION }}
  run: |
    if [ -f test-results/junit.xml ]; then
      curl --fail-with-body \
        "$TDF_URL/api/v1/projects/$TDF_PROJECT_ID/runs/import" \
        -H "Authorization: Bearer $TDF_API_KEY" \
        --form-string "name=${GITHUB_WORKFLOW} #${GITHUB_RUN_NUMBER}" \
        --form-string "product_version=${PRODUCT_VERSION}" \
        --form-string "metadata={\"ci_provider\":\"github-actions\",\"build_number\":\"${GITHUB_RUN_ID}\",\"commit\":\"${GITHUB_SHA}\",\"branch\":\"${GITHUB_REF_NAME}\"}" \
        --form "files=@test-results/junit.xml;type=application/xml"
    fi
```

### 直接写入 JSON 结果与同步用例库

自定义测试框架可先创建运行并设置 `product_version`，再通过 JSON API 写入结果：

```bash
curl --fail-with-body \
  "$TDF_URL/api/v1/projects/$TDF_PROJECT_ID/runs" \
  -H "Authorization: Bearer $TDF_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{"name":"nightly-main","product_version":"2.4.1","metadata":{"ci_provider":"custom","build_number":"1842"}}'
```

使用响应中的运行 ID 提交结果到 `POST /api/v1/runs/{run_id}/results`。自动化结果不要求同步用例库；如果还要维护用例说明，可调用 `POST /api/v1/projects/{project_id}/cases/bulk`，按 `identifier` 批量新增或更新。API 中的 `folder` / `folder_id` 对应界面中的**所属模块**。

### 结果标识规则与配套示例

同一运行中，结果按 `(result_key, iteration)` 更新：优先使用 JUnit properties 中的 `pytest_nodeid`；没有该属性时使用 `classname::name`。`iteration` 用于区分同一结果的不同迭代，默认值为 `0`。

仓库 [autotest-testdataflow](https://github.com/jialiangbao/autotest-testdataflow) 提供 pytest + Playwright、Jenkins 动态选择用例、用例同步、JUnit/Allure 上传和按产品版本记录测试运行的端到端示例。

## MCP Server（AI Agent 集成）

仓库内置了一个零额外依赖、只读的 MCP Server（`tdf-mcp`），让 Claude Code、Claude Desktop、Cursor 等支持 MCP 的 AI Agent 直接读取 TestDataFlow 的测试运行、失败日志和用例库，用于失败归因、自动化用例修复建议和质量趋势分析。

- 一次调用 `get_failure_context` 获取运行汇总、失败/错误结果、堆栈、stdout/stderr 和匹配到的用例
- `get_quality_trend` 按时间顺序返回通过率变化；`get_failure_trends` 找出跨运行反复失败的测试
- 只读：只需要 `read` 权限的 API Key，不会修改测试数据
- 仅用 Python 标准库实现 stdio JSON-RPC，不需要安装额外依赖

快速启动：

```bash
export TDF_BASE_URL="http://127.0.0.1:8000"
export TDF_API_KEY="<your-read-api-key>"
uv run --project /path/to/testdataflow tdf-mcp
```

接入 Claude Code：

```bash
claude mcp add testdataflow \
  -e TDF_BASE_URL=http://127.0.0.1:8000 \
  -e TDF_API_KEY=<your-read-api-key> \
  -- uv run --project /path/to/testdataflow tdf-mcp
```

之后可以直接让 AI 分析：“读取项目 1 最近一次失败运行，结合用例库给出修复建议”，或者“分析最近 10 次运行的通过率和反复失败测试”。完整工具列表、Claude Desktop 配置和安全边界见 [docs/mcp.md](docs/mcp.md)。

## 与同类项目对比

TestDataFlow 不试图替代所有重型测试平台，而是专注“**轻量自托管 + 用例与结果统一 + 快速接入 CI**”这一个切入点。

| 项目 | 定位 | 部署与使用特点 |
| --- | --- | --- |
| **TestDataFlow** | 轻量测试数据中心 | 单 Python 应用 + SQLite；手工用例库、JUnit/JSON 结果、API Key、双语和响应式界面，一条 Docker Compose 启动 |
| [Allure Report](https://github.com/allure-framework/allure2) | 测试报告可视化 | 报告展示能力强、生态成熟，通常配合测试框架适配器使用，本身不是完整的用例库与项目管理平台 |
| [ReportPortal](https://github.com/reportportal/reportportal) | 自动化测试报告与分析平台 | 功能完整、适合较大团队，通常需要多服务栈和专职运维 |
| [Kiwi TCMS](https://github.com/kiwitcms/Kiwi) | 开源测试用例管理系统 | 测试计划、用例和流程管理成熟，功能面更偏完整测试管理 |
| [TestLink](https://github.com/TestLinkOpenSourceTRMS/testlink-code) | 经典测试与需求管理系统 | 功能覆盖广，适合已有测试管理流程的团队 |

### 适用场景

- 小团队或个人开发者需要一个可自托管的测试用例与执行结果中心
- 内网、离线或受限网络环境，不希望引入多组件测试平台
- 同时存在手工测试用例和 pytest/Jenkins/自研 CI 自动化结果
- 希望快速查看通过率、失败原因、执行日志和 Allure 报告链接
- 教学、演示、外包交付或内部工具平台原型

### 不适合的场景

- 需要复杂多租户隔离、细粒度项目权限和完整审计合规
- 需要超大规模并发分析和长期海量历史数据仓库
- 需要需求、缺陷、迭代、发布全流程闭环的完整 ALM 系统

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
| `PATCH` | `/auth/me` | 修改显示名称与邮箱 |
| `POST` | `/auth/password` | 修改当前用户密码并撤销旧会话 |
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
│   ├── mcp_server.py # 只读 MCP Server（AI Agent 集成）
│   └── cli.py        # 命令行入口
├── tests/            # 回归测试
├── assets/           # README 演示截图
├── docker-compose.yml
├── Dockerfile
├── pyproject.toml
└── .env.example
```

## Roadmap

当前版本为 `0.3.0`，以下方向来自实际使用需求，欢迎在 Issues 中投票或补充：

- 增加 GitHub Actions、GitLab CI 示例模板
- 用例与结果的 CSV 导入导出
- 可选的 Allure 报告附件归档与聚合
- PostgreSQL 部署、备份和恢复实践
- 更细粒度的项目权限与审计日志

## 许可证

本项目采用 [Apache License 2.0](LICENSE) 开源。你可以自由使用、修改、分发和商用，包括闭源集成；请保留许可证和版权声明。

## 参与贡献

TestDataFlow 还处于早期发展阶段，非常欢迎各种形式的参与：

- **Star**：如果这个项目对你有帮助，点一个 Star 可以让更多测试开发和 QA 团队发现它。
- **试用与反馈**：按上面的快速开始跑起来，在 [Issues](https://github.com/jialiangbao/testdataflow/issues) 反馈问题、使用场景或文档缺口。
- **Fork 与 PR**：修复 Bug、补充 CI 集成示例、改进中英文文档、增加测试用例都非常欢迎 [提交 Pull Request](https://github.com/jialiangbao/testdataflow/pulls)。
- **分享**：把项目推荐给正在寻找轻量测试管理或 CI 结果汇总方案的团队。

提交代码前请先阅读 [CONTRIBUTING.md](CONTRIBUTING.md) 并运行 `uv run pytest -q`，同时确认没有包含实际凭据、数据库或测试业务数据。参与社区时请遵守 [行为准则](CODE_OF_CONDUCT.md)；安全漏洞请通过 [SECURITY.md](SECURITY.md) 私下报告。
