"""Tests for the deterministic core (no LangChain import needed)."""
from datetime import date

from creditrisk.analyst import rules_recommend
from creditrisk.data import build_portfolio
from creditrisk.limits import detect_breaches, exposure_matrix
from creditrisk.models import BreachKind, Severity
from creditrisk.tasks import TaskStore


def test_net_exposure_nets_collateral():
    pf = build_portfolio()
    m = exposure_matrix(pf, "CITI")
    assert round(m["REPO"][0]) == 400  # 1500 gross - 1100 collateral
    assert round(m["TOTAL"][0]) == round(sum(m[p][0] for p in ("DEPOSITS", "LOANS", "REPO", "TRADING")))


def test_breach_mix_and_ordering():
    bs = detect_breaches(build_portfolio())
    kinds = {b.kind for b in bs}
    assert kinds == {BreachKind.CURRENT, BreachKind.PROJECTED, BreachKind.WARNING}
    sev = [b.severity for b in bs]
    assert sev == sorted(sev, key=lambda s: ["CRITICAL", "HIGH", "MEDIUM", "LOW"].index(s.value))
    assert all(b.excess_mm > 0 for b in bs if b.kind is BreachKind.CURRENT)


def test_tasks_deduplicate_and_route(tmp_path):
    store = TaskStore(tmp_path / "t.json")
    b = next(b for b in detect_breaches(build_portfolio()) if b.kind is BreachKind.CURRENT)
    t1, new1 = store.create(b, rules_recommend(b), today=date(2026, 1, 1))
    t2, new2 = store.create(b, rules_recommend(b), today=date(2026, 1, 1))
    assert new1 and not new2 and t1.id == t2.id
    assert len(store.load()) == 1
    assert t1.severity in (Severity.CRITICAL, Severity.HIGH)
