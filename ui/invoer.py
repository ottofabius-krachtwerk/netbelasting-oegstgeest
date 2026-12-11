"""Invoervelden in de zijbalk, met hun standaardwaarden. Data en aannames staan in parameters.csv en buurten.csv.

ALGEMEEN geldt voor alle buurten samen, PER_BUURT krijgt per buurt een eigen veld (met dezelfde standaardwaarde).
"""
from dataclasses import dataclass

from model.data import WONINGTYPEN


@dataclass(frozen=True)
class Veld:
    kaart: int  # bordnummer van de tab waar het veld bij hoort
    label: str
    eenheid: str
    standaard: float
    min: float
    max: float
    stap: float
    uitleg: str = ""


ALGEMEEN = {
    "koken_penetratie_groei": Veld(2, "Extra huishoudens met elektrisch koken",
                                   "% van alle huishoudens in de buurt, bovenop het huidige aandeel", 0, 0, 100, 1),
    # COP: standaardwaarde komt uit parameters.csv (zie UIT_DATA); hier alleen het bereik
    "cop_ae": Veld(3, "COP warmtepomp all-electric", "kWh warmte per kWh stroom, op deze koude dag", 3.0, 1, 7, 0.1,
                   "Eén COP voor de hele dag. Standaard de waarde uit de parameters (aanname, bron open)"),
    "cop_mt_wp": Veld(3, "COP collectieve warmtepomp", "kWh warmte per kWh stroom, systeem-COP naar 70 °C", 3.0, 1, 6, 0.1,
                      "Standaard de waarde uit de parameters (aanname, bron open)"),
    "t_net_zlt": Veld(3, "Temperatuur ZLT-warmtenet", "°C watertemperatuur van het net", 25, 5, 45, 1,
                      "Projectaanname: 25 °C"),
    "t_bron_zlt": Veld(3, "Temperatuur bronwater ZLT", "°C, de bronwarmtepomp tilt dit naar de temperatuur van het net",
                       10, 0, 40, 1, "Projectaanname: 10 °C"),
    "mt_gas_pct": Veld(3, "Piek- en backupvoorziening (gas)", "% van de piekvraag warmte van het MT-net", 0, 0, 100, 5),
    "pomp_w_woning": Veld(3, "Pompvermogen warmtenet", "W per aansluiting (woning of gebouw); constant", 50, 0, 500, 5,
                         "50 W per woning, gelijktijdigheid 1,0 (simulatiesheet gemeente Oegstgeest); hetzelfde "
                         "vermogen per aangesloten niet-woning (aanname)"),
    # leidingverlies in het warmtenet in de buurt: vaste hoeveelheid warmte per aansluiting, los van de warmtevraag
    "netverlies_mt_gj": Veld(3, "Netverlies MT-warmtenet", "GJ warmte per aansluiting (woning of gebouw) per jaar; vast, "
                             "los van de warmtevraag", 10.5, 0, 30, 0.5,
                             "PBL Startanalyse 2025, Tabel 36: MT/HT-net 70/40 °C, 10,5 GJ per aansluiting. Alleen bij "
                             "een collectieve warmtepomp in de buurt"),
    "netverlies_zlt_gj": Veld(3, "Netverlies ZLT-warmtenet", "GJ warmte per aansluiting (woning of gebouw) per jaar; vast, "
                              "los van de warmtevraag", 0, 0, 10, 0.1,
                              "PBL Startanalyse 2025, Tabel 36: ZLT-net 15/9 °C, 0 GJ per aansluiting. Alleen bij een "
                              "bron in de buurt"),
    "publiek_aandeel": Veld(4, "Aandeel publiek laden", "% van de laadenergie in de buurt; de rest laadt thuis",
                            40, 0, 100, 5, "Standaard 40 % is een aanname (bron open)"),
    "slim_thuis": Veld(4, "Aandeel slim laden thuis", "% van de laadenergie thuis", 0, 0, 100, 5),
    "slim_publiek": Veld(4, "Aandeel slim laden publiek", "% van de laadenergie bij publieke laadpunten", 0, 0, 100, 5),
    "groei_niet_huish": Veld(6, "Groei verbruik niet-huishoudelijk gemeente",
                             "MWh per jaar, bovenop het huidige verbruik; gelijk verdeeld over de buurten",
                             0, -20000, 100000, 100),
    "slim_log_bestel": Veld(5, "Aandeel slim laden bestelbussen", "% van de laadenergie van bestelbussen", 10, 0, 100, 5,
                            "Standaard per zichtjaar 10, 30 en 50 %: voorlopige aanname, nog te onderbouwen"),
    "slim_log_truck": Veld(5, "Aandeel slim laden trucks", "% van de laadenergie van trucks", 20, 0, 100, 5,
                           "Standaard per zichtjaar 20, 40 en 50 %: voorlopige aanname, nog te onderbouwen"),
    "bat_adoptie": Veld(8, "Woningen met thuisbatterij", "% van alle woningen in de buurt", 10, 0, 100, 1),
}

PER_BUURT = {
    # extra woningen per type (negatief: sloop); tellen mee in woningen basis en thuisbatterij, niet in de warmteoplossing
    # (tab 3 heeft een eigen invoer voor nieuwbouw)
    "extra_netneutraal": Veld(1, "Extra netneutrale woningen", "aantal in de buurt; geen netbelasting, dus niet in de "
                              "berekening", 0, 0, 5000, 1),
    **{f"extra_woningen_{k}": Veld(1, f"Extra woningen {w.lower()}", "aantal woningen in de buurt; negatief is sloop",
                                   0, -5000, 5000, 1) for w, k in WONINGTYPEN.items()},
    "extra_nieuwbouw": Veld(3, "Extra nieuwbouwwoningen", "aantal woningen in de buurt, elk met een eigen warmtepomp; "
                            "los van de extra woningen in tab 1", 0, 0, 5000, 1,
                            "Warmtevraag per woning: beste inschatting voor netbewuste nieuwbouw, nog te onderbouwen"),
    "wp_aandeel_huidig": Veld(3, "Woningen met nu al een warmtepomp",
                              "% van alle woningen; die gaan niet nog eens over", 0, 0, 100, 1),
    "stadswarmte_pct": Veld(3, "Woningen met stadswarmte", "% van alle woningen; die blijven op stadswarmte", 0, 0, 100, 1,
                            "Het profiel van de bestaande woningen gaat × (100 % − dit aandeel)"),
    "isolatie_reductie": Veld(3, "Isolatie", "% minder warmtevraag per woning dan nu", 0, 0, 80, 1),
    "zon_benutting_woningen_pct": Veld(7, "Extra zon woningen", "% van de resterende dakpotentie op woningen", 0, 0, 50, 1),
    "zon_benutting_overig_pct": Veld(7, "Extra zon niet-woningen", "% van de resterende dakpotentie op niet-woningen "
                                     "(overige daken)", 0, 0, 50, 1),
}
WARMTEOPLOSSING = "all-electric"  # standaard per buurt (in alle zichtjaren; telt alleen in 2050 mee in de stapeling)
EV_SCENARIO = "middel"  # standaard prognose voor het aantal EV's (laag, middel of hoog), voor alle buurten
JAREN = (2025, 2035, 2050)
JAAR = JAREN[-1]  # standaard zichtjaar
# De warmteoplossing (bestaande woningen en niet-woningen) telt pas vanaf dit zichtjaar mee in de stapeling; daarvoor geen
# toename. Nieuwbouw met eigen warmtepomp telt in elk jaar mee. Tab 3 rekent in elk jaar door, ter informatie.
JAAR_WARMTEOPLOSSING = 2050

# Standaardwaarden per zichtjaar: bij het kiezen van een zichtjaar staan deze velden op de waarde van dat jaar. Eigen
# wijzigingen vervallen bij een jaarwissel (het jaar zit in de sleutel van het veld). Velden die hier niet staan, hebben
# in alle jaren de standaardwaarde van het Veld zelf. 2025 is de huidige situatie.
# LET OP: de waarden voor 2035 en 2050 zijn voorlopige aannames (nog te onderbouwen en met Otto af te stemmen).
STANDAARD_PER_JAAR = {
    "koken_penetratie_groei": {2025: 0, 2035: 25, 2050: 75},
    "slim_thuis": {2025: 0, 2035: 25, 2050: 50},
    "slim_publiek": {2025: 0, 2035: 25, 2050: 50},
    # logistiek: wagenparken laden op het eigen terrein en sturen eerder slim (netaansluiting, kosten); trucks het
    # sterkst door het hoge laadvermogen. Voorlopige aanname, nog te onderbouwen.
    "slim_log_bestel": {2025: 10, 2035: 30, 2050: 50},
    "slim_log_truck": {2025: 20, 2035: 40, 2050: 50},
    "groei_niet_huish": {2025: 0, 2035: 3600, 2050: 7200},  # MWh per jaar; ruim 10 en 20 % van 36 GWh
    "bat_adoptie": {2025: 10, 2035: 20, 2050: 35},
    "isolatie_reductie": {2025: 0, 2035: 10, 2050: 20},
    "zon_benutting_woningen_pct": {2025: 0, 2035: 20, 2050: 40},
    "zon_benutting_overig_pct": {2025: 0, 2035: 20, 2050: 40},
}
# De warmteoplossing wisselt bewust niet mee met het zichtjaar (blijft de eigen keuze per buurt).


def standaard(naam: str, veld: Veld, jaar: int) -> float:
    """Standaardwaarde van een invoerveld in het gekozen zichtjaar."""
    return float(STANDAARD_PER_JAAR.get(naam, {}).get(jaar, veld.standaard))


# Invoervelden met een standaardwaarde uit parameters.csv; ze blijven meetellen in de status (placeholder)
UIT_DATA = {"cop_ae", "cop_mt_wp"}
NAMEN = (set(ALGEMEEN) - UIT_DATA) | set(PER_BUURT) | {"warmteoplossing", "pomp_kw_buurt", "ev_scenario"}  # geen data: telt niet mee in de status
