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

## 安装

包名是 `agent-playground`，代码里的导入名是 `agent_playground`。

在本仓库开发时，`uv` 和 `pip` 都支持。建议同一个环境里选一种方式管理依赖。

使用 `uv`：

```bash
uv sync --extra dev
uv run pytest -q
uv run python examples/01_single_agent_python.py
uv run python examples/03_generate_review_refine.py
```

使用 `pip`：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m pytest -q
python examples/01_single_agent_python.py
python examples/03_generate_review_refine.py
```

如果还没有发布到 PyPI，其他本地项目可以直接从当前目录安装：

```bash
# uv
uv add --editable G:\Agent-Playground

# pip
python -m pip install -e G:\Agent-Playground
```

发布到 PyPI 之后：

```bash
# uv
uv add agent-playground

# pip
python -m pip install agent-playground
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
```

## Trace

每次运行都会产生结构化 `Trace`。它会记录模型调用、工具调用、stdout、stderr、
exit code、错误、artifact、timeline event、team round、agent role 和 reviewer
决策。

```python
run.trace.print_timeline()
run.trace.export_json("trace.json")
```

CLI 查看 trace：

```bash
agent-playground trace traces/example.json
agent-playground trace traces/example.json --timeline
agent-playground trace traces/example.json --events
```

## Sandbox

`SubprocessSandbox` 会把模型生成的 Python 代码放到独立子进程中运行，并使用隔离
工作目录、timeout、最小环境变量、stdout/stderr 捕获、exit code 捕获和常见越界
写入拦截。

它只适合本地实验隔离，不是生产级安全沙箱。

如果本机安装了 Docker，也可以使用 `DockerSandbox` 做本地 Docker 实验。

## 构建检查

```bash
# uv
uv run python -m build
uv run python -m twine check dist/*

# pip
python -m build
python -m twine check dist/*
```
