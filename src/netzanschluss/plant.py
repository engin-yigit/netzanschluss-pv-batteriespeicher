"""Park network between the inverters and the grid connection point.

Balanced steady state per phase. Units: kV, kA, MW, Mvar, MVA. Active power is
export-positive. The connection cable is a pi model; the PV and the storage
stations form two groups of identical transformers in parallel at the end of
the cable. Reactive power is shared between the groups in proportion to their
remaining converter capability.
"""

from dataclasses import dataclass

import numpy as np
import pandapower as pp

KV = 20.0
OMEGA = 2 * np.pi * 50


@dataclass(frozen=True)
class Cable:
    std_type: str
    systems: int
    km: float
    r: float  # ohm/km per system
    x: float
    c_nf: float
    max_i_ka: float
    mm2: float

    @property
    def z(self):
        return complex(self.r, self.x) * self.km / self.systems

    @property
    def b_half(self):
        return OMEGA * self.c_nf * 1e-9 * self.km * self.systems / 2

    @property
    def rated_a(self):
        return 1000 * self.max_i_ka * self.systems


@dataclass(frozen=True)
class Network:
    cable: Cable
    z_pv: complex  # ohm, all PV stations in parallel, referred to 20 kV
    z_st: complex  # ohm, storage stations; nan without storage
    s_pv: float  # converter ratings in MVA
    s_st: float
    p_pv: float  # converter active power ratings in MW
    p_st: float


def cable(std_type, systems, km):
    t = pp.load_std_type(pp.create_empty_network(), std_type, "line")
    return Cable(
        std_type, systems, km, t["r_ohm_per_km"], t["x_ohm_per_km"], t["c_nf_per_km"],
        t["max_i_ka"], t["q_mm2"],
    )


def station_impedance(c, group):
    st = c["stations"]
    rating = st[group]["count"] * st[group]["rating_mva"]
    return complex(st["ur"], np.sqrt(st["uk"] ** 2 - st["ur"] ** 2)) * KV**2 / rating


def network(c, park, cab):
    has_storage = park.storage_mw > 0
    return Network(
        cable=cab,
        z_pv=station_impedance(c, "pv"),
        z_st=station_impedance(c, "storage") if has_storage else complex(np.nan, np.nan),
        s_pv=park.pv_inverter_mva,
        s_st=park.storage_inverter_mva if has_storage else 0.0,
        p_pv=park.pv_inverter_mw,
        p_st=park.storage_mw if has_storage else 0.0,
    )


def from_nap(net, u, p_nap, q_nap, p_st):
    """Back-calculate the converter operating points for a given power at the NAP.

    u is the voltage magnitude at the NAP in p.u. (angle reference).
    Returns a dict of arrays; p_pv is the PV active power needed at the converter terminals.
    """
    u, p_nap, q_nap, p_st = np.broadcast_arrays(*map(np.asarray, (u, p_nap, q_nap, p_st)))
    cab = net.cable
    v_nap = KV * u / np.sqrt(3) + 0j
    i_grid = np.conj((p_nap + 1j * q_nap) / (3 * v_nap))
    i_series = i_grid + 1j * cab.b_half * v_nap
    v_park = v_nap + cab.z * i_series
    i_park = i_series + 1j * cab.b_half * v_park
    s_park = 3 * v_park * np.conj(i_park)
    storage = net.s_st > 0
    loss_pv = np.zeros_like(s_park)
    loss_st = np.zeros_like(s_park)
    p_pv = s_park.real - p_st
    for _ in range(100):
        q_total = s_park.imag + loss_pv.imag + loss_st.imag
        room_pv = np.sqrt(np.maximum(net.s_pv**2 - p_pv**2, 0.0))
        room_st = np.sqrt(np.maximum(net.s_st**2 - p_st**2, 0.0)) if storage else 0.0
        share = np.divide(room_pv, room_pv + room_st, out=np.ones_like(room_pv), where=(room_pv + room_st) > 0)
        q_pv = q_total * share
        q_st = q_total - q_pv
        mv_pv = p_pv + 1j * q_pv - loss_pv
        mv_st = p_st + 1j * q_st - loss_st
        i_pv = np.conj(mv_pv / (3 * v_park))
        i_st = np.conj(mv_st / (3 * v_park))
        new_pv = 3 * abs(i_pv) ** 2 * net.z_pv
        new_st = 3 * abs(i_st) ** 2 * net.z_st if storage else np.zeros_like(new_pv)
        new_p_pv = s_park.real + new_pv.real + new_st.real - p_st
        change = max(np.max(abs(new_pv - loss_pv)), np.max(abs(new_st - loss_st)), np.max(abs(new_p_pv - p_pv)))
        loss_pv, loss_st, p_pv = new_pv, new_st, new_p_pv
        if change < 1e-12:
            break
    else:
        raise ArithmeticError("Park loss iteration did not converge")
    v_pv = v_park + net.z_pv * i_pv
    v_st = v_park + net.z_st * i_st if storage else v_park
    return dict(
        p_pv=p_pv,
        q_pv=q_pv,
        q_st=q_st,
        s_pv=abs(p_pv + 1j * q_pv),
        s_st=abs(p_st + 1j * q_st),
        u_park=abs(v_park) * np.sqrt(3) / KV,
        u_pv=abs(v_pv) * np.sqrt(3) / KV,
        u_st=abs(v_st) * np.sqrt(3) / KV,
        i_nap_a=1000 * abs(i_grid),
        i_cable_a=1000 * np.maximum(abs(i_series), np.maximum(abs(i_park), abs(i_grid))),
        loss_cable=(s_park - (p_nap + 1j * q_nap)).real,
        loss_trafo=(loss_pv + loss_st).real,
        loss_cable_series=3 * abs(i_series) ** 2 * cab.z.real,
    )


def to_nap(net, u, q_nap, p_pv, p_st):
    """Active power at the NAP for given converter active powers and NAP reactive power."""
    p_nap = np.asarray(p_pv, float) + np.asarray(p_st, float)
    for _ in range(50):
        r = from_nap(net, u, p_nap, q_nap, p_st)
        error = r["p_pv"] - p_pv
        p_nap = p_nap - error
        if np.max(abs(error)) < 1e-11:
            r = from_nap(net, u, p_nap, q_nap, p_st)
            r["p_nap"] = p_nap
            return r
    raise ArithmeticError("NAP power iteration did not converge")


def within_ratings(net, r, p_st=0.0, tolerance=1e-9):
    """Converter apparent and active power and cable current.

    Station transformers are not checked separately: their ratings exceed the
    converter ratings of their group.
    """
    ok = (r["s_pv"] <= net.s_pv * (1 + tolerance)) & (r["p_pv"] <= net.p_pv * (1 + tolerance))
    ok &= r["i_cable_a"] <= net.cable.rated_a * (1 + tolerance)
    if net.s_st > 0:
        ok &= (r["s_st"] <= net.s_st * (1 + tolerance)) & (abs(np.asarray(p_st)) <= net.p_st * (1 + tolerance))
    return ok


def select_cable(c, km, p_av_e, q_max, ik_ka, clearing_time=None):
    """Smallest standard cable (total cross-section) meeting current and short-circuit duty.

    The short-circuit duty conservatively takes the full initial current at the NAP
    as the current through the cable for the clearing time.
    """
    cc = c["cable"]
    clearing_time = cc["clearing_time_s"] if clearing_time is None else clearing_time
    current = 1000 * np.hypot(p_av_e, q_max) / (np.sqrt(3) * KV * cc["design_voltage_pu"])
    rows = []
    for std_type in cc["types"]:
        for n in range(1, cc["max_parallel"] + 1):
            cab = cable(std_type, n, km)
            thermal_mm2 = 1000 * ik_ka * np.sqrt(clearing_time) / cc["k_al_xlpe"]
            rows.append(
                dict(
                    std_type=std_type,
                    systems=n,
                    total_mm2=n * cab.mm2,
                    required_a=current,
                    rated_a=cab.rated_a,
                    required_mm2=thermal_mm2,
                    feasible=current <= cab.rated_a and thermal_mm2 <= cab.mm2,
                )
            )
    ok = sorted((r for r in rows if r["feasible"]), key=lambda r: (r["total_mm2"], r["systems"]))
    if not ok:
        raise ValueError("No standard cable meets the requirements")
    return cable(ok[0]["std_type"], ok[0]["systems"], km), ok[0]


def pandapower_model(c, net, u, p_pv, q_pv, p_st, q_st):
    """Forward model of the park network in pandapower for one operating point.

    The NAP is the slack bus at voltage u; the converters are static generators.
    Returns the active and reactive power delivered at the NAP.
    """
    st = c["stations"]
    n = pp.create_empty_network(sn_mva=1.0)
    nap = pp.create_bus(n, vn_kv=KV)
    mv = pp.create_bus(n, vn_kv=KV)
    pp.create_ext_grid(n, nap, vm_pu=u)
    pp.create_line(n, nap, mv, net.cable.km, net.cable.std_type, parallel=net.cable.systems)
    groups = [("pv", p_pv, q_pv)]
    if net.s_st > 0:
        groups.append(("storage", p_st, q_st))
    for group, p, q in groups:
        lv = pp.create_bus(n, vn_kv=st["lv_kv"])
        pp.create_transformer_from_parameters(
            n, mv, lv, sn_mva=st[group]["rating_mva"], vn_hv_kv=KV, vn_lv_kv=st["lv_kv"],
            vkr_percent=100 * st["ur"], vk_percent=100 * st["uk"], pfe_kw=0.0, i0_percent=0.0,
            parallel=st[group]["count"],
        )
        pp.create_sgen(n, lv, p_mw=p, q_mvar=q)
    pp.runpp(n, numba=False, calculate_voltage_angles=True, tolerance_mva=1e-10)
    return -n.res_ext_grid.p_mw.iat[0], -n.res_ext_grid.q_mvar.iat[0]
