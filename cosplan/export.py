"""Markdown and JSON exports for schedules and shopping lists."""

from __future__ import annotations

import json
from typing import Any

from .model import Project
from .schedule import ScheduleResult, budget_status, budget_summary

_CURRENCY_SYMBOLS = {"USD": "$", "EUR": "EUR ", "GBP": "GBP "}


def format_money(value: float, currency: str) -> str:
    code = (currency or "USD").upper()
    symbol = _CURRENCY_SYMBOLS.get(code)
    if symbol is None:
        return f"{value:,.2f} {code}"
    if symbol.strip() == code:
        return f"{code} {value:,.2f}"
    return f"{symbol}{value:,.2f}"


def _cell(value: Any) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def _format_hours(value: float) -> str:
    return f"{value:g}"


def _dependency_names(project: Project, part) -> str:
    if not part.depends_on:
        return "-"
    names = []
    for slug in part.depends_on:
        try:
            names.append(project.part_by_slug(slug).name)
        except Exception:
            names.append(slug)
    return ", ".join(names)


def _budget_target_text(project: Project, money) -> str | None:
    status = budget_status(project)
    if status is None:
        return None
    if status["over"]:
        return (
            f"**Target budget:** {money(status['target'])} "
            f"({money(abs(status['difference']))} over)"
        )
    return (
        f"**Target budget:** {money(status['target'])} "
        f"({money(status['difference'])} under)"
    )


def _countdown_text(result: ScheduleResult) -> str:
    if result.con_date is None:
        return "No convention date set."
    days = (result.con_date - result.today).days
    if days > 0:
        return f"{days} day(s) until the convention."
    if days == 0:
        return "The convention is today."
    return f"The convention was {-days} day(s) ago."


def schedule_to_dict(project: Project, result: ScheduleResult) -> dict[str, Any]:
    days_away = (
        (result.con_date - result.today).days
        if result.con_date is not None
        else None
    )
    return {
        "project": project.name,
        "con": {
            "name": project.con_name,
            "date": project.con_date or None,
            "days_away": days_away,
        },
        "today": result.today.isoformat(),
        "deadline": result.deadline.isoformat() if result.deadline else None,
        "buffer_days": project.buffer_days,
        "hours_per_day": project.hours_per_day,
        "fits": result.fits,
        "overflow_days": result.overflow_days,
        "totals": {
            "work_hours": result.total_work_hours,
            "dry_hours": result.total_dry_hours,
        },
        "entries": [
            {
                "part": entry.part.name,
                "slug": entry.part.slug,
                "status": entry.part.status,
                "start": entry.start.isoformat(),
                "finish": entry.finish.isoformat(),
                "work_hours": entry.part.work_hours,
                "dry_hours": entry.part.dry_hours,
                "work_days": entry.work_days,
                "dry_days": entry.dry_days,
                "depends_on": list(entry.part.depends_on),
                "materials": [
                    {
                        "material": need.material,
                        "quantity": need.quantity,
                    }
                    for need in entry.part.materials
                ],
                "notes": entry.part.notes,
            }
            for entry in result.entries
        ],
    }


def schedule_json(project: Project, result: ScheduleResult) -> str:
    return json.dumps(
        schedule_to_dict(project, result), indent=2, sort_keys=False
    )


def schedule_markdown(project: Project, result: ScheduleResult) -> str:
    lines: list[str] = [f"# Build schedule: {project.name}", ""]
    if project.con_name:
        lines.append(f"**Convention:** {project.con_name}")
    lines.append(f"**Countdown:** {_countdown_text(result)}")
    if result.con_date is not None:
        lines.append(f"**Con date:** {result.con_date.isoformat()}")
    if result.deadline is not None:
        lines.append(
            f"**Build deadline:** {result.deadline.isoformat()} "
            f"({project.buffer_days} buffer day(s))"
        )
    lines.append(
        f"**Assumed pace:** {_format_hours(project.hours_per_day)} hour(s) per build day"
    )
    lines.append("")

    if not result.fits and result.overflow_days:
        lines.append(
            f"> Warning: this plan starts {result.overflow_days} day(s) before "
            "today. Reduce scope, add help, or pick a later convention."
        )
        lines.append("")

    if not result.entries:
        lines.append("All parts are marked done. Nothing left to schedule.")
        lines.append("")
        return "\n".join(lines).rstrip() + "\n"

    lines.append(
        "| Part | Status | Start | Finish | Work | Dry | Depends on |"
    )
    lines.append("| --- | --- | --- | --- | ---: | ---: | --- |")
    for entry in result.entries:
        lines.append(
            "| {name} | {status} | {start} | {finish} | {work} | {dry} | {deps} |".format(
                name=_cell(entry.part.name),
                status=_cell(entry.part.status),
                start=entry.start.isoformat(),
                finish=entry.finish.isoformat(),
                work=f"{_format_hours(entry.part.work_hours)}h "
                f"({entry.work_days}d)",
                dry=f"{_format_hours(entry.part.dry_hours)}h "
                f"({entry.dry_days}d)",
                deps=_cell(_dependency_names(project, entry.part)),
            )
        )
    lines.append("")
    lines.append(
        f"**Remaining work:** {_format_hours(result.total_work_hours)} hour(s); "
        f"**drying time:** {_format_hours(result.total_dry_hours)} hour(s)."
    )
    lines.append("")
    lines.append(
        "The scheduler reserves one part at a time in dependency order, "
        "including its drying window, so cure time cannot be skipped silently."
    )
    return "\n".join(lines).rstrip() + "\n"


def shopping_items(project: Project) -> list[dict[str, Any]]:
    items = []
    for material in project.materials:
        buy = material.buy_quantity
        if buy <= 0:
            continue
        items.append(
            {
                "material": material.name,
                "slug": material.slug,
                "category": material.category,
                "unit": material.unit,
                "need": material.quantity,
                "have": material.have,
                "buy": buy,
                "unit_cost": material.unit_cost,
                "line_cost": round(buy * material.unit_cost, 2),
            }
        )
    items.sort(key=lambda item: (item["category"].lower(), item["material"].lower()))
    return items


def shopping_to_dict(project: Project) -> dict[str, Any]:
    totals = budget_summary(project)
    payload = {
        "project": project.name,
        "currency": project.currency,
        "totals": totals,
        "items": shopping_items(project),
    }
    status = budget_status(project)
    if status is not None:
        payload["target_budget"] = status
    return payload


def shopping_json(project: Project) -> str:
    return json.dumps(shopping_to_dict(project), indent=2, sort_keys=False)


def shopping_markdown(project: Project) -> str:
    totals = budget_summary(project)
    items = shopping_items(project)
    money = lambda value: format_money(value, project.currency)

    lines: list[str] = [f"# Shopping list: {project.name}", ""]
    lines.append(f"**Planned budget:** {money(totals['planned'])}")
    target_line = _budget_target_text(project, money)
    if target_line:
        lines.append(target_line)
    lines.append(f"**Already owned:** {money(totals['owned'])}")
    lines.append(f"**Left to spend:** {money(totals['remaining'])}")
    lines.append("")

    if not items:
        lines.append("Nothing left to buy. Every material is fully covered.")
        return "\n".join(lines).rstrip() + "\n"

    lines.append("| Material | Category | Need | Have | Buy | Unit cost | Line cost |")
    lines.append("| --- | --- | ---: | ---: | ---: | ---: | ---: |")
    for item in items:
        lines.append(
            "| {name} | {category} | {need:g} {unit} | {have:g} | "
            "{buy:g} {unit} | {unit_cost} | {line_cost} |".format(
                name=_cell(item["material"]),
                category=_cell(item["category"]),
                need=item["need"],
                have=item["have"],
                buy=item["buy"],
                unit=_cell(item["unit"]),
                unit_cost=money(item["unit_cost"]),
                line_cost=money(item["line_cost"]),
            )
        )
    lines.append("")
    lines.append(f"**To buy:** {len(items)} material(s).")
    return "\n".join(lines).rstrip() + "\n"


def status_markdown(project: Project, result: ScheduleResult) -> str:
    totals = budget_summary(project)
    done = sum(1 for part in project.parts if part.status == "done")
    active = sum(
        1 for part in project.parts if part.status == "in-progress"
    )
    money = lambda value: format_money(value, project.currency)

    lines = [f"# {project.name}", ""]
    if project.con_name:
        lines.append(f"**Convention:** {project.con_name}")
    lines.append(f"**Countdown:** {_countdown_text(result)}")
    lines.append(
        f"**Parts:** {len(project.parts)} total, {done} done, "
        f"{active} in progress, {len(project.parts) - done - active} todo"
    )
    lines.append(
        f"**Budget:** {money(totals['planned'])} planned, "
        f"{money(totals['remaining'])} left to spend"
    )
    target_line = _budget_target_text(project, money)
    if target_line:
        lines.append(target_line)
    if result.entries:
        lines.append(
            f"**Schedule:** {result.earliest_start.isoformat()} to "
            f"{result.latest_finish.isoformat()} "
            f"({'fits' if result.fits else 'does not fit'})"
        )
    else:
        lines.append("**Schedule:** nothing pending")
    return "\n".join(lines).rstrip() + "\n"
