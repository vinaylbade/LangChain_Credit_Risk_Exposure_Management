"""Deterministic exposure aggregation and limit-breach detection (no LLM involved)."""
from __future__ import annotations

from collections import defaultdict

from .data import Portfolio
from .models import TOTAL, Breach, BreachKind, Severity


def exposure_matrix(pf: Portfolio, cp_id: str) -> dict[str, dict[int, float]]:
    """{scope -> {horizon -> net exposure}} including a TOTAL row."""
    m: dict[str, dict[int, float]] = defaultdict(lambda: defaultdict(float))
    for e in pf.exposures:
        if e.counterparty_id == cp_id:
            m[e.product.value][e.horizon_months] += e.net_mm
            m[TOTAL][e.horizon_months] += e.net_mm
    return {k: dict(sorted(v.items())) for k, v in m.items()}


def classify_severity(kind: BreachKind, utilization: float, horizon: int) -> Severity:
    if kind is BreachKind.CURRENT:
        return Severity.CRITICAL if utilization >= 1.20 else Severity.HIGH
    if kind is BreachKind.PROJECTED:
        return Severity.HIGH if horizon <= 3 else Severity.MEDIUM
    return Severity.LOW


def detect_breaches(pf: Portfolio) -> list[Breach]:
    """One breach per (counterparty, scope): earliest horizon where the limit is
    exceeded (CURRENT if today, else PROJECTED), otherwise a WARNING if the warning
    trigger is crossed anywhere in the window."""
    out: list[Breach] = []
    for lim in pf.limits:
        series = exposure_matrix(pf, lim.counterparty_id).get(lim.scope, {})
        if not series:
            continue
        peak = max(series.values())
        hit = next(((h, v) for h, v in series.items() if v > lim.limit_mm), None)
        kind = None
        if hit:
            kind = BreachKind.CURRENT if hit[0] == 0 else BreachKind.PROJECTED
        else:
            hit = next(((h, v) for h, v in series.items() if v >= lim.limit_mm * lim.warning_pct), None)
            if hit:
                kind = BreachKind.WARNING
        if not kind or not hit:
            continue
        h, v = hit
        util = v / lim.limit_mm
        out.append(Breach(
            id=f"{lim.counterparty_id}-{lim.scope}-{kind.value}",
            counterparty_id=lim.counterparty_id, counterparty_name=pf.name(lim.counterparty_id),
            scope=lim.scope, kind=kind, horizon_months=h, exposure_mm=round(v, 1),
            peak_exposure_mm=round(peak, 1), limit_mm=lim.limit_mm, utilization=round(util, 3),
            excess_mm=round(max(v - lim.limit_mm, 0), 1), severity=classify_severity(kind, util, h)))
    order = {Severity.CRITICAL: 0, Severity.HIGH: 1, Severity.MEDIUM: 2, Severity.LOW: 3}
    return sorted(out, key=lambda b: (order[b.severity], -b.utilization))
