# Methodik

**Stand: 23.12.2026**

Diese Datei beschreibt den Rechenweg von den Parametern in [`config/study.json`](config/study.json) und den Referenzwerten in [`data/referenzwerte.json`](data/referenzwerte.json) bis zu den Tabellen in `results/tables/`. Alle Leistungen sind symmetrisch und im Erzeugerzählpfeilsystem angegeben: Positive Wirkleistung ist Einspeisung, positive Blindleistung ist übererregt.

## Ablauf

| Schritt | Skript | Ergebnis |
| --- | --- | --- |
| Kennwerte von Netz und PV-Profil | `scripts/scenario.py` | `scenario.csv`, `study_cases.csv` |
| Netzverträglichkeit in den SimBench-Planungsfällen | `scripts/hosting.py` | `hosting.csv`, `hosting_curve.csv`, `hosting_check.csv`, `connection.csv` |
| Kurzschlussstrom am NAP | `scripts/faults.py` | `faults.csv` |
| Anschlusskabel und Blindleistungsbereich | `scripts/design.py` | `cable.csv`, `pq.csv`, `park_check.csv` |
| Jahresbetrieb und Sensitivitäten | `scripts/annual.py` | `annual.csv`, `annual_check.csv`, `base_grid.csv`, `results/data/annual_*.csv.gz` |
| Grafiken und Berichte | `scripts/figures.py`, `scripts/report.py` | `results/figures/`, `results/reports/` |

`scripts/reproduce.py` führt alle Schritte nacheinander aus (etwa 10 Minuten). `scripts/verify_delivery.py` startet die Tests, prüft die Aussagen des README gegen die Tabellen und vergleicht alle ausgelieferten Dateien mit den Prüfsummen in `results/delivery.json`. Die Berichte übernehmen jede Zahl aus der Konfiguration, den Referenzwerten oder den Ergebnistabellen.

## Regelwerke und Grenzwerte

Der technische Rahmen für den Anschluss an das Mittelspannungsnetz ist die VDE-AR-N 4110. Bis Ende 2026 gilt die Ausgabe 2023-09, ab dem 1. Januar 2027 die Ausgabe 2027-01; für Übergangsfälle bleibt die Ausgabe 2023-09 anwendbar. Die VDE-FNN-Seite nennt keine Stichtage; die Übergangsregelung steht in der Norm selbst und ist nicht ausgewertet ([VDE FNN](https://www.vde.com/de/fnn/themen/tar/tar-mittelspannung-vde-ar-n-4110), Abruf 21.12.2026). Die Norm wurde nicht im Einzelnen ausgewertet. Die Grenzwerte der Studie stammen aus folgenden Quellen:

| Grenzwert | Wert | Herkunft |
| --- | --- | --- |
| Spannungsänderung durch die Erzeugung | ≤ 2 % der Spannung ohne Park | TAB Mittelspannung SWK Konstanz, zu 5.3.2, am NAP; die Prüfung an allen 20-kV-Knoten ist eine Annahme der Studie |
| Q(U)-Kennlinie | 0 bei 1,02 pu; +0,33 · P_b inst (übererregt) bei U ≤ 0,98 pu, −0,33 · P_b inst (untererregt) bei U ≥ 1,06 pu | TAB Mittelspannung Netze BW, Bild 4; Beispiel eines anderen Netzbetreibers |
| Spannungsband | 0,965 bis 1,055 pu | Planungsband der Studie, angelehnt an die Planungsfälle von SimBench |
| Auslastung | ≤ 100 % im Normalbetrieb | Planungsgrenze der Studie |
| Blindleistung in den Planungsfällen | cos φ = 1 | Annahme der Studie |
| Spannungsregelung im Umspannwerk | ideal und stufenlos | Modellannahme |
| Kurzschlussbeitrag der Umrichter | 1,2 · I_r | Annahme ohne Herstellerdaten |
| Begrenzte Anschlusswirkleistung | P_AV,E ≤ ΣP_Emax | § 8a EEG |
| Speicher der Anlagenkombination | ≥ 25 % der Gesamtleistung, 2 h Einspeicherung mit Nennleistung | InnAusV § 13 Abs. 2 Nr. 1 |

Die beiden TAB stammen von verschiedenen Netzbetreibern. Sie dienen als Beispiele für übliche Vorgaben und bilden keinen realen Anschluss ab.

Die Vorgabe der SWK Konstanz bezieht sich auf die Einspeisung der einzelnen Anlage, und so prüft sie die Studie. Die [D-A-CH-CZ-Regeln für Netzrückwirkungen](https://strom.ch/de/media/13851/download) (Teil B, Abschnitt II, 1.1.1) begrenzen dagegen die Spannungsänderung aller Erzeugungs- und Speicheranlagen zusammen auf 2 % gegenüber der Spannung ohne diese Anlagen; der Netzbetreiber kann andere Werte vorgeben. Zum Vergleich rechnet `scripts/hosting.py` jeden Planungsfall ohne Park auch ohne die Anlagen, die direkt an das 20-kV-Netz angeschlossen sind. Die Erzeugung aus unterlagerten Netzen bleibt dabei in Betrieb, die Sammelschiene behält ihren Wert. Am Abzweig A ist keine solche Anlage angeschlossen; dort bliebe die Grenze bei geregelter Sammelschiene gleich. An einem anderen Abzweig erreichen die vorhandenen Anlagen schon ohne Park 3,4 % ([`hosting_check.csv`](results/tables/hosting_check.csv), Spalten `du_existing_max` und `du_existing_feeder`).

## Netz

SimBench `1-MV-rural--0-sw` mit 20-kV-Kabel- und Freileitungsnetz, zwei 25-MVA-Transformatoren (u_k 12 %) an gekuppelter Sammelschiene (Bus 2) und den Lastprofilen des Jahres 2016 in 35.136 Viertelstunden. Im Netz sind 11,4 MW Wind, 12,5 MW Erzeugung aus unterlagerten Netzen, 1,6 MW Biomasse, Wasserkraft und PV sowie 17,3 MW Last angeschlossen ([Szenariokennwerte](results/tables/scenario.csv)).

Die Stufenschalter werden als ideale, stufenlose Regelung abgebildet: Die Spannung der 110-kV-Quelle wird je Fall oder je Viertelstunde so skaliert, dass die Sammelschiene ihren Sollwert hält. Ohne diese Regelung läge das Netz mit der festen SimBench-Quellspannung von 1,025 pu schon ohne Park in 2.752 Viertelstunden (7,8 %) außerhalb des Planungsbands, mit bis zu 1,0627 pu ([Netz ohne Park](results/tables/base_grid.csv), Spalten `fixed_*`). Der Sollwert von 1,02 pu im Jahresbetrieb ist so gewählt, dass ohne Park alle 20-kV-Knoten das ganze Jahr im Planungsband bleiben; sie liegen dann zwischen 1,0031 und 1,0544 pu ([Netz ohne Park](results/tables/base_grid.csv)). Weil das Maximum nahe an 1,055 pu liegt, ist die Regelung eine tragende Annahme.

## Standorte

| Standort | Bus | Kabellänge | Lage |
| --- | ---: | ---: | --- |
| A | 35 | 1,0 km | Abzweig ohne große Windparks, 4,5 km Leitungsweg vom Umspannwerk |
| B | 2 | 5,5 km | Sammelschiene des Umspannwerks |

A steht für den Anschluss am nächstgelegenen Mittelspannungsknoten, B für den Anschluss im Umspannwerk. Die Kabellängen sind Annahmen für eine Parkfläche, die 1 km von Bus 35 entfernt liegt; der Weg zum Umspannwerk folgt dem vorhandenen Leitungsweg.

## Netzverträglichkeit

Die Prüfung nutzt die SimBench-Planungsfälle mit hoher Einspeisung: hW und hPV bei Starklast, lW und lPV bei Schwachlast. Die Faktoren stammen aus der Tabelle der Planungsfälle im SimBench-Datensatz ([Planungsfälle](results/tables/study_cases.csv)):

| Fall | Last P | Wind | PV | übrige Erneuerbare |
| --- | ---: | ---: | ---: | ---: |
| hW | 1,0 | 1,0 | 0,8 | 1,0 |
| hPV | 1,0 | 0,85 | 0,95 | 1,0 |
| lW | 0,1 | 1,0 | 0,8 | 1,0 |
| lPV | 0,1 | 0,85 | 0,95 | 1,0 |

Die Sammelschiene bleibt auf dem Wert, den der Fall ohne Park ergibt. Der Park speist mit cos φ = 1; die Blindleistung nach Q(U) bleibt damit als Reserve außen vor.

Kriterien, jeweils gegenüber demselben Fall ohne Park:

- Spannungsänderung höchstens 2 % der Spannung ohne Park, |U − U₀| / U₀ ≤ 0,02, an jedem 20-kV-Knoten.
- Spannung zwischen 0,965 und 1,055 pu.
- Auslastung jeder Leitung und jedes Transformators höchstens 100 % im Normalbetrieb.

Die Einspeisung wird in 0,5-MW-Schritten bis 16 MW erhöht. Zwischen dem letzten zulässigen und dem ersten unzulässigen Wert sucht eine Intervallhalbierung die Grenze auf 0,01 MW. P_AV,E ist die kleinste Grenze aller Fälle, abgerundet auf 0,1 MW und höchstens ΣP_Emax.

Am gefundenen Grenzwert rechnet das Fixpunktverfahren des Jahresbetriebs denselben Zustand ein zweites Mal. Beide Verfahren nutzen dasselbe Netzmodell aus pandapower; der Vergleich prüft die numerische Lösung, nicht die Netzdaten. `hosting_check.csv` enthält außerdem die Spannungsänderung bei P_AV,E, wenn die Stufenschalter auf den Park nicht reagieren, und eine lineare Abschätzung ΔU/U ≈ R·P/U² entlang des Pfads zum NAP. Die Rechnung ohne Regelung gilt nur für die vier Planungsfälle und die Spannungsänderung; Grenzen und Jahresbetrieb mit Park werden ohne Regelung nicht neu bestimmt.

## Park

| Teil | Annahme |
| --- | --- |
| PV-Generator | 12 MWp |
| PV-Wechselrichter | 10,2 MW (AC/DC 0,85), S_r = P/0,95 |
| Speicher | 4 MW, 8 MWh Nennkapazität, 95 % Wirkungsgrad je Richtung, Umrichter S_r = P/0,95 |
| Stationen | PV 4 × 3,15 MVA, Speicher 2 × 2,5 MVA, 20/0,8 kV, u_k 6 %, u_r 1 %, ohne Leerlaufverluste |
| Anschlusskabel | NA2XS2Y aus der pandapower-Bibliothek, π-Modell |

Die Nennkapazität von 8 MWh erlaubt zwei Stunden Einspeicherung mit 4 MW, wie es § 13 Abs. 2 Nr. 1 InnAusV verlangt. Bei 95 % Entladewirkungsgrad gibt der volle Speicher 7,6 MWh am Umrichter ab, das sind 1,9 h bei 4 MW.

Das Mittelspannungsnetz im Park ist nicht entworfen: Die Stationen sind Annahmen, Kabel zwischen ihnen fehlen im Modell. Die Stationen einer Gruppe werden parallel zusammengefasst. Ihre Bemessungsleistung liegt über der Umrichterleistung der Gruppe (12,6 gegen 10,7 MVA und 5,0 gegen 4,2 MVA) und wird daher nicht gesondert geprüft. Geprüft werden Schein- und Wirkleistung der Umrichter und der Kabelstrom. Das Parknetz wird vom NAP aus rückwärts gerechnet: Aus Spannung, Wirk- und Blindleistung am NAP folgen die Ströme im Kabel, die Spannung an der Parksammelschiene und die Leistungen an den Umrichtern. Die Blindleistung wird nach freier Umrichterkapazität auf PV und Speicher verteilt. Eine Vorwärtsrechnung desselben Parknetzes in pandapower dient als Kontrolle.

### Anschlusskabel

Gewählt wird der kleinste Gesamtquerschnitt aus 1 × oder 2 × NA2XS2Y 95 bis 240 mm², der

- den Strom bei P_AV,E und Q_max = 0,33 · ΣP_Emax bei 0,965 pu trägt (Bemessungsstrom der Bibliothek, keine Verlegefaktoren) und
- den Anfangs-Kurzschlusswechselstrom am NAP für 0,5 s aushält: A ≥ I_k″ · √t / k mit k = 94 A·s^0,5/mm² für Aluminium und VPE. Vereinfachend fließt der größte Strom der drei 110-kV-Varianten vollständig durch ein Kabelsystem; Fehlerort und Stromaufteilung werden nicht untersucht. Als Sensitivität dient 1 s Abschaltzeit.

Das Ergebnis ist eine Vorbemessung, keine Kabelauslegung. An B liegt der Mindestquerschnitt für den Kurzschluss bei 0,5 s knapp unter 95 mm²; die Wahl hängt deshalb an der angenommenen Abschaltzeit.

### Blindleistung

Die Q(U)-Kennlinie folgt Netze BW, TAB Mittelspannung, Bild 4:

Q = 0,33 · P_b inst · clip((1,02 − U) / 0,04, −1, 1)

mit P_b inst = ΣP_Emax = 14,2 MW als Bezugsgröße. An A liegt die installierte Leistung über P_AV,E; nach TAB bleibt dann P_b inst die Bezugsgröße. An B sind beide Werte gleich. Die Bezugsgröße gehört zum Anschluss und bleibt in allen Varianten des Jahresbetriebs gleich, auch ohne Speicher. Die Kennlinie hat kein Totband.

`pq.csv` prüft die Kennlinie für 0,96 bis 1,065 pu und drei Einspeisungen: 20, 50 und 100 % der höchsten Einspeisung, die bei der jeweiligen Spannung mit Q(U) erreichbar ist, höchstens P_AV,E. Die Wirkleistung kommt nur aus der PV; der Speicher liefert dabei keine Wirkleistung. An A wird so P_AV,E erreicht. An B begrenzt die PV-Leistung die Einspeisung auf 9,8 bis 9,9 MW. Mehr wäre nur mit gleichzeitiger Entladung möglich, die in der untersuchten Betriebsweise nicht vorkommt. Auch dann bliebe die Einspeisung am NAP wegen der Verluste im Parknetz unter der Summe der Umrichterleistungen von 14,2 MW; der genaue Höchstwert ist nicht berechnet. `pq.csv` enthält auch die Spannung an den Umrichterklemmen; zulässige Klemmenspannungen der Hersteller sind nicht geprüft.

## PV-Zeitreihe

Das SimBench-Profil PV3 wird so skaliert, dass der Generator 1.080 kWh/kWp im Jahr liefert. Das Fraunhofer ISE nennt diesen Wert als Beispiel für eine neue, nach Süden ausgerichtete Anlage mit 1.270 kWh/m² Einstrahlung in Modulebene und 85 % Performance Ratio. Die Skalierung bezieht sich auf die Abgabe nach dem Wechselrichter vor dessen Leistungsgrenze. Das skalierte Profil erreicht 0,98 kW/kWp; die Leistungsgrenze von 10,2 MW greift in 335 Viertelstunden, danach bleiben 1.076 kWh/kWp ([Szenariokennwerte](results/tables/scenario.csv)). Das Profil liegt auf derselben Zeitachse wie Last und Wind im Netz; ob alle Profile denselben Wetterstandort abbilden, ist nicht dokumentiert. Als Sensitivität dient 950 kWh/kWp.

## Jahresbetrieb

Für jede Viertelstunde gilt:

1. Aus der Spannung am NAP folgt die Blindleistung nach Q(U).
2. Bei begrenztem Anschluss folgt aus der Parkrechnung die Summe der Umrichterleistungen, die mit den Parkverlusten genau P_AV,E am NAP ergibt.
3. Der Speicher lädt den Überschuss darüber, höchstens 4 MW und bis 8 MWh, und entlädt, solange unter dieser Grenze Platz ist. Er startet leer, kennt keine Prognose und lädt nicht aus dem Netz. Weil die Verluste von der Aufteilung zwischen PV und Speicher abhängen, werden Grenze und Speicherfahrplan gemeinsam iteriert. Die PV wird nur abgeregelt, wenn der Speicher voll ist oder seine Leistung nicht reicht.
4. Die Parkrechnung liefert die Wirkleistung am NAP.
5. Das ganze Netz wird mit diesem Einspeisepunkt gelöst. Die neue NAP-Spannung geht in Schritt 1 zurück, bis sie sich um weniger als 10⁻⁹ pu ändert.

Das Netz wird für alle Viertelstunden gleichzeitig mit einem Fixpunktverfahren auf der Admittanzmatrix aus pandapower gelöst. Die Sammelschiene wird dabei auf 1,02 pu geregelt. Jede Lösung muss ein Leistungsresiduum unter 10⁻⁶ MVA erreichen.

Der Speicher arbeitet nur gegen die Abregelung. Diese Betriebsweise zeigt, wie viel Energie der Speicher am begrenzten Anschluss zurückgewinnt; ein Einsatz nach Strompreisen könnte die Ladezeiten verschieben und ist nicht Teil der Studie.

Die Umrichter stellen Blindleistung nach Q(U) auch ohne PV-Einspeisung bereit (Annahme). Nachts bezieht der Park deshalb geringe Wirkleistung für die Verluste; die Jahresenergie am NAP ist eine Nettoeinspeisung, der Bezug steht in `annual.csv` (`import_mwh`).

Die Energiebilanz je Lauf lautet:

PV verfügbar − abgeregelt − Speicherverluste − Speicherinhalt am Jahresende − Kabel- und Trafoverluste = Nettoeinspeisung am NAP.

Vollzyklen sind die entladene Energie am Umrichter geteilt durch die Nennkapazität der jeweiligen Variante (8 MWh im Hauptfall, 4 und 16 MWh in den Sensitivitäten).

Sensitivitäten: Speicherdauer 0, 1, 2 und 4 h bei 4 MW sowie 950 kWh/kWp ohne und mit 2-h-Speicher, jeweils an beiden Standorten.

## Kurzschluss

`pandapower.shortcircuit.calc_sc` nach IEC 60909, Maximalfall mit dem Spannungsfaktor c = 1,1, den pandapower für Spannungen über 1 kV ansetzt. Die 110-kV-Quelle hat 500, 1.000 oder 2.000 MVA mit R/X = 0,1. Bestehende Erzeugungsanlagen und die Umrichter des Parks sind Stromquellen mit 1,2-fachem Bemessungsstrom. Die Ergebnisse werden auf sechs Nachkommastellen gerundet, weil sich die letzten Stellen zwischen Läufen unterscheiden können.

## Validierung

| Prüfung | Ort | Ergebnis |
| --- | --- | --- |
| Grenzwert mit zweitem Löser nachgerechnet | `hosting_check.csv` | Differenz der relativen Spannungsänderung < 10⁻¹⁰ |
| Zeitreihe gegen pandapower an 12 Betriebspunkten (7 an A, 5 an B, 10 Zeitpunkte) | `annual_check.csv` | Spannung < 10⁻¹¹ pu, Auslastung < 10⁻⁸ % |
| Parknetz vorwärts in pandapower | `park_check.csv`, `annual_check.csv` | < 10⁻¹⁰ MW |
| Energiebilanz | `annual.csv`, Spalte `balance_mwh` | < 10⁻¹⁰ MWh |
| Komponenten | `tests/test_study.py` | Speicherbilanz, Q(U), Profilskalierung, Kabelwahl, Regelung, Rundung von P_AV,E |

Die Werte zeigen, dass die Gleichungen numerisch gelöst sind. Über die Genauigkeit des Modells gegenüber einem realen Netz sagen sie nichts.

## Grenzen

Entwurf des Mittelspannungsnetzes im Park, Ausfall eines Transformators (n-1), Schutz, dynamisches Verhalten und Fault-Ride-Through, Oberschwingungen und Flicker, Verlegebedingungen und Erwärmung des Kabels, Klemmenspannungen der Umrichter nach Herstellerangaben, Leerlaufverluste, Eigenverbrauch, Verfügbarkeit, Alterung, Strompreise, Kosten und Erlöse sind nicht enthalten. Diese Verluste können den Abstand zwischen A und B im Hauptfall (24 MWh/a, im Mittel 2,7 kW) verändern; ihre Größe ist nicht bestimmt.
