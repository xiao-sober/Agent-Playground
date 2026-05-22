# Agent Playground

[English](README.md)

Agent Playground 是一个本地优先、轻量级、教育向的 AI Agent 实验框架。

它把四个方向收敛在一起：

- 多 Agent 协作的特定模式
- 可读、可理解的 Agent 框架代码
- 结构化 trace 与 timeline 调试
- 模型生成 Python 代码的沙箱执行

项目刻意保持小接口：`Agent`、`ModelAdapter`、`Tool`、`Sandbox`、
`Trace`、`Run`、`ReviewTeam`。

## 这个项目是什么

当前只围绕两个纵向切片：

- **Single Agent + Python Sandbox + Trace**：让 Agent 生成 Python 代码，在隔离
  subprocess sandbox 中执行，并查看结构化 trace。
- **Generate -> Review -> Refine**：固定三 Agent 协作模式，共享同一个 trace，
  reviewer 返回结构化 JSON 决策。

它不是 RAG、长期记忆、任意 Agent 图运行时、工作流 DSL、插件市场、托管服务或
Web 控制台。

## 架构图

```mermaid
flowchart TD
    U["用户 / examples / CLI"] --> A["Agent.run(task)"]

    A --> MA["ModelAdapter"]
    FM["FakeModelAdapter"] -. 测试 .-> MA
    OA["OpenAI-compatible adapter"] -. 真实模型 .-> MA

    A --> PT["PythonTool"]
    PT --> SB["Sandbox"]
    SB --> SS["SubprocessSandbox"]
    SB --> DS["DockerSandbox"]
    PT --> OUT["ToolResult<br/>stdout / stderr / exit code / artifacts"]

    A --> TR["TraceRecorder"]
    MA --> TR
    OUT --> TR
    TR --> TJ["Trace JSON"]
    TR --> TV["Timeline / events view"]

    RT["ReviewTeam<br/>Generate -> Review -> Refine"] --> G["generator Agent"]
    RT --> R["reviewer Agent<br/>JSON decision"]
    RT --> RF["refiner Agent"]
    G --> TR
    R --> TR
    RF --> TR
```

`ReviewTeam` 是固定协作模式，只编排三个普通 `Agent`。它们共享同一个 trace，
所以模型调用、reviewer 决策、工具执行和 sandbox policy 元数据可以放在一起检查。

## 安装

包名是 `agent-playground`，代码里的导入名是 `agent_playground`。包已经发布到
PyPI：[agent-playground](https://pypi.org/project/agent-playground/)。

### 作为依赖使用

当你想在另一个 Python 项目里使用 Agent Playground 时，用这种方式安装。

如果你是从 GitHub 克隆这个仓库，并且目标是开发 Agent Playground 本身，跳过这一节，
直接看 [开发本仓库](#开发本仓库)。

```bash
# uv
uv add agent-playground

# pip
python -m pip install agent-playground
```

检查安装结果：

```bash
python -c "import agent_playground; print(agent_playground.__version__)"
```

如果你使用的镜像源还没有同步最新版，可以临时指定官方 PyPI：

```bash
# uv
uv add --index-url https://pypi.org/simple agent-playground

# pip
python -m pip install --index-url https://pypi.org/simple agent-playground
```

### 开发本仓库

当你从 GitHub 克隆仓库，并且想修改框架代码、examples、tests 或文档时，用这一节。

这种情况下不需要再安装 PyPI 上的包。下面的命令使用的是当前仓库里的本地源码。

```bash
git clone https://github.com/xiao-sober/Agent-Playground.git
cd Agent-Playground
```

在本仓库开发时，`uv` 和 `pip` 都支持。建议同一个环境里选一种方式管理依赖。

在源码目录中使用 `uv`：

```bash
uv sync --extra dev
uv run pytest -q
uv run python examples/01_single_agent_python.py
uv run python examples/03_generate_review_refine.py
uv run python examples/06_docker_sandbox.py
uv run python examples/07_trace_readability.py
```

在源码目录中使用 `pip`：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m pytest -q
python examples/01_single_agent_python.py
python examples/03_generate_review_refine.py
python examples/06_docker_sandbox.py
python examples/07_trace_readability.py
```

### 在其他项目测试本地改动

如果要在其他本地项目里测试尚未发布的新改动，可以从当前目录 editable 安装：

```bash
# uv
uv add --editable G:\Agent-Playground

# pip
python -m pip install -e G:\Agent-Playground
```

## 最小 Single Agent

```python
from agent_playground import Agent, FakeModelAdapter, PythonTool, SubprocessSandbox

model = FakeModelAdapter("""```python
print("hello from sandbox")
```""")

agent = Agent(
    name="coder",
    model=model,
    tools=[PythonTool(SubprocessSandbox(timeout_seconds=3))],
)

run = agent.run("Write and run a tiny Python program.")

print(run.output)
run.trace.print_timeline()
run.trace.export_json("trace.json")
```

## Generate-Review-Refine

```python
from agent_playground import Agent, FakeModelAdapter, ReviewTeam

generator = Agent("generator", FakeModelAdapter("initial answer"))
reviewer = Agent(
    "reviewer",
    FakeModelAdapter(
        '{"status": "pass", "issues": [], "suggestions": [], "reason": "ok"}'
    ),
)
refiner = Agent("refiner", FakeModelAdapter("refined answer"))

team = ReviewTeam(generator=generator, reviewer=reviewer, refiner=refiner)
run = team.run("Create a small solution and review it.")

print(run.status)
print(run.output)
run.trace.print_timeline()
```

## 配置真实模型

真实模型通过本地 provider JSON 配置。项目不会自动读取 `.env`，只使用 provider
配置里的 `api_key` 字段。

从模板创建本地配置：

```powershell
Copy-Item config/providers.example.json config/providers.local.json
notepad config/providers.local.json
```

推荐结构：

```json
{
  "providers": {
    "bailian": {
      "name": "bailian",
      "api_type": "openai",
      "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
      "api_key": "replace-with-your-api-key",
      "models": {
        "default": "qwen3.6-plus",
        "single_agent": "qwen3.6-plus",
        "generator": "qwen3.6-plus",
        "reviewer": "qwen3.6-plus",
        "refiner": "qwen3.6-plus"
      }
    }
  }
}
```

运行 Qwen / 百炼示例：

```bash
# uv
uv run python examples/04_qwen_single_agent.py
uv run python examples/05_qwen_generate_review_refine.py

# pip
python examples/04_qwen_single_agent.py
python examples/05_qwen_generate_review_refine.py
```

也可以通过 CLI 调用配置好的模型：

```bash
agent-playground run --provider bailian --model-alias single_agent "Write Python code that prints 1 + 1."
agent-playground run --provider bailian --model-alias single_agent --sandbox docker "Write Python code that prints 1 + 1."
```

## Trace

每次运行都会产生结构化 `Trace`。它会记录模型调用、工具调用、stdout、stderr、
exit code、错误、artifact、timeline event、team round、agent role 和 reviewer
决策，也会记录不含敏感信息的 sandbox policy 元数据。

```python
run.trace.print_timeline()
run.trace.export_json("trace.json")
```

静态 HTML 查看器：

```python
from agent_playground import export_trace_html

export_trace_html(run.trace, "trace.html")
```

CLI 查看 trace：

```bash
agent-playground trace traces/example.json
agent-playground trace traces/example.json --timeline
agent-playground trace traces/example.json --events
agent-playground trace traces/example.json --html trace.html
```

Trace 可读性示例：

```bash
python examples/07_trace_readability.py
```

HTML viewer 是一个本地单文件，使用内联 CSS，不启动服务，也不需要 JavaScript 框架。

## Sandbox

`SubprocessSandbox` 会把模型生成的 Python 代码放到独立子进程中运行，并使用隔离
工作目录、timeout、最小环境变量、stdout/stderr 捕获、exit code 捕获和常见越界
写入拦截。它的 policy 元数据会进入 trace tool call，方便调试时看清执行边界。

它只适合本地实验隔离，不是生产级安全沙箱。

如果本机安装了 Docker，也可以使用 `DockerSandbox` 做本地 Docker 实验。它默认使用
`python:3.11-slim`，关闭容器网络，设置内存、CPU、pids 限制，并使用只读容器根文件
系统，把 `/workspace` 挂载为任务工作区。

```python
from agent_playground import DockerSandbox, PythonTool

tool = PythonTool(DockerSandbox(timeout_seconds=5))
```

## 构建检查

```bash
# uv
uv run python -m build
uv run python -m twine check dist/*

# pip
python -m build
python -m twine check dist/*
```
