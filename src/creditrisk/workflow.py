r"""LangGraph workflow:

  load_exposures -> detect_breaches -> (any actionable?) -> analyse_breaches -> assign_tasks -> report
                                          \-- no ------------------------------------------> report
"""
from __future__ import annotations

from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from .analyst import get_analyst
from .data import Portfolio, build_portfolio
from .limits import detect_breaches
from .models import Breach, BreachKind, Recommendation, Task
from .tasks import TaskStore


class State(TypedDict, total=False):
    portfolio: Portfolio
    breaches: list[Breach]
    recommendations: list[Recommendation]
    tasks: list[Task]
    new_task_ids: list[str]
    report: str


def build_graph(store: TaskStore, use_llm: bool | None = None, include_warnings: bool = False):
    analyst = get_analyst(use_llm)

    def load_exposures(state: State) -> dict[str, Any]:
        # Prototype: synthetic data. Swap for risk-engine / data-warehouse extracts.
        return {"portfolio": state.get("portfolio") or build_portfolio()}

    def detect(state: State) -> dict[str, Any]:
        bs = detect_breaches(state["portfolio"])
        if not include_warnings:
            bs = [b for b in bs if b.kind is not BreachKind.WARNING]
        return {"breaches": bs}

    def route(state: State) -> str:
        return "analyse" if state["breaches"] else "report"

    def analyse(state: State) -> dict[str, Any]:
        recs = analyst.batch(state["breaches"])  # parallel over breaches
        return {"recommendations": recs}

    def assign(state: State) -> dict[str, Any]:
        by_id = {r.breach_id: r for r in state["recommendations"]}
        tasks, new = [], []
        for b in state["breaches"]:
            task, created = store.create(b, by_id[b.id])
            tasks.append(task)
            if created:
                new.append(task.id)
        return {"tasks": tasks, "new_task_ids": new}

    def report(state: State) -> dict[str, Any]:
        bs, recs = state["breaches"], {r.breach_id: r for r in state.get("recommendations", [])}
        tasks = {t.breach_id: t for t in state.get("tasks", [])}
        new = set(state.get("new_task_ids", []))
        lines = [f"Counterparties monitored: {len(state['portfolio'].counterparties)} | Breaches: {len(bs)} | New tasks: {len(new)}", ""]
        for b in bs:
            r, t = recs[b.id], tasks[b.id]
            lines += [
                f"{b.severity.value:<8} {b.counterparty_name} / {b.scope} / {b.kind.value}"
                f"  exposure ${b.exposure_mm:,.0f}mm vs limit ${b.limit_mm:,.0f}mm ({b.utilization:.0%}, month {b.horizon_months})",
                f"         action: {r.action.value} [{r.source}] - {r.rationale}",
                f"         task:   {t.id} -> {t.assignee}, due {t.due_date}" + ("" if t.id in new else "  (already open)"), ""]
        return {"report": "\n".join(lines)}

    g = StateGraph(State)
    for name, fn in [("load", load_exposures), ("detect", detect), ("analyse", analyse), ("assign", assign), ("report", report)]:
        g.add_node(name, fn)
    g.add_edge(START, "load")
    g.add_edge("load", "detect")
    g.add_conditional_edges("detect", route, {"analyse": "analyse", "report": "report"})
    g.add_edge("analyse", "assign")
    g.add_edge("assign", "report")
    g.add_edge("report", END)
    return g.compile()


def run_workflow(task_path: str = "output/tasks.json", use_llm: bool | None = None,
                 include_warnings: bool = False, portfolio: Portfolio | None = None) -> State:
    graph = build_graph(TaskStore(task_path), use_llm, include_warnings)
    return graph.invoke({"portfolio": portfolio} if portfolio else {})
