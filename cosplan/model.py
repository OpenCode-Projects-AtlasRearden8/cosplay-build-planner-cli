"""Data model and validation for cosplay build plans."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
import datetime as dt
import re
from typing import Any


STATUSES = ("todo", "in-progress", "done")
_SCHEMA_VERSION = 1
_SLUG_SEPARATORS = re.compile(r"[^a-z0-9]+")


class ProjectError(ValueError):
    """Raised when a project is missing data or contains invalid data."""


def slugify(value: str) -> str:
    """Turn a display name into a stable lowercase identifier."""
    slug = _SLUG_SEPARATORS.sub("-", value.strip().lower()).strip("-")
    if not slug:
        raise ProjectError(f"Cannot derive an identifier from {value!r}")
    return slug


def parse_date(value: str) -> dt.date:
    try:
        return dt.date.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise ProjectError(
            f"Invalid date {value!r}; use ISO format YYYY-MM-DD"
        ) from exc


def _non_negative(value: Any, label: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ProjectError(f"{label} must be a number") from exc
    if number < 0:
        raise ProjectError(f"{label} cannot be negative")
    return number


def _non_negative_int(value: Any, label: str) -> int:
    if isinstance(value, bool):
        raise ProjectError(f"{label} must be a whole number")
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise ProjectError(f"{label} must be a whole number") from exc
    if isinstance(value, float) and value != number:
        raise ProjectError(f"{label} must be a whole number")
    if number < 0:
        raise ProjectError(f"{label} cannot be negative")
    return number


@dataclass
class MaterialNeed:
    """A reference from a costume part to a material and quantity."""

    material: str
    quantity: float = 1.0

    def to_dict(self) -> dict[str, Any]:
        return {"material": self.material, "quantity": self.quantity}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MaterialNeed":
        return cls(
            material=str(data["material"]),
            quantity=_non_negative(data.get("quantity", 1.0), "quantity"),
        )


@dataclass
class Part:
    name: str
    work_hours: float = 0.0
    dry_hours: float = 0.0
    status: str = "todo"
    depends_on: list[str] = field(default_factory=list)
    materials: list[MaterialNeed] = field(default_factory=list)
    notes: str = ""

    @property
    def slug(self) -> str:
        return slugify(self.name)

    def to_dict(self) -> dict[str, Any]:
        return {
            "slug": self.slug,
            "name": self.name,
            "work_hours": self.work_hours,
            "dry_hours": self.dry_hours,
            "status": self.status,
            "depends_on": list(self.depends_on),
            "materials": [need.to_dict() for need in self.materials],
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Part":
        return cls(
            name=str(data["name"]),
            work_hours=_non_negative(data.get("work_hours", 0.0), "work_hours"),
            dry_hours=_non_negative(data.get("dry_hours", 0.0), "dry_hours"),
            status=str(data.get("status", "todo")),
            depends_on=[str(item) for item in data.get("depends_on", [])],
            materials=[
                MaterialNeed.from_dict(item)
                for item in data.get("materials", [])
            ],
            notes=str(data.get("notes", "")),
        )


@dataclass
class Material:
    name: str
    category: str = "misc"
    unit: str = "unit"
    quantity: float = 0.0
    have: float = 0.0
    unit_cost: float = 0.0

    @property
    def slug(self) -> str:
        return slugify(self.name)

    @property
    def planned_cost(self) -> float:
        return round(self.quantity * self.unit_cost, 2)

    @property
    def buy_quantity(self) -> float:
        return max(0.0, round(self.quantity - self.have, 4))

    @property
    def remaining_cost(self) -> float:
        return round(self.buy_quantity * self.unit_cost, 2)

    def to_dict(self) -> dict[str, Any]:
        return {
            "slug": self.slug,
            "name": self.name,
            "category": self.category,
            "unit": self.unit,
            "quantity": self.quantity,
            "have": self.have,
            "unit_cost": self.unit_cost,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Material":
        return cls(
            name=str(data["name"]),
            category=str(data.get("category", "misc")),
            unit=str(data.get("unit", "unit")),
            quantity=_non_negative(data.get("quantity", 0.0), "quantity"),
            have=_non_negative(data.get("have", 0.0), "have"),
            unit_cost=_non_negative(data.get("unit_cost", 0.0), "unit_cost"),
        )


@dataclass
class Project:
    name: str = "Untitled Costume"
    con_name: str = ""
    con_date: str = ""
    buffer_days: int = 2
    hours_per_day: float = 2.0
    currency: str = "USD"
    budget: float = 0.0
    parts: list[Part] = field(default_factory=list)
    materials: list[Material] = field(default_factory=list)

    def part_by_slug(self, reference: str) -> Part:
        """Find a part by slug or case-insensitive display name."""
        wanted = reference.strip().lower()
        for part in self.parts:
            if part.slug == wanted or part.name.strip().lower() == wanted:
                return part
        raise ProjectError(f"Unknown part {reference!r}")

    def material_by_slug(self, reference: str) -> Material:
        """Find a material by slug or case-insensitive display name."""
        wanted = reference.strip().lower()
        for material in self.materials:
            if material.slug == wanted or material.name.strip().lower() == wanted:
                return material
        raise ProjectError(f"Unknown material {reference!r}")

    def add_part(self, part: Part) -> None:
        if any(existing.slug == part.slug for existing in self.parts):
            raise ProjectError(f"A part named {part.name!r} already exists")
        self.parts.append(part)

    def add_material(self, material: Material) -> None:
        if any(existing.slug == material.slug for existing in self.materials):
            raise ProjectError(
                f"A material named {material.name!r} already exists"
            )
        self.materials.append(material)

    def remove_part(self, reference: str) -> Part:
        part = self.part_by_slug(reference)
        self.parts.remove(part)
        for other in self.parts:
            if part.slug in other.depends_on:
                other.depends_on = [
                    item for item in other.depends_on if item != part.slug
                ]
        return part

    def remove_material(self, reference: str) -> Material:
        material = self.material_by_slug(reference)
        self.materials.remove(material)
        for part in self.parts:
            part.materials = [
                need for need in part.materials if need.material != material.slug
            ]
        return material

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": _SCHEMA_VERSION,
            "name": self.name,
            "con_name": self.con_name,
            "con_date": self.con_date,
            "buffer_days": self.buffer_days,
            "hours_per_day": self.hours_per_day,
            "currency": self.currency,
            "budget": self.budget,
            "parts": [part.to_dict() for part in self.parts],
            "materials": [material.to_dict() for material in self.materials],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Project":
        if not isinstance(data, dict):
            raise ProjectError("Project data must be a JSON object")
        version = data.get("schema_version", _SCHEMA_VERSION)
        if version != _SCHEMA_VERSION:
            raise ProjectError(
                f"Unsupported schema version {version!r}; expected {_SCHEMA_VERSION}"
            )
        try:
            project = cls(
                name=str(data.get("name", "Untitled Costume")),
                con_name=str(data.get("con_name", "")),
                con_date=str(data.get("con_date", "")),
                buffer_days=_non_negative_int(
                    data.get("buffer_days", 2), "buffer_days"
                ),
                hours_per_day=_non_negative(
                    data.get("hours_per_day", 2.0), "hours_per_day"
                ),
                currency=str(data.get("currency", "USD")),
                budget=_non_negative(data.get("budget", 0.0), "budget"),
                parts=[Part.from_dict(item) for item in data.get("parts", [])],
                materials=[
                    Material.from_dict(item)
                    for item in data.get("materials", [])
                ],
            )
        except ProjectError:
            raise
        except (KeyError, TypeError, ValueError) as exc:
            raise ProjectError(f"Invalid project data: {exc}") from exc
        validate_project(project)
        return project


def topological_parts(project: Project) -> list[Part]:
    """Return parts in dependency-first order, raising on cycles."""
    by_slug = {part.slug: part for part in project.parts}
    indegree = {slug: 0 for slug in by_slug}
    children: dict[str, list[str]] = defaultdict(list)

    for part in project.parts:
        for dependency in part.depends_on:
            if dependency not in by_slug:
                raise ProjectError(
                    f"Part {part.name!r} depends on unknown part {dependency!r}"
                )
            children[dependency].append(part.slug)
            indegree[part.slug] += 1

    queue = [
        part.slug for part in project.parts if indegree[part.slug] == 0
    ]
    ordered: list[str] = []
    while queue:
        current = queue.pop(0)
        ordered.append(current)
        for child in children[current]:
            indegree[child] -= 1
            if indegree[child] == 0:
                queue.append(child)

    if len(ordered) != len(project.parts):
        cycle = sorted(
            slug for slug, count in indegree.items() if count > 0
        )
        raise ProjectError(
            "Dependency cycle detected among: " + ", ".join(cycle)
        )
    return [by_slug[slug] for slug in ordered]


def validate_project(project: Project) -> None:
    """Validate the whole project and raise ProjectError on the first problem."""
    if not project.name.strip():
        raise ProjectError("Project name cannot be empty")
    if project.con_date:
        parse_date(project.con_date)
    project.buffer_days = _non_negative_int(
        project.buffer_days, "buffer_days"
    )
    project.hours_per_day = _non_negative(
        project.hours_per_day, "hours_per_day"
    )
    if project.hours_per_day <= 0:
        raise ProjectError("hours_per_day must be greater than zero")
    if not project.currency.strip():
        raise ProjectError("currency cannot be empty")
    project.budget = _non_negative(project.budget, "budget")

    part_slugs: set[str] = set()
    for part in project.parts:
        if not part.name.strip():
            raise ProjectError("Part name cannot be empty")
        if part.slug in part_slugs:
            raise ProjectError(f"Duplicate part identifier {part.slug!r}")
        part_slugs.add(part.slug)
        if part.status not in STATUSES:
            raise ProjectError(
                f"Part {part.name!r} has invalid status {part.status!r}; "
                f"expected one of {', '.join(STATUSES)}"
            )
        _non_negative(part.work_hours, "work_hours")
        _non_negative(part.dry_hours, "dry_hours")

    material_slugs: set[str] = set()
    for material in project.materials:
        if not material.name.strip():
            raise ProjectError("Material name cannot be empty")
        if material.slug in material_slugs:
            raise ProjectError(
                f"Duplicate material identifier {material.slug!r}"
            )
        material_slugs.add(material.slug)
        _non_negative(material.quantity, "quantity")
        _non_negative(material.have, "have")
        _non_negative(material.unit_cost, "unit_cost")

    for part in project.parts:
        for dependency in part.depends_on:
            if dependency not in part_slugs:
                raise ProjectError(
                    f"Part {part.name!r} depends on unknown part {dependency!r}"
                )
        for need in part.materials:
            if need.material not in material_slugs:
                raise ProjectError(
                    f"Part {part.name!r} references unknown material "
                    f"{need.material!r}"
                )
            _non_negative(need.quantity, "material quantity")

    topological_parts(project)
