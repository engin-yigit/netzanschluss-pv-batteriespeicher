"""Study parameters and the quantities derived from them."""

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
TABLES = ROOT / "results" / "tables"
DATA = ROOT / "results" / "data"
REFERENCES = ROOT / "data" / "referenzwerte.json"


def load(path=ROOT / "config" / "study.json"):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def references():
    """Published reference values used to place the scenario (data/referenzwerte.json)."""
    return json.loads(REFERENCES.read_text(encoding="utf-8"))


@dataclass(frozen=True)
class Park:
    """Ratings of the PV and storage combination (MW, MVA, MWh)."""

    module_mwp: float
    pv_inverter_mw: float
    storage_mw: float
    storage_mwh: float
    power_factor: float

    @property
    def p_emax(self):
        """Sum of the maximum active power of all units (P_b inst)."""
        return self.pv_inverter_mw + self.storage_mw

    @property
    def pv_inverter_mva(self):
        return self.pv_inverter_mw / self.power_factor

    @property
    def storage_inverter_mva(self):
        return self.storage_mw / self.power_factor

    @property
    def storage_share(self):
        """Share of the storage in the installed power of the combination."""
        return self.storage_mw / (self.module_mwp + self.storage_mw)


def park(c, hours=None):
    pv, st = c["pv"], c["storage"]
    hours = st["hours"] if hours is None else hours
    return Park(
        module_mwp=pv["module_mwp"],
        pv_inverter_mw=round(pv["module_mwp"] * pv["ac_dc_ratio"], 6),
        storage_mw=st["power_mw"] if hours > 0 else 0.0,
        storage_mwh=st["power_mw"] * hours,
        power_factor=c["converter"]["power_factor_rated"],
    )


def q_of_u(c, p_b_inst, u):
    """Q(U) characteristic at the connection point, generator convention.

    Positive values are overexcited (injection). The characteristic is zero at
    u_q0 and reaches q_ratio * P_b inst underexcited at u_full, symmetric below.
    """
    r = c["reactive_power"]
    band = r["u_full_pu"] - r["u_q0_pu"]
    return r["q_ratio"] * p_b_inst * np.clip((r["u_q0_pu"] - np.asarray(u)) / band, -1.0, 1.0)
