# Quellen, Daten und Nutzungsbedingungen

**Stand: 23.12.2026**

Die [MIT-Lizenz](LICENSE) gilt für den projekteigenen Quellcode. Für externe Software, Daten und Publikationen gelten die Bedingungen der jeweiligen Herausgeber. Die Python-Pakete werden separat installiert; Normtexte und Herstellerunterlagen sind nicht enthalten.

## Netz und Daten

Die Ergebnisse enthalten Informationen aus [SimBench](https://simbench.de/de/downloads/), Version 1.6.3, Netz 1-MV-rural--0-sw ([Meinecke et al., Energies 13, 3290](https://doi.org/10.3390/en13123290)). Der Programmcode von SimBench steht unter BSD-3-Clause. Für die Datenbank gilt die [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), für Dateninhalte die [DbCL 1.0](https://opendatacommons.org/licenses/dbcl/1-0/) ([Lizenzangaben](https://simbench.de/de/faq/)).

Abgeleitete Datenbanken dieser Studie, insbesondere die Zeitreihen in `results/data/` und die Tabellen in `results/tables/`, werden unter ODbL 1.0 bereitgestellt. Die Verarbeitung von den installierten Originaldaten bis zu diesen Dateien ist über `config/study.json`, `src/netzanschluss/` und `scripts/reproduce.py` nachvollziehbar. Die Rohdaten werden nicht separat mitgeliefert; sie werden mit dem Paket `simbench` installiert.

**Referenzwerte.** [`data/referenzwerte.json`](data/referenzwerte.json) enthält die Kennwerte aus der Innovationsausschreibung, dem Fraunhofer ISE, der InnAusV und dem Stand der VDE-AR-N 4110 mit Quelle und Abrufdatum. Anzahl, Summe, kleinste und größte Gebotsmenge der Zuschläge stammen aus einer eigenen Auswertung der verlinkten Zuschlagsliste; die Liste selbst ist nicht enthalten.

## Quellenverzeichnis

| Quelle | Version/Abruf | Lizenz | Verwendung im Projekt | Nachweis |
| --- | --- | --- | --- | --- |
| [pandapower](https://www.pandapower.org/references/) | 3.4.0 | BSD-3-Clause laut Paketlizenz | Netzmodell, Planungsfälle, Kurzschluss, Kontrollrechnungen | [Thurner et al., IEEE Transactions on Power Systems 33 (2018), S. 6510–6521](https://doi.org/10.1109/TPWRS.2018.2829021) |
| [SimBench](https://simbench.de/de/downloads/) | Paket 1.6.3 | BSD-3-Clause (Code), ODbL 1.0 (Datenbank), DbCL 1.0 (Inhalte) | Netz, Last- und Erzeugungsprofile, Planungsfälle | [Szenariokennwerte](results/tables/scenario.csv) · [Planungsfälle](results/tables/study_cases.csv) |
| [§ 8a EEG](https://www.gesetze-im-internet.de/eeg_2014/__8a.html) und [Bundesnetzagentur, FAQ Netzanschluss](https://www.bundesnetzagentur.de/DE/Fachthemen/ElektrizitaetundGas/ErneuerbareEnergien/Netzanschluss/faq_table2.html) | Abruf 20.12.2026 | Gesetzestext; Webseite verlinkt | Begrenzte Anschlusswirkleistung P_AV,E unterhalb der installierten Leistung | [Methodik](METHODIK.md#regelwerke-und-grenzwerte) |
| [Innovationsausschreibungsverordnung](https://www.gesetze-im-internet.de/innausv/__13.html), § 2 Nr. 1, § 13 Abs. 2 Nr. 1 und Abs. 4 | Abruf 21.12.2026 | Gesetzestext | Anlagenkombination an einem gemeinsamen Verknüpfungspunkt; Speicher ≥ 25 % der Gesamtleistung und 2 h Einspeicherung mit Nennleistung; Laden nur aus der Kombination | [Referenzwerte](data/referenzwerte.json) |
| [Bundesnetzagentur, Innovationsausschreibung zum 1. September 2026](https://www.bundesnetzagentur.de/DE/Fachthemen/ElektrizitaetundGas/Ausschreibungen/Innovation/GT1092026/artikel.html) mit [Zuschlagsliste](https://www.bundesnetzagentur.de/DE/Fachthemen/ElektrizitaetundGas/Ausschreibungen/_DL/Innovations/Zuschlagslisten/ZuschlagslisteSep26.xlsx?__blob=publicationFile&v=3) | Abruf 20.12.2026 | Webseite verlinkt; Liste nicht weitergegeben | Einordnung der Parkgröße: 32 Zuschläge mit 480.111 kW, alle mit Solar und Speicher, 2,7 bis 27,5 MW | [Referenzwerte](data/referenzwerte.json) |
| [Fraunhofer ISE, Aktuelle Fakten zur Photovoltaik in Deutschland](https://www.ise.fraunhofer.de/de/veroeffentlichungen/studien/aktuelle-fakten-zur-photovoltaik-in-deutschland.html) | Fassung vom 9.12.2026, Abruf 20.12.2026 | Publikation, nur Kennwerte referenziert | Spezifischer Ertrag 1.080 kWh/kWp einer neuen Südanlage mit 1.270 kWh/m² und 85 % Performance Ratio; AC/DC-Verhältnis großer Anlagen um 85 % | [Referenzwerte](data/referenzwerte.json) |
| [Netze BW, TAB Mittelspannung](https://api.netze-bw.de/ctfservice/v1/assets/6GDkuDxty3GBA9EwLM6YFC%3Fdownload%3D1) | Ausgabe Juli 2026, 10.2.2.4, Bild 4 | Publikation, verlinkt | Q(U)-Kennlinie als Beispiel; kein realer Anschluss bei diesem Netzbetreiber | [Konfiguration](config/study.json) |
| [Stadtwerke Konstanz, TAB Mittelspannung](https://www.enwg-veroeffentlichungen.de/konstanz/Netze/Stromnetz/Netzanschluss/20211012-TAB-Mittelspannung.pdf) | zu 5.3.2, S. 6 | Publikation, verlinkt | Vorgabe von 2 % Spannungsänderung am NAP als Beispiel | [Konfiguration](config/study.json) |
| [D-A-CH-CZ-Regeln für die Beurteilung von Netzrückwirkungen](https://strom.ch/de/media/13851/download), Teil B, Abschnitt II | 3. Ausgabe 2022, 1.1.1, S. 6; Abruf 22.12.2026 | Publikation, verlinkt | 2 % Spannungsänderung durch alle Erzeugungs- und Speicheranlagen zusammen, als Vergleich zur Prüfung des Parks allein | [Methodik](METHODIK.md#regelwerke-und-grenzwerte) |
| [Sarajlić, Dissertation TU Dortmund 2023](https://eldorado.tu-dortmund.de/bitstream/2003/42309/1/Dissertation_Sarajlic.pdf) | 2023 | Publikation, verlinkt | Planungsfälle der SimBench-Netze; 0,965 und 1,055 pu als Spannung der Mittelspannungsseite in den Niederspannungsfällen, hier als Planungsband für das 20-kV-Netz verwendet | [Methodik](METHODIK.md#regelwerke-und-grenzwerte) |
| [VDE FNN, TAR Mittelspannung](https://www.vde.com/de/fnn/themen/tar/tar-mittelspannung-vde-ar-n-4110) | Abruf 21.12.2026 | Webseite verlinkt; Normtext nicht ausgewertet | Stand der Anschlussregel: VDE-AR-N 4110:2023-09, ab 1. Januar 2027 Ausgabe 2027-01 | [Referenzwerte](data/referenzwerte.json) |

Eigene Annahmen sind Kabellängen, Stationsdaten, Speicherwirkungsgrad, 110-kV-Kurzschlussleistung, Abschaltzeit, Kurzschlussbeitrag der Umrichter und die Betriebsweise des Speichers. Die Studie ist kein Konformitätsnachweis.

## Software und Schriften

NumPy, pandas, SciPy, NetworkX, ReportLab und pypdf werden separat unter BSD-Lizenzen installiert. Matplotlib verwendet die Matplotlib-Lizenz, Pillow die MIT-CMU-Lizenz.

**Schriften.** Die PDF-Berichte verwenden Teilmengen von DejaVu Sans und DejaVu Sans Bold aus Matplotlib. Die eingebetteten Schriftdateien enthalten die Urheber- und Lizenzhinweise zu Bitstream Vera und Arev. Die Lizenztexte liegen auch im installierten Matplotlib-Paket unter `mpl-data/fonts/ttf/LICENSE_DEJAVU`.

Für eigene Berichtstexte und Grafiken wird keine zusätzliche Nutzungslizenz eingeräumt. Die Rechte an den zugrunde liegenden Daten bleiben unberührt.
