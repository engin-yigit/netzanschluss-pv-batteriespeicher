"""SimBench medium-voltage grid with a voltage-controlled substation busbar.

The on-load tap changers of the HV/MV transformers are represented as ideal,
continuous control: the HV source voltage is adjusted until the MV busbar
reaches its set point. Injections are export-positive in MW and Mvar.
"""

import copy
import warnings

import numpy as np
import pandas as pd
import pandapower as pp
import pandapower.topology as top
import simbench as sb

# Deprecation notices of the installed pandapower version do not affect the results.
warnings.filterwarnings("ignore", category=FutureWarning)


def load_grid(name):
    return sb.get_simbench_net(name)


def busbar(net):
    buses = net.trafo.lv_bus.unique()
    return int(buses.min())


def mv_buses(net):
    return net.bus.index[net.bus.vn_kv == 20].to_numpy()


def study_case(net, case):
    """Copy of the grid with the SimBench study-case scaling of loads, generators and slack."""
    values = sb.get_absolute_values(net, profiles_instead_of_study_cases=False)
    out = copy.deepcopy(net)
    for (element, column), table in values.items():
        out[element].loc[table.columns, column] = table.loc[case].to_numpy()
    return out


def existing_voltage_change(case_net, setpoint, base, bus):
    """Voltage change caused by the existing plants connected to the 20 kV grid itself.

    Compares the case without the park with the same case without these plants, at the same
    busbar voltage. Generation in the underlying low-voltage grids stays in operation.
    Returns the largest relative change of all 20 kV buses and of the feeder of the given bus.
    """
    net = copy.deepcopy(case_net)
    net.sgen.loc[net.sgen.type != "lv_RES", ["p_mw", "q_mvar"]] = 0.0
    run_controlled(net, setpoint)
    u, _ = state(net)
    du = (base[0] - u).abs() / u
    if bus == busbar(net):
        feeder = [bus]
    else:
        graph = top.create_nxgraph(net, include_trafos=False, nogobuses=[busbar(net)])
        feeder = [b for b in top.connected_component(graph, bus) if b in du.index]
    return du.max(), du.loc[feeder].max()


def run_controlled(net, setpoint, tolerance=1e-10):
    """Newton power flow with the busbar held at its set point by the tap changers."""
    bus = busbar(net)
    for _ in range(30):
        pp.runpp(net, numba=False, calculate_voltage_angles=True, tolerance_mva=1e-10)
        u = net.res_bus.vm_pu.at[bus]
        if abs(u - setpoint) < tolerance:
            return net
        net.ext_grid["vm_pu"] = net.ext_grid.vm_pu * setpoint / u
    raise ArithmeticError("Busbar voltage control did not converge")


def state(net):
    """Voltages of the 20 kV buses and loading of lines and transformers."""
    u = net.res_bus.vm_pu.loc[mv_buses(net)]
    loading = pd.concat(
        [
            net.res_line.loading_percent.rename(lambda i: f"L{i}"),
            net.res_trafo.loading_percent.rename(lambda i: f"T{i}"),
        ]
    )
    return u, loading


def connection_check(case_net, setpoint, base, bus, p_mw, criteria, control=True):
    """Evaluate one feed-in at a candidate connection point at cos phi = 1.

    Without control the HV source keeps the voltage of the case without the park,
    i.e. the tap changers do not react to the park.
    """
    net = copy.deepcopy(case_net)
    pp.create_sgen(net, bus, p_mw=p_mw, q_mvar=0.0, name="park")
    if control:
        run_controlled(net, setpoint)
    else:
        pp.runpp(net, numba=False, calculate_voltage_angles=True, tolerance_mva=1e-10)
    u, loading = state(net)
    u0, _ = base
    # Change relative to the voltage before connection, as in the TAB wording.
    du = (u - u0).abs() / u0
    checks = {
        "du": du.max() > criteria["du_max"],
        "u_max": u.max() > criteria["u_max_pu"],
        "u_min": u.min() < criteria["u_min_pu"],
        "loading": loading.max() > criteria["loading_max_percent"],
    }
    return dict(
        p_mw=p_mw,
        du_max=du.max(),
        du_bus=int(du.idxmax()),
        u_max=u.max(),
        u_max_bus=int(u.idxmax()),
        u_min=u.min(),
        loading_max=loading.max(),
        loading_element=loading.idxmax(),
        limit=",".join(k for k, v in checks.items() if v),
        passed=not any(checks.values()),
    )


class TimeSeriesGrid:
    """Fixed-point AC solution of all quarter-hours on the SimBench admittance matrix."""

    def __init__(self, net, setpoint):
        self.net = net
        self.setpoint = setpoint
        pp.runpp(net, numba=False, calculate_voltage_angles=True)
        ppc = net._ppc["internal"]
        if net.sn_mva != 1 or len(ppc["ref"]) != 1:
            raise ValueError("Unexpected grid base")
        ref = int(ppc["ref"][0])
        ids = np.arange(ppc["Ybus"].shape[0])
        order = np.r_[ref, ids[ids != ref]]
        self.y = ppc["Ybus"][order, :][:, order].tocsc()
        count = len(net.line) + len(net.trafo)
        self.yf = ppc["Yf"][:count, order]
        self.yt = ppc["Yt"][:count, order]
        # Rated branch power on the per-unit current base (1 MVA).
        self.rated = np.r_[net.line.max_i_ka.to_numpy() * 20 * np.sqrt(3), net.trafo.sn_mva]
        self.labels = [f"L{i}" for i in net.line.index] + [f"T{i}" for i in net.trafo.index]
        self.pos = np.argsort(order)[net._pd2ppc_lookups["bus"]]
        self.mv = self.pos[mv_buses(net)]
        self.mv_bus = mv_buses(net)
        self.bb = self.pos[busbar(net)]
        self.z = np.linalg.inv(self.y[1:, 1:].toarray())
        self.zy0 = self.z @ self.y[1:, 0].toarray().ravel()

    def injections(self):
        """Absolute injections of the existing loads and generators from the SimBench profiles."""
        n = self.net
        load, ren = n.profiles["load"], n.profiles["renewables"]
        s = np.zeros((self.y.shape[0], len(ren)), complex)
        for row in n.load.itertuples():
            p = load[row.profile + "_pload"].to_numpy()
            q = load[row.profile + "_qload"].to_numpy()
            s[self.pos[row.bus]] -= row.p_mw * p + 1j * row.q_mvar * q
        for row in n.sgen.itertuples():
            f = ren[row.profile].to_numpy()
            s[self.pos[row.bus]] += (row.p_mw + 1j * row.q_mvar) * f
        if not (n.load.in_service.all() and n.sgen.in_service.all()):
            raise ValueError("Out-of-service elements are not supported")
        if not ((n.load.scaling == 1).all() and (n.sgen.scaling == 1).all()):
            raise ValueError("Scaling factors are not supported")
        return s

    def solve(self, s, bus=None, p=None, reactive=None, start=None, setpoint=None, source=None):
        """Solve all columns of s; optionally add p and a voltage-dependent Q at one bus.

        reactive maps the voltage magnitude at that bus to Q in Mvar. With source, the
        110 kV voltage is held at this value instead of controlling the busbar.
        Returns the full voltage matrix (reference first), Q at the bus and the residual.
        """
        setpoint = self.setpoint if setpoint is None else setpoint
        s = s.copy()
        j = None if bus is None else self.pos[bus]
        if j is not None:
            s[j] = s[j] + p
        steps = s.shape[1]
        v = np.ones((len(s) - 1, steps), complex) if start is None else start[1:].copy()
        if source is not None:
            v0 = np.full(steps, source, complex)
        else:
            v0 = np.full(steps, setpoint, complex) if start is None else start[0].copy()
        q = np.zeros(steps)
        for _ in range(200):
            if reactive is not None:
                q = reactive(abs(v[j - 1]))
            load = s[1:].copy()
            if reactive is not None:
                load[j - 1] = load[j - 1] + 1j * q
            new = self.z @ np.conj(load / v) - np.outer(self.zy0, v0)
            if source is None:
                v0 = v0 * setpoint / abs(new[self.bb - 1])
            change = np.max(abs(new - v))
            v = new
            if change < 1e-12:
                break
        else:
            raise ArithmeticError("Time series power flow did not converge")
        v = self.z @ np.conj(load / v) - np.outer(self.zy0, v0)
        full = np.vstack([v0, v])
        mismatch = (full * np.conj(self.y @ full))[1:] - load
        residual = float(np.max(abs(mismatch)))
        if not np.isfinite(residual) or residual > 1e-6:
            raise ArithmeticError(f"Power flow residual {residual}")
        busbar_error = 0.0 if source is not None else float(np.max(abs(abs(full[self.bb]) - setpoint)))
        if busbar_error > 1e-8:
            raise ArithmeticError(f"Busbar control error {busbar_error}")
        return full, q, residual

    def static_injections(self, net):
        """Injections of one static grid state, e.g. a SimBench study case."""
        s = np.zeros((self.y.shape[0], 1), complex)
        for row in net.load.itertuples():
            s[self.pos[row.bus], 0] -= row.p_mw + 1j * row.q_mvar
        for row in net.sgen.itertuples():
            s[self.pos[row.bus], 0] += row.p_mw + 1j * row.q_mvar
        return s

    def measures(self, v):
        """Voltage magnitudes of the 20 kV buses and branch loading in percent."""
        current = np.maximum(abs(self.yf @ v), abs(self.yt @ v))
        return abs(v[self.mv]), 100 * current / self.rated[:, None]

    def validate(self, s_column, bus, p, q, v_column):
        """Newton power flow in pandapower for one quarter-hour of the fixed-point solution."""
        n = copy.deepcopy(self.net)
        n.load[["p_mw", "q_mvar"]] = 0.0
        n.sgen[["p_mw", "q_mvar"]] = 0.0
        # The existing injections are lumped per node of the admittance matrix.
        done = set()
        for b in n.bus.index:
            k = self.pos[b]
            if k in done or s_column[k] == 0:
                continue
            done.add(k)
            pp.create_sgen(n, b, p_mw=s_column[k].real, q_mvar=s_column[k].imag)
        if bus is not None:
            pp.create_sgen(n, bus, p_mw=p, q_mvar=q)
        n.ext_grid["vm_pu"] = abs(v_column[0])
        pp.runpp(n, numba=False, calculate_voltage_angles=True, tolerance_mva=1e-10)
        modelled = abs(v_column[self.pos[n.bus.index]])
        u_error = float(np.max(abs(n.res_bus.vm_pu.to_numpy() - modelled)))
        expected = np.r_[n.res_line.loading_percent, n.res_trafo.loading_percent]
        _, actual = self.measures(v_column[:, None])
        i_error = float(np.max(abs(expected - actual[:, 0])))
        return u_error, i_error


def utc_index(net):
    """Quarter-hour time stamps of the SimBench profiles in UTC."""
    raw = net.profiles["renewables"].time
    local = pd.to_datetime(raw, format="%d.%m.%Y %H:%M").dt.tz_localize(
        "Europe/Berlin", ambiguous="infer"
    )
    utc = local.dt.tz_convert("UTC")
    if not (utc.diff().dropna() == pd.Timedelta(minutes=15)).all():
        raise ValueError("Profiles are not equidistant in UTC")
    return pd.DatetimeIndex(utc)
