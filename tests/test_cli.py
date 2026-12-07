import json

from cosplan.ai import Suggestion
from cosplan.cli import main


def base_args(data, *rest):
    return ["--data", str(data), "--today", "2026-07-01", *rest]


def test_full_cli_workflow(tmp_path, capsys):
    data = tmp_path / "plan.json"

    assert main(base_args(
        data,
        "init",
        "Astarion",
        "--con",
        "Gen Con",
        "--date",
        "2026-08-01",
        "--buffer-days",
        "2",
        "--hours-per-day",
        "2",
        "--budget",
        "50",
    )) == 0
    assert "Created" in capsys.readouterr().out

    assert main(base_args(
        data,
        "material",
        "add",
        "EVA Foam",
        "--category",
        "foam",
        "--unit",
        "sheet",
        "--quantity",
        "4",
        "--have",
        "1",
        "--unit-cost",
        "5",
    )) == 0
    capsys.readouterr()

    assert main(base_args(
        data,
        "part",
        "add",
        "Foam base",
        "--work-hours",
        "4",
        "--dry-hours",
        "24",
        "--material",
        "EVA Foam:2",
    )) == 0
    capsys.readouterr()

    assert main(base_args(
        data,
        "part",
        "add",
        "Paint base",
        "--work-hours",
        "2",
        "--dry-hours",
        "48",
        "--depends-on",
        "Foam base",
    )) == 0
    capsys.readouterr()

    assert main(base_args(data, "part", "status", "Foam base", "in-progress")) == 0
    assert "in-progress" in capsys.readouterr().out

    schedule = tmp_path / "schedule.md"
    assert main(base_args(data, "schedule", "--output", str(schedule))) == 0
    assert "Wrote" in capsys.readouterr().out
    schedule_text = schedule.read_text(encoding="utf-8")
    assert "# Build schedule: Astarion" in schedule_text
    assert "Paint base" in schedule_text

    schedule_json_path = tmp_path / "schedule.json"
    assert main(base_args(
        data, "schedule", "--format", "json", "--output", str(schedule_json_path)
    )) == 0
    capsys.readouterr()
    payload = json.loads(schedule_json_path.read_text(encoding="utf-8"))
    assert payload["project"] == "Astarion"
    assert payload["con"]["days_away"] == 31

    shopping_path = tmp_path / "shopping.json"
    assert main(base_args(
        data, "shopping", "--format", "json", "--output", str(shopping_path)
    )) == 0
    capsys.readouterr()
    shopping = json.loads(shopping_path.read_text(encoding="utf-8"))
    assert shopping["items"][0]["material"] == "EVA Foam"
    assert shopping["items"][0]["buy"] == 3

    assert main(base_args(data, "status")) == 0
    status_out = capsys.readouterr().out
    assert "31 day(s) until the convention" in status_out
    assert "Foam base" in status_out
    assert "**Target budget:** $50.00 ($30.00 under)" in status_out

    assert main(base_args(data, "validate")) == 0
    assert "is valid" in capsys.readouterr().out


def test_missing_project_is_a_friendly_error(tmp_path, capsys):
    data = tmp_path / "missing.json"
    assert main(base_args(data, "status")) == 1
    err = capsys.readouterr().err
    assert "No project file" in err
    assert "cosplan init" in err


def test_init_refuses_to_clobber_without_force(tmp_path, capsys):
    data = tmp_path / "plan.json"
    assert main(["--data", str(data), "init", "First"]) == 0
    capsys.readouterr()
    assert main(["--data", str(data), "init", "Second"]) == 1
    assert "already exists" in capsys.readouterr().err
    assert main(["--data", str(data), "init", "Second", "--force"]) == 0
    assert "Created" in capsys.readouterr().out


def test_invalid_material_link_is_rejected(tmp_path, capsys):
    data = tmp_path / "plan.json"
    assert main(["--data", str(data), "init", "Test"]) == 0
    capsys.readouterr()
    assert main([
        "--data",
        str(data),
        "part",
        "add",
        "Cape",
        "--material",
        "Fabric",
    ]) == 1
    assert "MATERIAL:QUANTITY" in capsys.readouterr().err


def test_duplicate_part_is_rejected(tmp_path, capsys):
    data = tmp_path / "plan.json"
    assert main(["--data", str(data), "init", "Test"]) == 0
    assert main(["--data", str(data), "part", "add", "Wig"]) == 0
    capsys.readouterr()
    assert main(["--data", str(data), "part", "add", "wig"]) == 1
    assert "already exists" in capsys.readouterr().err


def test_part_and_material_edit_commands(tmp_path, capsys):
    data = tmp_path / "plan.json"
    assert main(["--data", str(data), "init", "Editable", "--budget", "20"]) == 0
    assert main([
        "--data", str(data), "material", "add", "EVA Foam",
        "--quantity", "4", "--have", "1", "--unit-cost", "5",
    ]) == 0
    assert main([
        "--data", str(data), "part", "add", "Foam base",
        "--work-hours", "4", "--material", "EVA Foam:2",
    ]) == 0
    assert main(["--data", str(data), "part", "add", "Wig"]) == 0
    capsys.readouterr()

    assert main([
        "--data", str(data), "part", "edit", "Foam base",
        "--work-hours", "5.5", "--dry-hours", "12",
        "--notes", "Cure overnight", "--depends-on", "Wig",
    ]) == 0
    assert "Updated part" in capsys.readouterr().out

    plan = json.loads(data.read_text(encoding="utf-8"))
    part = next(item for item in plan["parts"] if item["name"] == "Foam base")
    assert part["work_hours"] == 5.5
    assert part["dry_hours"] == 12
    assert part["notes"] == "Cure overnight"
    assert part["depends_on"] == ["wig"]

    assert main([
        "--data", str(data), "part", "edit", "Foam base",
        "--no-dependencies", "--no-materials",
    ]) == 0
    capsys.readouterr()
    plan = json.loads(data.read_text(encoding="utf-8"))
    part = next(item for item in plan["parts"] if item["name"] == "Foam base")
    assert part["depends_on"] == []
    assert part["materials"] == []

    assert main([
        "--data", str(data), "material", "edit", "EVA Foam",
        "--category", "foam", "--unit", "sheet",
        "--quantity", "6", "--have", "2", "--unit-cost", "7.5",
    ]) == 0
    capsys.readouterr()
    plan = json.loads(data.read_text(encoding="utf-8"))
    material = plan["materials"][0]
    assert material["quantity"] == 6
    assert material["have"] == 2
    assert material["unit_cost"] == 7.5
    assert material["category"] == "foam"


def test_config_updates_project_settings(tmp_path, capsys):
    data = tmp_path / "plan.json"
    assert main(["--data", str(data), "init", "Before"]) == 0
    assert main([
        "--data", str(data), "config",
        "--name", "After", "--con", "Gen Con",
        "--date", "2026-09-01", "--budget", "125",
    ]) == 0
    capsys.readouterr()

    plan = json.loads(data.read_text(encoding="utf-8"))
    assert plan["name"] == "After"
    assert plan["con_name"] == "Gen Con"
    assert plan["con_date"] == "2026-09-01"
    assert plan["budget"] == 125


def test_corrupt_project_files_produce_friendly_errors(tmp_path, capsys):
    data = tmp_path / "plan.json"

    data.write_text("{not json", encoding="utf-8")
    assert main(["--data", str(data), "status"]) == 1
    assert "not valid JSON" in capsys.readouterr().err

    data.write_text('{"name": "Broken", "buffer_days": "two"}', encoding="utf-8")
    assert main(["--data", str(data), "status"]) == 1
    assert "buffer_days" in capsys.readouterr().err

    data.write_bytes(b"\xff\xfe\x00")
    assert main(["--data", str(data), "status"]) == 1
    assert "not valid UTF-8" in capsys.readouterr().err


def test_suggest_uses_patched_suggestion(tmp_path, capsys, monkeypatch):
    data = tmp_path / "plan.json"
    assert main(["--data", str(data), "init", "Test"]) == 0
    assert main(["--data", str(data), "part", "add", "Wig"]) == 0
    capsys.readouterr()

    def fake_suggest(project, **kwargs):
        return Suggestion(
            source="model",
            text="1. Wig - sew it first.",
            order=["wig"],
            model=kwargs.get("model", ""),
            endpoint="http://planner.test/v1/chat/completions",
        )

    monkeypatch.setattr("cosplan.cli.suggest_build_order", fake_suggest)

    assert main(["--data", str(data), "suggest"]) == 0
    assert "1. Wig" in capsys.readouterr().out

    assert main([
        "--data",
        str(data),
        "suggest",
        "--format",
        "json",
        "--output",
        str(tmp_path / "suggestion.json"),
    ]) == 0
    capsys.readouterr()
    payload = json.loads(
        (tmp_path / "suggestion.json").read_text(encoding="utf-8")
    )
    assert payload["source"] == "model"
    assert payload["order"] == ["wig"]
