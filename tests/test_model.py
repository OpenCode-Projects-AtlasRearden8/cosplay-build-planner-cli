import pytest

from cosplan.model import (
    Material,
    MaterialNeed,
    Part,
    Project,
    ProjectError,
    slugify,
    topological_parts,
    validate_project,
)


def sample_project() -> Project:
    project = Project(
        name="Astarion",
        con_name="Gen Con",
        con_date="2026-08-01",
        buffer_days=2,
        hours_per_day=2.0,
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
    project.add_part(Part(name="Foam Pauldron", work_hours=4, dry_hours=24))
    project.add_part(
        Part(
            name="Painted Pauldron",
            work_hours=2,
            dry_hours=48,
            depends_on=["foam-pauldron"],
            materials=[MaterialNeed("eva-foam", 2)],
        )
    )
    return project


def test_slugify_makes_stable_identifiers():
    assert slugify("EVA Foam") == "eva-foam"
    assert slugify("  Painted -- Pauldron  ") == "painted-pauldron"


def test_project_round_trip_preserves_parts_and_materials():
    project = sample_project()
    restored = Project.from_dict(project.to_dict())

    assert restored.name == "Astarion"
    assert restored.con_date == "2026-08-01"
    assert [part.name for part in restored.parts] == [
        "Foam Pauldron",
        "Painted Pauldron",
    ]
    assert restored.parts[1].depends_on == ["foam-pauldron"]
    assert restored.parts[1].materials[0].material == "eva-foam"
    assert restored.materials[0].quantity == 4
    assert restored.materials[0].unit_cost == 5


def test_duplicate_part_names_are_rejected():
    project = sample_project()
    with pytest.raises(ProjectError, match="already exists"):
        project.add_part(Part(name="foam pauldron"))


def test_unknown_dependency_is_rejected():
    project = sample_project()
    project.add_part(Part(name="Cape", depends_on=["missing-part"]))
    with pytest.raises(ProjectError, match="unknown part"):
        validate_project(project)


def test_dependency_cycle_is_rejected():
    project = Project(name="Loop")
    project.add_part(
        Part(name="A", depends_on=["b"])
    )
    project.add_part(
        Part(name="B", depends_on=["a"])
    )
    with pytest.raises(ProjectError, match="cycle"):
        topological_parts(project)


def test_invalid_status_is_rejected():
    project = Project(name="Bad status")
    project.add_part(Part(name="Wig", status="finished"))
    with pytest.raises(ProjectError, match="invalid status"):
        validate_project(project)


def test_removing_a_dependency_cleans_references():
    project = sample_project()
    project.remove_part("Foam Pauldron")
    assert project.parts[0].depends_on == []
    validate_project(project)


def test_budget_round_trips_through_json_shape():
    project = sample_project()
    project.budget = 150.0
    restored = Project.from_dict(project.to_dict())
    assert restored.budget == 150.0


def test_malformed_project_data_raises_project_error():
    with pytest.raises(ProjectError, match="buffer_days"):
        Project.from_dict({"name": "Broken", "buffer_days": "two"})
    with pytest.raises(ProjectError, match="whole number"):
        Project.from_dict({"name": "Broken", "buffer_days": 2.5})
    with pytest.raises(ProjectError, match="budget"):
        Project.from_dict({"name": "Broken", "budget": -5})


def test_material_costs_and_buy_quantity():
    material = Material(
        name="Wig fiber",
        quantity=3,
        have=1,
        unit_cost=12.5,
    )
    assert material.planned_cost == 37.5
    assert material.buy_quantity == 2
    assert material.remaining_cost == 25.0
