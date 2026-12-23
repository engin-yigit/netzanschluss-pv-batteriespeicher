"""Key figures of the SimBench grid and the scaled PV profile used in the scenario."""

import sys
from pathlib import Path

import networkx as nx
import pandas as pd
import pandapower.topology as top

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from netzanschluss import grid, profiles, study  # noqa: E402


def main():
    c = study.load()
    net = grid.load_grid(c["grid"]["network"])
    sgen = net.sgen.groupby("type").p_mw.sum()
    graph = top.create_nxgraph(net, calc_branch_impedances=False)
    bus_a = c["candidates"]["A"]["bus"]
    path_km = nx.shortest_path_length(graph, grid.busbar(net), bus_a, weight="weight")

    # The key figures name one transformer type; both units of the substation must match it.
    if net.trafo.sn_mva.nunique() != 1 or net.trafo.vk_percent.nunique() != 1:
        raise ValueError("Substation transformers differ")
    rows = [
        ("transformers", len(net.trafo), "-"),
        ("transformer_rating", net.trafo.sn_mva.iat[0], "MVA"),
        ("transformer_uk", net.trafo.vk_percent.iat[0], "%"),
        ("mv_buses", len(grid.mv_buses(net)), "-"),
        ("load", net.load.p_mw.sum(), "MW"),
        ("wind", sgen.get("Wind_MV", 0.0), "MW"),
        ("lv_generation", sgen.get("lv_RES", 0.0), "MW"),
        ("other_mv_generation", sgen.drop(["Wind_MV", "lv_RES"], errors="ignore").sum(), "MW"),
        ("line_path_to_A", path_km, "km"),
        ("slack_voltage_profile", net.ext_grid.vm_pu.iat[0], "pu"),
    ]
    for name, spec in [("", None), ("_sensitivity", c["pv"]["yield_sensitivity_kwh_per_kwp"])]:
        potential, ac = profiles.pv_available(net, c, spec)
        kwp = c["pv"]["module_mwp"] * 1000
        rows += [
            (f"pv_yield{name}", potential.sum() / 4 * 1000 / kwp, "kWh/kWp"),
            (f"pv_yield_after_inverter{name}", ac.sum() / 4 * 1000 / kwp, "kWh/kWp"),
            (f"pv_peak{name}", potential.max() * 1000 / kwp, "kW/kWp"),
            (f"pv_inverter_limited_quarter_hours{name}", int((potential > ac).sum()), "-"),
        ]
    out = pd.DataFrame(rows, columns=["quantity", "value", "unit"])
    study.TABLES.mkdir(parents=True, exist_ok=True)
    out.to_csv(study.TABLES / "scenario.csv", index=False, float_format="%.6f")

    cases = net.loadcases.loc[c["grid"]["stress_cases"], ["pload", "qload", "Wind_p", "PV_p", "RES_p", "Slack_vm"]]
    cases.index.name = "case"
    cases.to_csv(study.TABLES / "study_cases.csv", float_format="%.6f")


if __name__ == "__main__":
    main()
