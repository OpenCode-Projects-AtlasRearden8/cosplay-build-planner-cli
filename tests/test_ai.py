import json

from cosplan.ai import build_messages, fallback_text, suggest_build_order
from cosplan.model import Part, Project


def ai_project() -> Project:
    project = Project(
        name="Astarion",
        con_name="Gen Con",
        con_date="2026-08-01",
        hours_per_day=2.0,
    )
    project.add_part(Part(name="Foam base", work_hours=4, dry_hours=24))
    project.add_part(
        Part(
            name="Paint base",
            work_hours=2,
            dry_hours=48,
            depends_on=["foam-base"],
        )
    )
    return project


def test_build_messages_include_parts_and_dependencies():
    messages = build_messages(ai_project())
    assert messages[0]["role"] == "system"
    user = messages[1]["content"]
    assert "Astarion" in user
    assert "Foam base" in user
    assert "depends on foam-base" in user
    assert "2h" in user


def test_model_response_is_used_when_endpoint_works():
    captured = {}

    def fake_fetcher(url, payload, headers, timeout):
        captured["url"] = url
        captured["payload"] = payload
        captured["headers"] = headers
        captured["timeout"] = timeout
        return json.dumps(
            {"choices": [{"message": {"content": "1. Foam base\n2. Paint base"}}]}
        )

    suggestion = suggest_build_order(
        ai_project(),
        base_url="http://planner.test/v1",
        model="test-model",
        api_key="test-key",
        timeout=5,
        fetcher=fake_fetcher,
    )

    assert suggestion.source == "model"
    assert suggestion.text == "1. Foam base\n2. Paint base"
    assert suggestion.order == ["foam-base", "paint-base"]
    assert suggestion.model == "test-model"
    assert captured["url"] == "http://planner.test/v1/chat/completions"
    assert captured["payload"]["model"] == "test-model"
    assert captured["headers"]["Authorization"] == "Bearer test-key"
    assert captured["timeout"] == 5


def test_failed_endpoint_falls_back_to_local_order():
    def broken_fetcher(url, payload, headers, timeout):
        raise RuntimeError("connection refused")

    suggestion = suggest_build_order(
        ai_project(), fetcher=broken_fetcher, timeout=1
    )

    assert suggestion.source == "local"
    assert "Local build order" in suggestion.text
    assert "1. Foam base" in suggestion.text
    assert "2. Paint base" in suggestion.text
    assert "connection refused" in suggestion.error
    assert suggestion.order == ["foam-base", "paint-base"]


def test_empty_model_content_falls_back():
    def empty_fetcher(url, payload, headers, timeout):
        return json.dumps({"choices": [{"message": {"content": "   "}}]})

    suggestion = suggest_build_order(ai_project(), fetcher=empty_fetcher)
    assert suggestion.source == "local"
    assert "empty response" in suggestion.error


def test_fallback_reports_when_everything_is_done():
    project = ai_project()
    for part in project.parts:
        part.status = "done"
    assert "no pending build order" in fallback_text(project)
