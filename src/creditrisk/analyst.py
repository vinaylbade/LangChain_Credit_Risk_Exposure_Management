"""Breach analyst: turns a Breach into a Recommendation.

Two interchangeable implementations behind one LangChain Runnable:
  * rules  - deterministic playbook, works offline (default)
  * llm    - a chat model with structured output (set CREDIT_RISK_LLM=anthropic + ANTHROPIC_API_KEY)
The LLM only *recommends*; breach detection and task routing stay deterministic.
"""
from __future__ import annotations

import os
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from langchain_core.runnables import Runnable

from .models import Action, Breach, BreachKind, Recommendation, Severity

PLAYBOOK_STEPS = {
    "DEPOSITS": ["Ask Treasury to move placements to alternative banks / central bank", "Shorten placement tenors"],
    "LOANS": ["Review drawn vs committed amounts", "Explore loan sell-down or participation"],
    "REPO": ["Reduce reverse-repo volumes or tighten haircuts", "Request additional collateral / switch to tri-party"],
    "TRADING": ["Seek novation, compression or tear-ups", "Call margin / negotiate lower threshold under CSA"],
    "TOTAL": ["Review product mix and rebalance across desks", "Consider pausing new business with this name"],
}


def rules_recommend(b: Breach) -> Recommendation:
    steps = list(PLAYBOOK_STEPS.get(b.scope, PLAYBOOK_STEPS["TOTAL"]))
    where = f"{b.counterparty_name} {b.scope}"
    if b.kind is BreachKind.CURRENT:
        if b.severity is Severity.CRITICAL:
            action, why = Action.ESCALATE_TO_CRO, f"{where} is {b.utilization:.0%} utilised, ${b.excess_mm:,.0f}mm over limit; no new business until cured."
        else:
            action, why = Action.TEMPORARY_EXCESS_APPROVAL, f"{where} exceeds limit by ${b.excess_mm:,.0f}mm ({b.utilization:.0%}); cure or obtain temporary excess approval."
            steps.append("Prepare temporary excess request with expiry date")
    elif b.kind is BreachKind.PROJECTED:
        if b.exposure_mm / b.limit_mm >= 1.10:
            action = Action.REDUCE_EXPOSURE
        else:
            action = Action.LIMIT_INCREASE_REVIEW
            steps.append("Assess counterparty rating/outlook to justify a limit increase")
        why = f"{where} is projected to reach {b.utilization:.0%} of limit in month {b.horizon_months} (peak ${b.peak_exposure_mm:,.0f}mm vs ${b.limit_mm:,.0f}mm)."
    else:
        action, why = Action.MONITOR, f"{where} at {b.utilization:.0%} of limit (warning trigger crossed); monitor and pre-plan mitigation."
        steps = ["Add to weekly watchlist"]
    return Recommendation(breach_id=b.id, action=action, rationale=why, suggested_steps=steps, source="rules")


def _llm_analyst() -> Runnable:
    from langchain_core.runnables import RunnableLambda
    from langchain_core.prompts import ChatPromptTemplate

    provider = os.getenv("CREDIT_RISK_LLM", "").lower()
    if provider != "anthropic":
        raise RuntimeError("Only CREDIT_RISK_LLM=anthropic is wired up in this prototype")
    from langchain_anthropic import ChatAnthropic  # lazy: optional dependency

    model = ChatAnthropic(model=os.getenv("CREDIT_RISK_MODEL", "claude-sonnet-5-5"), temperature=0)
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a senior counterparty credit risk analyst at a custody bank. Recommend ONE action for the "
                   "limit breach below. Be factual, cite only the numbers given, and keep rationale under 60 words."),
        ("human", "Breach: {breach}\nAllowed actions: {actions}\nReturn breach_id exactly as given."),
    ])
    chain = prompt | model.with_structured_output(Recommendation)

    def run(b: Breach) -> Recommendation:
        rec = chain.invoke({"breach": b.model_dump_json(), "actions": [a.value for a in Action]})
        rec.source = "llm"
        return rec

    return RunnableLambda(run)


def get_analyst(use_llm: bool | None = None) -> Runnable:
    """Return a Runnable[Breach, Recommendation]. Falls back to rules if the LLM is unavailable."""
    from langchain_core.runnables import RunnableLambda

    if use_llm is None:
        use_llm = bool(os.getenv("CREDIT_RISK_LLM"))
    if use_llm:
        try:
            llm = _llm_analyst()
            rules = RunnableLambda(rules_recommend)
            return llm.with_fallbacks([rules])  # any LLM error -> deterministic playbook
        except Exception as exc:  # missing package / key
            print(f"[analyst] LLM unavailable ({exc}); using rules")
    return RunnableLambda(rules_recommend)
