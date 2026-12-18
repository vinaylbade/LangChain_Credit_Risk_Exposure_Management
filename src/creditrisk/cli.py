"""CLI: creditrisk run | tasks | chat"""
from __future__ import annotations

import argparse

from .tasks import TaskStore
from .workflow import run_workflow


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="creditrisk", description=__doc__)
    ap.add_argument("command", choices=["run", "tasks", "chat"])
    ap.add_argument("--tasks-file", default="output/tasks.json")
    ap.add_argument("--llm", action="store_true", help="use LLM analyst (needs CREDIT_RISK_LLM=anthropic + API key)")
    ap.add_argument("--warnings", action="store_true", help="also raise tasks for early warnings")
    ap.add_argument("--reset", action="store_true", help="clear the task file first")
    a = ap.parse_args(argv)
    store = TaskStore(a.tasks_file)
    if a.reset:
        store.reset()
    if a.command == "run":
        print(run_workflow(a.tasks_file, True if a.llm else None, a.warnings)["report"])
    elif a.command == "tasks":
        for t in store.load():
            print(f"{t.id} [{t.status}] {t.severity.value:<8} {t.assignee:<34} due {t.due_date}  {t.title}")
    else:
        from .agent_chat import chat
        chat()


if __name__ == "__main__":
    main()
