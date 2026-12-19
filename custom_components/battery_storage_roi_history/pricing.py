"""Price conversion and incremental valuation of discharged energy."""

from dataclasses import dataclass
from math import isfinite


def price_in_eur(state):
    """Accept an explicit energy price or a unitless numeric helper in EUR/kWh."""
    if state is None:
        return None
    unit = (state.attributes.get("unit_of_measurement") or "").lower().replace(" ", "")
    if unit in ("€/kwh", "eur/kwh", "€", "eur", ""):
        divisor = 1
    elif unit in ("ct/kwh", "cent/kwh", "cents/kwh", "c/kwh", "¢/kwh", "ct", "cent"):
        divisor = 100
    elif unit in ("eur/mwh", "€/mwh"):
        divisor = 1000
    else:
        return None
    try:
        price = float(state.state.replace(",", ".")) / divisor
    except (ValueError, TypeError):
        return None
    return price if isfinite(price) else None


@dataclass
class Valuation:
    """A checkpoint at the last accepted reading, per config entry."""

    baseline: float
    reading: float
    avoided: float
    rate: float
    estimated: bool = False
    price_gap: bool = False

    def advance(self, reading, price):
        """Close the old tariff first. Never reprice an earlier interval."""
        if reading is not None and reading >= self.reading:
            delta = reading - self.reading
            if delta > 0:
                self.avoided += delta * self.rate
                if self.price_gap or price is None:
                    self.estimated = True
            self.reading = reading
        elif price is not None and price != self.rate:
            self.estimated = True
        if price is not None:
            self.rate = price
        self.price_gap = price is None
