"""Kurzfassung and Bericht as PDF.

Inputs come from config/study.json and data/referenzwerte.json, results from
results/tables and results/data.
"""

import math
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from netzanschluss import study  # noqa: E402
from report_layout import Report  # noqa: E402

STEM = "Netzanschluss_PV_Batteriespeicher"
SUBJECT = "Netzanschluss eines PV-Batteriespeicherparks"
MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
          "November", "Dezember"]


def num(v, n=1):
    return f"{v:,.{n}f}".translate(str.maketrans(".,", ",.")).replace("-", "−")


def short(v, n=3):
    """Configuration values without trailing zeros, e.g. 0.965 -> 0,965 and 2.0 -> 2."""
    s = num(v, n)
    return s.rstrip("0").rstrip(",") if "," in s else s


def up(x, n=0):
    """Upper bounds are rounded up, so that "höchstens" stays true after rounding."""
    return num(math.ceil(x * 10 ** n - 1e-9) / 10 ** n, n)


def small(x, n=1):
    """Small energies below the display resolution are shown as an upper bound."""
    return "< " + num(10 ** -n, n) if abs(x) < 0.5 * 10 ** -n else num(x, n)


def sci(x):
    """Upper bound as a power of ten, e.g. 3e-11 -> 10⁻¹⁰."""
    exponent = math.ceil(math.log10(max(abs(x), 1e-15)))
    sup = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")
    return "10" + str(exponent).translate(sup)


def date_de(iso):
    d = pd.Timestamp(iso)
    return f"{d.day}. {MONTHS[d.month - 1]} {d.year}"


def cable_name(systems, std_type):
    """'NA2XS2Y 1x120 RM/25 12/20 kV' with one system -> '1 × NA2XS2Y 120 mm²'."""
    kind, size = std_type.split()[:2]
    return f"{int(systems)} × {kind} {size.split('x')[-1]} mm²"


def tables():
    t = {}
    for name in ["hosting", "hosting_curve", "connection", "hosting_check", "cable", "faults", "pq", "annual",
                 "annual_check", "base_grid", "park_check", "scenario"]:
        t[name] = pd.read_csv(study.TABLES / f"{name}.csv")
    return t


def values():
    """Formatted values shared by the reports and the README check."""
    c = study.load()
    ref = study.references()
    t = tables()
    park = study.park(c)
    crit = c["criteria"]
    scen = t["scenario"].set_index("quantity").value
    con = t["connection"].set_index("site")
    a = t["annual"]
    spec = c["pv"]["specific_yield_kwh_per_kwp"]
    low_spec = c["pv"]["yield_sensitivity_kwh_per_kwp"]
    hours = c["storage"]["hours"]

    def variant(site, h, specific=spec):
        return a[(a.site == site) & (a.storage_hours == h) & (a.specific_yield == specific)].iloc[0]

    longest = max(c["storage"]["hours_sensitivity"])
    a0, a2, a4 = variant("A", 0), variant("A", hours), variant("A", longest)
    b0, b2 = variant("B", 0), variant("B", hours)
    low_a0, low_a2, low_b2 = variant("A", 0, low_spec), variant("A", hours, low_spec), variant("B", hours, low_spec)
    cab = t["cable"].set_index("site")
    f = t["faults"]
    sc = f[f.hv_sk_mva == c["short_circuit"]["reference_mva"]].set_index("site")
    hc = t["hosting_check"]
    hosting = t["hosting"]
    curve = t["hosting_curve"]
    pq = t["pq"].groupby("site")[["pv_loading", "storage_loading", "cable_loading", "u_converter_max"]].max()
    ac = t["annual_check"]
    steps = len(pd.read_csv(study.DATA / "annual_A.csv.gz", usecols=["time_utc"]))
    tender = ref["innovation_tender"]
    ise = ref["pv_yield"]
    rule = ref["connection_rule"]
    req = ref["storage_requirement"]
    installed = park.module_mwp + park.storage_mw
    mean_mw = tender["awarded_kw"] / tender["awards"] / 1000
    gap = b2.nap_mwh - a2.nap_mwh
    fixed_a = hc[hc.site == "A"].du_fixed_tap.max()
    hosting_a = hosting[hosting.site == "A"].hosting_mw
    efficiency = c["storage"]["efficiency"]
    base = t["base_grid"].iloc[0]
    q = c["reactive_power"]
    return dict(
        # Scenario inputs
        mwp=short(park.module_mwp), pv_mw=num(park.pv_inverter_mw), ac_dc=short(c["pv"]["ac_dc_ratio"], 2),
        st_mw=short(park.storage_mw), st_mwh=short(park.storage_mwh), st_h=short(hours),
        eff=short(100 * efficiency), installed=short(installed),
        usable_mwh=num(park.storage_mwh * efficiency), usable_h=num(park.storage_mwh * efficiency / park.storage_mw),
        km_a=num(c["candidates"]["A"]["route_km"]), km_b=num(c["candidates"]["B"]["route_km"]),
        km_diff=num(c["candidates"]["B"]["route_km"] - c["candidates"]["A"]["route_km"]),
        du_lim=short(100 * crit["du_max"]), u_min=short(crit["u_min_pu"]), u_max=short(crit["u_max_pu"]),
        load_lim=short(crit["loading_max_percent"]), setpoint=num(c["grid"]["busbar_setpoint_pu"], 2),
        scan_step=short(crit["hosting_scan_step_mw"]), resolution=short(crit["hosting_resolution_mw"]),
        u_full=num(q["u_full_pu"], 2), u_q0=num(q["u_q0_pu"], 2), u_low=num(2 * q["u_q0_pu"] - q["u_full_pu"], 2),
        stations=f"PV {c['stations']['pv']['count']} × {num(c['stations']['pv']['rating_mva'], 2)} MVA, Speicher "
                 f"{c['stations']['storage']['count']} × {num(c['stations']['storage']['rating_mva'])} MVA, "
                 f"u_k {short(100 * c['stations']['uk'])} %",
        design_u=short(c["cable"]["design_voltage_pu"]), k=short(c["cable"]["k_al_xlpe"]),
        clear=short(c["cable"]["clearing_time_s"]), slow=short(c["cable"]["clearing_time_sensitivity_s"]),
        sc_ref=num(c["short_circuit"]["reference_mva"], 0), i_fault=short(c["converter"]["fault_current_pu"]),
        pq_umin=short(t["pq"].u_pu.min()), pq_umax=short(t["pq"].u_pu.max()),
        yield_=num(spec, 0), low_yield=num(low_spec, 0),
        # Published reference values
        bid_date=date_de(tender["bid_date"]), awards=str(tender["awards"]),
        awarded_mw=num(tender["awarded_kw"] / 1000, 0), mean_mw=num(mean_mw),
        all_combined="alle" if tender["awards_with_solar_and_storage"] == tender["awards"]
        else f"{tender['awards_with_solar_and_storage']} von {tender['awards']}",
        award_min=num(tender["smallest_award_kw"] / 1000), award_max=num(tender["largest_award_kw"] / 1000),
        share_req=short(100 * req["min_share_of_total_installed_power"]),
        req_h=short(req["min_charging_hours_at_rated_power"]),
        irr=num(ise["plane_irradiation_kwh_per_m2"], 0), pr=short(100 * ise["performance_ratio"]),
        rule_now=rule["edition_in_force"].split(":")[-1], rule_next=rule["next_edition"].split(":")[-1],
        rule_from=date_de(rule["next_edition_from"]),
        # SimBench grid and profile
        trafos=str(int(scen["transformers"])), trafo_mva=num(scen["transformer_rating"], 0),
        peak=num(scen["pv_peak"], 2), after_inv=num(scen["pv_yield_after_inverter"], 0),
        # Grid check
        p_emax=num(park.p_emax), p_av_e_a=num(con.at["A", "p_av_e_mw"]), p_av_e_b=num(con.at["B", "p_av_e_mw"]),
        share_a=num(100 * con.at["A", "p_av_e_mw"] / park.p_emax, 0),
        searched=num(hosting.searched_to_mw.max(), 0),
        host_a_min=num(hosting_a.min(), 2), host_a_max=num(hosting_a.max(), 2),
        b_loading_max=up(curve[curve.site == "B"].loading_max.max()),
        overload_a=num(curve[(curve.site == "A") & (curve.loading_max > crit["loading_max_percent"])].p_mw.min(), 1),
        du_fixed_a=up(100 * fixed_a, 2), du_fixed_b=up(100 * hc[hc.site == "B"].du_fixed_tap.max(), 2),
        fixed_ok=fixed_a <= crit["du_max"],
        du_linear=num(100 * hc[hc.site == "A"].du_nap_linear.max(), 2),
        du_flow=num(100 * hc[hc.site == "A"].du_nap_ac.max(), 2),
        du_existing=num(100 * hc.du_existing_max.max(), 1),
        # Connection
        cable_a=cable_name(cab.at["A", "systems"], cab.at["A", "std_type"]),
        cable_b=cable_name(cab.at["B", "systems"], cab.at["B", "std_type"]),
        mm2_a=num(cab.at["A", "total_mm2"] / cab.at["A", "systems"], 0),
        mm2_b=num(cab.at["B", "total_mm2"] / cab.at["B", "systems"], 0),
        need_a=num(cab.at["A", "required_a"], 0), need_b=num(cab.at["B", "required_a"], 0),
        sc_mm2_b=num(cab.at["B", "required_mm2"], 0), slow_mm2_b=num(cab.at["B", "required_mm2_slow"], 0),
        slow_cable_b=cable_name(cab.at["B", "systems_slow"], cab.at["B", "std_type_slow"]),
        ik_a=num(sc.at["A", "ikss_total_ka"], 1), ik_b=num(sc.at["B", "ikss_total_ka"], 1),
        ik_park=num(sc.at["A", "ikss_park_ka"], 2),
        ik_rise_a=num(sc.at["A", "ikss_total_ka"] - sc.at["A", "ikss_grid_ka"], 2),
        ik_rise_b=num(sc.at["B", "ikss_total_ka"] - sc.at["B", "ikss_grid_ka"], 2),
        q_max=num(c["reactive_power"]["q_ratio"] * park.p_emax, 2),
        top_b=f"{num(cab.at['B', 'p_top_min_mw'], 1)} bis {num(cab.at['B', 'p_top_max_mw'], 1)}",
        pv_load_a=up(100 * pq.at["A", "pv_loading"]), pv_load_b=up(100 * pq.at["B", "pv_loading"]),
        st_load_a=up(100 * pq.at["A", "storage_loading"]), st_load_b=up(100 * pq.at["B", "storage_loading"]),
        cab_load_a=up(100 * pq.at["A", "cable_loading"]), cab_load_b=up(100 * pq.at["B", "cable_loading"]),
        u_conv_a=num(pq.at["A", "u_converter_max"], 3), u_conv_b=num(pq.at["B", "u_converter_max"], 3),
        # Annual operation
        steps=num(steps, 0), available=num(a2.available_mwh, 0), clipping=num(a2.clipping_mwh, 0),
        curt0=num(a0.curtailed_mwh, 0), curt2=num(a2.curtailed_mwh, 0), curt4=num(a4.curtailed_mwh, 0),
        curt2_share=num(100 * a2.curtailed_share, 1),
        b_curt0=num(b0.curtailed_mwh, 0), b_curt2=num(b2.curtailed_mwh, 0),
        avoided=num(100 * (1 - a2.curtailed_mwh / a0.curtailed_mwh), 0),
        low0=num(low_a0.curtailed_mwh, 0), low2=num(low_a2.curtailed_mwh, 1),
        nap_a0=num(a0.nap_mwh, 0), nap_a=num(a2.nap_mwh, 0), nap_a4=num(a4.nap_mwh, 0), nap_b=num(b2.nap_mwh, 0),
        gap=num(gap, 0), gap_share=num(100 * gap / b2.nap_mwh, 1), gap0=num(b0.nap_mwh - a0.nap_mwh, 0),
        gap_kw=num(gap * 1000 / (steps / 4), 1), low_gap=num(low_a2.nap_mwh - low_b2.nap_mwh, 0),
        cable_loss_a=num(a2.cable_loss_mwh, 0), cable_loss_b=num(b2.cable_loss_mwh, 0),
        cycles=num(a2.full_cycles, 0), h4=short(a4.storage_hours),
        a4_vs_b="mehr" if a4.nap_mwh > b2.nap_mwh else "weniger",
        storage_loss=[num(r.storage_loss_mwh, 0) for r in (a0, a2, a4, b2)],
        grid_loss=[num(r.cable_loss_mwh + r.trafo_loss_mwh, 0) for r in (a0, a2, a4, b2)],
        losses_a4=num(a4.curtailed_mwh + a4.storage_loss_mwh + a4.cable_loss_mwh + a4.trafo_loss_mwh, 0),
        losses_b=num(b2.cable_loss_mwh + b2.trafo_loss_mwh, 0),
        p_max_a=num(a2.p_nap_max_mw, 1), p_max_b=num(b2.p_nap_max_mw, 1),
        import_a=small(a2.import_mwh), import_b=small(b2.import_mwh),
        q_min_a=num(-a2.q_nap_min_mvar, 2), u_nap_max_a=up(a2.u_nap_max_pu, 4), du_op_a=up(100 * a2.du_max, 2),
        u_mv_max=num(max(a2.u_mv_max_pu, b2.u_mv_max_pu), 4),
        park_raises_u=round(max(a2.u_mv_max_pu, b2.u_mv_max_pu), 4) > round(t["base_grid"].u_mv_max_pu.iat[0], 4),
        u_base_max=num(base.u_mv_max_pu, 4), u_base_min=num(base.u_mv_min_pu, 4),
        fixed_source=short(base.fixed_source_pu), fixed_share=num(100 * base.fixed_share_outside, 1),
        fixed_u_max=num(base.fixed_u_mv_max_pu, 4),
        # Validation
        solver=sci(hc.solver_difference.abs().max()), n_points=str(len(ac)),
        n_a=str((ac.site == "A").sum()), n_b=str((ac.site == "B").sum()), n_times=str(ac.time_utc.nunique()),
        u_error=sci(ac.grid_u_error_pu.abs().max()), loading_error=sci(ac.grid_loading_error_percent.abs().max()),
        park_error=sci(max(ac.park_p_error_mw.abs().max(), t["park_check"].p_error_mw.abs().max())),
        balance=sci(a.balance_mwh.abs().max()),
    )


def check_statements(c, t):
    """Statements the report words as fixed results; stop if a new run no longer supports them."""
    hosting, a, crit = t["hosting"], t["annual"], c["criteria"]
    problems = []
    if not (hosting[hosting.site == "A"].limit == "du").all():
        problems.append("A is not limited by the voltage change in every case")
    if (hosting[hosting.site == "B"].hosting_mw < hosting.searched_to_mw.max()).any():
        problems.append("B is limited within the search range")
    check = t["hosting_check"]
    if not check.du_existing_max.max() > crit["du_max"] or (check.du_existing_feeder > 1e-6).any():
        problems.append("voltage change of the existing plants")
    if (a[a.site == "B"].curtailed_mwh > 1e-6).any():
        problems.append("curtailment at B")
    if (a.band_violations > 0).any() or (a.overloads > 0).any() or not a.ratings_ok.all():
        problems.append("violations in annual operation")
    if (t["base_grid"].band_violations > 0).any():
        problems.append("base grid outside the band")
    if (t["pq"][["pv_loading", "storage_loading", "cable_loading"]] > 1 + 1e-9).any().any():
        problems.append("rating exceeded in the reactive power check")
    if not (t["base_grid"].fixed_quarter_hours_outside > 0).all():
        problems.append("base grid without control stays inside the band")
    # Direction of the comparisons that the text words as "weniger" / "vor B"
    spec, low, hours = (c["pv"]["specific_yield_kwh_per_kwp"], c["pv"]["yield_sensitivity_kwh_per_kwp"],
                        c["storage"]["hours"])

    def nap(site, h, y):
        return a[(a.site == site) & (a.storage_hours == h) & (a.specific_yield == y)].nap_mwh.iat[0]

    if not nap("B", hours, spec) > nap("A", hours, spec):
        problems.append("A is not below B in the main case")
    if not nap("B", 0, spec) > nap("A", 0, spec):
        problems.append("A is not below B without storage")
    if not nap("A", hours, low) > nap("B", hours, low):
        problems.append("A is not ahead of B at the lower yield")
    if problems:
        raise ValueError("Report text no longer matches the results: " + "; ".join(problems))


def pages(c, t, v):
    hosting = t["hosting"].set_index(["site", "case"])
    curve = t["hosting_curve"].sort_values("p_mw")
    cab = t["cable"].set_index("site")
    f = t["faults"]

    def case_row(case):
        b = curve[(curve.site == "B") & (curve.case == case)]
        return [case, num(hosting.at[("A", case), "hosting_mw"], 2),
                f"ΔU an Bus {hosting.at[('A', case), 'limit_detail'].split()[-1]}",
                "≥ " + num(hosting.at[("B", case), "hosting_mw"], 0), num(b.loading_max.iat[-1], 0) + " %"]

    summary = [
        ["Kennwert", "A: Abzweig", "B: UW-Sammelschiene"],
        ["Anschlusswirkleistung P_AV,E", f"{v['p_av_e_a']} MW", f"{v['p_av_e_b']} MW"],
        ["Höchste Einspeisung im Jahr", f"{v['p_max_a']} MW", f"{v['p_max_b']} MW"],
        ["Begrenzung im Netz", f"Spannungsänderung {v['du_lim']} %", f"keine bis {v['searched']} MW"],
        ["Anschlusskabel", f"{v['cable_a']}, {v['km_a']} km", f"{v['cable_b']}, {v['km_b']} km"],
        ["Abregelung ohne / mit 2-h-Speicher", f"{v['curt0']} / {v['curt2']} MWh/a",
         f"{v['b_curt0']} / {v['b_curt2']} MWh/a"],
        ["Nettoeinspeisung am NAP", f"{v['nap_a']} MWh/a", f"{v['nap_b']} MWh/a"],
    ]
    first = ("Kurzfassung", [
        ("sub", "Fragestellung"),
        ("text", "Ein Projektierer plant in einem ländlichen 20-kV-Netz eine Anlagenkombination für die "
                 f"Innovationsausschreibung. Sie besteht aus {v['mwp']} MWp Photovoltaik mit {v['pv_mw']} MW "
                 f"Wechselrichterleistung und einem Batteriespeicher mit {v['st_mw']} MW und {v['st_mwh']} MWh, der "
                 "nur aus der PV geladen wird. Beantragt wird die Summe der Umrichterleistungen, ΣP_Emax = "
                 f"{v['p_emax']} MW. Für den Netzanschlusspunkt (NAP) gibt es zwei Möglichkeiten: den Abzweig A, "
                 f"{v['km_a']} km vom Park entfernt, und die Sammelschiene B des Umspannwerks in {v['km_b']} km "
                 "Entfernung."),
        ("sub", "Ergebnis"),
        ("text", f"An A sind {v['p_av_e_a']} MW möglich, also {v['share_a']} % der beantragten Leistung. Bei "
                 f"höherer Einspeisung würde sich die Spannung um mehr als {v['du_lim']} % gegenüber dem Netz ohne "
                 "Park ändern. An B lässt sich die volle beantragte Leistung anschließen. Im Jahresbetrieb "
                 f"erreicht der Park dort höchstens {v['p_max_b']} MW, weil der Speicher nur PV-Energie zeitlich "
                 f"verschiebt. Mit dem 2-h-Speicher speist der Park an A {v['gap']} MWh/a ({v['gap_share']} %) "
                 f"weniger ein als an B, ohne Speicher sind es {v['gap0']} MWh/a. Bei einem Ertrag von "
                 f"{v['low_yield']} kWh/kWp liegt A mit Speicher um {v['low_gap']} MWh/a vor B. In den untersuchten "
                 "Fällen sind beide Standorte mit 2-h-Speicher energetisch also etwa gleichwertig."),
        ("table", summary, [0.38, 0.31, 0.31], 8.6, None),
        ("image", "speicher", 150, "Abregelung an A und Nettoeinspeisung am NAP je Speicherdauer"),
        ("text", "Gerechnet wird im SimBench-Netz mit idealer Spannungsregelung im Umspannwerk und einem "
                 "vorbemessenen Kabel. Schutz, Ausfall eines Transformators, Kosten und Erlöse wurden nicht "
                 "untersucht."),
    ])
    scenario = ("Szenario und Annahmen", [
        ("text", "Das Netz stammt aus SimBench, der Park ist frei gewählt. Werte ohne Quelle sind in der Tabelle "
                 "als Annahme gekennzeichnet."),
        ("table", [
            ["Größe", "Wert", "Grundlage"],
            ["Netz", f"SimBench {c['grid']['network']}, 20 kV, {v['trafos']} × {v['trafo_mva']} MVA",
             "offenes Referenznetz, Lastjahr 2016"],
            ["Spannung UW-Sammelschiene", f"geregelt; im Jahresbetrieb {v['setpoint']} pu",
             "Annahme: Stufenschalter als ideale Regelung"],
            ["Spannungsband", f"{v['u_min']} bis {v['u_max']} pu", "Planungsband der Studie, angelehnt an SimBench"],
            ["Spannungsänderung", f"≤ {v['du_lim']} % der Spannung ohne Park, alle 20-kV-Knoten",
             "TAB SWK Konstanz zu 5.3.2 (am NAP); Prüfung aller Knoten: Annahme"],
            ["Planungsfälle", "SimBench hW, hPV, lW, lPV; Park mit cos φ = 1", "Annahme; Q(U) bleibt als Reserve"],
            ["Auslastung", f"≤ {v['load_lim']} %, Normalbetrieb (n-0)", "Planungsgrenze der Studie"],
            ["Photovoltaik", f"{v['mwp']} MWp, AC/DC {v['ac_dc']}, {v['yield_']} kWh/kWp",
             "Fraunhofer ISE: Beispiel neue Südanlage"],
            ["Speicher", f"{v['st_mw']} MW, {v['st_mwh']} MWh, {v['eff']} % je Richtung",
             f"InnAusV § 13 Abs. 2: ≥ {v['share_req']} % der Gesamtleistung, {v['req_h']} h Einspeicherung "
             f"mit Nennleistung; Wirkungsgrad Annahme"],
            ["Blindleistung", f"Q(U), ±{v['q_max']} Mvar bei {v['u_low']} / {v['u_full']} pu",
             "TAB Netze BW, Bild 4; P_b inst = ΣP_Emax"],
            ["Stationen", v["stations"], "Annahme"],
            ["Kurzschluss", f"IEC 60909 max., 110 kV {v['sc_ref']} MVA, Umrichter {v['i_fault']} · I_r", "Annahme"],
            ["Anschlussregel", f"VDE-AR-N 4110:{v['rule_now']}; ab {v['rule_from']} Ausgabe {v['rule_next']}",
             "nicht im Einzelnen ausgewertet"],
        ], [0.23, 0.39, 0.38], 8.2, "Szenario und Grundlagen"),
        ("sub", "Einordnung"),
        ("text", f"In der Innovationsausschreibung zum {v['bid_date']} erhielten {v['awards']} Gebote mit zusammen "
                 f"{v['awarded_mw']} MW einen Zuschlag. Laut Zuschlagsliste verbinden {v['all_combined']} Solar und "
                 f"Speicher. Im Mittel sind es {v['mean_mw']} MW je Zuschlag, die Spanne reicht von "
                 f"{v['award_min']} bis {v['award_max']} MW. Mit {v['installed']} MW installierter Leistung liegt "
                 f"der Park knapp über diesem Mittelwert. Der Speicher kommt mit {v['st_mw']} von {v['installed']} "
                 f"MW genau auf den vorgeschriebenen Mindestanteil von {v['share_req']} %. Seine "
                 f"{v['st_mwh']} MWh reichen aus, um {v['req_h']} Stunden lang mit Nennleistung zu laden. Beim Entladen liefert der "
                 f"volle Speicher {v['usable_mwh']} MWh."),
        ("text", f"Als PV-Zeitreihe dient das SimBench-Profil PV3, skaliert auf {v['yield_']} kWh/kWp. Diesen Wert "
                 f"nennt das Fraunhofer ISE für eine neue Südanlage mit {v['irr']} kWh/m² Einstrahlung in "
                 f"Modulebene und {v['pr']} % Performance Ratio. Das skalierte Profil erreicht {v['peak']} kW/kWp. "
                 f"Durch die Begrenzung im Wechselrichter gehen {v['clipping']} MWh/a verloren, übrig bleiben "
                 f"{v['after_inv']} kWh/kWp. Die Zeitachse ist dieselbe wie bei Last und Wind."),
    ])
    fixed = (f"Reagieren die Stufenschalter nicht auf den Park, beträgt die Spannungsänderung bei P_AV,E in den "
             f"vier Planungsfällen an A höchstens {v['du_fixed_a']} % und an B {v['du_fixed_b']} %. ")
    fixed += ("Die Grenze an A wird also auch dann knapp eingehalten. Der Jahresbetrieb setzt die Regelung der "
              "Sammelschiene dagegen voraus." if v["fixed_ok"] else
              "Das liegt über der Grenze. Das Ergebnis für A setzt deshalb die Spannungsregelung im Umspannwerk "
              "voraus.")
    grid_page = ("Netzverträglichkeit", [
        ("text", "Aus Sicht des Netzbetreibers zählt, wie viel Leistung das Netz auch bei ungünstiger Belastung "
                 "noch aufnimmt. Gerechnet werden deshalb die vier SimBench-Planungsfälle mit hoher Einspeisung, "
                 "je zwei bei Stark- und Schwachlast. Der Park speist mit cos φ = 1 ein, und die Stufenschalter "
                 "halten die Sammelschiene auf dem Wert, den sie ohne Park hätte. Die größte zulässige Leistung "
                 f"wird zuerst in Schritten von {v['scan_step']} MW gesucht und dann durch Intervallhalbierung auf "
                 f"{v['resolution']} MW genau bestimmt."),
        ("table", [["Fall", "A: Grenze [MW]", "A: begrenzt durch", "B: Grenze [MW]",
                    f"B: Auslastung bei {v['searched']} MW"]]
                  + [case_row(k) for k in c["grid"]["stress_cases"]], [0.12, 0.2, 0.24, 0.2, 0.24], 8.6,
         "Netzgrenzen in den Planungsfällen"),
        ("image", "netzanschluss", 205, "Spannungsänderung und Auslastung über der Einspeisung"),
        ("text", "An A steigt die Spannung am Ende des Abzweigs nahezu linear mit der Einspeisung. P_AV,E wird auf "
                 f"{v['p_av_e_a']} MW abgerundet. Bei {v['overload_a']} MW wäre zusätzlich eine Leitung über "
                 f"{v['load_lim']} % ausgelastet. An B hält die Regelung die Spannung der Sammelschiene konstant. "
                 f"{fixed}"),
        ("text", f"Die {v['du_lim']} % gelten hier für den Park allein, wie in der TAB der SWK Konstanz. Die "
                 "D-A-CH-CZ-Regeln begrenzen dagegen die Wirkung aller Erzeugungs- und Speicheranlagen im Netz "
                 "zusammen. Der Netzbetreiber kann auch andere Werte vorgeben. Am Abzweig A ist sonst keine Anlage "
                 "direkt an das 20-kV-Netz angeschlossen, bei geregelter Sammelschiene bliebe die Grenze dort also "
                 "gleich. An einem anderen Abzweig kommen die vorhandenen Anlagen im Modell schon ohne Park auf "
                 f"{v['du_existing']} %."),
    ])
    connection = ("Anschluss und Parknetz", [
        ("text", "Gewählt wird der kleinste Querschnitt aus der pandapower-Bibliothek, der den Strom bei P_AV,E, "
                 f"Q_max = {v['q_max']} Mvar und {v['design_u']} pu trägt und den Kurzschlussstrom {v['clear']} s "
                 f"lang aushält (k = {v['k']} A·s^0,5/mm²). Vereinfachend wird angenommen, dass der gesamte "
                 "Anfangs-Kurzschlusswechselstrom am NAP durch ein Kabelsystem fließt. B braucht wegen der vollen "
                 "Leistung zwei parallele Systeme."),
        ("table", [
            ["Standort", "Kabel", "Bedarf", "Bemessung", "Mindestquerschnitt Kurzschluss"],
            *[[s, cable_name(cab.at[s, "systems"], cab.at[s, "std_type"]),
               f"{num(cab.at[s, 'required_a'], 0)} A", f"{num(cab.at[s, 'rated_a'], 0)} A",
               f"{num(cab.at[s, 'required_mm2'], 0)} mm²"] for s in ("A", "B")],
        ], [0.12, 0.3, 0.16, 0.16, 0.26], 8.6, "Vorbemessung des Anschlusskabels"),
        ("text", f"An B liegt der Mindestquerschnitt für den Kurzschluss mit {v['sc_mm2_b']} mm² nur knapp unter "
                 f"den gewählten {v['mm2_b']} mm². Hier kommt es auf die angenommene Abschaltzeit an: Bei "
                 f"{v['slow']} s wären {v['slow_mm2_b']} mm² je System nötig, also {v['slow_cable_b']}."),
        ("table", [
            ["Kurzschlussleistung 110 kV", "A: Netz", "A: mit Park", "B: Netz", "B: mit Park"],
            *[[f"{num(s, 0)} MVA",
               *[num(f[(f.site == site) & (f.hv_sk_mva == s)][col].iat[0], 2) + " kA"
                 for site in ("A", "B") for col in ("ikss_grid_ka", "ikss_total_ka")]]
              for s in c["short_circuit"]["hv_levels_mva"]],
        ], [0.28, 0.18, 0.18, 0.18, 0.18], 8.6, "Anfangs-Kurzschlusswechselstrom am NAP"),
        ("text", f"Die Umrichter des Parks speisen {v['ik_park']} kA ein. Bei {v['sc_ref']} MVA steigt der "
                 f"Anfangs-Kurzschlusswechselstrom am NAP dadurch um {v['ik_rise_a']} kA (A) bzw. {v['ik_rise_b']} "
                 "kA (B). Der Anstieg ist etwas kleiner als der Umrichterstrom, weil Netz- und Umrichterstrom "
                 f"nicht phasengleich sind. Bestehende Erzeugungsanlagen sind als Stromquellen mit {v['i_fault']} · "
                 "I_r enthalten."),
        ("sub", "Blindleistungsbereich"),
        ("text", f"Für Spannungen von {v['pq_umin']} bis {v['pq_umax']} pu und Einspeisungen bis P_AV,E wird "
                 "berechnet, was die Umrichter liefern müssen, damit am NAP die Q(U)-Vorgabe eingehalten wird. Die "
                 f"Wirkleistung kommt dabei nur aus der PV. An A lässt sich so P_AV,E = {v['p_av_e_a']} MW "
                 f"erreichen. An B begrenzt die PV-Leistung die Einspeisung auf {v['top_b']} MW. Mehr wäre nur "
                 "möglich, wenn der Speicher gleichzeitig entlädt, was in der untersuchten Betriebsweise nicht "
                 "vorkommt. Auch dann bliebe die Einspeisung wegen der Verluste im Parknetz unter der Summe der "
                 f"Umrichterleistungen von {v['p_emax']} MW. Der genaue Höchstwert wurde nicht berechnet. Die "
                 f"PV-Umrichter sind höchstens zu {v['pv_load_a']} % (A) bzw. {v['pv_load_b']} % (B) ausgelastet, "
                 f"die Speicherumrichter zu {v['st_load_a']} % bzw. {v['st_load_b']} %, das Kabel zu "
                 f"{v['cab_load_a']} % bzw. {v['cab_load_b']} %. An den Umrichterklemmen treten bis zu "
                 f"{v['u_conv_a']} pu (A) bzw. {v['u_conv_b']} pu (B) auf. Ob die Hersteller das zulassen, wurde "
                 "nicht geprüft."),
    ])
    year = ("Jahresbetrieb", [
        ("text", f"Der Jahresbetrieb umfasst {v['steps']} Viertelstunden, für die jeweils der "
                 "Wechselstrom-Lastfluss im ganzen Netz berechnet wird. Die Wirkleistung am NAP ist auf P_AV,E "
                 "begrenzt, die Verluste im Parknetz sind dabei berücksichtigt. Der Speicher lädt nur PV-Energie, "
                 "die sonst abgeregelt würde, und entlädt, sobald die Einspeisung unter P_AV,E fällt. Prognosen "
                 "und Marktpreise spielen keine Rolle. Die Speichervarianten eines Standorts rechnen mit demselben "
                 f"Kabel, demselben P_AV,E und derselben Q(U)-Bezugsgröße von {v['p_emax']} MW."),
        ("table", [
            ["Kennwert [MWh/a]", "A ohne Speicher", f"A mit {v['st_h']} h", f"A mit {v['h4']} h",
             f"B mit {v['st_h']} h"],
            ["PV verfügbar", *[v["available"]] * 4],
            ["Abgeregelt", v["curt0"], v["curt2"], v["curt4"], v["b_curt2"]],
            ["Speicherverluste", *v["storage_loss"]],
            ["Kabel- und Trafoverluste", *v["grid_loss"]],
            ["Nettoeinspeisung am NAP", v["nap_a0"], v["nap_a"], v["nap_a4"], v["nap_b"]],
        ], [0.28, 0.18, 0.18, 0.18, 0.18], 8.6, "Jahresenergie"),
        ("image", "tagesverlauf", 190, "Tagesverlauf an A an einem sonnigen Sommertag"),
        ("text", f"Der 2-h-Speicher vermeidet an A {v['avoided']} % der Abregelung und kommt dabei auf "
                 f"{v['cycles']} Vollzyklen im Jahr. Mit {v['h4']} h speist A {v['a4_vs_b']} ein als B. "
                 "Restabregelung, Speicher-, Kabel- und Trafoverluste summieren sich an A dann auf "
                 f"{v['losses_a4']} MWh/a, während an B allein in Kabel und Stationen {v['losses_b']} MWh/a "
                 "verloren gehen. An B wird auch ohne Speicher nicht abgeregelt. Für den Netzanschluss wäre er "
                 "dort also nicht nötig."),
        ("text", f"Bei {v['low_yield']} kWh/kWp sinkt die Abregelung an A auf {v['low0']} MWh/a ohne und "
                 f"{v['low2']} MWh/a mit Speicher. A speist dann mit Speicher {v['low_gap']} MWh/a mehr ein als B. "
                 f"Im Hauptfall entspricht der Abstand von {v['gap']} MWh/a im Jahresmittel nur {v['gap_kw']} kW. "
                 "Leerlaufverluste und Eigenbedarf sind im Modell nicht enthalten und können ihn verschieben. In "
                 f"beiden Ertragsfällen sind A und B mit {v['st_h']}-h-Speicher nach der Nettoeinspeisung deshalb "
                 "etwa gleichwertig."),
    ])
    peak = (f"Die höchste Spannung im 20-kV-Netz steigt von {v['u_base_max']} auf {v['u_mv_max']} pu."
            if v["park_raises_u"] else
            f"Die höchste Spannung im 20-kV-Netz ist mit {v['u_mv_max']} pu dieselbe wie ohne Park.")
    voltage = ("Blindleistung und Spannung im Betrieb", [
        ("image", "blindleistung", 180, "Blindleistung nach Q(U) am Standort A"),
        ("text", f"An A beträgt die Spannung am NAP im Betrieb höchstens {v['u_nap_max_a']} pu. Der Park bezieht "
                 f"dann nach Q(U) {v['q_min_a']} Mvar induktive Blindleistung und wirkt so der Spannungsanhebung "
                 f"entgegen. Gegenüber dem Jahr ohne Park ändert sich die Spannung um höchstens {v['du_op_a']} %, "
                 "also weniger als in den Planungsfällen mit cos φ = 1. An B hält die Regelung des Umspannwerks "
                 f"{v['setpoint']} pu. Bei dieser Spannung verlangt die Q(U)-Kennlinie keine Blindleistung. Es wird "
                 "angenommen, dass die Umrichter auch nachts Blindleistung bereitstellen. Der Park bezieht dafür "
                 f"{v['import_a']} MWh/a (A) bzw. {v['import_b']} MWh/a (B) Wirkenergie."),
        ("text", f"Ohne die Spannungsregelung im Umspannwerk ließe sich das Band nicht einhalten. Mit der festen "
                 f"Quellspannung von {v['fixed_source']} pu läge die Spannung schon ohne Park in {v['fixed_share']} % "
                 f"der Viertelstunden außerhalb. Mit geregelter Sammelschiene bleibt sie ohne Park zwischen "
                 f"{v['u_base_min']} und {v['u_base_max']} pu."),
        ("text", "Mit dem Park bleibt die Spannung an beiden Standorten in jeder Viertelstunde zwischen "
                 f"{v['u_min']} und {v['u_max']} pu. {peak} Im SimBench-Netz wird weder eine Leitung noch ein "
                 "Transformator überlastet. Die Stationstransformatoren im Park wurden nicht einzeln geprüft. Ihre "
                 "Bemessungsleistung liegt über der Umrichterleistung der jeweiligen Gruppe."),
    ])
    checks = ("Validierung und Grenzen", [
        ("sub", "Validierung"),
        ("text", "Die Netzgrenzen wurden mit pandapower (Newton-Raphson) gesucht. Das Fixpunktverfahren des "
                 "Jahresbetriebs ergibt am Grenzwert denselben Zustand, die relative Spannungsänderung "
                 f"unterscheidet sich um weniger als {v['solver']}. Weil beide Verfahren dasselbe Netzmodell "
                 "nutzen, bestätigt der Vergleich nur die Rechnung und nicht die Netzdaten. Aus der Zeitreihe "
                 f"wurden {v['n_points']} Betriebspunkte ({v['n_a']} an A, {v['n_b']} an B, {v['n_times']} "
                 f"Zeitpunkte) mit pandapower nachgerechnet. Die Abweichungen liegen unter {v['u_error']} pu bei "
                 f"der Spannung und unter {v['loading_error']} % bei der Auslastung. Für das Parknetz weicht die "
                 f"Kontrollrechnung in pandapower am NAP um weniger als {v['park_error']} MW ab. Die Energiebilanz "
                 f"geht in jedem Jahreslauf bis auf {v['balance']} MWh auf. Eine lineare Abschätzung mit ΔU/U ≈ "
                 f"R·P/U² über den Pfad zum NAP ergibt an der Grenze von A {v['du_linear']} %, der Lastfluss "
                 f"{v['du_flow']} %."),
        ("sub", "Grenzen"),
        ("text", "Die Modellstudie ersetzt keine Netzverträglichkeitsprüfung. SimBench bildet kein reales Netz ab. "
                 "Die Parameter des 110-kV-Netzes, die Stationsdaten und die Wirkungsgrade sind Annahmen, und die "
                 "Stufenschalter regeln ideal und stufenlos. Das Mittelspannungsnetz im Park ist vereinfacht: Die "
                 "Stationen sind je Gruppe zusammengefasst, die Kabel dazwischen fehlen. Die Grenzwerte stammen "
                 "aus den TAB zweier Netzbetreiber und aus eigenen Planungsannahmen. Die VDE-AR-N 4110 wurde nicht "
                 f"im Einzelnen ausgewertet. Ab {v['rule_from']} gilt die Ausgabe {v['rule_next']}, für "
                 f"Übergangsfälle bleibt die Ausgabe {v['rule_now']} anwendbar. Nicht untersucht wurden der Ausfall "
                 "eines Transformators (n-1), Schutz, Dynamik, Oberschwingungen, die Kabelverlegung, Kosten und "
                 "Erlöse. Der Speicher dient hier nur dazu, Abregelung zu vermeiden. Ein Betrieb nach Strompreisen "
                 "würde Ladezeiten, Abregelung und Ausnutzung des Anschlusses an beiden Standorten verändern."),
        ("sub", "Quellen"),
        ("table", [
            ["Quelle", "Verwendung"],
            ["§ 8a EEG; Bundesnetzagentur, FAQ Netzanschluss", "Begrenzte Anschlusswirkleistung P_AV,E"],
            ["InnAusV § 2 Nr. 1 und § 13", "Anlagenkombination, Anforderungen an den Speicher"],
            [f"Bundesnetzagentur, Innovationsausschreibung {v['bid_date']}", "Zuschläge und Größe der Kombinationen"],
            ["Fraunhofer ISE, Aktuelle Fakten zur Photovoltaik, 9. Dezember 2026",
             "Spezifischer Ertrag, AC/DC-Verhältnis"],
            ["TAB Mittelspannung Netze BW, Juli 2026, Bild 4", "Q(U)-Kennlinie"],
            ["TAB Mittelspannung SWK Konstanz, zu 5.3.2", "Spannungsänderung am NAP"],
            ["D-A-CH-CZ-Regeln für Netzrückwirkungen, Teil B, 2022", "Spannungsänderung aller Anlagen zusammen"],
            ["VDE FNN, TAR Mittelspannung VDE-AR-N 4110", "Stand der Anschlussregel"],
            ["SimBench 1.6.3 (Meinecke et al., Energies 13, 3290, 2020)", "Netz, Profile, Planungsfälle"],
        ], [0.58, 0.42], 8.2, None),
        ("text", "Links und Lizenzen stehen in THIRD_PARTY.md im Repository."),
    ])
    return [first, scenario, grid_page, connection, year, voltage, checks]


def write():
    c = study.load()
    t = tables()
    v = values()
    folder = study.ROOT / "results" / "reports"
    folder.mkdir(parents=True, exist_ok=True)
    check_statements(c, t)
    content = pages(c, t, v)

    for kind, selected in (("Kurzfassung", content[:1]), ("Bericht", content)):
        report = Report(folder / f"{STEM}_{kind}_DE.pdf", SUBJECT, kind, len(selected))
        figure_no = table_no = 0
        for title, items in selected:
            report.page(title)
            for code, *args in items:
                if code == "table":
                    rows, widths, size, caption = args
                    if caption:
                        table_no += 1
                        report.caption(f"Tabelle {table_no}: {caption}")
                    report.table(rows, widths, size)
                elif code == "image":
                    figure, height, caption = args
                    figure_no += 1
                    report.image(study.ROOT / "results" / "figures" / f"{figure}.png", height)
                    report.caption(f"Abbildung {figure_no}: {caption}", after=True)
                elif code == "text":
                    report.text(args[0])
                else:
                    report.sub(args[0])
        report.save()


if __name__ == "__main__":
    write()
