# AGENTS.md

## Project: Agent Playground

Agent Playground 是一个本地优先、轻量级、教育向的 AI Agent 实验框架。

项目目标不是做通用企业级 Agent 平台，而是把下面四个方向结合起来：

1. **多 Agent 协作的特定模式**
2. **轻量级 / 教育向框架**
3. **Agent 调试与可观测性**
4. **Agent 代码执行安全沙箱**

核心目标：

> 让开发者能在本地运行可理解的 Agent 实验，通过受限沙箱执行模型生成的代码，并用结构化 trace 看清每一步发生了什么。

---

## Product Positioning

Agent Playground 应该保持“小而清楚”。

它应该像一个可读、可调试、可实验的教学框架，而不是生产系统。

优先级从高到低：

1. 清楚的执行流程
2. 可观察的 trace
3. 安全边界清晰的代码执行
4. 固定且可解释的多 Agent 协作模式
5. 少量可替换的模型适配器

不要为了“看起来像框架”而加入抽象。

---

## Core Directions

### 1. Specific Multi-Agent Collaboration Patterns

多 Agent 能力只实现少量固定模式。

当前允许的模式：

- `Generate -> Review -> Refine`

这个模式应该清晰、可测试、可观察。

暂时不要实现：

- 任意 Agent graph
- 动态路由
- swarm
- planner-executor
- workflow DSL
- 多层嵌套 team
- 自动任务拆解系统

如果以后增加新模式，也应该是一个明确命名、明确输入输出、明确 trace 结构的模式，而不是通用图运行时。

---

### 2. Lightweight / Educational Framework

代码应优先可读。

设计原则：

- public API 小
- 模块少而清楚
- dataclass 优先
- 普通函数优先
- 少继承
- 少魔法
- 少全局状态
- 测试使用 fake model，不依赖真实 API

目标 public concepts：

- `Agent`
- `ModelAdapter`
- `Tool`
- `Sandbox`
- `Trace`
- `Run`
- `ReviewTeam`

Provider 配置、真实模型接入、PyPI 发布等都只是支撑能力，不是项目核心方向。

---

### 3. Agent Debugging And Observability

Trace 是项目的一等数据模型，不是 console log。

每次运行必须产生结构化 trace。

Trace 至少记录：

- run id
- task
- agent name
- team name，如果有
- round，如果有
- agent role，如果有
- step type
- model request metadata
- model response text
- tool call
- tool input / output
- stdout
- stderr
- exit code
- elapsed time
- errors
- artifacts
- timeline events

多 Agent 运行必须使用一个共享 trace。

共享 trace 必须能回答这些问题：

- 哪个 agent 在什么时候被调用？
- 它的 role 是什么？
- 它收到了什么任务或上下文？
- 模型返回了什么？
- reviewer 的结构化决策是什么？
- refiner 为什么被调用？
- 哪个 round 通过或失败？
- 最终 team status 是什么？

Trace JSON 应该适合机器读取；timeline view 应该适合人类快速检查。

---

### 4. Agent Safety Sandbox

模型生成的代码不能直接在宿主进程里 `exec`。

Python 代码执行必须经过 sandbox。

当前允许：

- restricted subprocess sandbox

未来可以增加：

- Docker sandbox

Sandbox 默认原则：

- 临时或隔离工作目录
- timeout
- 捕获 stdout / stderr / exit code / duration
- 尽量不传入宿主环境变量
- 不自动读取 `.env`
- 不把项目根目录作为可写 sandbox
- 不声称 subprocess 是强安全边界

描述 sandbox 时使用：

> isolated for local experimentation

不要称它为 fully secure。

---

## Current Implementation Scope

当前实现应收敛在两个纵向切片：

### Slice 1: Single Agent + Python Sandbox + Trace

用户可以：

1. 创建一个 `Agent`
2. 使用 fake 或真实 model adapter
3. 让模型产出 Python code block
4. 用 `PythonTool` 在 sandbox 中执行
5. 查看 stdout / stderr / exit code
6. 导出 JSON trace
7. 查看 timeline

### Slice 2: Generate-Review-Refine ReviewTeam

用户可以：

1. 创建 generator / reviewer / refiner 三个普通 `Agent`
2. 创建 `ReviewTeam`
3. 运行一个任务
4. reviewer 返回结构化 JSON
5. status 为 `pass` 时停止
6. status 为 `fail` 时调用 refiner
7. 达到 `max_rounds` 时停止
8. 查看一个共享 trace

---

## Reviewer JSON Contract

Reviewer 必须返回 JSON。

允许格式：

```json
{
  "status": "pass",
  "issues": [],
  "suggestions": [],
  "reason": "The solution meets the task requirements."
}
```

或：

```json
{
  "status": "fail",
  "issues": ["The function does not handle numbers less than 2."],
  "suggestions": ["Return False when n < 2."],
  "reason": "Prime numbers must be greater than 1."
}
```

只允许：

- `pass`
- `fail`

如果 reviewer 返回非法 JSON：

1. trace 中记录解析错误
2. 本轮 review 视为 `fail`
3. raw output 写入 trace
4. 未达到 `max_rounds` 时继续 refine

---

## Model Provider Rules

模型 provider 是可替换支撑层，不是核心架构。

允许：

- fake model for tests
- OpenAI-compatible adapter
- 本地 ignored provider config

要求：

- 不在 tracked 文件中保存 API key
- 不把 API key 写入 trace
- 测试不能依赖真实 API
- provider config 只负责模型接入，不要扩展成插件系统

本地敏感配置、`.env`、发布笔记等文件不能进入 tracked 文件。

---

## Non-Goals

除非明确重新定义项目方向，否则不要实现：

- RAG
- long-term memory
- vector database
- browser automation
- web dashboard
- hosted SaaS
- plugin marketplace
- arbitrary graph runtime
- planner-executor framework
- distributed task queue
- database persistence
- human approval workflow
- enterprise deployment framework

如果用户提出相关需求，先给出更小的、符合本项目方向的替代方案。

---

## Code Organization

推荐结构：

```text
agent_playground/
  agents/
  models/
  tools/
  sandbox/
  trace/
  teams/
  cli/

config/
  providers.example.json

examples/
tests/
```

避免新增这些目录，除非之后明确改变方向：

```text
graphs/
workflows/
memory/
planners/
routers/
plugins/
dashboard/
server/
database/
```

---

## Testing Rules

每个核心行为都应有测试。

必须保持：

- fake model 测试
- sandbox 测试
- trace JSON 测试
- ReviewTeam pass/fail/refine/max_rounds 测试
- invalid reviewer JSON 测试
- provider config 不泄露 key 的测试

不要声称测试通过，除非实际运行过。

推荐命令：

```bash
python -m pytest -q
```

---

## Documentation Rules

README 只写如何使用项目。

不在 README 中写：

- 个人发布计划
- PyPI 操作备忘
- 本地真实 API key
- 复杂路线图

包发布、PyPI、私有操作笔记写到 ignored 文件，例如：

```text
PUBLISHING.local.md
```

---

## Security Rules

永远不要：

- 把 API key 写进 tracked 文件
- 把 secret 写进 trace
- 自动读取 `.env`
- 把宿主所有环境变量传入 sandbox
- 直接执行模型生成的 host shell
- 把 subprocess sandbox 描述为生产级安全沙箱
- 把项目根目录暴露为 sandbox 可写目录

如果发现用户把 key 发到对话里：

1. 不落盘
2. 不复述
3. 建议轮换
4. 继续用 env 或 ignored local config 方案

---

## Current Bias

现在项目已经有足够功能深度。

下一阶段优先做：

- 收敛 API
- 改善 trace 可读性
- 改善错误消息
- 简化 README
- 保持 tests 快速稳定
- 增强 sandbox 边界说明

暂时不要继续扩展新系统。
