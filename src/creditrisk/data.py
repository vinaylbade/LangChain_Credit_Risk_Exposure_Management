"""Hypothetical portfolio generator.

Everything here is invented for demonstration: counterparties are real bank names
used as labels only; the exposures, limits and ratings are NOT real data.
The "own bank" is BNY. Exposure = what BNY loses if the counterparty defaults.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from .models import TOTAL, Counterparty, ExposurePoint, Limit, Product

HORIZONS = (0, 1, 3, 6, 12)  # months; 0 = current

P = Product
# id: (name, sector, rating, country)
COUNTERPARTIES = {
    "CITI": ("Citigroup Inc.", "Global Bank", "A", "US"),
    "JPM": ("JPMorgan Chase & Co.", "Global Bank", "A+", "US"),
    "GS": ("Goldman Sachs Group", "Investment Bank", "A", "US"),
    "BAC": ("Bank of America Corp.", "Global Bank", "A+", "US"),
    "MS": ("Morgan Stanley", "Investment Bank", "A", "US"),
    "HSBC": ("HSBC Holdings plc", "Global Bank", "A", "GB"),
    "DB": ("Deutsche Bank AG", "Global Bank", "BBB+", "DE"),
    "STT": ("State Street Corp.", "Custody Bank", "A", "US"),
}

# id: (current gross by product, mitigants by product, monthly growth by product, total limit, product limits)
# Chosen so a run shows a mix of current breaches, projected breaches, warnings and clean names.
SPEC = {
    "CITI": ({P.DEPOSITS: 900, P.LOANS: 700, P.REPO: 1500, P.TRADING: 520},
             {P.REPO: 1100, P.TRADING: 60}, {P.DEPOSITS: .01, P.LOANS: .00, P.REPO: .03, P.TRADING: .02},
             2400, {P.DEPOSITS: 1000, P.LOANS: 900, P.REPO: 600, P.TRADING: 500}),
    "JPM": ({P.DEPOSITS: 600, P.LOANS: 400, P.REPO: 1800, P.TRADING: 700},
            {P.REPO: 1300, P.TRADING: 120}, {P.DEPOSITS: .00, P.LOANS: .00, P.REPO: .01, P.TRADING: .015},
            2500, {P.DEPOSITS: 900, P.LOANS: 700, P.REPO: 800, P.TRADING: 800}),
    "GS": ({P.DEPOSITS: 100, P.LOANS: 500, P.REPO: 1400, P.TRADING: 900},
           {P.REPO: 1000, P.TRADING: 150}, {P.DEPOSITS: .00, P.LOANS: .01, P.REPO: .02, P.TRADING: .05},
           1500, {P.DEPOSITS: 300, P.LOANS: 700, P.REPO: 600, P.TRADING: 900}),
    "BAC": ({P.DEPOSITS: 800, P.LOANS: 300, P.REPO: 1000, P.TRADING: 350},
            {P.REPO: 700, P.TRADING: 50}, {P.DEPOSITS: .01, P.LOANS: .00, P.REPO: .00, P.TRADING: .00},
            2200, {P.DEPOSITS: 1200, P.LOANS: 600, P.REPO: 600, P.TRADING: 600}),
    "MS": ({P.DEPOSITS: 150, P.LOANS: 350, P.REPO: 1700, P.TRADING: 560},
           {P.REPO: 1250, P.TRADING: 90}, {P.DEPOSITS: .00, P.LOANS: .00, P.REPO: .02, P.TRADING: .01},
           1300, {P.DEPOSITS: 300, P.LOANS: 500, P.REPO: 700, P.TRADING: 700}),
    "HSBC": ({P.DEPOSITS: 500, P.LOANS: 250, P.REPO: 900, P.TRADING: 420},
             {P.REPO: 650, P.TRADING: 70}, {P.DEPOSITS: .00, P.LOANS: .02, P.REPO: .03, P.TRADING: .02},
             1300, {P.DEPOSITS: 700, P.LOANS: 400, P.REPO: 500, P.TRADING: 600}),
    "DB": ({P.DEPOSITS: 120, P.LOANS: 200, P.REPO: 800, P.TRADING: 650},
           {P.REPO: 600, P.TRADING: 100}, {P.DEPOSITS: .00, P.LOANS: .00, P.REPO: .00, P.TRADING: .03},
           700, {P.DEPOSITS: 200, P.LOANS: 300, P.REPO: 400, P.TRADING: 450}),
    "STT": ({P.DEPOSITS: 450, P.LOANS: 100, P.REPO: 600, P.TRADING: 200},
            {P.REPO: 450, P.TRADING: 25}, {P.DEPOSITS: .01, P.LOANS: .00, P.REPO: .01, P.TRADING: .01},
            1500, {P.DEPOSITS: 900, P.LOANS: 300, P.REPO: 400, P.TRADING: 400}),
}


@dataclass
class Portfolio:
    counterparties: dict[str, Counterparty] = field(default_factory=dict)
    exposures: list[ExposurePoint] = field(default_factory=list)
    limits: list[Limit] = field(default_factory=list)

    def name(self, cp_id: str) -> str:
        return self.counterparties[cp_id].name

    def resolve(self, text: str) -> str | None:
        """Map an id or (partial) name such as 'citi' to a counterparty id."""
        t = text.strip().lower()
        for cid, cp in self.counterparties.items():
            if t == cid.lower() or t in cp.name.lower():
                return cid
        return None


def build_portfolio(seed: int = 7) -> Portfolio:
    """Deterministic synthetic portfolio with small seeded noise on projections."""
    rng = random.Random(seed)
    pf = Portfolio()
    for cid, (name, sector, rating, country) in COUNTERPARTIES.items():
        pf.counterparties[cid] = Counterparty(id=cid, name=name, sector=sector, rating=rating, country=country)
        gross, mitig, growth, total_limit, prod_limits = SPEC[cid]
        pf.limits.append(Limit(counterparty_id=cid, scope=TOTAL, limit_mm=total_limit))
        for prod, lim in prod_limits.items():
            pf.limits.append(Limit(counterparty_id=cid, scope=prod.value, limit_mm=lim))
        for prod in Product:
            for h in HORIZONS:
                noise = 1 + rng.uniform(-0.01, 0.01) if h else 1.0
                g = gross[prod] * (1 + growth[prod]) ** h * noise
                m = mitig.get(prod, 0.0) * (1 + growth[prod] * 0.5) ** h  # collateral grows slower
                pf.exposures.append(ExposurePoint(counterparty_id=cid, product=prod, horizon_months=h,
                                                  gross_mm=round(g, 1), mitigant_mm=round(m, 1)))
    return pf
