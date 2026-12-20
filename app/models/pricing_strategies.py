"""
[PATTERN: Strategy] Dynamic stay pricing.

Standard, weekend, and peak-occupancy rules share one interface. The processor
chooses a rule at runtime, then applies tax to the final taxable subtotal.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Dict, Type

TAX_RATE = 0.10


@dataclass(frozen=True)
class PricingBreakdown:
    room_total: float
    add_on_total: float
    surcharge: float
    tax: float
    total: float
    rule: str


class PricingStrategy(ABC):
    rule = "standard"

    @abstractmethod
    def surcharge_rate(self) -> float:
        ...


class StandardPricingStrategy(PricingStrategy):
    """[Strategy] No dynamic surcharge."""
    rule = "standard"

    def surcharge_rate(self) -> float:
        return 0.0


class WeekendPricingStrategy(PricingStrategy):
    """[Strategy] Applies a 15% room surcharge to stays with a Friday/Saturday night."""
    rule = "weekend"

    def surcharge_rate(self) -> float:
        return 0.15


class PeakOccupancyPricingStrategy(PricingStrategy):
    """[Strategy] Applies a 25% room surcharge during peak occupancy."""
    rule = "peak_occupancy"

    def surcharge_rate(self) -> float:
        return 0.25


class PricingStrategyFactory:
    _registry: Dict[str, Type[PricingStrategy]] = {
        StandardPricingStrategy.rule: StandardPricingStrategy,
        WeekendPricingStrategy.rule: WeekendPricingStrategy,
        PeakOccupancyPricingStrategy.rule: PeakOccupancyPricingStrategy,
    }

    @classmethod
    def select(cls, check_in: date, check_out: date, occupancy_ratio: float) -> PricingStrategy:
        if occupancy_ratio >= 0.80:
            return cls._registry[PeakOccupancyPricingStrategy.rule]()
        weekend = any(
            (check_in + timedelta(days=offset)).weekday() in (4, 5)
            for offset in range((check_out - check_in).days)
        )
        if weekend:
            return cls._registry[WeekendPricingStrategy.rule]()
        return cls._registry[StandardPricingStrategy.rule]()


class PricingProcessor:
    """[Strategy] Context: calculate room surcharge, add-ons, and tax."""

    def __init__(self, strategy: PricingStrategy, surcharge_rate: float = None,
                 tax_rate: float = TAX_RATE):
        self._strategy = strategy
        self._surcharge_rate = (
            strategy.surcharge_rate() if surcharge_rate is None else surcharge_rate
        )
        self._tax_rate = tax_rate

    def calculate(self, room_total: float, add_on_total: float) -> PricingBreakdown:
        surcharge = round(room_total * self._surcharge_rate, 2)
        taxable = room_total + surcharge + add_on_total
        tax = round(taxable * self._tax_rate, 2)
        total = round(taxable + tax, 2)
        return PricingBreakdown(
            room_total=round(room_total, 2),
            add_on_total=round(add_on_total, 2),
            surcharge=surcharge,
            tax=tax,
            total=total,
            rule=self._strategy.rule,
        )
