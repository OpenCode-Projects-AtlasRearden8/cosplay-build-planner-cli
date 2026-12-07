"""Optional OpenAI-compatible suggestion client with an offline fallback."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import urllib.error
import urllib.request

from .model import Project, topological_parts

DEFAULT_BASE_URL = "http://localhost:11434/v1"
DEFAULT_MODEL = "llama3.2"


@dataclass
class Suggestion:
    source: str
    text: str
    order: list[str] = field(default_factory=list)
    model: str = ""
    endpoint: str = ""
    error: str = ""


def pending_parts(project: Project):
    return [
        part for part in topological_parts(project) if part.status != "done"
    ]


def build_messages(project: Project) -> list[dict[str, str]]:
    system = (
        "You are a practical cosplay build planner. Give a numbered build order "
        "that respects dependencies and leaves realistic drying time. Keep the "
        "answer concise and specific to the supplied parts. Never invent parts "
        "or materials that are not listed."
    )
    lines = [
        f"Costume: {project.name}",
        f"Convention: {project.con_name or 'not set'}",
        f"Con date: {project.con_date or 'not set'}",
        f"Buffer days: {project.buffer_days}",
        f"Build hours available per day: {project.hours_per_day:g}",
        "",
        "Parts (dependency order from local scheduler):",
    ]
    for part in pending_parts(project):
        deps = ", ".join(part.depends_on) if part.depends_on else "none"
        lines.append(
            f"- {part.name}: work {part.work_hours:g}h, dry {part.dry_hours:g}h, "
            f"status {part.status}, depends on {deps}"
        )
    if project.materials:
        lines.append("")
        lines.append("Materials:")
        for material in project.materials:
            lines.append(
                f"- {material.name}: need {material.quantity:g} {material.unit}, "
                f"have {material.have:g}, cost {material.unit_cost:g} "
                f"{project.currency} per {material.unit}"
            )
    lines.append("")
    lines.append(
        "Write a numbered build order with one short reason per step and a "
        "final note about the tightest deadline risk."
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": "\n".join(lines)},
    ]


def _http_post(
    url: str,
    payload: dict,
    headers: dict[str, str],
    timeout: float,
) -> str:
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code}: {detail[:300]}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Could not reach {url}: {exc.reason}") from exc


def fallback_text(project: Project) -> str:
    parts = pending_parts(project)
    if not parts:
        return "Every part is marked done. There is no pending build order."
    lines = [
        "Local build order (model unavailable, dependency-first fallback)",
        "",
    ]
    for index, part in enumerate(parts, start=1):
        deps = ", ".join(part.depends_on) if part.depends_on else "none"
        lines.append(
            f"{index}. {part.name} - work {part.work_hours:g}h, "
            f"dry {part.dry_hours:g}h; depends on: {deps}."
        )
    lines.append("")
    lines.append(
        "Run 'cosplan schedule' for dated windows. To use a model, start an "
        "OpenAI-compatible server such as Ollama and run 'cosplan suggest' again."
    )
    return "\n".join(lines)


def suggest_build_order(
    project: Project,
    base_url: str = DEFAULT_BASE_URL,
    model: str = DEFAULT_MODEL,
    api_key: str | None = None,
    timeout: float = 30.0,
    fetcher=None,
) -> Suggestion:
    order = [part.slug for part in pending_parts(project)]
    endpoint = base_url.rstrip("/") + "/chat/completions"
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    payload = {
        "model": model,
        "messages": build_messages(project),
        "temperature": 0.2,
        "stream": False,
    }

    post = fetcher or _http_post
    try:
        raw = post(endpoint, payload, headers, timeout)
        data = json.loads(raw)
        text = data["choices"][0]["message"]["content"].strip()
        if not text:
            raise RuntimeError("The model returned an empty response")
        return Suggestion(
            source="model",
            text=text,
            order=order,
            model=model,
            endpoint=endpoint,
        )
    except Exception as exc:
        return Suggestion(
            source="local",
            text=fallback_text(project),
            order=order,
            model=model,
            endpoint=endpoint,
            error=str(exc),
        )
