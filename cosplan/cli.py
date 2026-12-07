"""Command-line interface for the cosplay build planner."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path
import sys
from typing import Any

from . import __version__
from .ai import (
    DEFAULT_BASE_URL,
    DEFAULT_MODEL,
    suggest_build_order,
)
from .export import (
    format_money,
    schedule_json,
    schedule_markdown,
    shopping_json,
    shopping_markdown,
    status_markdown,
)
from .model import (
    STATUSES,
    Material,
    MaterialNeed,
    Part,
    Project,
    ProjectError,
    parse_date,
    validate_project,
)
from .schedule import build_schedule
from .storage import load_project, save_project


def _today(args: argparse.Namespace) -> dt.date:
    if getattr(args, "today", None):
        return parse_date(args.today)
    return dt.date.today()


def _load(args: argparse.Namespace) -> Project:
    return load_project(args.data)


def _write(text: str, output: str | None) -> None:
    if not text.endswith("\n"):
        text += "\n"
    if output:
        target = Path(output)
        if target.parent and not target.parent.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        print(f"Wrote {target}")
    else:
        print(text, end="")


def _table(headers: list[str], rows: list[list[str]]) -> str:
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for row in rows:
        cells = [str(cell).replace("|", "\\|") for cell in row]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _dependency_label(project: Project, part: Part) -> str:
    if not part.depends_on:
        return "-"
    names = []
    for slug in part.depends_on:
        try:
            names.append(project.part_by_slug(slug).name)
        except ProjectError:
            names.append(slug)
    return ", ".join(names)


def _split_material_arg(raw: str) -> tuple[str, float]:
    if ":" not in raw:
        raise ProjectError(
            f"Material link {raw!r} must use MATERIAL:QUANTITY, for example 'EVA foam:2'"
        )
    reference, quantity_text = raw.rsplit(":", 1)
    if not reference.strip():
        raise ProjectError(f"Material link {raw!r} is missing a material name")
    try:
        quantity = float(quantity_text)
    except ValueError as exc:
        raise ProjectError(
            f"Material link {raw!r} has a non-numeric quantity"
        ) from exc
    if quantity <= 0:
        raise ProjectError(f"Material link {raw!r} must have a positive quantity")
    return reference.strip(), quantity


def cmd_init(args: argparse.Namespace) -> int:
    target = Path(args.data)
    if target.exists() and not args.force:
        raise ProjectError(
            f"{target} already exists. Use --force to replace it."
        )
    project = Project(
        name=args.name,
        con_name=args.con_name,
        con_date=args.con_date,
        buffer_days=args.buffer_days,
        hours_per_day=args.hours_per_day,
        currency=args.currency,
        budget=args.budget,
    )
    validate_project(project)
    save_project(project, target)
    print(f"Created {target} for {project.name}.")
    return 0


def cmd_config(args: argparse.Namespace) -> int:
    project = _load(args)
    for attribute in (
        "name",
        "con_name",
        "con_date",
        "buffer_days",
        "hours_per_day",
        "currency",
        "budget",
    ):
        value = getattr(args, attribute, None)
        if value is not None:
            setattr(project, attribute, value)
    validate_project(project)
    save_project(project, args.data)
    print(f"Updated {args.data}.")
    return 0


def cmd_part_add(args: argparse.Namespace) -> int:
    project = _load(args)
    dependencies = []
    for reference in args.depends_on:
        dependencies.append(project.part_by_slug(reference).slug)

    needs: list[MaterialNeed] = []
    for raw in args.material:
        reference, quantity = _split_material_arg(raw)
        material = project.material_by_slug(reference)
        needs.append(MaterialNeed(material=material.slug, quantity=quantity))

    part = Part(
        name=args.name,
        work_hours=args.work_hours,
        dry_hours=args.dry_hours,
        status=args.status,
        depends_on=dependencies,
        materials=needs,
        notes=args.notes,
    )
    project.add_part(part)
    validate_project(project)
    save_project(project, args.data)
    print(f"Added part {part.name!r} ({part.slug}).")
    return 0


def cmd_part_edit(args: argparse.Namespace) -> int:
    project = _load(args)
    part = project.part_by_slug(args.name_or_slug)

    if args.work_hours is not None:
        part.work_hours = args.work_hours
    if args.dry_hours is not None:
        part.dry_hours = args.dry_hours
    if args.status is not None:
        part.status = args.status
    if args.notes is not None:
        part.notes = args.notes

    if args.no_dependencies:
        part.depends_on = []
    elif args.depends_on is not None:
        part.depends_on = [
            project.part_by_slug(reference).slug
            for reference in args.depends_on
        ]

    if args.no_materials:
        part.materials = []
    elif args.material is not None:
        needs: list[MaterialNeed] = []
        for raw in args.material:
            reference, quantity = _split_material_arg(raw)
            material = project.material_by_slug(reference)
            needs.append(MaterialNeed(material=material.slug, quantity=quantity))
        part.materials = needs

    validate_project(project)
    save_project(project, args.data)
    print(f"Updated part {part.name!r}.")
    return 0


def cmd_part_status(args: argparse.Namespace) -> int:
    project = _load(args)
    part = project.part_by_slug(args.name_or_slug)
    part.status = args.status
    validate_project(project)
    save_project(project, args.data)
    print(f"Part {part.name!r} is now {part.status}.")
    return 0


def cmd_part_remove(args: argparse.Namespace) -> int:
    project = _load(args)
    part = project.remove_part(args.name_or_slug)
    validate_project(project)
    save_project(project, args.data)
    print(f"Removed part {part.name!r}.")
    return 0


def cmd_part_list(args: argparse.Namespace) -> int:
    project = _load(args)
    if not project.parts:
        print("No parts yet. Add one with 'cosplan part add'.")
        return 0
    rows = []
    for part in project.parts:
        materials = ", ".join(
            f"{need.material} x{need.quantity:g}" for need in part.materials
        ) or "-"
        rows.append(
            [
                part.name,
                part.status,
                f"{part.work_hours:g}h",
                f"{part.dry_hours:g}h",
                _dependency_label(project, part),
                materials,
            ]
        )
    print(_table(
        ["Part", "Status", "Work", "Dry", "Depends on", "Materials"], rows
    ))
    return 0


def cmd_material_add(args: argparse.Namespace) -> int:
    project = _load(args)
    material = Material(
        name=args.name,
        category=args.category,
        unit=args.unit,
        quantity=args.quantity,
        have=args.have,
        unit_cost=args.unit_cost,
    )
    project.add_material(material)
    validate_project(project)
    save_project(project, args.data)
    print(f"Added material {material.name!r} ({material.slug}).")
    return 0


def cmd_material_edit(args: argparse.Namespace) -> int:
    project = _load(args)
    material = project.material_by_slug(args.name_or_slug)
    for attribute in ("category", "unit", "quantity", "have", "unit_cost"):
        value = getattr(args, attribute, None)
        if value is not None:
            setattr(material, attribute, value)
    validate_project(project)
    save_project(project, args.data)
    print(f"Updated material {material.name!r}.")
    return 0


def cmd_material_remove(args: argparse.Namespace) -> int:
    project = _load(args)
    material = project.remove_material(args.name_or_slug)
    validate_project(project)
    save_project(project, args.data)
    print(f"Removed material {material.name!r}.")
    return 0


def cmd_material_list(args: argparse.Namespace) -> int:
    project = _load(args)
    if not project.materials:
        print("No materials yet. Add one with 'cosplan material add'.")
        return 0
    rows = []
    for material in project.materials:
        rows.append(
            [
                material.name,
                material.category,
                f"{material.quantity:g} {material.unit}",
                f"{material.have:g} {material.unit}",
                format_money(material.unit_cost, project.currency),
                format_money(material.remaining_cost, project.currency),
            ]
        )
    print(_table(
        ["Material", "Category", "Need", "Have", "Unit cost", "Left to spend"],
        rows,
    ))
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    project = _load(args)
    result = build_schedule(project, _today(args))
    print(status_markdown(project, result), end="")
    if project.parts:
        print()
        print(_table(
            ["Part", "Status", "Work", "Dry", "Depends on"],
            [
                [
                    part.name,
                    part.status,
                    f"{part.work_hours:g}h",
                    f"{part.dry_hours:g}h",
                    _dependency_label(project, part),
                ]
                for part in project.parts
            ],
        ))
    return 0


def cmd_schedule(args: argparse.Namespace) -> int:
    project = _load(args)
    result = build_schedule(project, _today(args))
    if args.format == "json":
        _write(schedule_json(project, result), args.output)
    else:
        _write(schedule_markdown(project, result), args.output)
    return 0


def cmd_shopping(args: argparse.Namespace) -> int:
    project = _load(args)
    if args.format == "json":
        _write(shopping_json(project), args.output)
    else:
        _write(shopping_markdown(project), args.output)
    return 0


def cmd_suggest(args: argparse.Namespace) -> int:
    project = _load(args)
    suggestion = suggest_build_order(
        project,
        base_url=args.base_url,
        model=args.model,
        api_key=os.environ.get("COSPLAN_API_KEY"),
        timeout=args.timeout,
    )
    if args.format == "json":
        payload: dict[str, Any] = {
            "source": suggestion.source,
            "model": suggestion.model,
            "endpoint": suggestion.endpoint,
            "order": suggestion.order,
            "text": suggestion.text,
        }
        if suggestion.error:
            payload["error"] = suggestion.error
        _write(json.dumps(payload, indent=2), args.output)
    else:
        _write(suggestion.text, args.output)
    if suggestion.error:
        print(
            f"note: used local fallback ({suggestion.error})",
            file=sys.stderr,
        )
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    project = _load(args)
    validate_project(project)
    print(f"{args.data} is valid.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cosplan",
        description=(
            "Local-first cosplay build planner for parts, materials, budgets, "
            "drying time, and convention deadlines."
        ),
    )
    parser.add_argument(
        "--data",
        default="cosplan.json",
        help="Path to the project JSON file (default: cosplan.json)",
    )
    parser.add_argument(
        "--today",
        default=None,
        help="Override today's date (YYYY-MM-DD) for deterministic output",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    init = subparsers.add_parser("init", help="Create a new build plan")
    init.add_argument("name", help="Costume name")
    init.add_argument("--con", dest="con_name", default="", help="Convention name")
    init.add_argument("--date", dest="con_date", default="", help="Con date YYYY-MM-DD")
    init.add_argument("--buffer-days", type=int, default=2, help="Days to reserve before the con")
    init.add_argument("--hours-per-day", type=float, default=2.0, help="Build hours per day")
    init.add_argument("--currency", default="USD", help="Currency code (default: USD)")
    init.add_argument("--budget", type=float, default=0.0, help="Optional total budget target")
    init.add_argument("--force", action="store_true", help="Overwrite an existing plan")
    init.set_defaults(func=cmd_init)

    config = subparsers.add_parser("config", help="Update project settings")
    config.add_argument("--name", default=None)
    config.add_argument("--con", dest="con_name", default=None)
    config.add_argument("--date", dest="con_date", default=None)
    config.add_argument("--buffer-days", type=int, default=None)
    config.add_argument("--hours-per-day", type=float, default=None)
    config.add_argument("--currency", default=None)
    config.add_argument("--budget", type=float, default=None)
    config.set_defaults(func=cmd_config)

    part = subparsers.add_parser("part", help="Manage costume parts")
    part_sub = part.add_subparsers(dest="part_command", required=True)

    part_add = part_sub.add_parser("add", help="Add a costume part")
    part_add.add_argument("name")
    part_add.add_argument(
        "--work-hours",
        type=float,
        default=0.0,
        help="Hands-on build hours (sewing, cutting, sanding, assembly)",
    )
    part_add.add_argument("--dry-hours", type=float, default=0.0)
    part_add.add_argument("--status", choices=STATUSES, default="todo")
    part_add.add_argument("--depends-on", action="append", default=[], metavar="PART")
    part_add.add_argument(
        "--material",
        action="append",
        default=[],
        metavar="MATERIAL:QTY",
        help="Link a material and quantity, repeatable",
    )
    part_add.add_argument("--notes", default="")
    part_add.set_defaults(func=cmd_part_add)

    part_edit = part_sub.add_parser("edit", help="Update a part's time, status, links, or notes")
    part_edit.add_argument("name_or_slug")
    part_edit.add_argument("--work-hours", type=float, default=None)
    part_edit.add_argument("--dry-hours", type=float, default=None)
    part_edit.add_argument("--status", choices=STATUSES, default=None)
    part_edit.add_argument("--notes", default=None)
    part_edit.add_argument(
        "--depends-on",
        action="append",
        default=None,
        metavar="PART",
        help="Replace dependencies with the listed parts",
    )
    part_edit.add_argument(
        "--no-dependencies",
        action="store_true",
        help="Remove all dependencies",
    )
    part_edit.add_argument(
        "--material",
        action="append",
        default=None,
        metavar="MATERIAL:QTY",
        help="Replace material links with the listed materials",
    )
    part_edit.add_argument(
        "--no-materials",
        action="store_true",
        help="Remove all material links",
    )
    part_edit.set_defaults(func=cmd_part_edit)

    part_status = part_sub.add_parser("status", help="Set a part's status")
    part_status.add_argument("name_or_slug")
    part_status.add_argument("status", choices=STATUSES)
    part_status.set_defaults(func=cmd_part_status)

    part_list = part_sub.add_parser("list", help="List parts")
    part_list.set_defaults(func=cmd_part_list)

    part_remove = part_sub.add_parser("remove", help="Remove a part")
    part_remove.add_argument("name_or_slug")
    part_remove.set_defaults(func=cmd_part_remove)

    material = subparsers.add_parser("material", help="Manage materials")
    material_sub = material.add_subparsers(dest="material_command", required=True)

    material_add = material_sub.add_parser("add", help="Add a material")
    material_add.add_argument("name")
    material_add.add_argument("--category", default="misc")
    material_add.add_argument("--unit", default="unit")
    material_add.add_argument("--quantity", type=float, default=0.0)
    material_add.add_argument("--have", type=float, default=0.0)
    material_add.add_argument("--unit-cost", type=float, default=0.0)
    material_add.set_defaults(func=cmd_material_add)

    material_edit = material_sub.add_parser(
        "edit", help="Update a material's stock, cost, unit, or category"
    )
    material_edit.add_argument("name_or_slug")
    material_edit.add_argument("--category", default=None)
    material_edit.add_argument("--unit", default=None)
    material_edit.add_argument("--quantity", type=float, default=None)
    material_edit.add_argument("--have", type=float, default=None)
    material_edit.add_argument("--unit-cost", type=float, default=None)
    material_edit.set_defaults(func=cmd_material_edit)

    material_list = material_sub.add_parser("list", help="List materials")
    material_list.set_defaults(func=cmd_material_list)

    material_remove = material_sub.add_parser("remove", help="Remove a material")
    material_remove.add_argument("name_or_slug")
    material_remove.set_defaults(func=cmd_material_remove)

    subparsers.add_parser("status", help="Show countdown, budget, and schedule").set_defaults(
        func=cmd_status
    )

    schedule = subparsers.add_parser("schedule", help="Export the build schedule")
    schedule.add_argument("--format", choices=("md", "json"), default="md")
    schedule.add_argument("--output", default=None, help="Write to a file")
    schedule.set_defaults(func=cmd_schedule)

    shopping = subparsers.add_parser("shopping", help="Export the shopping list")
    shopping.add_argument("--format", choices=("md", "json"), default="md")
    shopping.add_argument("--output", default=None, help="Write to a file")
    shopping.set_defaults(func=cmd_shopping)

    suggest = subparsers.add_parser(
        "suggest", help="Ask an OpenAI-compatible endpoint for a build order"
    )
    suggest.add_argument("--base-url", default=DEFAULT_BASE_URL)
    suggest.add_argument("--model", default=DEFAULT_MODEL)
    suggest.add_argument("--timeout", type=float, default=30.0)
    suggest.add_argument("--format", choices=("md", "json"), default="md")
    suggest.add_argument("--output", default=None, help="Write to a file")
    suggest.set_defaults(func=cmd_suggest)

    subparsers.add_parser("validate", help="Validate the project file").set_defaults(
        func=cmd_validate
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except ProjectError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
