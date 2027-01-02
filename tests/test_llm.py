import os
from types import SimpleNamespace

import pytest

from petrag.config import load_config, load_env
from petrag.llm import LLMError, make_llm, parse_json_object
from petrag.llm.fake import FakeLLM
from petrag.llm.gemini import GeminiClient


class FakeGenaiClient:
    """模仿 google.genai.Client：client.models.generate_content(...)"""

    def __init__(self, texts):
        self.texts = list(texts)
        self.calls = []
        self.models = self

    def generate_content(self, *, model, contents, config):
        self.calls.append(SimpleNamespace(model=model, contents=contents, config=config))
        item = self.texts.pop(0)
        if isinstance(item, Exception):
            raise item
        return SimpleNamespace(text=item)


MSGS = [{"role": "user", "content": "嗨"}]


def test_parse_json_object():
    assert parse_json_object('{"a": 1}') == {"a": 1}
    assert parse_json_object('```json\n{"a": 1}\n```') == {"a": 1}
    with pytest.raises(ValueError):
        parse_json_object("[1]")
    with pytest.raises(ValueError):
        parse_json_object("not json")


def test_gemini_generate_maps_roles_and_system():
    fake = FakeGenaiClient(["好"])
    llm = GeminiClient(model="m-1", client=fake)
    msgs = [{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"},
            {"role": "user", "content": "c"}]
    assert llm.generate("SYS", msgs) == "好"
    call = fake.calls[0]
    assert call.model == "m-1"
    assert [c.role for c in call.contents] == ["user", "model", "user"]
    assert call.contents[2].parts[0].text == "c"
    assert call.config.system_instruction == "SYS"


def test_gemini_generate_attaches_images_to_last_user():
    fake = FakeGenaiClient(["ok"])
    GeminiClient(model="m", client=fake).generate("S", MSGS, images=[(b"\x89PNG", "image/png")])
    parts = fake.calls[0].contents[0].parts
    assert len(parts) == 2 and parts[1].inline_data.mime_type == "image/png"


def test_gemini_generate_json_uses_schema():
    fake = FakeGenaiClient(['{"x": 1}'])
    schema = {"type": "object", "properties": {"x": {"type": "integer"}}}
    assert GeminiClient(model="m", client=fake).generate_json("S", MSGS, schema) == {"x": 1}
    cfg = fake.calls[0].config
    assert cfg.response_mime_type == "application/json"
    assert cfg.response_json_schema == schema


def test_gemini_generate_json_retries_bad_json():
    fake = FakeGenaiClient(["oops", '{"x": 2}'])
    assert GeminiClient(model="m", client=fake).generate_json("S", MSGS, {}) == {"x": 2}
    assert len(fake.calls) == 2


def test_gemini_generate_json_gives_up():
    fake = FakeGenaiClient(["bad"] * 3)
    with pytest.raises(LLMError, match="合法 JSON"):
        GeminiClient(model="m", client=fake, json_retries=2).generate_json("S", MSGS, {})
    assert len(fake.calls) == 3


def test_gemini_wraps_api_errors_and_empty_text():
    with pytest.raises(LLMError, match="呼叫失敗"):
        GeminiClient(model="m", client=FakeGenaiClient([RuntimeError("429")])).generate("S", MSGS)
    with pytest.raises(LLMError, match="沒有回傳文字"):
        GeminiClient(model="m", client=FakeGenaiClient([None])).generate("S", MSGS)


@pytest.mark.parametrize("code, expected", [(429, "用量上限"), (503, "忙碌")])
def test_gemini_api_errors_are_short(code, expected):
    err = RuntimeError("{'error': {'message': 'long raw json'}}")
    err.code = code
    with pytest.raises(LLMError, match=expected) as e:
        GeminiClient(model="m", client=FakeGenaiClient([err])).generate("S", MSGS)
    assert "raw json" not in str(e.value) and e.value.__cause__ is err


def test_gemini_requires_model_and_key(monkeypatch):
    with pytest.raises(LLMError, match="llm.model"):
        GeminiClient(model="TBD", client=object())
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(LLMError, match="GEMINI_API_KEY"):
        GeminiClient(model="m")


def test_gemini_rejects_bad_messages():
    llm = GeminiClient(model="m", client=FakeGenaiClient([]))
    with pytest.raises(LLMError):
        llm.generate("S", [])
    with pytest.raises(LLMError):
        llm.generate("S", [{"role": "system", "content": "x"}])


def test_make_llm(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    llm = make_llm({"provider": "gemini", "model": "gemini-x"})
    assert isinstance(llm, GeminiClient) and llm.model == "gemini-x"
    with pytest.raises(LLMError):
        make_llm({"provider": "nope"})


def test_make_llm_sets_timeout_and_retries(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    assert make_llm({"model": "m"})._client._api_client._http_options.timeout == 120_000
    llm = make_llm({"model": "m", "timeout": 30, "api_attempts": 2})
    opts = llm._client._api_client._http_options
    assert opts.timeout == 30_000
    assert opts.retry_options.attempts == 2


def test_fake_llm_records_calls():
    llm = FakeLLM([{"a": 1}, '{"b": 2}'])
    assert llm.generate_json("S", MSGS, {}) == {"a": 1}
    assert llm.generate("S", MSGS) == '{"b": 2}'
    assert len(llm.calls) == 2
    with pytest.raises(LLMError):
        llm.generate("S", MSGS)


def test_load_config_and_env(tmp_path, monkeypatch):
    (tmp_path / "config.yaml").write_text("llm:\n  model: abc\n", encoding="utf-8")
    (tmp_path / ".env").write_text("# c\nPETRAG_TEST_KEY='v1'\n", encoding="utf-8")
    monkeypatch.delenv("PETRAG_TEST_KEY", raising=False)
    cfg = load_config(tmp_path / "config.yaml", env=tmp_path / ".env")
    assert cfg["llm"]["model"] == "abc"
    assert os.environ["PETRAG_TEST_KEY"] == "v1"
    monkeypatch.setenv("PETRAG_TEST_KEY", "keep")
    load_env(tmp_path / ".env")
    assert os.environ["PETRAG_TEST_KEY"] == "keep"
    with pytest.raises(FileNotFoundError, match="config.example.yaml"):
        load_config(tmp_path / "missing.yaml")


def test_example_config_parses():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    cfg = load_config(root / "config.example.yaml", env=root / "no.env")
    assert {"llm", "vision", "web", "embedding", "chroma", "retrieval", "source", "handoff"} <= cfg.keys()


def test_node_url_follows_web_port():
    from petrag.config import node_url
    old = {"handoff": {"node_url": "http://127.0.0.1:9000"}}
    assert node_url({}) == "http://127.0.0.1:8766"
    assert node_url(old) == "http://127.0.0.1:9000"                          # 舊的 config.yaml
    assert node_url({**old, "web": {"port": 9001}}) == "http://127.0.0.1:9001"
