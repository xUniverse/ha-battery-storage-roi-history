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


# Deliberately generous limits: reject meter glitches, not fast or coarse meters.
MIN_CAPACITY_KWH = 5.0
MAX_CAPACITIES_PER_HOUR = 2.0
TOLERANCE_CAPACITIES = 2.0


@dataclass
class Valuation:
    """A checkpoint at the last accepted reading, per config entry."""

    baseline: float
    reading: float
    avoided: float
    rate: float
    estimated: bool = False
    price_gap: bool = False
    # Energy valued after a restart, before the price source reported again.
    pending: bool = False
    # Timestamp of the last accepted reading. Unknown before the first one.
    accepted: float | None = None
    # Identifies the discharge meter, even if its entity ID is renamed.
    meter: str | None = None
    # Matches the reset last confirmed in the options.
    reset: str | None = None

    def plausible(self, reading, now, capacity):
        """Check whether the battery can have discharged this much since then."""
        if self.accepted is None:
            return True
        hours = max(0.0, now - self.accepted) / 3600
        limit = max(capacity, MIN_CAPACITY_KWH) * (
            TOLERANCE_CAPACITIES + MAX_CAPACITIES_PER_HOUR * hours
        )
        return reading - self.reading <= limit

    def advance(self, reading, price, now, starting=False):
        """Close the old tariff first. Never reprice an earlier interval."""
        if reading is not None and reading >= self.reading:
            delta = reading - self.reading
            if delta > 0:
                self.avoided += delta * self.rate
                if self.price_gap or price is None:
                    if starting:
                        self.pending = True
                    else:
                        self.estimated = True
            self.reading = reading
            self.accepted = now
        elif price is not None and price != self.rate:
            self.estimated = True
        if price is not None or not starting:
            # An unchanged price confirms the rate used while starting up.
            if self.pending and price != self.rate:
                self.estimated = True
            self.pending = False
        if price is not None:
            self.rate = price
        self.price_gap = price is None and not starting
