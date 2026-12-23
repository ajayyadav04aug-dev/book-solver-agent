from types import SimpleNamespace as NS

import pytest

from bookagent.__main__ import run
from bookagent.agent import Agent
from bookagent.ocr import BaiduOCR, parse_pages


class HTTP:
    def __init__(self, *replies):
        self.replies = list(replies)

    def post(self, *a, **k):
        data = self.replies.pop(0)
        return NS(json=lambda: data)


def test_ocr_retries_rate_limit_and_caches(tmp_path):
    http = HTTP({"access_token": "t"}, {"error_code": 18},
                {"words_result": [{"words": "1. 2+2=?"}]})
    ocr = BaiduOCR("k", "s", tmp_path, session=http, sleep=lambda s: None)
    assert ocr.read(b"img") == "1. 2+2=?"
    assert ocr.read(b"img") == "1. 2+2=?"   # served from cache
    assert not http.replies


def test_parse_pages():
    assert parse_pages("1-3,7", 8) == [0, 1, 2, 6]
    with pytest.raises(ValueError):
        parse_pages("9", 8)


def use(name, data):
    return NS(stop_reason="tool_use",
              content=[NS(type="tool_use", name=name, input=data)])


def test_pipeline_drops_invented_sources_and_resumes(tmp_path):
    question = {"number": "1", "page": 1, "text": "2+2=?"}
    solution = {"topic": "sums", "difficulty": "Easy",
                "difficulty_basis": "online_source", "difficulty_reason": "basic",
                "sources": ["https://made.up"], "steps": ["add"], "final_answer": "4"}
    extract = use("save_questions", {"questions": [question]})
    replies = [extract, use("submit_solution", solution),
               use("submit_check", {"verdict": "agree", "own_answer": "4", "comment": ""}),
               extract]
    client = NS(messages=NS(create=lambda **k: replies.pop(0)))
    ocr = NS(read=lambda image: "1. 2+2=?")
    for _ in range(2):   # second run must reuse the saved solution
        results = run(ocr, Agent(client, "m"), [(1, b"img")], tmp_path,
                      log=lambda m: None)
        assert results[0]["solution"]["sources"] == []
        assert results[0]["solution"]["difficulty_basis"] == "model_estimate"
    assert "**Answer:** 4" in (tmp_path / "report.md").read_text()
