"""Figures for README and reports."""

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from netzanschluss import study  # noqa: E402

TEAL, INK, ORANGE, GREY, BLUE = "#006F71", "#142F45", "#C8642B", "#8A9BA8", "#38596C"
DAY = "2016-07-24"  # sunny summer day with curtailment at A
SOURCE = "SimBench 1.6.3  •  simbench.de  •  ODbL 1.0  •  opendatacommons.org/licenses/odbl/1-0/"
plt.rcParams.update({"font.size": 10, "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left"})


def de(x, n):
    return f"{x:,.{n}f}".translate(str.maketrans(".,", ",."))


def comma(x, pos=None):
    return f"{x:g}".replace(".", ",").replace("-", "−")


def style(ax):
    ax.spines[["right", "top"]].set_visible(False)
    ax.grid(color="#D7E1E9", linewidth=0.8)
    ax.set_axisbelow(True)
    ax.xaxis.set_major_formatter(FuncFormatter(comma))
    ax.yaxis.set_major_formatter(FuncFormatter(comma))


def save(fig, name):
    fig.tight_layout()
    fig.text(0.5, -0.02, SOURCE, ha="center", size=7.5, color="#455D70")
    folder = study.ROOT / "results" / "figures"
    folder.mkdir(parents=True, exist_ok=True)
    fig.savefig(folder / f"{name}.png", dpi=170, bbox_inches="tight", facecolor="white",
                metadata={"Software": None})
    plt.close(fig)


def grid_figure():
    c = study.load()
    curve = pd.read_csv(study.TABLES / "hosting_curve.csv")
    connection = pd.read_csv(study.TABLES / "connection.csv").set_index("site")
    fig, (left, right) = plt.subplots(1, 2, figsize=(10, 3.9))
    colors = {"A": TEAL, "B": ORANGE}
    km = {s: f"{c['candidates'][s]['route_km']:.1f}".replace(".", ",") for s in ("A", "B")}
    names = {"A": f"A (Abzweig, {km['A']} km)", "B": f"B (UW-Sammelschiene, {km['B']} km)"}
    for site in ("A", "B"):
        d = curve[curve.site == site]
        g = d.groupby("p_mw").agg(du=("du_max", "max"), load=("loading_max", "max")).reset_index()
        g = g[np.isclose(g.p_mw * 2, np.round(g.p_mw * 2))]
        left.plot(g.p_mw, 100 * g.du, color=colors[site], lw=2, marker="o", ms=3, label=names[site])
        right.plot(g.p_mw, g.load, color=colors[site], lw=2, marker="o", ms=3, label=names[site])
    left.axhline(100 * c["criteria"]["du_max"], color=INK, ls="--", lw=1)
    left.text(0.3, 100 * c["criteria"]["du_max"] + 0.12, f"Grenze {comma(100 * c['criteria']['du_max'])} %", color=INK, size=9)
    limit = c["criteria"]["loading_max_percent"]
    right.axhline(limit, color=INK, ls="--", lw=1)
    right.text(0.3, limit + 2, f"Grenze {comma(limit)} %", color=INK, size=9)
    p_emax = study.park(c).p_emax
    for ax in (left, right):
        ax.axvline(connection.at["A", "p_av_e_mw"], color=TEAL, ls=":", lw=1.2)
        ax.axvline(p_emax, color=GREY, ls=":", lw=1.2)
        style(ax)
        ax.set_xlabel("Einspeisung am NAP bei cos φ = 1 [MW]")
    left.text(connection.at["A", "p_av_e_mw"] + 0.2, 0.2, "P_AV,E A", color=TEAL, size=9)
    left.text(p_emax + 0.2, 0.2, "ΣP_Emax", color=GREY, size=9)
    left.set_ylabel("Größte Spannungsänderung [%]")
    right.set_ylabel("Höchste Auslastung [%]")
    left.set_title("Spannungsänderung gegenüber U ohne Park")
    right.set_title("Leitungen und Transformatoren")
    left.legend(frameon=False, loc="upper left")
    save(fig, "netzanschluss")


def storage_figure():
    c = study.load()
    a = pd.read_csv(study.TABLES / "annual.csv")
    fig, (left, right) = plt.subplots(1, 2, figsize=(10, 3.7))
    yields = [(c["pv"]["specific_yield_kwh_per_kwp"], TEAL), (c["pv"]["yield_sensitivity_kwh_per_kwp"], GREY)]
    for spec, color in yields:
        label = f"{de(spec, 0)} kWh/kWp"
        site = {s: a[(a.site == s) & (a.specific_yield == spec)].drop_duplicates("storage_hours")
                .sort_values("storage_hours") for s in ("A", "B")}
        left.plot(site["A"].storage_hours, site["A"].curtailed_mwh, color=color, marker="o", lw=2, label=label)
        right.plot(site["A"].storage_hours, site["A"].nap_mwh / 1000, color=color, marker="o", lw=2,
                   label=f"A, {label}")
        right.plot(site["B"].storage_hours, site["B"].nap_mwh / 1000, color=color, marker="s", ms=4, ls="--",
                   lw=1.2, label=f"B, {label}")
    left.set_title("Abregelung an A")
    left.set_ylabel("Abgeregelte PV-Energie [MWh/a]")
    right.set_title("Energie am Netzanschlusspunkt")
    right.set_ylabel("Einspeisung [GWh/a]")
    for ax in (left, right):
        ax.set_xlabel(f"Speicherdauer bei {de(c['storage']['power_mw'], 0)} MW [h]")
        ax.set_xticks(sorted({c["storage"]["hours"], *c["storage"]["hours_sensitivity"]}))
        style(ax)
    left.legend(frameon=False)
    # Between the two yield levels, clear of the curves
    right.legend(frameon=False, fontsize=8.5, ncol=2, loc="center right", bbox_to_anchor=(1.0, 0.42))
    save(fig, "speicher")


def day_figure():
    c = study.load()
    connection = pd.read_csv(study.TABLES / "connection.csv").set_index("site")
    full = pd.read_csv(study.DATA / "annual_A.csv.gz")
    t = pd.to_datetime(full.time_utc).dt.tz_convert("Europe/Berlin")
    d = full[t.dt.strftime("%Y-%m-%d") == DAY]
    h = (t[d.index].dt.hour + t[d.index].dt.minute / 60).to_numpy()
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(10, 4.8), sharex=True, gridspec_kw={"height_ratios": [2.2, 1]})
    top.fill_between(h, d.pv_available_mw, d.pv_mw, color=ORANGE, alpha=0.25, step="post", label="abgeregelt")
    top.step(h, d.pv_available_mw, where="post", color=ORANGE, lw=1.5, label="PV verfügbar")
    top.step(h, d.p_nap_mw, where="post", color=TEAL, lw=2, label="Wirkleistung am NAP")
    top.step(h, d.discharge_mw - d.charge_mw, where="post", color=BLUE, lw=1.3, label="Speicher (+ Entladen)")
    top.axhline(connection.at["A", "p_av_e_mw"], color=INK, ls="--", lw=1)
    top.text(0.3, connection.at["A", "p_av_e_mw"] + 0.25, "P_AV,E", size=9, color=INK)
    top.set_ylabel("Leistung [MW]")
    top.set_title(f"Standort A am {pd.Timestamp(DAY).strftime('%d.%m.%Y')} (Ortszeit)")
    top.legend(frameon=False, ncol=2, fontsize=8.5, loc="upper left")
    # The stored energy is given at the end of each quarter-hour; with constant power it changes
    # linearly within the interval, so the points are joined from the start of the first interval.
    start = full.stored_mwh.iat[d.index[0] - 1] if d.index[0] > 0 else 0.0
    bottom.plot(np.r_[h[0], h + 0.25], np.r_[start, d.stored_mwh], color=BLUE, lw=2)
    bottom.axhline(study.park(c).storage_mwh, color=GREY, ls=":", lw=1)
    bottom.set_ylabel("Inhalt [MWh]")
    bottom.set_xlabel("Uhrzeit [h]")
    bottom.set_xticks(range(0, 25, 3))
    for ax in (top, bottom):
        style(ax)
    save(fig, "tagesverlauf")


def reactive_figure():
    c = study.load()
    p_b = study.park(c).p_emax
    d = pd.read_csv(study.DATA / "annual_A.csv.gz")
    day = d[d.p_nap_mw > 0.01]
    u = np.linspace(0.96, 1.08, 200)
    fig, ax = plt.subplots(figsize=(10, 3.6))
    ax.plot(u, study.q_of_u(c, p_b, u), color=INK, lw=1.5, label=f"Kennlinie Q(U), P_b inst = {de(p_b, 1)} MW")
    ax.scatter(day.u_nap_pu, day.q_nap_mvar, s=3, color=TEAL, alpha=0.25, label="Viertelstunden an A mit Einspeisung")
    ax.axvline(c["criteria"]["u_max_pu"], color=GREY, ls=":", lw=1)
    ax.set_xlabel("Spannung am NAP [pu]")
    ax.set_ylabel("Blindleistung [Mvar] (+ übererregt)")
    ax.set_title("Blindleistung nach Q(U) am Standort A")
    ax.set_xlim(1.005, 1.065)
    ax.set_ylim(-5.2, 1.2)
    style(ax)
    ax.legend(frameon=False, loc="lower left", markerscale=4)
    save(fig, "blindleistung")


def main():
    grid_figure()
    storage_figure()
    day_figure()
    reactive_figure()


if __name__ == "__main__":
    main()
