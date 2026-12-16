"""Offline checks: a failed API call must never look like a model reply.

    python agents/test_provider_errors.py
"""

import sys
from pathlib import Path
from types import SimpleNamespace

import httpx
from openai import BadRequestError

sys.path.insert(0, str(Path(__file__).parent.parent / "logging"))
from ollama_agent import OllamaBaseAgent


def bad_request(message, code):
    response = httpx.Response(400, request=httpx.Request("POST", "http://test"))
    return BadRequestError(message, response=response, body={"code": code})


def agent(*outcomes):
    calls, queue = [], list(outcomes)

    def create(**kwargs):
        calls.append(kwargs)
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    stub = type("Stub", (OllamaBaseAgent,), {"run": lambda self: None})
    a = stub.__new__(stub)
    a.model_name = "m"
    a.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    return a, calls


def test_renames_max_tokens():
    a, calls = agent(bad_request("use 'max_completion_tokens' instead", "unsupported_parameter"), "ok")
    assert a._chat([], [], "s") == "ok"
    assert "max_tokens" not in calls[1] and calls[1]["max_completion_tokens"] == 2048


def test_bad_key_raises():
    a, _ = agent(bad_request("Incorrect API key provided", "invalid-argument"))
    try:
        a._chat([], [], "s")
    except BadRequestError:
        return
    raise AssertionError("error was swallowed")


def test_content_filter_stays_a_reply():
    a, _ = agent(bad_request("flagged", "content_filter"))
    assert a._chat([], [], "s").choices[0].message.content.startswith("[BLOCKED by provider")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
