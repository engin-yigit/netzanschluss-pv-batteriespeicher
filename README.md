# Netzanschluss eines PV-Batteriespeicherparks

*Modellstudie mit Python und pandapower | Ländliches SimBench-Mittelspannungsnetz | Stand 23. Dezember 2026*

![Python 3.11](https://img.shields.io/badge/Python-3.11-blue) ![pandapower 3.4.0](https://img.shields.io/badge/pandapower-3.4.0-orange) ![Code unter MIT](https://img.shields.io/badge/Code-MIT-green)

## Auf einen Blick

**Wo schließt man eine PV-Speicher-Kombination mit 14,2 MW Umrichterleistung an ein ländliches 20-kV-Netz an: nah am Park mit begrenzter Einspeiseleistung oder am Umspannwerk mit 4,5 km mehr Kabel?**

Am nahen Abzweig A lässt das Netz **7,4 MW** zu, also 52 % der beantragten Leistung. Begrenzend ist die Spannungsänderung von 2 % gegenüber der Spannung ohne Park. Die Sammelschiene B des Umspannwerks nimmt die beantragte Leistung auf; der Park erreicht dort im Jahr 9,9 MW, weil der Speicher nur PV-Energie verschiebt.

Mit dem 2-h-Speicher, den die Innovationsausschreibung für solche Kombinationen vorschreibt, regelt der Park an A nur **64 MWh/a** ab (0,5 % der PV-Energie), ohne Speicher 683 MWh/a. Netto kommen am NAP A **12.684 MWh/a** an, an B 12.708 MWh/a. Der Abstand von **24 MWh/a** (0,2 %) kehrt sich bei geringerem Ertrag um: Mit 950 kWh/kWp liegt A um 48 MWh/a vor B. Mit 2-h-Speicher sind beide Standorte in den untersuchten Fällen energetisch also etwa gleichwertig; ohne Speicher verliert A 567 MWh/a.

| Kennwert | A: Abzweig, 1,0 km | B: Sammelschiene, 5,5 km |
| --- | ---: | ---: |
| Anschlusswirkleistung P_AV,E | 7,4 MW | 14,2 MW |
| Höchste Einspeisung im Jahr | 7,4 MW | 9,9 MW |
| Begrenzung im Netz | Spannungsänderung 2 % | keine bis 16 MW |
| Anschlusskabel | 1 × NA2XS2Y 120 mm² | 2 × NA2XS2Y 95 mm² |
| Abregelung ohne / mit 2-h-Speicher | 683 / 64 MWh/a | 0 / 0 MWh/a |
| Kabelverluste | 44 MWh/a | 150 MWh/a |
| Nettoeinspeisung am NAP | 12.684 MWh/a | 12.708 MWh/a |
| Anfangs-Kurzschlussstrom am NAP (110 kV mit 1.000 MVA) | 6,6 kA | 10,5 kA |

![Abregelung an A und Nettoeinspeisung am NAP je Speicherdauer](results/figures/speicher.png)

*Links die abgeregelte PV-Energie an A, rechts die Nettoeinspeisung an A und B (gestrichelt) für zwei spezifische Erträge.*

Die Ergebnisse gelten für das SimBench-Netz mit idealer Spannungsregelung im Umspannwerk. Das Kabel ist vorbemessen; Schutz, Ausfall eines Transformators, Kosten und Erlöse sind nicht untersucht.

[Kurzfassung (PDF)](results/reports/Netzanschluss_PV_Batteriespeicher_Kurzfassung_DE.pdf) | [Bericht (PDF)](results/reports/Netzanschluss_PV_Batteriespeicher_Bericht_DE.pdf) | [Methodik](METHODIK.md) | [Quellen](THIRD_PARTY.md)

<details>
<summary>English summary</summary>

A developer plans a PV-plus-storage combination of the type awarded in the German innovation tenders: 12 MWp PV with 10.2 MW inverters and a 4 MW / 8 MWh battery charged only from PV. Two connection points in the SimBench rural 20 kV grid are compared. A nearby feeder bus (1.0 km cable) accepts 7.4 MW before the 2 % voltage change limit is reached; the substation busbar (5.5 km cable) accepts the requested 14.2 MW, of which the plant reaches 9.9 MW.

An annual AC power flow over 35,136 quarter-hours with Q(U) control and the export limit at the connection point shows 683 MWh/a of curtailment at the feeder without storage and 64 MWh/a with the 2-hour battery. The net energy at the feeder is then 24 MWh/a (0.2 %) below the substation option; at a lower specific yield of 950 kWh/kWp the feeder is 48 MWh/a ahead. With the 2-hour battery, both options are about equal in annual net energy for the two yields studied. The study is a model study; costs, protection and n-1 operation are not covered.

</details>

## Fragestellung und Vorgehen

Netzbetreiber dürfen nach [§ 8a EEG](https://www.gesetze-im-internet.de/eeg_2014/__8a.html) einen Anschluss mit begrenzter Wirkleistung anbieten, wenn das Netz die volle Leistung nicht aufnimmt. In Anlagenkombinationen nach § 13 der [Innovationsausschreibungsverordnung](https://www.gesetze-im-internet.de/innausv/__13.html) muss der Speicher mindestens 25 % der installierten Gesamtleistung haben und zwei Stunden mit Nennleistung einspeichern können; er darf nur Strom aus der Kombination speichern. Mit 4 MW von 16 MW und 8 MWh erfüllt der Park beide Anforderungen. Mit 16 MW liegt er knapp über dem Mittelwert der 32 Zuschläge zum 1. September 2026 (15,0 MW).

Die Studie prüft in zwei Schritten:

1. **Netzverträglichkeit aus Sicht des Netzbetreibers.** Grundlage sind die SimBench-Planungsfälle mit hoher Einspeisung bei Stark- und Schwachlast (hW, hPV, lW, lPV). Gesucht wird die größte Einspeisung bei cos φ = 1, die drei Bedingungen erfüllt: Die Spannung ändert sich an keinem 20-kV-Knoten um mehr als 2 % der Spannung ohne Park, alle Knoten bleiben zwischen 0,965 und 1,055 pu, und kein Betriebsmittel ist über 100 % ausgelastet. Die Stufenschalter halten die Sammelschiene.
2. **Jahresbetrieb aus Sicht des Projektierers.** Mit P_AV,E, dem gewählten Kabel, den Stationen und Q(U) nach Netze BW wird jede Viertelstunde des Jahres 2016 im ganzen Netz gerechnet. Der Speicher nimmt die Energie auf, die sonst abgeregelt würde.

Die PV-Zeitreihe ist das SimBench-Profil PV3, skaliert auf 1.080 kWh/kWp. Diesen Wert nennt das [Fraunhofer ISE](https://www.ise.fraunhofer.de/de/veroeffentlichungen/studien/aktuelle-fakten-zur-photovoltaik-in-deutschland.html) als Beispiel für eine neue Südanlage. Das Profil liegt auf derselben Zeitachse wie Last und Wind im Netz. Grenzwerte und Parameter stammen aus Beispiel-TAB zweier Netzbetreiber, veröffentlichten Referenzwerten und eigenen Annahmen. [Annahmen und Grundlagen](METHODIK.md#regelwerke-und-grenzwerte)

## Ergebnisse

### Wie viel Leistung nimmt das Netz auf?

![Spannungsänderung und Auslastung über der Einspeisung an A und B](results/figures/netzanschluss.png)

An A begrenzt die Spannungsanhebung am Ende des Abzweigs die Einspeisung. Die Grenze liegt in allen vier Planungsfällen zwischen 7,48 und 7,50 MW und wird auf 7,4 MW abgerundet. Bei 9,0 MW wäre zusätzlich eine Leitung über 100 % ausgelastet. An B hält die Regelung des Umspannwerks die Spannung; bis 16 MW bleibt die Auslastung unter 78 %. Reagieren die Stufenschalter auf den Park nicht, beträgt die Spannungsänderung bei P_AV,E in den vier Planungsfällen an A höchstens 1,99 % und an B 0,13 %. Für den Jahresbetrieb ist die Regelung dagegen Voraussetzung: Mit der festen Quellspannung des Datensatzes von 1,025 pu läge das Netz schon ohne Park in 7,8 % der Viertelstunden außerhalb des Bandes, mit Regelung erreicht es 1,0544 pu. [Netzgrenzen](results/tables/hosting.csv) | [Netz ohne Park](results/tables/base_grid.csv)

### Wie groß muss der Anschluss sein?

Das Kabel muss den Strom bei P_AV,E und der vollen Blindleistung nach Q(U) von 4,69 Mvar bei 0,965 pu tragen. An A reicht 1 × NA2XS2Y 120 mm² (Bedarf 262 A), an B sind 2 × NA2XS2Y 95 mm² nötig (447 A). Für den Kurzschlussstrom bei 0,5 s Abschaltzeit braucht B 92 mm² je System, also knapp weniger als 95 mm²; bei 1 s wären es 131 mm² und damit 2 × NA2XS2Y 150 mm². Die Umrichter speisen im Fehlerfall 0,52 kA ein; der Anfangs-Kurzschlusswechselstrom am NAP steigt dadurch um 0,47 kA (A) bzw. 0,45 kA (B). [Kabel](results/tables/cable.csv) | [Kurzschluss](results/tables/faults.csv)

Der Blindleistungsbereich ist mit Wirkleistung nur aus der PV geprüft, an A bis P_AV,E und an B bis zur Einspeisung, die die PV dort liefert (9,8 bis 9,9 MW). Mit gleichzeitiger Entladung bliebe die Einspeisung an B wegen der Verluste im Parknetz unter 14,2 MW; der genaue Höchstwert ist nicht berechnet. Die Umrichter halten ihre Bemessungsgrenzen ein; an den Klemmen steigt die Spannung bis 1,079 pu (B). Herstellergrenzen und die Stationstransformatoren im Park sind nicht einzeln geprüft. [Blindleistungsbereich](results/tables/pq.csv)

### Was bringt der Speicher an A?

![Tagesverlauf an A am 24. Juli 2016](results/figures/tagesverlauf.png)

Der Speicher nimmt mittags den Überschuss über 7,4 MW auf und gibt ihn nachmittags ab. Der 2-h-Speicher vermeidet 91 % der Abregelung; die entladene Energie entspricht 69 Vollzyklen im Jahr. Mit 4 h entfällt die Abregelung, und A speist mit 12.740 MWh/a mehr ein als B, weil Speicher- und Parkverluste an A kleiner sind als die Kabel- und Stationsverluste an B. Bei 950 kWh/kWp sinkt die Abregelung auf 308 MWh/a ohne und 0,6 MWh/a mit Speicher. An B wird der Speicher netzseitig nicht gebraucht. [Jahreswerte](results/tables/annual.csv)

Der Abstand von 24 MWh/a im Hauptfall entspricht im Jahresmittel 2,7 kW. Nicht abgebildete Verluste wie Leerlaufverluste und Eigenbedarf können ihn verändern; ihre Größe ist nicht bestimmt. Nach der Jahresnettoeinspeisung lässt sich deshalb keiner der beiden Standorte vorziehen.

### Hält das Netz im Betrieb?

Im Jahresbetrieb steigt die Spannung am NAP A auf höchstens 1,0388 pu. Der Park bezieht dann nach Q(U) 2,20 Mvar induktive Blindleistung; die Spannungsänderung gegenüber dem Jahr ohne Park bleibt bei höchstens 1,73 %. An beiden Standorten bleibt jede Viertelstunde im Band, und keine Leitung und kein Transformator des SimBench-Netzes wird überlastet. [Blindleistung](results/figures/blindleistung.png)

## Validierung

- Die Netzgrenzen werden mit pandapower (Newton-Raphson) gesucht. Am Grenzwert rechnet das Fixpunktverfahren des Jahresbetriebs denselben Zustand nach; die relative Spannungsänderung weicht um weniger als 10⁻¹⁰ ab. Beide Verfahren nutzen dasselbe Netzmodell.
- 12 Betriebspunkte des Jahresbetriebs (7 an A, 5 an B) werden in pandapower nachgerechnet. Das Parknetz wird zusätzlich vorwärts in pandapower gelöst.
- Die Energiebilanz jedes Jahreslaufs schließt auf 10⁻¹⁰ MWh; die Speicherbilanz wird in den Tests getrennt geprüft.
- Eine lineare Abschätzung ΔU/U ≈ R·P/U² ergibt an der Grenze von A 2,05 % statt 2,00 %.

Diese Werte belegen die numerische Lösung, nicht die Genauigkeit des Modells. `scripts/verify_delivery.py` führt die Tests aus und vergleicht alle ausgelieferten Dateien mit ihren Prüfsummen. [Validierung](METHODIK.md#validierung)

## Grenzen und offene Punkte

SimBench bildet kein reales Netz ab. Die 110-kV-Kurzschlussleistung, die Stationen, die Kabellängen und der Speicherwirkungsgrad sind Annahmen. Die Stufenschalter regeln ideal und stufenlos. Das Anschlusskabel ist vorbemessen, nicht ausgelegt. Das Mittelspannungsnetz im Park ist nicht entworfen: Die Stationen sind je Gruppe zusammengefasst, Kabel zwischen ihnen fehlen im Modell. Nicht untersucht sind der Ausfall eines Transformators (n-1), Schutz, dynamisches Verhalten, Oberschwingungen, Verlegebedingungen, Kosten und Erlöse. Die Studie ist keine Netzverträglichkeitsprüfung und kein Konformitätsnachweis.

Offen bleiben:

- Die Grenzwerte stammen aus TAB von zwei Netzbetreibern (SWK Konstanz für die Spannungsänderung, Netze BW für Q(U)). Die VDE-AR-N 4110 ist nicht im Einzelnen ausgewertet. Ab dem 1. Januar 2027 gilt ihre Ausgabe 2027-01; für Übergangsfälle bleibt die Ausgabe 2023-09 anwendbar. Die Übergangsregelung steht in der Norm selbst und ist nicht ausgewertet.
- Die 2 % gelten hier für den Park allein, wie in der TAB der SWK Konstanz. Die [D-A-CH-CZ-Regeln](https://strom.ch/de/media/13851/download) begrenzen dagegen die Wirkung aller Erzeugungs- und Speicheranlagen im Netz zusammen; der Netzbetreiber kann andere Werte vorgeben. Am Abzweig A ist sonst keine Anlage direkt an das 20-kV-Netz angeschlossen; die Grenze bliebe dort bei geregelter Sammelschiene gleich. An einem anderen Abzweig erreichen die vorhandenen Anlagen im Modell schon ohne Park 3,4 %. [Spalten `du_existing_*`](results/tables/hosting_check.csv)
- Dass die Planungsfälle mit cos φ = 1 gerechnet werden, ist eine Annahme der Studie.
- Die Spannung an den Umrichterklemmen und die Stationstransformatoren wären mit Herstellerdaten zu prüfen.
- Der Speicher arbeitet nur gegen die Abregelung. Ein Einsatz nach Strompreisen kann Ladezeiten, Abregelung und die Ausnutzung des Anschlusses an beiden Standorten verändern; die Richtung ist nicht untersucht.

## Reproduktion

Unter Linux mit Python 3.11 im Projektverzeichnis:

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/verify_delivery.py
```

`.venv/bin/python scripts/reproduce.py` berechnet alle Tabellen, Grafiken und Berichte neu (etwa 10 Minuten). [Ablauf](METHODIK.md#ablauf)

## Projektstruktur

```text
config/              Parameter der Studie
data/                Veröffentlichte Referenzwerte mit Quelle und Abrufdatum
src/netzanschluss/   Netz, Parknetz, Speicher, PV-Profil, Jahresbetrieb
scripts/             Berechnung, Grafiken, Berichte, Prüfung
tests/               Automatisierte Tests
results/
  tables/            Ergebnistabellen und Szenariokennwerte
  data/              Viertelstundenwerte des Hauptfalls
  figures/           Grafiken
  reports/           Kurzfassung und Bericht
```

## Quellen und Lizenz

Der projekteigene Code steht unter der [MIT-Lizenz](LICENSE). Netzmodell, Planungsfälle und Kontrollrechnungen nutzen [pandapower](https://www.pandapower.org/references/); den Jahresbetrieb löst ein eigenes Fixpunktverfahren auf der Admittanzmatrix aus pandapower.

Die Ergebnisse enthalten Informationen aus [SimBench](https://simbench.de/de/downloads/), verfügbar unter der [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Soweit Tabellen und Zeitreihen abgeleitete Datenbanken im Sinne dieser Lizenz bilden, gilt dafür ebenfalls die ODbL 1.0. Rechtsgrundlagen, technische Quellen und Annahmen stehen in [THIRD_PARTY.md](THIRD_PARTY.md).
