"""Initial symmetrical short-circuit current at both connection points (IEC 60909, maximum case)."""

import copy
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pandapower.shortcircuit as sc
import pandapower as pp

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from netzanschluss import grid, study  # noqa: E402


def prepare(net, c, s_sc):
    n = copy.deepcopy(net)
    cfg = c["short_circuit"]
    n.ext_grid["s_sc_max_mva"] = s_sc
    n.ext_grid["rx_max"] = cfg["rx"]
    # Existing generation units as converter-coupled current sources.
    n.sgen["k"] = c["converter"]["fault_current_pu"]
    n.sgen["generator_type"] = "current_source"
    n.sgen["sn_mva"] = n.sgen.sn_mva.fillna(n.sgen.p_mw)
    return n


def main():
    c = study.load()
    park = study.park(c)
    s_conv = park.pv_inverter_mva + park.storage_inverter_mva
    k = c["converter"]["fault_current_pu"]
    park_ka = k * s_conv / (np.sqrt(3) * 20)
    net = grid.load_grid(c["grid"]["network"])
    rows = []
    for s_sc in c["short_circuit"]["hv_levels_mva"]:
        for site, cand in c["candidates"].items():
            bus = cand["bus"]
            n = prepare(net, c, s_sc)
            sc.calc_sc(n, case="max", ip=False, bus=bus)
            without = n.res_bus_sc.ikss_ka.at[bus]
            pp.create_sgen(n, bus, p_mw=park.p_emax, sn_mva=s_conv, k=k, generator_type="current_source", name="park")
            sc.calc_sc(n, case="max", ip=False, bus=bus)
            total = n.res_bus_sc.ikss_ka.at[bus]
            rows.append(
                dict(
                    site=site,
                    bus=bus,
                    hv_sk_mva=s_sc,
                    ikss_grid_ka=without,
                    ikss_park_ka=park_ka,
                    ikss_total_ka=total,
                    ikss_sum_ka=without + park_ka,
                    skss_total_mva=np.sqrt(3) * 20 * total,
                    rk_ohm=n.res_bus_sc.rk_ohm.at[bus],
                    xk_ohm=n.res_bus_sc.xk_ohm.at[bus],
                )
            )
    out = pd.DataFrame(rows)
    # Rounded to avoid last-digit differences between runs of the short-circuit solver.
    study.TABLES.mkdir(parents=True, exist_ok=True)
    out.round(6).to_csv(study.TABLES / "faults.csv", index=False, float_format="%.6f")
    print(out[["site", "hv_sk_mva", "ikss_grid_ka", "ikss_total_ka"]].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
