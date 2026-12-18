"""LangChain tools exposing the exposure data and task system to an agent."""
from __future__ import annotations

from langchain_core.tools import BaseTool, tool

from .analyst import rules_recommend
from .data import Portfolio
from .limits import detect_breaches, exposure_matrix
from .tasks import TaskStore


def make_tools(pf: Portfolio, store: TaskStore) -> list[BaseTool]:
    def _cp(name: str) -> str:
        cid = pf.resolve(name)
        if not cid:
            raise ValueError(f"Unknown counterparty '{name}'. Known: {', '.join(pf.counterparties)}")
        return cid

    @tool
    def get_exposure_profile(counterparty: str) -> str:
        """Net exposure ($mm) by product for a counterparty today and at +1/3/6/12 months. Accepts id or name (e.g. 'CITI')."""
        cid = _cp(counterparty)
        m = exposure_matrix(pf, cid)
        hs = sorted(next(iter(m.values())))
        lines = [f"{pf.name(cid)} - net exposure $mm", "scope".ljust(10) + "".join(f"{('now' if h == 0 else f'+{h}m'):>9}" for h in hs)]
        for scope, series in m.items():
            lines.append(scope.ljust(10) + "".join(f"{series[h]:>9,.0f}" for h in hs))
        return "\n".join(lines)

    @tool
    def get_limit_utilization(counterparty: str) -> str:
        """Current limit, exposure and utilisation per scope (TOTAL and each product) for a counterparty."""
        cid = _cp(counterparty)
        m = exposure_matrix(pf, cid)
        rows = [f"{l.scope}: exposure {m[l.scope][0]:,.0f} / limit {l.limit_mm:,.0f} = {m[l.scope][0] / l.limit_mm:.0%}"
                for l in pf.limits if l.counterparty_id == cid]
        return f"{pf.name(cid)}\n" + "\n".join(rows)

    @tool
    def list_breaches(min_severity: str = "LOW") -> str:
        """List current, projected and warning limit breaches across all counterparties, worst first. min_severity: LOW|MEDIUM|HIGH|CRITICAL."""
        rank = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]
        floor = rank.index(min_severity.upper())
        bs = [b for b in detect_breaches(pf) if rank.index(b.severity.value) >= floor]
        return "\n".join(f"{b.id}: {b.severity.value} {b.kind.value} util={b.utilization:.0%} month={b.horizon_months} excess=${b.excess_mm:,.0f}mm" for b in bs) or "No breaches."

    @tool
    def create_limit_task(breach_id: str) -> str:
        """Create (or return the existing) limits-management task for a breach id from list_breaches, routed to the right assignee."""
        b = next((x for x in detect_breaches(pf) if x.id == breach_id), None)
        if not b:
            return f"Unknown breach id {breach_id}"
        task, created = store.create(b, rules_recommend(b))
        return f"{'Created' if created else 'Already open'}: {task.id} -> {task.assignee}, due {task.due_date}: {task.title}"

    return [get_exposure_profile, get_limit_utilization, list_breaches, create_limit_task]
