"""JSON persistence for cosplay build plans."""

from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile

from .model import Project, ProjectError


def load_project(path: str | os.PathLike[str]) -> Project:
    file_path = Path(path)
    try:
        raw = file_path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise ProjectError(
            f"No project file at {file_path}. Run 'cosplan init' first."
        ) from exc
    except UnicodeError as exc:
        raise ProjectError(
            f"{file_path} is not valid UTF-8 text: {exc}"
        ) from exc
    except OSError as exc:
        raise ProjectError(f"Could not read {file_path}: {exc}") from exc

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ProjectError(f"{file_path} is not valid JSON: {exc}") from exc
    try:
        return Project.from_dict(data)
    except ProjectError as exc:
        raise ProjectError(f"{file_path}: {exc}") from exc


def save_project(project: Project, path: str | os.PathLike[str]) -> None:
    file_path = Path(path)
    parent = file_path.parent
    if parent and not parent.exists():
        parent.mkdir(parents=True, exist_ok=True)

    payload = json.dumps(project.to_dict(), indent=2, sort_keys=False) + "\n"
    descriptor, temp_name = tempfile.mkstemp(
        prefix=f".{file_path.name}.", suffix=".tmp", dir=str(parent or Path("."))
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, file_path)
    except Exception:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise
