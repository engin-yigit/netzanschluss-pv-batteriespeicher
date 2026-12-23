"""PV generation of the new park from the SimBench profile shape."""

import numpy as np


def pv_available(net, c, specific_yield=None):
    """Available AC power of the PV inverters in MW per quarter-hour.

    The SimBench profile keeps its time structure and is scaled to the specific
    annual yield of the modules (kWh/kWp). The inverter rating limits the output.
    """
    pv = c["pv"]
    shape = net.profiles["renewables"][pv["profile"]].to_numpy(float)
    if (shape < 0).any() or not np.isfinite(shape).all():
        raise ValueError("Invalid PV profile")
    target = pv["specific_yield_kwh_per_kwp"] if specific_yield is None else specific_yield
    per_kwp = shape * target / (shape.sum() / 4)
    # Output before the inverter limit; the yield already contains the conversion losses.
    potential = pv["module_mwp"] * per_kwp
    ac = np.minimum(potential, pv["module_mwp"] * pv["ac_dc_ratio"])
    return potential, ac
