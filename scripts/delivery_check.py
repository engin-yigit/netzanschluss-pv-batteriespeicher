"""Static checks of the delivery: required files, local information, README values and checksums."""

import hashlib
import json
from pathlib import Path
import re
import sys

from pypdf import PdfReader
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "results" / "delivery.json"
PRIVATE = re.compile(r"/home/|/Users/|[A-Z]:\\Users\\|@users\.noreply|github_pat_|ghp_", re.I)


# README statements with their numbers. Each phrase is filled with values recomputed from the
# configuration, the reference values and the tables and must appear verbatim. A number that is
# changed inside one of these phrases is detected; text outside them is not checked.
README_PHRASES = [
    "an ein ländliches 20-kV-Netz an: nah am Park mit begrenzter Einspeiseleistung oder am Umspannwerk mit "
    "{km_diff} km mehr Kabel",
    "Am nahen Abzweig A lässt das Netz **{p_av_e_a} MW** zu, also {share_a} % der beantragten Leistung",
    "der Park erreicht dort im Jahr {p_max_b} MW",
    "regelt der Park an A nur **{curt2} MWh/a** ab ({curt2_share} % der PV-Energie), ohne Speicher {curt0} MWh/a",
    "Netto kommen am NAP A **{nap_a} MWh/a** an, an B {nap_b} MWh/a",
    "Der Abstand von **{gap} MWh/a** ({gap_share} %)",
    "Mit {low_yield} kWh/kWp liegt A um {low_gap} MWh/a vor B",
    "ohne Speicher verliert A {gap0} MWh/a",
    "| Kennwert | A: Abzweig, {km_a} km | B: Sammelschiene, {km_b} km |",
    "| Anschlusswirkleistung P_AV,E | {p_av_e_a} MW | {p_av_e_b} MW |",
    "| Höchste Einspeisung im Jahr | {p_max_a} MW | {p_max_b} MW |",
    "| Begrenzung im Netz | Spannungsänderung {du_lim} % | keine bis {searched} MW |",
    "| Anschlusskabel | {cable_a} | {cable_b} |",
    "| Abregelung ohne / mit 2-h-Speicher | {curt0} / {curt2} MWh/a | {b_curt0} / {b_curt2} MWh/a |",
    "| Kabelverluste | {cable_loss_a} MWh/a | {cable_loss_b} MWh/a |",
    "| Nettoeinspeisung am NAP | {nap_a} MWh/a | {nap_b} MWh/a |",
    "| Anfangs-Kurzschlussstrom am NAP (110 kV mit {sc_ref} MVA) | {ik_a} kA | {ik_b} kA |",
    "Mit {st_mw} MW von {installed} MW und {st_mwh} MWh erfüllt der Park beide Anforderungen",
    "Mittelwert der {awards} Zuschläge zum {bid_date} ({mean_mw} MW)",
    "skaliert auf {yield_} kWh/kWp",
    "zwischen {host_a_min} und {host_a_max} MW und wird auf {p_av_e_a} MW abgerundet",
    "Bei {overload_a} MW wäre zusätzlich eine Leitung über {load_lim} % ausgelastet",
    "bis {searched} MW bleibt die Auslastung unter {b_loading_max} %",
    "an keinem 20-kV-Knoten um mehr als {du_lim} % der Spannung ohne Park, alle Knoten bleiben zwischen {u_min} "
    "und {u_max} pu, und kein Betriebsmittel ist über {load_lim} % ausgelastet",
    "läge das Netz schon ohne Park in {fixed_share} % der Viertelstunden außerhalb des Bandes",
    "Quellspannung des Datensatzes von {fixed_source} pu",
    "an A höchstens {du_fixed_a} % und an B {du_fixed_b} %",
    "mit Regelung erreicht es {u_base_max} pu",
    "nach Q(U) von {q_max} Mvar bei {design_u} pu",
    "An A reicht {cable_a} (Bedarf {need_a} A), an B sind {cable_b} nötig ({need_b} A)",
    "Abschaltzeit braucht B {sc_mm2_b} mm² je System",
    "bei {slow} s wären es {slow_mm2_b} mm² und damit {slow_cable_b}",
    "speisen im Fehlerfall {ik_park} kA ein",
    "um {ik_rise_a} kA (A) bzw. {ik_rise_b} kA (B)",
    "an den Klemmen steigt die Spannung bis {u_conv_b} pu (B)",
    "an B bis zur Einspeisung, die die PV dort liefert ({top_b} MW)",
    "bliebe die Einspeisung an B wegen der Verluste im Parknetz unter {p_emax} MW",
    "Überschuss über {p_av_e_a} MW",
    "vermeidet {avoided} % der Abregelung; die entladene Energie entspricht {cycles} Vollzyklen",
    "A speist mit {nap_a4} MWh/a mehr ein als B",
    "Bei {low_yield} kWh/kWp sinkt die Abregelung auf {low0} MWh/a ohne und {low2} MWh/a mit Speicher",
    "Der Abstand von {gap} MWh/a im Hauptfall entspricht im Jahresmittel {gap_kw} kW",
    "am NAP A auf höchstens {u_nap_max_a} pu",
    "nach Q(U) {q_min_a} Mvar induktive Blindleistung",
    "bleibt bei höchstens {du_op_a} %",
    "weicht um weniger als {solver} ab",
    "{n_points} Betriebspunkte des Jahresbetriebs ({n_a} an A, {n_b} an B)",
    "schließt auf {balance} MWh",
    "an der Grenze von A {du_linear} % statt {du_flow} %",
    "erreichen die vorhandenen Anlagen im Modell schon ohne Park {du_existing} %",
    "Ab dem {rule_from} gilt ihre Ausgabe {rule_next}; für Übergangsfälle bleibt die Ausgabe {rule_now} anwendbar",
]
README_PHRASES_EN = [
    "accepts {p_av_e_a} MW before the {du_lim} % voltage change limit",
    "accepts the requested {p_emax} MW, of which the plant reaches {p_max_b} MW",
    "nearby feeder bus ({km_a} km cable)",
    "the substation busbar ({km_b} km cable)",
    "over {steps} quarter-hours",
    "shows {curt0} MWh/a of curtailment at the feeder without storage and {curt2} MWh/a",
    "then {gap} MWh/a ({gap_share} %) below",
    "of {low_yield} kWh/kWp the feeder is {low_gap} MWh/a ahead",
]


def readme_values():
    """The README statements are recomputed from the tables and must match word for word.

    The statements that the reports word as fixed results are checked against the tables as well.
    """
    sys.path.insert(0, str(ROOT / "src"))
    from figures import DAY
    from netzanschluss import study
    from report import check_statements, date_de, tables, values

    check_statements(study.load(), tables())

    text = (ROOT / "README.md").read_text(encoding="utf-8")
    v = {k: x for k, x in values().items() if isinstance(x, str)}
    en = {k: x.translate(str.maketrans(".,", ",.")).replace("−", "-") for k, x in v.items()}
    phrases = [p.format(**v) for p in README_PHRASES] + [p.format(**en) for p in README_PHRASES_EN]
    phrases.append(f"Tagesverlauf an A am {date_de(DAY)}")
    missing = [p for p in phrases if p not in text]
    if missing:
        raise ValueError("README differs from the tables:\n" + "\n".join(missing))


def check():
    files = [
        p
        for p in ROOT.rglob("*")
        if p.is_file()
        and p != INDEX
        and not any(
            (s.startswith(".") and s != ".gitignore") or s in ("__pycache__", "raw")
            for s in p.relative_to(ROOT).parts
        )
    ]
    docs = list((ROOT / "results/reports").glob("*.pdf"))
    if len(docs) != 2 or not all(
        any(p.name.endswith(tag + "_DE.pdf") for p in docs) for tag in ("Kurzfassung", "Bericht")
    ):
        raise ValueError("Two German reports required")
    for item in [
        "README.md",
        "METHODIK.md",
        "THIRD_PARTY.md",
        "LICENSE",
        ".gitignore",
        "requirements.txt",
        "scripts/reproduce.py",
        "scripts/verify_delivery.py",
    ]:
        if not (ROOT / item).is_file():
            raise FileNotFoundError(item)
    for p in files:
        if p.suffix == ".pdf":
            doc = PdfReader(p)
            body = str(doc.metadata) + " ".join(page.extract_text() for page in doc.pages)
            if doc.metadata.author != "Engin Yiğit" or any(
                len(page.extract_text()) < 80 for page in doc.pages
            ):
                raise ValueError(p)
        elif p.suffix == ".png":
            with Image.open(p) as fig:
                body = str(fig.info)
                fig.verify()
        elif p.name in {"LICENSE", ".gitignore"}:
            body = p.read_text(encoding="utf-8")
        elif (
            p.suffix in (".md", ".csv", ".json", ".txt", ".py", ".toml", ".yaml")
            and p.name != "delivery_check.py"
        ):
            body = p.read_text(encoding="utf-8")
        else:
            continue
        if PRIVATE.search(body):
            raise ValueError(f"Local information: {p.name}")
    return {
        p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(files)
    }


if __name__ == "__main__":
    readme_values()
    current = check()
    if sys.argv[1:] == ["--record"]:
        INDEX.write_text(json.dumps(current, indent=2) + "\n", encoding="utf8")
    elif json.loads(INDEX.read_text()) != current:
        raise ValueError("Delivery differs from the checked outputs")
    print(f"{len(current)} checked files")
