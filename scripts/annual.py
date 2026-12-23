"""Annual quarter-hour simulation of the park at both connection points.

Main case with the study parameters, sensitivities for storage size and specific
yield, and pandapower checks at selected quarter-hours.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from netzanschluss import grid, operation, plant, profiles, study  # noqa: E402


def site_setup(c, site):
    connection = pd.read_csv(study.TABLES / "connection.csv").set_index("site")
    cables = pd.read_csv(study.TABLES / "cable.csv").set_index("site")
    cab = plant.cable(cables.at[site, "std_type"], int(cables.at[site, "systems"]), c["candidates"][site]["route_km"])
    return connection.at[site, "p_av_e_mw"], cab


def main():
    c = study.load()
    net = grid.load_grid(c["grid"]["network"])
    ts = grid.TimeSeriesGrid(net, c["grid"]["busbar_setpoint_pu"])
    times = grid.utc_index(net)
    s = ts.injections()
    v_base, _, residual = ts.solve(s)
    u_base, load_base = ts.measures(v_base)
    crit = c["criteria"]
    # Same year with the fixed SimBench source voltage, to show why the busbar control is assumed.
    source = float(net.ext_grid.vm_pu.iat[0])
    v_fixed, _, _ = ts.solve(s, source=source)
    u_fixed, _ = ts.measures(v_fixed)
    outside = (u_fixed > crit["u_max_pu"]) | (u_fixed < crit["u_min_pu"])
    base = dict(
        u_mv_max_pu=u_base.max(),
        u_mv_min_pu=u_base.min(),
        band_violations=int(np.sum((u_base > crit["u_max_pu"]) | (u_base < crit["u_min_pu"]))),
        loading_max_percent=load_base.max(),
        residual_mva=residual,
        fixed_source_pu=source,
        fixed_u_mv_max_pu=u_fixed.max(),
        fixed_u_mv_min_pu=u_fixed.min(),
        fixed_quarter_hours_outside=int(outside.any(axis=0).sum()),
        fixed_share_outside=float(outside.any(axis=0).mean()),
    )
    study.TABLES.mkdir(parents=True, exist_ok=True)
    study.DATA.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([base]).to_csv(study.TABLES / "base_grid.csv", index=False, float_format="%.6f")

    variants = [("main", c["pv"]["specific_yield_kwh_per_kwp"], c["storage"]["hours"])]
    variants += [("storage", c["pv"]["specific_yield_kwh_per_kwp"], h) for h in c["storage"]["hours_sensitivity"]]
    variants += [("yield", c["pv"]["yield_sensitivity_kwh_per_kwp"], h) for h in (0.0, c["storage"]["hours"])]
    p_b_inst = study.park(c).p_emax
    rows, checks = [], []
    for site, cand in c["candidates"].items():
        bus = cand["bus"]
        p_av_e, cab = site_setup(c, site)
        u_start = abs(v_base[ts.pos[bus]])
        for kind, specific_yield, hours in variants:
            park = study.park(c, hours)
            network = plant.network(c, park, cab)
            potential, available = profiles.pv_available(net, c, specific_yield)
            r = operation.simulate(c, ts, s, bus, network, park, p_av_e, available, u_start, p_b_inst)
            u_mv, loading = ts.measures(r["v"])
            row = operation.summary(c, park, p_av_e, network, r, u_mv, loading, u_base)
            row.update(
                site=site,
                variant=kind,
                specific_yield=specific_yield,
                storage_hours=hours,
                clipping_mwh=float(np.sum(potential - available) * operation.DT),
            )
            rows.append(row)
            print(site, kind, specific_yield, hours, round(row["curtailed_mwh"], 1), round(row["nap_mwh"], 1), flush=True)
            if kind != "main":
                continue
            series = pd.DataFrame(
                dict(
                    time_utc=times.strftime("%Y-%m-%dT%H:%MZ"),
                    pv_available_mw=r["available"],
                    pv_mw=r["p_pv"],
                    charge_mw=r["charge"],
                    discharge_mw=r["discharge"],
                    stored_mwh=r["level"],
                    p_nap_mw=r["p_nap"],
                    q_nap_mvar=r["q_nap"],
                    u_nap_pu=r["u_nap"],
                    u_mv_max_pu=u_mv.max(axis=0),
                    u_mv_max_base_pu=u_base.max(axis=0),
                    loss_mw=r["loss_cable"] + r["loss_trafo"],
                )
            )
            series.to_csv(
                study.DATA / f"annual_{site}.csv.gz",
                index=False,
                float_format="%.6f",
                compression={"method": "gzip", "mtime": 0},
            )
            # Independent checks at characteristic quarter-hours.
            candidates = {
                "p_nap_max": int(np.argmax(r["p_nap"])),
                "u_nap_max": int(np.argmax(r["u_nap"])),
                "q_nap_min": int(np.argmin(r["q_nap"])),
                "u_mv_max": int(np.argmax(u_mv.max(axis=0))),
                "loading_max": int(np.argmax(loading.max(axis=0))),
                "charge_max": int(np.argmax(r["charge"])) if r["charge"].max() > 0 else None,
                "discharge_max": int(np.argmax(r["discharge"])) if r["discharge"].max() > 0 else None,
                "night": int(np.argmin(r["available"] + np.arange(len(r["available"])) * 1e-12)),
            }
            picks, used = {}, set()
            for label, t in candidates.items():
                if t is not None and t not in used:
                    picks[label] = t
                    used.add(t)
            for label, t in picks.items():
                u_error, i_error = ts.validate(s[:, t], bus, r["p_nap"][t], r["q_nap"][t], r["v"][:, t])
                p_pp, q_pp = plant.pandapower_model(
                    c, network, r["u_nap"][t], r["p_pv"][t], r["q_pv"][t], r["p_storage"][t], r["q_st"][t]
                )
                checks.append(
                    dict(
                        site=site,
                        point=label,
                        time_utc=times[t].strftime("%Y-%m-%dT%H:%MZ"),
                        p_nap_mw=r["p_nap"][t],
                        q_nap_mvar=r["q_nap"][t],
                        u_nap_pu=r["u_nap"][t],
                        grid_u_error_pu=u_error,
                        grid_loading_error_percent=i_error,
                        park_p_error_mw=abs(p_pp - r["p_nap"][t]),
                        park_q_error_mvar=abs(q_pp - r["q_nap"][t]),
                    )
                )
    first = ["site", "variant", "specific_yield", "storage_hours"]
    out = pd.DataFrame(rows)
    out = out[first + [k for k in out.columns if k not in first]]
    out.to_csv(study.TABLES / "annual.csv", index=False, float_format="%.10g")
    pd.DataFrame(checks).to_csv(study.TABLES / "annual_check.csv", index=False, float_format="%.9g")


if __name__ == "__main__":
    main()
