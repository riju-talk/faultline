"""Task registry: load and validate benchmark task files."""
import json
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import ValidationError

from app.schemas.task import Task


@dataclass
class RegistryResult:
    tasks: dict[str, Task] = field(default_factory=dict)
    errors: dict[str, str] = field(default_factory=dict)  # filename -> message

    @property
    def ok(self) -> bool:
        return not self.errors


def load_tasks(tasks_dir: str | Path) -> RegistryResult:
    result = RegistryResult()
    root = Path(tasks_dir)
    if not root.is_dir():
        result.errors[str(root)] = "tasks directory not found"
        return result
    for path in sorted(root.glob("*.json")):
        try:
            task = Task.model_validate(json.loads(path.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, ValidationError) as exc:
            result.errors[path.name] = str(exc).splitlines()[0] if isinstance(exc, json.JSONDecodeError) else exc.errors()[0]["msg"]
            continue
        if path.stem != task.task_id:
            result.errors[path.name] = f"filename must match task_id ({task.task_id})"
        elif task.task_id in result.tasks:
            result.errors[path.name] = "duplicate task_id"
        else:
            result.tasks[task.task_id] = task
    return result
