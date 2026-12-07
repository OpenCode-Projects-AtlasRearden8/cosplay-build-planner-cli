import datetime as dt

from cosplan.model import Material, Part, Project
from cosplan.schedule import (
    budget_status,
    budget_summary,
    build_schedule,
    days_until_con,
    part_days,
)


def schedule_project() -> Project:
    project = Project(
        name="Astarion",
        con_name="Gen Con",
        con_date="2026-06-01",
        buffer_days=2,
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
    project.add_part(Part(name="Wig", work_hours=3, dry_hours=0))
    return project


def test_backward_schedule_reserves_drying_days_and_dependencies():
    project = schedule_project()
    result = build_schedule(project, today=dt.date(2026, 5, 20))

    assert result.deadline == dt.date(2026, 5, 30)
    assert result.fits is True
    assert result.overflow_days == 0

    by_name = {entry.part.name: entry for entry in result.entries}
    assert by_name["Foam base"].start == dt.date(2026, 5, 23)
    assert by_name["Foam base"].finish == dt.date(2026, 5, 25)
    assert by_name["Foam base"].work_days == 2
    assert by_name["Foam base"].dry_days == 1

    assert by_name["Wig"].start == dt.date(2026, 5, 26)
    assert by_name["Wig"].finish == dt.date(2026, 5, 27)
    assert by_name["Wig"].work_days == 2

    assert by_name["Paint base"].start == dt.date(2026, 5, 28)
    assert by_name["Paint base"].finish == dt.date(2026, 5, 30)
    assert by_name["Paint base"].work_days == 1
    assert by_name["Paint base"].dry_days == 2

    assert by_name["Foam base"].finish < by_name["Paint base"].start


def test_schedule_detects_overflow_past_today():
    project = schedule_project()
    result = build_schedule(project, today=dt.date(2026, 5, 29))

    assert result.fits is False
    assert result.earliest_start == dt.date(2026, 5, 23)
    assert result.overflow_days == 6


def test_schedule_without_con_date_runs_forward_from_today():
    project = Project(name="No deadline")
    project.add_part(Part(name="Cut foam", work_hours=3, dry_hours=0))
    project.add_part(Part(name="Sew lining", work_hours=1, dry_hours=0))

    result = build_schedule(project, today=dt.date(2026, 2, 1))

    assert result.deadline is None
    assert result.con_date is None
    assert result.fits is True
    assert result.entries[0].start == dt.date(2026, 2, 1)
    assert result.entries[0].finish == dt.date(2026, 2, 2)
    assert result.entries[1].start == dt.date(2026, 2, 3)


def test_done_parts_are_excluded_from_remaining_schedule():
    project = schedule_project()
    project.part_by_slug("wig").status = "done"

    result = build_schedule(project, today=dt.date(2026, 5, 20))

    assert [entry.part.name for entry in result.entries] == [
        "Foam base",
        "Paint base",
    ]
    assert result.total_work_hours == 6
    assert result.total_dry_hours == 72


def test_all_done_has_empty_schedule():
    project = schedule_project()
    for part in project.parts:
        part.status = "done"

    result = build_schedule(project, today=dt.date(2026, 5, 20))

    assert result.entries == []
    assert result.fits is True
    assert result.earliest_start is None


def test_part_days_rounds_partial_time_up():
    part = Part(name="Cure", work_hours=0.5, dry_hours=25)
    assert part_days(part, 2.0) == (1, 2)
    assert part_days(Part(name="Zero"), 2.0) == (0, 0)


def test_budget_summary_tracks_owned_and_remaining():
    project = schedule_project()
    project.add_material(
        Material(name="Foam", quantity=4, have=1, unit_cost=5)
    )
    project.add_material(
        Material(name="Paint", quantity=2, have=2, unit_cost=5)
    )

    assert budget_summary(project) == {
        "planned": 30.0,
        "owned": 15.0,
        "remaining": 15.0,
    }


def test_budget_status_compares_planned_total_to_target():
    project = schedule_project()
    project.add_material(Material(name="Foam", quantity=4, have=1, unit_cost=5))
    project.budget = 30
    status = budget_status(project)
    assert status == {
        "target": 30.0,
        "planned": 20.0,
        "difference": 10.0,
        "over": False,
    }

    project.budget = 15
    assert budget_status(project)["over"] is True
    assert budget_status(project)["difference"] == -5.0

    project.budget = 0
    assert budget_status(project) is None


def test_days_until_con_counts_calendar_days():
    project = schedule_project()
    assert days_until_con(project, dt.date(2026, 5, 31)) == 1
    assert days_until_con(Project(name="None"), dt.date(2026, 5, 31)) is None
