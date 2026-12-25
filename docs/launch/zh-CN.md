# TestDataFlow：一个可自托管的轻量测试数据中心（Apache-2.0）

> 文章类型：项目发布 / 开源工具
> 适合渠道：掘金、知乎、博客园、微信公众号
> 仓库：https://github.com/jialiangbao/testdataflow
> Release：https://github.com/jialiangbao/testdataflow/releases/tag/v0.1.0
> 许可证：Apache License 2.0

## 标题备选

- TestDataFlow：一个可自托管的轻量测试数据中心（Apache-2.0）
- 用 FastAPI + SQLite 做了一个轻量测试数据中心，一条 Docker 命令启动
- 手工用例、JUnit 结果和 CI 报告放在一个工作区里：TestDataFlow v0.1.0 发布

## 正文

做测试平台时经常遇到一个很具体的问题：手工用例在文档或表格里，自动化结果散落在 Jenkins、pytest 日志、Allure 报告和聊天记录里。团队真正想查一件事时，要跨好几个系统拼接信息：

- 这个项目现在有多少手工用例和自动化用例？
- 最近一次运行有多少通过、失败、跳过？
- 失败的堆栈和标准输出在哪里？
- 自动化报告能否直接回传，而不要求先建立完整的用例映射？
- 为了收集这些数据，是否一定要维护 PostgreSQL、Elasticsearch、消息队列和多个微服务？

TestDataFlow 是为这个场景做的轻量方案。它是一个可自托管的**测试数据中心**，把项目、模块化用例库、手动测试运行、JUnit/JSON 执行结果和通过率分析集中到一个应用里，默认只需要一个 Python 进程和 SQLite。

项目已经以 Apache-2.0 开源，并发布了 v0.1.0：

- GitHub：https://github.com/jialiangbao/testdataflow
- Release：https://github.com/jialiangbao/testdataflow/releases/tag/v0.1.0

## 它解决什么问题

### 1. 手工用例和自动化结果放在一起

用例库支持多级模块、标签、优先级、前置条件、操作步骤和预期结果。用例的“执行类型”与普通标签独立，手工和自动化用例可以分开统计。

自动化侧不需要先建立用例映射：JUnit XML 可以直接导入测试运行，也可以调用 REST API 批量写入 JSON。结果按 `result_key + iteration` 幂等更新，重复导入或追加报告不会产生重复记录。

![TestDataFlow 项目概览](https://github.com/jialiangbao/testdataflow/blob/main/assets/screenshots/project-overview.png?raw=true)

### 2. 结果不是一张只显示通过率的表

测试运行页面会展示：

- 通过、失败、错误、跳过统计
- 耗时和按类分布
- 失败消息、堆栈、标准输出和标准错误
- JUnit properties 和 Allure 报告链接
- 状态筛选和结果搜索

通过率明确排除跳过结果：`通过数 ÷（结果总数 - 跳过数）`。没有结果或全部跳过时显示 `0%`，不会误报为全部通过。

![TestDataFlow 运行详情](https://github.com/jialiangbao/testdataflow/blob/main/assets/screenshots/run-detail.png?raw=true)

### 3. 部署和维护尽量简单

默认使用 SQLite，一个 Docker Compose 文件即可启动：

```bash
git clone https://github.com/jialiangbao/testdataflow.git
cd testdataflow
cp .env.example .env
# 编辑 .env，至少设置强密码和随机 TDF_SECRET_KEY
docker compose up -d --build
```

v0.1.0 也已发布到 GitHub Container Registry，可以直接使用预构建镜像：

```bash
docker pull ghcr.io/jialiangbao/testdataflow:0.1.0
```

没有 Elasticsearch、消息队列或其他外部中间件依赖，适合内网、离线环境、演示环境和资源有限的小团队。

### 4. 面向自动化和 CI

Web 会话之外，TestDataFlow 提供带 `read` / `write` 权限范围的 API Key。常见接入方式包括：

- pytest 生成 JUnit XML 后通过 `/api/v1/projects/{id}/runs/import` 上传
- 自定义测试框架通过 `/api/v1/runs/{id}/results` 写入 JSON
- 通过 `/api/v1/projects/{id}/cases/bulk` 按 `identifier` 同步用例说明
- Jenkins、GitHub Actions 或其他 CI 在测试结束后上传结果

项目还提供了一个配套自动化仓库：

https://github.com/jialiangbao/autotest-testdataflow

里面包含 pytest + Playwright 独立用例、Jenkins 动态选例、同步用例、上传 JUnit/Allure 报告和版本化运行名称的完整示例。

### 5. 日常使用细节

- 简体中文 / English 切换，语言偏好持久化，覆盖页面、弹窗、校验和动态提示
- 桌面与移动端响应式布局
- 个人资料：显示名称、邮箱、密码修改，修改密码后撤销已有登录会话
- 登录页和工作区展示产品版本
- 项目、模块、用例、运行和 API Key 管理
- Docker 数据卷、健康检查接口和管理员命令行工具

![用例库界面](https://github.com/jialiangbao/testdataflow/blob/main/assets/screenshots/case-library.png?raw=true)

### 6. 内置只读 MCP Server，接入 AI Agent

TestDataFlow 现在内置了一个零额外依赖、只读的 MCP Server（`tdf-mcp`），可以直接接入 Claude Code、Claude Desktop、Cursor 等支持 MCP 的 AI 客户端：

- `get_failure_context`：一次读取运行汇总、失败/错误结果、堆栈、stdout/stderr，并匹配用例库中的相关用例
- `get_quality_trend`：按时间顺序返回通过率趋势、平均/最佳/最差运行
- `get_failure_trends`：找出最近多次运行中反复失败的测试
- 只需要 `read` 权限的 API Key，不会修改任何测试数据

配置方式：

```bash
claude mcp add testdataflow \
  -e TDF_BASE_URL=http://127.0.0.1:8000 \
  -e TDF_API_KEY=<your-read-api-key> \
  -- uv run --project /path/to/testdataflow tdf-mcp
```

完整说明见仓库 `docs/mcp.md`。这让 AI Agent 不只是“理论上能接入”，而是可以直接读取真实失败上下文并给出修复建议，也可以基于多项目测试运行做质量趋势分析。

## 和同类项目怎么选

| 项目 | 更适合的场景 |
| --- | --- |
| **TestDataFlow** | 希望快速自托管一个轻量用例与结果中心，同时管理手工用例和 JUnit/JSON 自动化结果 |
| Allure Report | 需要成熟的测试报告展示和丰富的框架适配器 |
| ReportPortal | 较大团队的自动化测试报告与分析，可以接受多服务部署和运维成本 |
| Kiwi TCMS / TestLink | 更完整的传统测试用例、计划和需求管理流程 |

TestDataFlow 不试图替代这些重型平台，也不是多租户或完整 ALM 系统。它专注的是一个更小的切入点：**部署轻、接入快、把用例和执行结果放在一个清晰可查的工作区里**。

## 技术栈与项目结构

- Python 3.12+
- FastAPI
- SQLAlchemy 2
- SQLite
- Jinja2
- Pydantic 2
- Docker Compose

后端按认证、API Key、项目、用例、运行、JUnit 解析和结果导入拆分；前端使用服务端模板与少量原生交互，不引入复杂的 Node 构建链。

## 现在可以做什么

1. 打开 GitHub 仓库了解功能、截图和 API：  
   https://github.com/jialiangbao/testdataflow
2. 拉取预构建镜像并按照 README 配置 `.env` 和数据卷启动：
   ```bash
   docker pull ghcr.io/jialiangbao/testdataflow:0.1.0
   ```
3. 在 Issues 里反馈使用场景、缺失功能或文档问题：
   https://github.com/jialiangbao/testdataflow/issues
4. 如果项目对你有帮助，欢迎点一个 Star；也欢迎 Fork 后提交 PR、CI 集成示例或文档改进。

## 写在最后

TestDataFlow 目前还是 `0.1.0`，功能会围绕真实使用反馈继续迭代。接下来计划补充更多 CI 示例、CSV 导入导出、Allure 附件归档、PostgreSQL 部署实践和更细粒度的权限能力。

如果你也在维护测试平台，或者正在找一个不依赖重基础设施的测试数据汇总工具，欢迎试用并告诉我你的场景。你的反馈会直接影响后续路线。

- GitHub：https://github.com/jialiangbao/testdataflow
- 配套自动化：https://github.com/jialiangbao/autotest-testdataflow
- 许可证：Apache-2.0

## 社交平台短文案

### 朋友圈 / 群聊

> 我用 FastAPI + SQLite 做了 TestDataFlow 轻量测试数据中心，并配套了 autotest-testdataflow 自动化项目：pytest + Playwright 用例通过 Jenkins 定时任务或手动选例执行，自动同步用例、上传 JUnit/Allure 结果并按版本留存测试数据；支持手工用例库、API Key、中英文界面和 Docker 一键部署，用例结束后自动清理生成项目。并内置只读 MCP Server（tdf-mcp），AI Agent 可直接读取失败结果、日志、用例上下文和多项目测试数据，辅助定位与修复自动化用例，并生成产品质量趋势图，形成从自动化执行、数据沉淀到 AI 分析修复的闭环。已以 Apache-2.0 开源并发布 v0.1.0，欢迎试用拍砖：
> https://github.com/jialiangbao/testdataflow
> https://github.com/jialiangbao/autotest-testdataflow

### 更短版本（适合群聊 / 评论）

> TestDataFlow + autotest-testdataflow：FastAPI + SQLite 轻量测试数据中心，配套 pytest/Playwright + Jenkins 自动化回归；统一存储手工用例、CI/定时任务 JUnit/JSON 结果，自动同步用例与上传 Allure 报告，并清理测试生成项目。内置只读 MCP Server（tdf-mcp），AI Agent 可直接读取失败上下文、辅助修复自动化用例，汇总多项目数据生成产品质量趋势图。Apache-2.0 开源，v0.1.0 已发布，欢迎试用：
> https://github.com/jialiangbao/testdataflow
> https://github.com/jialiangbao/autotest-testdataflow

### 掘金/知乎评论区

> 项目定位是轻量自托管：不依赖 Elasticsearch/消息队列，重点解决“手工用例 + 自动化结果统一查看”和 CI 快速回传。如果大家有 JUnit 导入、Jenkins/GitHub Actions 集成或权限方面的需求，欢迎在 Issues 里提，我会优先根据真实场景迭代。
