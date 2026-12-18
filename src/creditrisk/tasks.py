"""Task store (JSON file) and assignee routing: the 'limits management' hand-off."""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path

from .models import Breach, Recommendation, Severity, Task

# Hypothetical user directory & SLA. Replace with Jira / ServiceNow / workflow-engine lookups.
OWNERS = {
    Severity.CRITICAL: ("Head of Credit Risk (M. Rao)", 1),
    Severity.HIGH: ("Senior Credit Officer (J. Alvarez)", 2),
    Severity.MEDIUM: ("Limits Manager (S. Chen)", 5),
    Severity.LOW: ("Credit Analyst (P. Novak)", 10),
}
PRODUCT_OWNER_OVERRIDE = {"DEPOSITS": "Treasury Desk (A. Osei)"}  # reducing placements is a Treasury call


class TaskStore:
    def __init__(self, path: str | Path = "output/tasks.json"):
        self.path = Path(path)

    def load(self) -> list[Task]:
        if not self.path.exists():
            return []
        return [Task(**t) for t in json.loads(self.path.read_text())]

    def _save(self, tasks: list[Task]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps([t.model_dump(mode="json") for t in tasks], indent=2))

    def reset(self) -> None:
        self._save([])

    def create(self, breach: Breach, rec: Recommendation, today: date | None = None) -> tuple[Task, bool]:
        """Create a task unless an OPEN one already exists for the same breach key."""
        tasks = self.load()
        key = f"{breach.counterparty_id}|{breach.scope}|{breach.kind.value}"
        for t in tasks:
            if t.key == key and t.status == "OPEN":
                return t, False
        owner, sla_days = OWNERS[breach.severity]
        if breach.scope in PRODUCT_OWNER_OVERRIDE and breach.severity not in (Severity.CRITICAL,):
            owner = PRODUCT_OWNER_OVERRIDE[breach.scope]
        today = today or date.today()
        task = Task(
            id=f"TASK-{len(tasks) + 1:04d}", key=key,
            title=f"[{breach.severity.value}] {breach.counterparty_name} {breach.scope} limit {breach.kind.value.lower()}",
            description=(f"{rec.action.value}: {rec.rationale}\nSteps:\n" + "\n".join(f"- {s}" for s in rec.suggested_steps)),
            assignee=owner, severity=breach.severity, due_date=(today + timedelta(days=sla_days)).isoformat(),
            action=rec.action, breach_id=breach.id, created_at=datetime.now().isoformat(timespec="seconds"))
        tasks.append(task)
        self._save(tasks)
        return task, True
