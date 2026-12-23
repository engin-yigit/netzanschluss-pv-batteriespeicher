"""Connection cable and reactive power capability at the connection point."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from netzanschluss import plant, study  # noqa: E402


def top_power(park, network, u, q):
    """Highest active power at the NAP in the studied operation (PV at rating, storage idle)."""
    u, q = np.broadcast_arrays(np.asarray(u, float), np.asarray(q, float))
    return plant.to_nap(network, u, q, np.full(u.shape, park.pv_inverter_mw), np.zeros(u.shape))["p_nap"]


def main():
    c = study.load()
    park = study.park(c)
    q_max = c["reactive_power"]["q_ratio"] * park.p_emax
    connection = pd.read_csv(study.TABLES / "connection.csv").set_index("site")
    faults = pd.read_csv(study.TABLES / "faults.csv")
    cables, pq, checks = [], [], []
    for site, cand in c["candidates"].items():
        p_av_e = connection.at[site, "p_av_e_mw"]
        ik = faults[faults.site == site].ikss_total_ka.max()
        cab, row = plant.select_cable(c, cand["route_km"], p_av_e, q_max, ik)
        slow = c["cable"]["clearing_time_sensitivity_s"]
        cab_slow, row_slow = plant.select_cable(c, cand["route_km"], p_av_e, q_max, ik, clearing_time=slow)
        network = plant.network(c, park, cab)
        # Required reactive power over the voltage range for active power levels up to the
        # highest feed-in reachable at each voltage.
        pq_cfg = c["pq_check"]
        u = np.round(np.arange(pq_cfg["u_min_pu"], pq_cfg["u_max_pu"] + pq_cfg["u_step_pu"] / 10, pq_cfg["u_step_pu"]), 6)
        q = study.q_of_u(c, park.p_emax, u)
        p_top = np.minimum(p_av_e, top_power(park, network, u, q))
        row.update(site=site, km=cand["route_km"], p_av_e_mw=p_av_e, q_max_mvar=q_max, ikss_ka=ik,
                   p_top_min_mw=p_top.min(), p_top_max_mw=p_top.max(),
                   required_mm2_slow=row_slow["required_mm2"], std_type_slow=cab_slow.std_type,
                   systems_slow=cab_slow.systems)
        cables.append(row)
        for share in pq_cfg["pv_shares"]:
            p = share * p_top
            p_st = np.zeros_like(u)
            r = plant.from_nap(network, u, p, q, p_st)
            if not plant.within_ratings(network, r, p_st).all():
                raise ValueError(f"{site}: reactive power requirement exceeds the ratings")
            for k in range(len(u)):
                pq.append(
                    dict(
                        site=site,
                        p_nap_mw=p[k],
                        u_pu=u[k],
                        q_nap_mvar=q[k],
                        p_pv_mw=r["p_pv"][k],
                        pv_active_loading=r["p_pv"][k] / network.p_pv,
                        p_storage_mw=p_st[k],
                        pv_loading=r["s_pv"][k] / network.s_pv,
                        storage_loading=r["s_st"][k] / network.s_st if network.s_st else 0.0,
                        cable_loading=r["i_cable_a"][k] / cab.rated_a,
                        u_converter_max=max(r["u_pv"][k], r["u_st"][k]),
                    )
                )
            # Forward check of the park model in pandapower.
            for k in (0, len(u) // 2, len(u) - 1):
                p_pp, q_pp = plant.pandapower_model(
                    c, network, u[k], r["p_pv"][k], r["q_pv"][k], p_st[k], r["q_st"][k]
                )
                checks.append(
                    dict(site=site, u_pu=u[k], p_nap_mw=p[k], q_nap_mvar=q[k],
                         p_error_mw=abs(p_pp - p[k]), q_error_mvar=abs(q_pp - q[k]))
                )
    out = study.TABLES
    pd.DataFrame(cables).to_csv(out / "cable.csv", index=False, float_format="%.6f")
    pq = pd.DataFrame(pq)
    pq.to_csv(out / "pq.csv", index=False, float_format="%.6f")
    pd.DataFrame(checks).to_csv(out / "park_check.csv", index=False, float_format="%.3e")
    print(pd.DataFrame(cables).to_string(index=False))
    print(pq.groupby("site")[["pv_loading", "storage_loading", "cable_loading", "u_converter_max"]].max())
    print(pd.DataFrame(checks)[["p_error_mw", "q_error_mvar"]].max())


if __name__ == "__main__":
    main()
