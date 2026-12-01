import json
from types import SimpleNamespace

import pytest

from app.extractor import ExtractionError, GeminiExtractor

OK_JSON = json.dumps({"supplier_name": "A", "line_items": []})


class HttpError(Exception):
    def __init__(self, code):
        self.code = code


class FakeClient:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = 0
        self.models = self

    def generate_content(self, **kw):
        self.calls += 1
        self.last_kwargs = kw
        o = self.outcomes.pop(0)
        if isinstance(o, Exception):
            raise o
        return o


def ok():
    return SimpleNamespace(
        text=OK_JSON,
        usage_metadata=SimpleNamespace(prompt_token_count=10, candidates_token_count=5, thoughts_token_count=None),
    )


def make(outcomes):
    sleeps = []
    client = FakeClient(outcomes)
    return GeminiExtractor("k", "m", client=client, sleep=sleeps.append), client, sleeps


def test_no_retry_on_success():
    ext, client, sleeps = make([ok()])
    assert ext.extract("x").invoice.supplier_name == "A"
    assert client.calls == 1 and sleeps == []


@pytest.mark.parametrize("code", [429, 500, 503])
def test_retries_transient_then_succeeds(code):
    ext, client, sleeps = make([HttpError(code), HttpError(code), ok()])
    ext.extract("x")
    assert client.calls == 3
    assert sleeps == [1, 2]


def test_gives_up_after_three_retries():
    ext, client, sleeps = make([HttpError(429)] * 4)
    with pytest.raises(ExtractionError):
        ext.extract("x")
    assert client.calls == 4
    assert sleeps == [1, 2, 4]


@pytest.mark.parametrize("err", [HttpError(400), HttpError(401), ValueError("boom")])
def test_no_retry_on_other_errors(err):
    ext, client, sleeps = make([err, ok()])
    with pytest.raises(ExtractionError):
        ext.extract("x")
    assert client.calls == 1 and sleeps == []


def test_call_has_30s_timeout():
    ext, client, _ = make([ok()])
    ext.extract("x")
    assert client.last_kwargs["config"].http_options.timeout == 30_000


def test_one_log_line_per_retry(caplog):
    ext, _, _ = make([HttpError(429), HttpError(503), ok()])
    with caplog.at_level("WARNING", logger="app.extractor"):
        ext.extract("x")
    assert len(caplog.records) == 2
    assert "retry 1/3" in caplog.records[0].getMessage()
    assert "retry 2/3" in caplog.records[1].getMessage()
