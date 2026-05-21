import json

import pytest

from agent_playground import Agent, OpenAICompatibleModelError, QwenModelAdapter


class _FakeHTTPResponse:
    def __init__(self, data):
        self._data = data

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def read(self):
        return json.dumps(self._data).encode("utf-8")


def test_qwen_adapter_posts_openai_compatible_chat_completion(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["timeout"] = timeout
        captured["authorization"] = request.get_header("Authorization")
        captured["body"] = json.loads(request.data.decode("utf-8"))
        return _FakeHTTPResponse(
            {
                "id": "chatcmpl-test",
                "model": "qwen3.6-plus",
                "choices": [
                    {
                        "message": {"content": "model answer"},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 3, "completion_tokens": 2},
            }
        )

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    model = QwenModelAdapter(api_key="test-api-key", timeout_seconds=12)
    response = model.generate("hello")

    assert captured["url"] == (
        "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions"
    )
    assert captured["timeout"] == 12
    assert captured["authorization"] == "Bearer test-api-key"
    assert captured["body"]["model"] == "qwen3.6-plus"
    assert captured["body"]["messages"] == [{"role": "user", "content": "hello"}]
    assert response.text == "model answer"
    assert response.metadata["provider"] == "qwen"
    assert response.metadata["usage"] == {"prompt_tokens": 3, "completion_tokens": 2}


def test_qwen_adapter_requires_api_key():
    with pytest.raises(OpenAICompatibleModelError, match="Missing api_key"):
        QwenModelAdapter(api_key="").generate("hello")


def test_qwen_adapter_safe_metadata_excludes_api_key(monkeypatch, tmp_path):
    def fake_urlopen(request, timeout):
        return _FakeHTTPResponse(
            {
                "id": "chatcmpl-test",
                "model": "qwen3.6-plus",
                "choices": [{"message": {"content": "plain answer"}}],
            }
        )

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    model = QwenModelAdapter(api_key="secret-value")
    agent = Agent("qwen", model, trace_dir=tmp_path / "traces")
    run = agent.run("answer directly")
    trace_json = json.dumps(run.trace.to_dict())

    assert "plain answer" in run.output
    assert "secret-value" not in trace_json
    assert run.trace.model.request_metadata["model"]["model"] == "qwen3.6-plus"
