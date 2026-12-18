"""Domain models. All figures are in USD millions and are HYPOTHETICAL."""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field, computed_field


class Product(str, Enum):
    DEPOSITS = "DEPOSITS"  # placements / nostro balances we hold AT the counterparty
    LOANS = "LOANS"  # credit extended to the counterparty
    REPO = "REPO"  # reverse repo / securities financing, net of collateral
    TRADING = "TRADING"  # derivatives & FX: MTM + potential future exposure (PFE)


TOTAL = "TOTAL"  # limit scope covering all products


class Severity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class BreachKind(str, Enum):
    WARNING = "WARNING"  # utilisation above warning trigger, still inside limit
    PROJECTED = "PROJECTED"  # forecast to exceed limit within the projection window
    CURRENT = "CURRENT"  # limit exceeded today


class Counterparty(BaseModel):
    id: str
    name: str
    sector: str
    rating: str
    country: str


class ExposurePoint(BaseModel):
    """Exposure to one counterparty for one product at one horizon (0 = today)."""

    counterparty_id: str
    product: Product
    horizon_months: int
    gross_mm: float
    mitigant_mm: float = 0.0  # collateral / netting benefit

    @computed_field  # type: ignore[prop-decorator]
    @property
    def net_mm(self) -> float:
        return max(self.gross_mm - self.mitigant_mm, 0.0)


class Limit(BaseModel):
    counterparty_id: str
    scope: str  # TOTAL or a Product value
    limit_mm: float
    warning_pct: float = 0.90


class Breach(BaseModel):
    id: str
    counterparty_id: str
    counterparty_name: str
    scope: str
    kind: BreachKind
    horizon_months: int  # month in which the condition first occurs
    exposure_mm: float  # exposure at that horizon
    peak_exposure_mm: float  # worst exposure inside projection window
    limit_mm: float
    utilization: float
    excess_mm: float
    severity: Severity


class Action(str, Enum):
    MONITOR = "MONITOR"
    REDUCE_EXPOSURE = "REDUCE_EXPOSURE"
    TEMPORARY_EXCESS_APPROVAL = "TEMPORARY_EXCESS_APPROVAL"
    LIMIT_INCREASE_REVIEW = "LIMIT_INCREASE_REVIEW"
    ESCALATE_TO_CRO = "ESCALATE_TO_CRO"


class Recommendation(BaseModel):
    breach_id: str
    action: Action
    rationale: str = Field(description="Short, factual justification for the action")
    suggested_steps: list[str] = Field(default_factory=list)
    source: str = "rules"  # "rules" or "llm"


class Task(BaseModel):
    id: str
    key: str  # dedupe key: counterparty|scope|kind
    title: str
    description: str
    assignee: str
    severity: Severity
    due_date: str
    action: Action
    breach_id: str
    status: str = "OPEN"
    created_at: str
