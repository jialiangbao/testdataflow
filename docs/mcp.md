# TestDataFlow MCP Server

TestDataFlow 内置了一个轻量、只读的 **MCP（Model Context Protocol）Server**，让 Claude Code、Claude Desktop、Cursor 等支持 MCP 的 AI Agent 直接读取测试运行结果、失败日志和用例库，用于失败归因、自动化用例修复建议和质量趋势分析。

- 零额外依赖：只用 Python 标准库实现 MCP stdio 传输和 JSON-RPC 2.0
- 只读：只需要 `read` 权限的 API Key，不会修改任何测试数据
- 面向失败分析：一次调用即可拿到失败结果、堆栈、stdout/stderr 和匹配的用例
- 面向质量趋势：按时间顺序返回通过率，以及跨运行反复失败的测试

> MCP Server 本身不调用大模型，只向 AI 客户端提供 TestDataFlow 的真实数据；推理和修复建议由 Claude 等 AI 客户端完成。

## 前置条件

1. TestDataFlow 服务已经启动，例如 `http://127.0.0.1:8000`
2. 在 TestDataFlow 的 **API Keys** 页面创建一个带 `read` 权限的 API Key（建议单独创建只读 Key，不要复用写权限 Key）
3. 本机有 Python 3.12+ 和 `uv`，或者已经安装 `testdataflow` 包

## 启动方式

设置环境变量：

```bash
export TDF_BASE_URL="http://127.0.0.1:8000"
export TDF_API_KEY="<your-read-api-key>"
```

从源码目录启动：

```bash
uv run --project /path/to/testdataflow tdf-mcp
```

等价方式：

```bash
# 直接以模块运行
PYTHONPATH=/path/to/testdataflow/src python -m testdataflow.mcp_server

# 如果已经安装 testdataflow 包
tdf-mcp
```

MCP Server 通过标准输入/输出通信，启动后不会输出普通日志；请把日志写到 stderr。可选的 `TDF_TIMEOUT` 环境变量用于设置 API 超时秒数，默认 20 秒。

> Windows 示例：`uv run --project E:\path\to\testdataflow tdf-mcp`。不要把真实 API Key 写入仓库、README 或截图。

## 接入 Claude Code

在电脑终端执行（替换项目路径和 API Key）：

```bash
claude mcp add testdataflow \
  -e TDF_BASE_URL=http://127.0.0.1:8000 \
  -e TDF_API_KEY=<your-read-api-key> \
  -- uv run --project /path/to/testdataflow tdf-mcp
```

查看是否注册成功：

```bash
claude mcp list
```

然后在 Claude Code 中直接提问，例如：

```text
读取 TestDataFlow 项目 1 的最新一次测试运行，分析失败原因，并结合用例库给出修复建议。
```

```text
分析项目 1 最近 10 次运行的通过率趋势，找出反复失败的测试，并输出一份质量趋势报告。
```

```text
帮我判断这次失败更像是产品缺陷、测试脚本问题还是环境问题，请引用具体日志和匹配到的测试用例。
```

## 接入 Claude Desktop 或其他 MCP 客户端

在 MCP 客户端配置文件中加入 stdio server。Claude Desktop 的配置文件通常位于：

- Windows：`%APPDATA%\Claude\claude_desktop_config.json`
- macOS：`~/Library/Application Support/Claude/claude_desktop_config.json`

示例配置：

```json
{
  "mcpServers": {
    "testdataflow": {
      "command": "uv",
      "args": ["run", "--project", "/path/to/testdataflow", "tdf-mcp"],
      "env": {
        "TDF_BASE_URL": "http://127.0.0.1:8000",
        "TDF_API_KEY": "<your-read-api-key>"
      }
    }
  }
}
```

如果 `testdataflow` 已通过 pip/uv 安装到环境中，也可以把 `command` 改成 `tdf-mcp`，删除 `args`。

Windows 上 `args` 中的项目路径请使用正斜杠，或确保 JSON 字符串中的反斜杠已正确转义。

## 可用工具

| 工具 | 作用 | 常用参数 |
| --- | --- | --- |
| `list_projects` | 列出项目、项目 ID、用例数、运行数和最近运行时间 | 无 |
| `list_test_runs` | 列出项目最近的测试运行 | `project_id`、`limit`、`name_contains` |
| `get_test_run` | 获取单个运行的详情、汇总和按类统计 | `run_id` |
| `list_run_results` | 查询运行结果，可按状态或关键词筛选 | `run_id`、`status`、`query`、`include_logs` |
| `get_run_failures` | 返回失败/错误结果及堆栈、stdout、stderr | `run_id`、`limit`、`max_log_chars` |
| `search_cases` | 按关键词、标签、自动化标记或模块搜索用例库 | `project_id`、`query`、`tag`、`automated`、`folder` |
| `get_case` | 获取单个用例的前置条件、步骤、预期结果和标签 | `case_id` |
| `get_failure_context` | 一次性返回运行汇总、失败结果与日志，并匹配用例库中的相关用例 | `project_id`、可选 `run_id`、`max_failures`、`include_cases` |
| `get_quality_trend` | 返回按时间排序的运行汇总、通过率趋势、平均/最佳/最差运行 | `project_id`、`run_limit` |
| `get_failure_trends` | 统计最近多次运行中反复失败的测试及最近错误信息 | `project_id`、`run_limit`、`top` |

### `get_failure_context` 的行为

这是为 AI 失败归因设计的核心工具：

1. 用 `project_id` 和可选的 `run_id` 找到目标运行；不传 `run_id` 时使用最新一次运行
2. 读取运行汇总和 `failed` / `error` 结果，返回 `message`、`content`、`system_out`、`system_err`、`properties`
3. 读取项目用例库，按 `node_id`、`identifier`、类名和用例名做启发式匹配，把相关用例的 `preconditions`、`steps` 和 `tags` 一起返回
4. 超过 `max_log_chars` 的日志会截断，避免单次响应过长

TestDataFlow 设计上**没有用例与结果的映射表**，因此 `matched_cases` 是启发式匹配结果，可能为空或匹配到同名用例，需要在结论中保留这一不确定性。

## 只读与安全边界

- MCP Server 只调用 TestDataFlow 的读取接口，不需要也不使用 `write` 权限
- API Key 只从环境变量读取，不会写入日志或返回给 AI 客户端
- 默认不返回完整日志；需要日志的工具会截断到 `max_log_chars`
- 建议让 MCP Server 只监听本机或可信网络，使用独立的只读 Key，并定期撤销不用的 Key
- 不要把真实 API Key、数据库文件或业务日志提交到 Git

## 验证与开发

运行 MCP Server 相关测试：

```bash
uv run pytest -q tests/test_mcp_server.py
```

本地手工测试 stdio 协议时，可以发送 JSON-RPC 行：

```json
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{}}}
{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"list_projects","arguments":{}}}
```

## 已知约束

- 通过率沿用 TestDataFlow 口径：排除 `skipped` 结果
- `get_failure_trends` 每次每个状态的每个运行最多读取 200 条结果，超出时会在 `truncated_results` 中说明
- MCP Server 目前使用 stdio 传输，适合本地桌面 AI 客户端；远程部署时请通过 SSH 隧道或受控网关访问
