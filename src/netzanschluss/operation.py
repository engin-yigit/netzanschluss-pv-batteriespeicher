"""Annual operation of the park at one connection point.

Per quarter-hour the PV output is limited so that the active power at the NAP
does not exceed P_AV,E (with the park losses), the storage takes the part that
would be curtailed, and the reactive power follows Q(U) at the NAP. Park model
and grid model are iterated until the NAP voltage no longer changes.
"""

import numpy as np

from . import plant, storage, study

DT = storage.DT


def converter_limit(network, u, p_av_e, q, p_storage):
    """Total converter active power (PV plus storage) that yields exactly P_AV,E at the NAP."""
    return plant.from_nap(network, u, p_av_e, q, p_storage)["p_pv"] + p_storage


def simulate(c, ts, s, bus, network, park, p_av_e, available, u_start, p_b_inst):
    """p_b_inst is the reference power of Q(U); it belongs to the connection, not to the variant."""

    def reactive(u):
        return study.q_of_u(c, p_b_inst, u)

    limited = p_av_e < p_b_inst
    u = np.asarray(u_start, float).copy()
    v = None
    for _ in range(20):
        q = reactive(u)
        # The park losses depend on how PV and storage share the power, so the
        # limit at the converters and the storage schedule are solved together.
        p_st = np.zeros_like(u)
        for _ in range(50):
            allowed = converter_limit(network, u, p_av_e, q, p_st) if limited else np.full_like(u, np.inf)
            charge, discharge, level = storage.dispatch(
                available, allowed, park.storage_mw, park.storage_mwh, c["storage"]["efficiency"]
            )
            change = np.max(abs(discharge - charge - p_st))
            p_st = discharge - charge
            if change < 1e-11:
                break
        else:
            raise ArithmeticError("Storage schedule did not converge")
        p_pv = np.minimum(available, allowed + charge)
        r = plant.to_nap(network, u, q, p_pv, p_st)
        if limited and r["p_nap"].max() > p_av_e + 1e-7:
            raise ArithmeticError("Export limit not met")
        v, q_grid, residual = ts.solve(s, bus=bus, p=r["p_nap"], reactive=reactive, start=v)
        u_new = abs(v[ts.pos[bus]])
        change = np.max(abs(u_new - u))
        u = u_new
        if change < 1e-9:
            break
    else:
        raise ArithmeticError("Park and grid iteration did not converge")
    if np.max(abs(q_grid - q)) > 1e-6:
        raise ArithmeticError("Reactive power not consistent")
    out = dict(r)
    out.update(
        v=v,
        u_nap=u,
        q_nap=q,
        available=available,
        p_pv=p_pv,
        charge=charge,
        discharge=discharge,
        level=level,
        p_storage=p_st,
        residual=residual,
    )
    return out


def summary(c, park, p_av_e, network, result, u_mv, loading, u_mv_base):
    r = result
    e = lambda x: float(np.sum(x) * DT)  # noqa: E731
    curtailed = e(r["available"] - r["p_pv"])
    storage_loss = e(r["charge"]) - e(r["discharge"]) - float(r["level"][-1])
    park_loss = e(r["loss_cable"] + r["loss_trafo"])
    e_nap = e(r["p_nap"])
    balance = e(r["available"]) - curtailed - storage_loss - float(r["level"][-1]) - park_loss - e_nap
    crit = c["criteria"]
    return dict(
        p_av_e_mw=p_av_e,
        storage_mwh=park.storage_mwh,
        available_mwh=e(r["available"]),
        curtailed_mwh=curtailed,
        curtailed_share=curtailed / e(r["available"]),
        curtailed_hours=float(np.sum(r["available"] - r["p_pv"] > 1e-6) * DT),
        charged_mwh=e(r["charge"]),
        discharged_mwh=e(r["discharge"]),
        storage_loss_mwh=storage_loss,
        storage_end_mwh=float(r["level"][-1]),
        full_cycles=e(r["discharge"]) / park.storage_mwh if park.storage_mwh else 0.0,
        cable_loss_mwh=e(r["loss_cable"]),
        trafo_loss_mwh=e(r["loss_trafo"]),
        nap_mwh=e_nap,
        import_mwh=-e(np.minimum(r["p_nap"], 0.0)),
        pv_curtailed_while_discharging=int(np.sum((r["discharge"] > 1e-9) & (r["available"] - r["p_pv"] > 1e-9))),
        nap_full_load_hours=e_nap / p_av_e,
        nap_kwh_per_kwp=e_nap / park.module_mwp,
        balance_mwh=balance,
        p_nap_max_mw=float(r["p_nap"].max()),
        q_nap_min_mvar=float(r["q_nap"].min()),
        q_nap_max_mvar=float(r["q_nap"].max()),
        u_nap_max_pu=float(r["u_nap"].max()),
        u_nap_min_pu=float(r["u_nap"].min()),
        u_mv_max_pu=float(u_mv.max()),
        u_mv_min_pu=float(u_mv.min()),
        band_violations=int(np.sum((u_mv > crit["u_max_pu"]) | (u_mv < crit["u_min_pu"]))),
        du_max=float(np.max(abs(u_mv - u_mv_base) / u_mv_base)),
        loading_max_percent=float(loading.max()),
        overloads=int(np.sum(loading > crit["loading_max_percent"])),
        cable_current_max_a=float(r["i_cable_a"].max()),
        cable_utilisation_max=float(r["i_cable_a"].max() / network.cable.rated_a),
        ratings_ok=bool(plant.within_ratings(network, r, r["p_storage"]).all()),
        pv_utilisation_max=float((r["s_pv"] / network.s_pv).max()),
        storage_utilisation_max=float((r["s_st"] / network.s_st).max()) if network.s_st else 0.0,
        residual_mva=r["residual"],
    )
