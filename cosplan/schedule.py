"""Backward build scheduling that accounts for work and drying time."""

from __future__ import annotations

from dataclasses import dataclass
import datetime as dt
import math

from .model import Part, Project, parse_date, topological_parts


@dataclass
class ScheduleEntry:
    part: Part
    start: dt.date
    finish: dt.date
    work_days: int
    dry_days: int


@dataclass
class ScheduleResult:
    entries: list[ScheduleEntry]
    today: dt.date
    con_date: dt.date | None
    deadline: dt.date | None
    fits: bool
    overflow_days: int
    total_work_hours: float
    total_dry_hours: float

    @property
    def earliest_start(self) -> dt.date | None:
        return self.entries[0].start if self.entries else None

    @property
    def latest_finish(self) -> dt.date | None:
        return self.entries[-1].finish if self.entries else None


def part_days(part: Part, hours_per_day: float) -> tuple[int, int]:
    work_days = math.ceil(part.work_hours / hours_per_day) if part.work_hours > 0 else 0
    dry_days = math.ceil(part.dry_hours / 24.0) if part.dry_hours > 0 else 0
    return work_days, dry_days


def con_deadline(project: Project) -> dt.date | None:
    if not project.con_date:
        return None
    return parse_date(project.con_date) - dt.timedelta(days=project.buffer_days)


def days_until_con(project: Project, today: dt.date) -> int | None:
    if not project.con_date:
        return None
    return (parse_date(project.con_date) - today).days


def build_schedule(
    project: Project, today: dt.date | None = None
) -> ScheduleResult:
    """Schedule unfinished parts so the last one lands on the deadline.

    Parts are processed in reverse dependency order: anything a part depends
    on is scheduled earlier. Each part claims one or more whole calendar days
    for work plus its drying window. When no con date is set the plan runs
    forward from today instead.
    """
    reference = today or dt.date.today()
    ordered = topological_parts(project)
    pending = [part for part in ordered if part.status != "done"]
    total_work = round(sum(part.work_hours for part in pending), 4)
    total_dry = round(sum(part.dry_hours for part in pending), 4)

    con = parse_date(project.con_date) if project.con_date else None
    deadline = con_deadline(project)

    if deadline is None:
        entries = _forward_entries(pending, reference, project.hours_per_day)
        return ScheduleResult(
            entries=entries,
            today=reference,
            con_date=con,
            deadline=None,
            fits=True,
            overflow_days=0,
            total_work_hours=total_work,
            total_dry_hours=total_dry,
        )

    entries = _backward_entries(
        pending, deadline, project.hours_per_day
    )
    earliest = entries[0].start if entries else reference
    fits = earliest >= reference
    overflow_days = max(0, (reference - earliest).days)
    return ScheduleResult(
        entries=entries,
        today=reference,
        con_date=con,
        deadline=deadline,
        fits=fits,
        overflow_days=overflow_days,
        total_work_hours=total_work,
        total_dry_hours=total_dry,
    )


def _forward_entries(
    parts: list[Part], start: dt.date, hours_per_day: float
) -> list[ScheduleEntry]:
    entries: list[ScheduleEntry] = []
    cursor = start
    for part in parts:
        work_days, dry_days = part_days(part, hours_per_day)
        span = max(1, work_days + dry_days)
        finish = cursor + dt.timedelta(days=span - 1)
        entries.append(
            ScheduleEntry(
                part=part,
                start=cursor,
                finish=finish,
                work_days=work_days,
                dry_days=dry_days,
            )
        )
        cursor = finish + dt.timedelta(days=1)
    return entries


def _backward_entries(
    parts: list[Part], deadline: dt.date, hours_per_day: float
) -> list[ScheduleEntry]:
    entries: list[ScheduleEntry] = []
    cursor = deadline
    for part in reversed(parts):
        work_days, dry_days = part_days(part, hours_per_day)
        span = max(1, work_days + dry_days)
        start = cursor - dt.timedelta(days=span - 1)
        entries.append(
            ScheduleEntry(
                part=part,
                start=start,
                finish=cursor,
                work_days=work_days,
                dry_days=dry_days,
            )
        )
        cursor = start - dt.timedelta(days=1)
    entries.reverse()
    return entries


def budget_summary(project: Project) -> dict[str, float]:
    planned = round(sum(item.planned_cost for item in project.materials), 2)
    remaining = round(sum(item.remaining_cost for item in project.materials), 2)
    owned = round(
        sum(
            min(item.have, item.quantity) * item.unit_cost
            for item in project.materials
        ),
        2,
    )
    return {
        "planned": planned,
        "owned": owned,
        "remaining": remaining,
    }


def budget_status(project: Project) -> dict[str, float] | None:
    """Compare the planned material total with the optional target budget."""
    if project.budget <= 0:
        return None
    planned = budget_summary(project)["planned"]
    difference = round(project.budget - planned, 2)
    return {
        "target": round(project.budget, 2),
        "planned": planned,
        "difference": difference,
        "over": difference < 0,
    }
