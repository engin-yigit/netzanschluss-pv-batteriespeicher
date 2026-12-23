"""Curtailment-avoiding storage operation without forecast.

The storage takes only PV energy that would otherwise be curtailed because of
the export limit and discharges as soon as there is room below that limit.
Powers in MW per quarter-hour, energy in MWh, the store starts empty.
"""

import numpy as np

DT = 0.25


def dispatch(available, allowed, power, energy, efficiency):
    """Return charge, discharge (at the converter terminals) and stored energy after each step."""
    if not (0 < efficiency <= 1 and power >= 0 and energy >= 0):
        raise ValueError("Invalid storage parameters")
    available = np.asarray(available, float)
    allowed = np.broadcast_to(np.asarray(allowed, float), available.shape)
    charge = np.zeros_like(available)
    discharge = np.zeros_like(available)
    level = np.zeros_like(available)
    stored = 0.0
    for t, (a, limit) in enumerate(zip(available, allowed)):
        surplus = max(a - limit, 0.0)
        room = max(limit - a, 0.0)
        x = max(min(surplus, power, (energy - stored) / (efficiency * DT)), 0.0)
        y = max(min(room, power, stored * efficiency / DT), 0.0)
        stored += (efficiency * x - y / efficiency) * DT
        if stored < -1e-9 or stored > energy + 1e-9 or x * y > 0:
            raise ArithmeticError("Invalid storage state")
        charge[t], discharge[t], level[t] = x, y, stored
    return charge, discharge, level
