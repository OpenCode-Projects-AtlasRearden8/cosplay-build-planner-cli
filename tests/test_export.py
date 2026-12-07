import datetime as dt
import json

from cosplan.export import (
    format_money,
    schedule_json,
    schedule_markdown,
    shopping_json,
    shopping_markdown,
    status_markdown,
)
from cosplan.model import Material, MaterialNeed, Part, Project
from cosplan.schedule import build_schedule


def export_project() -> Project:
    project = Project(
        name="Astarion",
        con_name="Gen Con",
        con_date="2026-06-01",
        buffer_days=2,
    )
    project.add_material(
        Material(
            name="EVA Foam",
            category="foam",
            unit="sheet",
            quantity=4,
            have=1,
            unit_cost=5,
        )
    )
    project.add_material(
        Material(
            name="Silver paint",
            category="paint",
            unit="can",
            quantity=2,
            have=2,
            unit_cost=8,
        )
    )
    project.add_part(Part(name="Foam base", work_hours=4, dry_hours=24))
    project.add_part(
        Part(
            name="Paint base",
            work_hours=2,
            dry_hours=48,
            depends_on=["foam-base"],
            materials=[MaterialNeed("eva-foam", 2)],
        )
    )
    return project


def test_format_money_supports_usd_and_other_codes():
    assert format_money(12.5, "USD") == "$12.50"
    assert format_money(12.5, "EUR") == "EUR 12.50"
    assert format_money(12.5, "CAD") == "12.50 CAD"


def test_schedule_markdown_has_table_and_totals():
    project = export_project()
    result = build_schedule(project, today=dt.date(2026, 5, 20))
    text = schedule_markdown(project, result)

    assert "# Build schedule: Astarion" in text
    assert "**Convention:** Gen Con" in text
    assert "| Part | Status | Start | Finish | Work | Dry | Depends on |" in text
    assert "Foam base" in text
    assert "Paint base" in text
    assert "**Remaining work:** 6 hour(s)" in text
    assert "**drying time:** 72 hour(s)" in text


def test_schedule_markdown_warns_when_plan_does_not_fit():
    project = export_project()
    result = build_schedule(project, today=dt.date(2026, 5, 29))
    text = schedule_markdown(project, result)

    assert "Warning: this plan starts 4 day(s) before today" in text


def test_schedule_json_is_machine_readable():
    project = export_project()
    result = build_schedule(project, today=dt.date(2026, 5, 20))
    payload = json.loads(schedule_json(project, result))

    assert payload["project"] == "Astarion"
    assert payload["con"]["name"] == "Gen Con"
    assert payload["con"]["days_away"] == 12
    assert payload["deadline"] == "2026-05-30"
    assert payload["fits"] is True
    assert payload["totals"] == {"work_hours": 6, "dry_hours": 72}
    assert [entry["part"] for entry in payload["entries"]] == [
        "Foam base",
        "Paint base",
    ]
    assert payload["entries"][1]["depends_on"] == ["foam-base"]


def test_shopping_list_excludes_fully_owned_materials():
    project = export_project()
    payload = json.loads(shopping_json(project))
    text = shopping_markdown(project)

    assert len(payload["items"]) == 1
    assert payload["items"][0]["material"] == "EVA Foam"
    assert payload["items"][0]["buy"] == 3
    assert payload["items"][0]["line_cost"] == 15
    assert payload["totals"] == {
        "planned": 36.0,
        "owned": 21.0,
        "remaining": 15.0,
    }
    assert "**Planned budget:** $36.00" in text
    assert "**Left to spend:** $15.00" in text
    assert "Silver paint" not in text


def test_budget_target_appears_in_shopping_and_status():
    project = export_project()
    project.budget = 50.0

    shopping_text = shopping_markdown(project)
    status_text = status_markdown(
        project, build_schedule(project, today=dt.date(2026, 5, 20))
    )
    shopping_payload = json.loads(shopping_json(project))

    assert "**Target budget:** $50.00 ($14.00 under)" in shopping_text
    assert "**Target budget:** $50.00 ($14.00 under)" in status_text
    assert shopping_payload["target_budget"]["target"] == 50.0
    assert shopping_payload["target_budget"]["difference"] == 14.0

    project.budget = 30.0
    over_text = shopping_markdown(project)
    assert "**Target budget:** $30.00 ($6.00 over)" in over_text


def test_shopping_markdown_handles_full_inventory():
    project = Project(name="Done shopping")
    project.add_material(Material(name="Thread", quantity=1, have=1, unit_cost=3))
    text = shopping_markdown(project)
    assert "Nothing left to buy" in text


def test_status_markdown_summarizes_progress():
    project = export_project()
    project.parts[0].status = "done"
    result = build_schedule(project, today=dt.date(2026, 5, 20))
    text = status_markdown(project, result)

    assert "**Parts:** 2 total, 1 done" in text
    assert "**Budget:** $36.00 planned, $15.00 left to spend" in text
    assert "**Countdown:** 12 day(s) until the convention." in text
