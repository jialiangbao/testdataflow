# TestDataFlow

轻量级测试数据处理中心，用于替代 TestPlanIt 当前实际在用的能力：Web 登录、API Key、用例库存储、测试运行与 JUnit 结果导入。

**与 TestPlanIt 的核心区别**：不再维护“用例 ↔ 测试运行”的映射关系。测试结果直接按 JUnit 中的自然标识（`pytest_nodeid`，没有时用 `classname::name`）写入运行，无需提前登记用例、无需 `testplanit-case.json`，也不会剔除未关联的用例。用例库独立存在，供人工维护用例说明、步骤和标签。

## 当前功能

- **登录与会话**：用户名/密码登录，HMAC-SHA256 签名的 HttpOnly Cookie 会话
- **API Key**：`tdf_` 前缀令牌，`read` / `write` 权限范围，创建时仅展示一次，支持撤销
- **项目**：按项目隔离用例与测试运行
- **用例存储**：用例标识、名称、类名、目录（自动创建多级目录）、描述、前置条件、步骤、标签、是否自动化、优先级、来源等；支持单条创建/修改/删除，以及按标识批量 upsert
- **测试运行**：创建/查询/修改/删除运行；记录 Allure 链接、备注、扩展元数据
- **结果导入**：
  - `POST /api/v1/projects/{project_id}/runs/import`：multipart 上传一个或多个 JUnit XML，直接写入新运行或已有运行
  - `POST /api/v1/runs/{run_id}/results`：JSON 批量写入结果
  - 同一运行内按 `(result_key, iteration)` 幂等更新；`result_key` 优先取 `pytest_nodeid` 属性，否则取 `classname::name`
  - 保留 `system-out` / `system-err`、失败 message / 堆栈、耗时、properties、iteration
- **汇总查询**：运行汇总（总数、通过、失败、错误、跳过、通过率、耗时、按类分布）、结果筛选与搜索
- **Web 页面**：登录、项目列表、项目详情（导入、运行、用例）、运行明细、API Key 管理

## 快速开始

需要 Python 3.12+ 与 `uv`。

```bash
cd testdataflow
cp .env.example .env      # 按需修改管理员账号、密钥、数据库地址
uv sync
uv run tdf run            # 默认 http://127.0.0.1:8000
```

首次启动且用户表为空时，会用 `TDF_ADMIN_USERNAME` / `TDF_ADMIN_PASSWORD` 创建管理员账号（默认 `admin` / `admin123`，部署前务必修改）。

打开 <http://127.0.0.1:8000> 登录后即可创建项目、导入 JUnit、管理用例和 API Key。

其他命令：

```bash
uv run tdf create-user alice secret --role member --display-name Alice
uv run tdf reset-password admin new-password
```

## Docker Compose 部署

```bash
cp .env.example .env      # 修改 TDF_SECRET_KEY、TDF_ADMIN_PASSWORD 等
docker compose up -d --build
curl http://127.0.0.1:8000/health
```

数据保存在名为 `tdf_data` 的卷中（容器内 `/app/data/testdataflow.db`）。对外端口由 `.env` 中的 `TDF_PUBLISH_PORT` 控制，默认 `8000`；网络受限时可设置 `PYTHON_IMAGE` 和 `PIP_INDEX_URL` 使用镜像源。

## 环境变量

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `TDF_DATABASE_URL` | `sqlite:///./data/testdataflow.db` | SQLAlchemy 数据库地址 |
| `TDF_SECRET_KEY` | `change-me-in-production` | 会话签名密钥 |
| `TDF_ADMIN_USERNAME` | `admin` | 首次启动创建的管理员用户名 |
| `TDF_ADMIN_PASSWORD` | `admin123` | 首次启动创建的管理员密码 |
| `TDF_SESSION_COOKIE` | `tdf_session` | 会话 Cookie 名 |
| `TDF_SESSION_TTL_SECONDS` | `604800` | 会话有效期 |
| `TDF_COOKIE_SECURE` | `false` | 是否只在 HTTPS 下发送会话 Cookie |
| `TDF_HOST` / `TDF_PORT` | `127.0.0.1` / `8000` | 监听地址与端口 |

## API 概览

所有接口位于 `/api/v1`，交互式文档见 `/api/docs`。浏览器会话使用 Cookie；脚本使用 `Authorization: Bearer tdf_...`。

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/auth/login` | 登录并写入会话 Cookie |
| POST | `/auth/logout` | 退出登录 |
| GET | `/auth/me` | 当前用户及权限范围 |
| GET/POST | `/tokens` | 列出 / 创建 API Key |
| DELETE | `/tokens/{id}` | 撤销 API Key |
| GET/POST | `/projects` | 列出 / 创建项目 |
| GET/PATCH/DELETE | `/projects/{id}` | 查看 / 修改 / 删除项目 |
| GET/POST | `/projects/{id}/cases` | 查询（`q`、`tag`、`automated`、`folder`、分页）/ 创建用例 |
| POST | `/projects/{id}/cases/bulk` | 按 `identifier` 批量 upsert 用例 |
| GET | `/projects/{id}/folders` | 列出用例目录 |
| GET/PATCH/DELETE | `/cases/{id}` | 查看 / 修改 / 删除用例 |
| GET/POST | `/projects/{id}/runs` | 列出 / 创建测试运行 |
| GET/PATCH/DELETE | `/runs/{id}` | 查看 / 修改 / 删除测试运行 |
| POST | `/projects/{id}/runs/import` | 上传 JUnit XML 导入结果 |
| POST | `/runs/{id}/results` | JSON 写入结果 |
| GET | `/runs/{id}/results` | 查询运行结果（`status`、`q`、分页） |
| GET | `/runs/{id}/summary` | 运行汇总 |
| POST | `/runs/{id}/complete` | 标记运行完成 |

### 导入 JUnit 示例

```bash
curl -X POST "$TDF_URL/api/v1/projects/1/runs/import" \
  -H "Authorization: Bearer $TDF_TOKEN" \
  -F "name=Enterprise--0.3.26-Scheduled-20261221" \
  -F "files=@testplanit-results/junit.xml"
```

同名运行已存在时会把结果按标识更新进该运行；也可以传 `-F run_id=3` 追加到指定运行。响应包含 `run_id`、`imported`、`updated` 和汇总信息。

### 批量同步用例示例

```bash
curl -X POST "$TDF_URL/api/v1/projects/1/cases/bulk" \
  -H "Authorization: Bearer $TDF_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "cases": [
      {
        "class_name": "EventsTest",
        "name": "Total Events count check",
        "folder": "Operations/Events",
        "tags": ["autotest"],
        "automated": true,
        "steps": [{"order": 1, "action": "Open Events page", "expected": "Events list is visible"}]
      }
    ]
  }'
```

## 开发与测试

```bash
uv sync
uv run pytest -q
```

## 目录结构

```text
src/testdataflow/
├── api/          # /api/v1 路由：auth、tokens、projects、cases、runs
├── services/     # 用例与结果导入/汇总逻辑
├── templates/    # 服务端渲染页面
├── static/       # 样式
├── models.py     # SQLAlchemy 模型
├── junit.py      # JUnit XML 解析
├── security.py   # 密码、会话、API Key
├── web.py        # Web 页面路由
├── main.py       # create_app 工厂
└── cli.py        # tdf 命令行
tests/            # pytest 测试
```
