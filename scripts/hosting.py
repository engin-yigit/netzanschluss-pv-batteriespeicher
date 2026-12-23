"""Grid check of both connection points in the SimBench study cases.

The DSO view: maximum feed-in at cos phi = 1 with all other plants at their
study-case output and the busbar voltage held by the tap changers.
"""

import sys
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd
import pandapower as pp

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from netzanschluss import grid, study  # noqa: E402


def boundary(check, passed_p, failed_p, resolution):
    """Largest passing feed-in between a passing and a failing value."""
    lo, hi = passed_p, failed_p
    rows = []
    while hi - lo > resolution / 2:
        mid = round((lo + hi) / 2, 6)
        r = check(mid)
        rows.append(r)
        lo, hi = (mid, hi) if r["passed"] else (lo, mid)
    return lo, rows


def main():
    c = study.load()
    crit = c["criteria"]
    p_emax = study.park(c).p_emax
    net = grid.load_grid(c["grid"]["network"])
    ts = grid.TimeSeriesGrid(grid.load_grid(c["grid"]["network"]), c["grid"]["busbar_setpoint_pu"])
    scan = np.round(np.arange(0, crit["hosting_scan_max_mw"] + 1e-9, crit["hosting_scan_step_mw"]), 6)
    curve, limits, checks = [], [], []
    for case in c["grid"]["stress_cases"]:
        case_net = grid.study_case(net, case)
        pp.runpp(case_net, numba=False, calculate_voltage_angles=True, tolerance_mva=1e-10)
        setpoint = case_net.res_bus.vm_pu.at[grid.busbar(case_net)]
        base = grid.state(case_net)
        if base[0].max() > crit["u_max_pu"] or base[0].min() < crit["u_min_pu"]:
            raise ValueError(f"Study case {case} violates the voltage band without the park")
        s_case = ts.static_injections(case_net)
        v_base, _, _ = ts.solve(s_case, setpoint=setpoint)
        for site, cand in c["candidates"].items():
            bus = cand["bus"]

            def check(p, case=case, site=site, bus=bus):
                r = grid.connection_check(case_net, setpoint, base, bus, p, crit)
                r.update(case=case, site=site, bus=bus, busbar_pu=setpoint)
                return r

            points = [check(p) for p in scan]
            flags = [r["passed"] for r in points]
            if not flags[0]:
                raise ValueError(f"{site}/{case}: no feed-in possible")
            reentry = any(b and not a for a, b in zip(flags, flags[1:]))
            if all(flags):
                p_max, extra = scan[-1], []
                first_fail = None
            else:
                k = flags.index(False)
                p_max, extra = boundary(check, scan[k - 1], scan[k], crit["hosting_resolution_mw"])
                first_fail = check(round(p_max + 0.01, 6))
            curve += points + extra
            limits.append(
                dict(
                    site=site,
                    case=case,
                    hosting_mw=p_max,
                    searched_to_mw=scan[-1],
                    limit=None if first_fail is None else first_fail["limit"],
                    limit_detail=None
                    if first_fail is None
                    else (
                        f"bus {first_fail['du_bus']}" if "du" in first_fail["limit"] else first_fail["loading_element"]
                    ),
                    reentry=reentry,
                )
            )
            # Second solver and linear estimate at the hosting limit.
            at = check(p_max)
            v, _, residual = ts.solve(s_case, bus=bus, p=p_max, setpoint=setpoint)
            u_own, load_own = ts.measures(v)
            u_ref, _ = ts.measures(v_base)
            du_own = np.max(abs(u_own - u_ref) / u_ref)
            path = pp.topology.create_nxgraph(case_net, include_trafos=False)
            route = nx.shortest_path(path, grid.busbar(case_net), bus)
            r_path = x_path = 0.0
            for a, b in zip(route, route[1:]):
                for kind, ix in path[a][b]:
                    if kind == "line":
                        line = case_net.line.loc[ix]
                        r_path += line.r_ohm_per_km * line.length_km / line.parallel
                        x_path += line.x_ohm_per_km * line.length_km / line.parallel
            u_bus0 = abs(v_base[ts.pos[bus], 0])
            # Relative change at the NAP: dU/U0 ~ R*P / (Un^2 * U0^2) for cos phi = 1.
            linear = r_path * p_max / (20**2 * u_bus0**2)
            actual = (abs(v[ts.pos[bus], 0]) - u_bus0) / u_bus0
            # Tap changers not reacting, at the feed-in that is rounded down to the planning step.
            p_round = min(np.floor(p_max / crit["hosting_step_mw"] + 1e-9) * crit["hosting_step_mw"], p_emax)
            fixed = grid.connection_check(case_net, setpoint, base, bus, round(p_round, 6), crit, control=False)
            du_existing, du_existing_feeder = grid.existing_voltage_change(case_net, setpoint, base, bus)
            checks.append(
                dict(
                    site=site,
                    case=case,
                    p_mw=p_max,
                    p_rounded_mw=round(p_round, 6),
                    du_fixed_tap=fixed["du_max"],
                    du_newton=at["du_max"],
                    du_fixed_point=du_own,
                    solver_difference=abs(at["du_max"] - du_own),
                    loading_newton=at["loading_max"],
                    loading_fixed_point=float(load_own.max()),
                    residual_mva=residual,
                    r_path_ohm=r_path,
                    x_path_ohm=x_path,
                    du_nap_linear=linear,
                    du_nap_ac=actual,
                    du_existing_max=du_existing,
                    du_existing_feeder=du_existing_feeder,
                )
            )
            print(case, site, p_max, flush=True)
    out = study.TABLES
    out.mkdir(parents=True, exist_ok=True)
    curve = pd.DataFrame(curve).sort_values(["site", "case", "p_mw"]).drop_duplicates(["site", "case", "p_mw"])
    curve.to_csv(out / "hosting_curve.csv", index=False, float_format="%.6f")
    limits = pd.DataFrame(limits)
    limits.to_csv(out / "hosting.csv", index=False, float_format="%.6f")
    pd.DataFrame(checks).to_csv(out / "hosting_check.csv", index=False, float_format="%.10g")
    rows = []
    step = crit["hosting_step_mw"]
    for site, cand in c["candidates"].items():
        g = limits[limits.site == site]
        k = g.hosting_mw.idxmin()
        hosting = np.floor(g.hosting_mw.min() / step + 1e-9) * step
        p_av_e = round(min(hosting, p_emax), 6)
        rows.append(
            dict(
                site=site,
                bus=cand["bus"],
                route_km=cand["route_km"],
                hosting_mw=round(hosting, 6),
                governing_case=g.at[k, "case"],
                governing_limit=g.at[k, "limit"],
                p_emax_mw=p_emax,
                p_av_e_mw=p_av_e,
                export_limited=p_av_e < p_emax,
            )
        )
    pd.DataFrame(rows).to_csv(out / "connection.csv", index=False, float_format="%.6f")


if __name__ == "__main__":
    main()
