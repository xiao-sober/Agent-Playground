from __future__ import annotations

import json
from html import escape
from pathlib import Path
from typing import Any

from agent_playground.trace.viewer import format_timeline, load_trace


def export_trace_html(trace_or_data: Any, path: str | Path) -> Path:
    """Write a self-contained HTML trace viewer file."""

    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(render_trace_html(trace_or_data), encoding="utf-8")
    return output_path


def render_trace_html(trace_or_data: Any) -> str:
    """Render trace data as a static, dependency-free HTML page."""

    data = _as_dict(trace_or_data)
    run_id = str(data.get("run_id", "unknown-run"))
    title = f"Agent Playground Trace {run_id}"
    model_calls = data.get("model_calls") or []
    tool_calls = data.get("tool_calls") or []
    events = data.get("events") or []
    timeline_lines = [line for line in format_timeline(data).splitlines() if line.strip()]

    return "\n".join(
        [
            "<!doctype html>",
            '<html lang="en" data-theme="light">',
            "<head>",
            '<meta charset="utf-8">',
            '<meta name="viewport" content="width=device-width, initial-scale=1">',
            f"<title>{_h(title)}</title>",
            f"<style>{_CSS}</style>",
            "</head>",
            "<body>",
            "<main>",
            _render_topbar(),
            _render_header(data),
            _render_metrics(data, model_calls, tool_calls, events),
            _render_timeline(timeline_lines),
            _render_review_decisions(events),
            _render_model_calls(model_calls),
            _render_tool_calls(tool_calls),
            _render_errors(data.get("errors") or []),
            _render_raw_json(data),
            "</main>",
            f"<script>{_JS}</script>",
            "</body>",
            "</html>",
        ]
    )


def _render_topbar() -> str:
    return """
<nav class="topbar" aria-label="Trace viewer controls">
  <div>
    <p class="eyebrow" data-i18n="viewer">Trace Viewer</p>
    <strong>Agent Playground</strong>
  </div>
  <div class="controls">
    <div class="segmented" aria-label="Language">
      <button type="button" data-lang-button="en" aria-pressed="true">EN</button>
      <button type="button" data-lang-button="zh" aria-pressed="false">中文</button>
    </div>
    <button type="button" class="theme-button" data-theme-toggle>
      <span data-theme-label data-i18n="dark_mode">Dark</span>
    </button>
  </div>
</nav>
""".strip()


def _render_header(data: dict[str, Any]) -> str:
    status = str(data.get("status") or "unknown")
    agent_label = data.get("team_name") or data.get("agent_name") or "unknown"
    return f"""
<header class="hero">
  <div>
    <p class="eyebrow" data-i18n="trace">Agent Playground Trace</p>
    <h1>{_h(str(data.get("task") or "Untitled run"))}</h1>
    <p class="muted"><span data-i18n="run">Run</span> <code>{_h(str(data.get("run_id") or ""))}</code></p>
  </div>
  <dl class="run-meta">
    <div><dt data-i18n="status">Status</dt><dd><span class="badge {status_class(status)}">{_h(status)}</span></dd></div>
    <div><dt data-i18n="agent_team">Agent / Team</dt><dd>{_h(str(agent_label))}</dd></div>
    <div><dt data-i18n="started">Started</dt><dd>{_h(str(data.get("started_at") or ""))}</dd></div>
    <div><dt data-i18n="ended">Ended</dt><dd>{_h(str(data.get("ended_at") or ""))}</dd></div>
  </dl>
</header>
""".strip()


def _render_metrics(
    data: dict[str, Any],
    model_calls: list[dict[str, Any]],
    tool_calls: list[dict[str, Any]],
    events: list[dict[str, Any]],
) -> str:
    review_count = sum(1 for event in events if event.get("type") == "review_completed")
    artifact_count = sum(len(tool_call.get("artifacts") or []) for tool_call in tool_calls)
    metrics = [
        ("model_calls", "Model Calls", len(model_calls)),
        ("tool_calls", "Tool Calls", len(tool_calls)),
        ("events", "Events", len(events)),
        ("reviews", "Reviews", review_count),
        ("artifacts", "Artifacts", artifact_count),
        ("errors", "Errors", len(data.get("errors") or [])),
    ]
    cards = "\n".join(
        f'<div class="metric"><dt data-i18n="{key}">{_h(label)}</dt><dd>{value}</dd></div>'
        for key, label, value in metrics
    )
    return f'<section class="metrics" aria-label="Trace summary">{cards}</section>'


def _render_timeline(lines: list[str]) -> str:
    if not lines:
        return ""
    items = "\n".join(f"<li>{_h(line)}</li>" for line in lines)
    return f"""
<section class="section">
  <h2 data-i18n="timeline">Timeline</h2>
  <ol class="timeline">
    {items}
  </ol>
</section>
""".strip()


def _render_review_decisions(events: list[dict[str, Any]]) -> str:
    reviews = [event for event in events if event.get("type") == "review_completed"]
    if not reviews:
        return ""

    cards: list[str] = []
    for event in reviews:
        payload = event.get("payload") or {}
        status = str(event.get("status") or payload.get("status") or "unknown")
        issues = payload.get("issues") or []
        suggestions = payload.get("suggestions") or []
        reason = payload.get("reason") or ""
        parse_error = payload.get("parse_error") or ""
        cards.append(
            f"""
<article class="card">
  <div class="card-title">
    <h3><span data-i18n="round">Round</span> {_h(str(event.get("round") or "?"))}</h3>
    <span class="badge {status_class(status)}">{_h(status)}</span>
  </div>
  {_paragraph("Reason", reason, label_key="reason")}
  {_list_block("Issues", issues, label_key="issues")}
  {_list_block("Suggestions", suggestions, label_key="suggestions")}
  {_paragraph("Parse Error", parse_error, css_class="error-text", label_key="parse_error")}
</article>
""".strip()
        )

    return f"""
<section class="section">
  <h2 data-i18n="review_decisions">Review Decisions</h2>
  <div class="card-grid">
    {"".join(cards)}
  </div>
</section>
""".strip()


def _render_model_calls(model_calls: list[dict[str, Any]]) -> str:
    if not model_calls:
        return ""

    cards: list[str] = []
    for index, call in enumerate(model_calls, start=1):
        metadata = call.get("request_metadata") or {}
        response = call.get("response_text") or ""
        label = _model_call_label(call)
        cards.append(
            f"""
<article class="card">
  <div class="card-title">
    <h3><span data-i18n="model_call">Model Call</span> {index}</h3>
    <span class="pill">{_h(label)}</span>
  </div>
  <pre>{_h(str(response))}</pre>
  <details>
    <summary data-i18n="request_metadata">Request metadata</summary>
    <pre>{_json(metadata)}</pre>
  </details>
</article>
""".strip()
        )

    return f"""
<section class="section">
  <h2 data-i18n="model_calls">Model Calls</h2>
  <div class="stack">
    {"".join(cards)}
  </div>
</section>
""".strip()


def _render_tool_calls(tool_calls: list[dict[str, Any]]) -> str:
    if not tool_calls:
        return ""

    cards: list[str] = []
    for index, tool_call in enumerate(tool_calls, start=1):
        metadata = tool_call.get("metadata") or {}
        sandbox_summary = _sandbox_summary(metadata)
        artifacts = tool_call.get("artifacts") or []
        cards.append(
            f"""
<article class="card">
  <div class="card-title">
    <h3><span data-i18n="tool_call">Tool Call</span> {index}: {_h(str(tool_call.get("tool_name") or "tool"))}</h3>
    <span class="pill">exit={_h(str(tool_call.get("exit_code")))}</span>
  </div>
  <p class="muted"><span data-i18n="elapsed">Elapsed</span>: {_h(_format_elapsed(tool_call.get("elapsed_seconds")))}{sandbox_summary}</p>
  {_pre_block("stdout", tool_call.get("stdout"), label_key="stdout")}
  {_pre_block("stderr", tool_call.get("stderr"), css_class="error-text", label_key="stderr")}
  {_paragraph("Error", tool_call.get("error"), css_class="error-text", label_key="error")}
  {_list_block("Artifacts", artifacts, label_key="artifacts")}
  <details>
    <summary data-i18n="sandbox_policy">Sandbox policy metadata</summary>
    <pre>{_json(metadata)}</pre>
  </details>
</article>
""".strip()
        )

    return f"""
<section class="section">
  <h2 data-i18n="tool_calls">Tool Calls</h2>
  <div class="stack">
    {"".join(cards)}
  </div>
</section>
""".strip()


def _render_errors(errors: list[str]) -> str:
    if not errors:
        return ""
    return f"""
<section class="section">
  <h2 data-i18n="errors">Errors</h2>
  {_list_block("Errors", errors, css_class="error-text", label_key="errors")}
</section>
""".strip()


def _render_raw_json(data: dict[str, Any]) -> str:
    return f"""
<section class="section">
  <h2 data-i18n="raw_json">Raw Trace JSON</h2>
  <details>
    <summary data-i18n="show_json">Show JSON</summary>
    <pre>{_json(data)}</pre>
  </details>
</section>
""".strip()


def _paragraph(label: str, value: Any, *, css_class: str = "", label_key: str | None = None) -> str:
    if value is None or value == "":
        return ""
    class_attr = f' class="{css_class}"' if css_class else ""
    i18n_attr = f' data-i18n="{label_key}"' if label_key else ""
    return f'<p{class_attr}><strong{i18n_attr}>{_h(label)}</strong>: {_h(str(value))}</p>'


def _list_block(
    label: str,
    items: list[Any],
    *,
    css_class: str = "",
    label_key: str | None = None,
) -> str:
    if not items:
        return ""
    class_attr = f' class="{css_class}"' if css_class else ""
    i18n_attr = f' data-i18n="{label_key}"' if label_key else ""
    rendered = "".join(f"<li>{_h(str(item))}</li>" for item in items)
    return f'<div{class_attr}><strong{i18n_attr}>{_h(label)}</strong>:<ul>{rendered}</ul></div>'


def _pre_block(label: str, value: Any, *, css_class: str = "", label_key: str | None = None) -> str:
    if value is None or value == "":
        return ""
    class_attr = f' class="{css_class}"' if css_class else ""
    i18n_attr = f' data-i18n="{label_key}"' if label_key else ""
    return f'<div{class_attr}><strong{i18n_attr}>{_h(label)}</strong>:<pre>{_h(str(value).rstrip())}</pre></div>'


def _model_call_label(call: dict[str, Any]) -> str:
    parts: list[str] = []
    if call.get("round") is not None:
        parts.append(f"round {call['round']}")
    if call.get("agent_name"):
        parts.append(str(call["agent_name"]))
    if call.get("role"):
        parts.append(f"role={call['role']}")
    if call.get("step_type"):
        parts.append(f"step={call['step_type']}")
    return ", ".join(parts) if parts else "model"


def _sandbox_summary(metadata: dict[str, Any]) -> str:
    if not metadata:
        return ""
    parts: list[str] = []
    for key in ("backend", "image", "timeout_seconds", "network_disabled", "read_only_root"):
        if key in metadata:
            parts.append(f"{key}={metadata[key]}")
    if not parts:
        return ""
    return f' | <span data-i18n="sandbox">Sandbox</span>: {_h("; ".join(parts))}'


def _format_elapsed(value: Any) -> str:
    if isinstance(value, int | float):
        return f"{value:.3f}s"
    return "unknown"


def _json(data: Any) -> str:
    return _h(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True))


def _h(value: str) -> str:
    return escape(value, quote=True)


def _as_dict(trace_or_data: Any) -> dict[str, Any]:
    if isinstance(trace_or_data, str | Path):
        return load_trace(trace_or_data)
    if hasattr(trace_or_data, "to_dict"):
        return trace_or_data.to_dict()
    return dict(trace_or_data)


def status_class(status: str) -> str:
    normalized = status.lower()
    if normalized in {"pass", "completed", "ok"}:
        return "status-ok"
    if normalized in {"fail", "failed", "error"}:
        return "status-bad"
    return "status-neutral"


_JS = r"""
const I18N = {
  en: {
    viewer: "Trace Viewer",
    trace: "Agent Playground Trace",
    run: "Run",
    status: "Status",
    agent_team: "Agent / Team",
    started: "Started",
    ended: "Ended",
    model_calls: "Model Calls",
    tool_calls: "Tool Calls",
    events: "Events",
    reviews: "Reviews",
    artifacts: "Artifacts",
    errors: "Errors",
    timeline: "Timeline",
    review_decisions: "Review Decisions",
    round: "Round",
    reason: "Reason",
    issues: "Issues",
    suggestions: "Suggestions",
    parse_error: "Parse Error",
    model_call: "Model Call",
    request_metadata: "Request metadata",
    tool_call: "Tool Call",
    elapsed: "Elapsed",
    stdout: "stdout",
    stderr: "stderr",
    error: "Error",
    sandbox: "Sandbox",
    sandbox_policy: "Sandbox policy metadata",
    raw_json: "Raw Trace JSON",
    show_json: "Show JSON",
    dark_mode: "Dark",
    light_mode: "Light"
  },
  zh: {
    viewer: "Trace 查看器",
    trace: "Agent Playground Trace",
    run: "运行",
    status: "状态",
    agent_team: "Agent / Team",
    started: "开始时间",
    ended: "结束时间",
    model_calls: "模型调用",
    tool_calls: "工具调用",
    events: "事件",
    reviews: "评审",
    artifacts: "产物",
    errors: "错误",
    timeline: "时间线",
    review_decisions: "评审决策",
    round: "轮次",
    reason: "原因",
    issues: "问题",
    suggestions: "建议",
    parse_error: "解析错误",
    model_call: "模型调用",
    request_metadata: "请求元数据",
    tool_call: "工具调用",
    elapsed: "耗时",
    stdout: "标准输出",
    stderr: "标准错误",
    error: "错误",
    sandbox: "沙箱",
    sandbox_policy: "沙箱策略元数据",
    raw_json: "原始 Trace JSON",
    show_json: "显示 JSON",
    dark_mode: "深色",
    light_mode: "浅色"
  }
};

function setLanguage(lang) {
  const selected = I18N[lang] ? lang : "en";
  document.documentElement.lang = selected === "zh" ? "zh-CN" : "en";
  document.querySelectorAll("[data-i18n]").forEach((node) => {
    const key = node.dataset.i18n;
    node.textContent = I18N[selected][key] || I18N.en[key] || node.textContent;
  });
  document.querySelectorAll("[data-lang-button]").forEach((button) => {
    const active = button.dataset.langButton === selected;
    button.setAttribute("aria-pressed", active ? "true" : "false");
  });
  localStorage.setItem("agent-playground-trace-lang", selected);
}

function setTheme(theme) {
  const selected = theme === "dark" ? "dark" : "light";
  document.documentElement.dataset.theme = selected;
  const toggle = document.querySelector("[data-theme-toggle]");
  if (toggle) {
    toggle.setAttribute("aria-pressed", selected === "dark" ? "true" : "false");
    toggle.dataset.themeState = selected;
    const label = toggle.querySelector("[data-theme-label]");
    if (label) {
      label.dataset.i18n = selected === "dark" ? "light_mode" : "dark_mode";
    }
  }
  localStorage.setItem("agent-playground-trace-theme", selected);
  setLanguage(localStorage.getItem("agent-playground-trace-lang") || "en");
}

document.querySelectorAll("[data-lang-button]").forEach((button) => {
  button.addEventListener("click", () => setLanguage(button.dataset.langButton));
});

const themeToggle = document.querySelector("[data-theme-toggle]");
if (themeToggle) {
  themeToggle.addEventListener("click", () => {
    const nextTheme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    setTheme(nextTheme);
  });
}

const preferredTheme = localStorage.getItem("agent-playground-trace-theme")
  || (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
setTheme(preferredTheme);
setLanguage(localStorage.getItem("agent-playground-trace-lang") || "en");
"""


_CSS = r"""
:root {
  color-scheme: light;
  --bg: #f4f6fb;
  --panel: #ffffff;
  --panel-soft: #f8fafc;
  --text: #172033;
  --muted: #667085;
  --line: #d8deea;
  --line-strong: #c5cedd;
  --accent: #2563eb;
  --accent-soft: #e8f0ff;
  --accent-strong: #1d4ed8;
  --ok: #15803d;
  --ok-bg: #e9f8ef;
  --bad: #b42318;
  --bad-bg: #fff1f0;
  --warn: #a16207;
  --warn-bg: #fff7df;
  --code: #111827;
  --code-text: #f8fafc;
  --shadow: 0 10px 30px rgba(28, 39, 64, 0.08);
}

:root[data-theme="dark"] {
  color-scheme: dark;
  --bg: #0d111b;
  --panel: #151b27;
  --panel-soft: #111723;
  --text: #e8edf7;
  --muted: #9aa6bb;
  --line: #293244;
  --line-strong: #3a455a;
  --accent: #7aa2ff;
  --accent-soft: #17233d;
  --accent-strong: #a9c1ff;
  --ok: #7ddc9b;
  --ok-bg: #123321;
  --bad: #ff9b93;
  --bad-bg: #3a1717;
  --warn: #f6ca67;
  --warn-bg: #332710;
  --code: #080b12;
  --code-text: #e8edf7;
  --shadow: 0 14px 36px rgba(0, 0, 0, 0.28);
}

* { box-sizing: border-box; }

body {
  margin: 0;
  background: var(--bg);
  color: var(--text);
  font: 14px/1.5 ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
}

body::before {
  content: "";
  position: fixed;
  inset: 0;
  pointer-events: none;
  background:
    linear-gradient(180deg, rgba(37, 99, 235, 0.08), transparent 300px),
    linear-gradient(90deg, rgba(21, 128, 61, 0.05), transparent 420px);
}

main {
  position: relative;
  width: min(1180px, calc(100% - 32px));
  margin: 0 auto;
  padding: 20px 0 56px;
}

.topbar {
  position: sticky;
  top: 0;
  z-index: 10;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  min-height: 64px;
  margin-bottom: 14px;
  padding: 10px 0;
  backdrop-filter: blur(16px);
}

.controls {
  display: flex;
  align-items: center;
  gap: 10px;
}

.segmented {
  display: inline-flex;
  gap: 2px;
  padding: 3px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--panel);
  box-shadow: var(--shadow);
}

button {
  min-height: 34px;
  border: 1px solid transparent;
  border-radius: 6px;
  background: transparent;
  color: var(--muted);
  font: inherit;
  font-weight: 650;
  cursor: pointer;
}

.segmented button {
  min-width: 52px;
  padding: 5px 10px;
}

button[aria-pressed="true"] {
  border-color: var(--line);
  background: var(--accent-soft);
  color: var(--accent-strong);
}

.theme-button {
  padding: 5px 12px;
  border-color: var(--line);
  background: var(--panel);
  color: var(--text);
  box-shadow: var(--shadow);
}

.hero {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(300px, 420px);
  gap: 18px;
  align-items: stretch;
  padding: 22px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--panel);
  box-shadow: var(--shadow);
}

.eyebrow {
  margin: 0 0 8px;
  color: var(--accent-strong);
  font-size: 12px;
  font-weight: 800;
  text-transform: uppercase;
  letter-spacing: 0;
}

h1, h2, h3, p { margin-top: 0; }

h1 {
  max-width: 820px;
  margin-bottom: 12px;
  font-size: 32px;
  line-height: 1.18;
  letter-spacing: 0;
}

h2 {
  margin: 0 0 14px;
  font-size: 20px;
  letter-spacing: 0;
}

h3 {
  margin: 0;
  font-size: 15px;
  letter-spacing: 0;
}

.muted { color: var(--muted); }

code {
  padding: 2px 5px;
  border: 1px solid var(--line);
  border-radius: 4px;
  background: var(--panel-soft);
}

.run-meta {
  display: grid;
  gap: 10px;
  margin: 0;
  padding: 14px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--panel-soft);
}

.run-meta div {
  display: grid;
  grid-template-columns: 100px minmax(0, 1fr);
  gap: 12px;
}

dt {
  color: var(--muted);
  font-size: 12px;
  font-weight: 650;
}

dd { margin: 0; overflow-wrap: anywhere; }

.metrics {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 12px;
  margin: 16px 0;
}

.metric {
  padding: 14px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--panel);
  box-shadow: var(--shadow);
}

.metric dd {
  margin-top: 4px;
  font-size: 26px;
  font-weight: 800;
}

.section {
  margin-top: 16px;
  padding: 18px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--panel);
  box-shadow: var(--shadow);
}

.timeline {
  margin: 0;
  padding: 2px 0 2px 18px;
  list-style: none;
  border-left: 2px solid var(--line-strong);
}

.timeline li {
  position: relative;
  margin-left: 10px;
  padding: 9px 0 9px 14px;
  border-bottom: 1px solid color-mix(in srgb, var(--line) 72%, transparent);
}

.timeline li:last-child { border-bottom: 0; }

.timeline li::before {
  content: "";
  position: absolute;
  left: -24px;
  top: 16px;
  width: 10px;
  height: 10px;
  border: 2px solid var(--panel);
  border-radius: 50%;
  background: var(--accent);
}

.card-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.stack {
  display: grid;
  gap: 12px;
}

.card {
  padding: 14px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--panel-soft);
}

.card-title {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.badge, .pill {
  display: inline-flex;
  align-items: center;
  min-height: 24px;
  padding: 3px 9px;
  border-radius: 999px;
  border: 1px solid var(--line);
  background: var(--panel);
  color: var(--muted);
  font-size: 12px;
  white-space: nowrap;
}

.status-ok { color: var(--ok); background: var(--ok-bg); border-color: color-mix(in srgb, var(--ok) 35%, var(--line)); }
.status-bad { color: var(--bad); background: var(--bad-bg); border-color: color-mix(in srgb, var(--bad) 35%, var(--line)); }
.status-neutral { color: var(--warn); background: var(--warn-bg); border-color: color-mix(in srgb, var(--warn) 35%, var(--line)); }

pre {
  max-height: 460px;
  overflow: auto;
  margin: 8px 0 0;
  padding: 12px;
  border-radius: 8px;
  background: var(--code);
  color: var(--code-text);
  font: 13px/1.45 ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

details {
  margin-top: 10px;
}

summary {
  cursor: pointer;
  color: var(--accent-strong);
  font-weight: 700;
}

ul {
  margin: 6px 0 0;
  padding-left: 20px;
}

.error-text {
  color: var(--bad);
}

@media (max-width: 980px) {
  .metrics { grid-template-columns: repeat(3, minmax(0, 1fr)); }
}

@media (max-width: 820px) {
  main { width: min(100% - 20px, 1180px); padding-top: 10px; }
  .topbar { align-items: flex-start; flex-direction: column; position: static; }
  .hero { grid-template-columns: 1fr; padding: 16px; }
  .metrics { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .card-grid { grid-template-columns: 1fr; }
  .run-meta div { grid-template-columns: 1fr; gap: 2px; }
  .card-title { align-items: flex-start; flex-direction: column; }
  h1 { font-size: 24px; }
}
"""
