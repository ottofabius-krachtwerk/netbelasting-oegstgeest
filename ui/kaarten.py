"""Kaartnamen en weergavevolgorde. De tabs tonen het bordnummer (k1 tot k8, zoals op het whiteboard) in de volgorde van
VOLGORDE, gelijk aan het bordnummer."""
from ui.charts import KLEUR

KAARTEN = {1: "Woningen basis", 2: "Elektrisch koken", 3: "Warmteoplossing", 4: "Laden personenauto's",
           5: "Laden logistiek", 6: "MKB en grootverbruik", 7: "Zonne-opwek", 8: "Thuisbatterij"}
VOLGORDE = [1, 2, 3, 4, 5, 6, 7, 8]  # volgorde van de tabs, van links naar rechts (bordnummers)
# Tabs met een rode titel (bordnummers): woningen basis, warmteoplossing, laden personenauto's, laden logistiek, MKB, zon
ROOD = set()  # alle tabtitels zwart (eerder rood: 1, 3, 4, 5, 6, 7)
POSITIE = {kaart: i + 1 for i, kaart in enumerate(VOLGORDE)}  # plek van links naar rechts, voor de kleuren
NR_STAPELING = 9  # stapeling is bord 9


def kn(kaart: int) -> int:
    """Nummer van een kaart zoals getoond in de tabtitel: het bordnummer."""
    return kaart


def kaartnaam(kaart: int) -> str:
    return f"{kn(kaart)} {KAARTEN[kaart]}"


def kleur(kaart: int) -> str:
    """Vaste kleur per kaart, in categorische volgorde van de tabs."""
    return KLEUR[POSITIE[kaart] - 1]


def meta(kaart: int) -> tuple[str, str]:
    """Korte regels 'Invoer' en 'Bronnen' bovenaan een tab."""
    t = kn
    return {
        2: ("huishoudens per buurt · extra aandeel elektrisch koken · kookenergie per huishouden · verloop koken",
            "woningen per buurt (huishoudens = woningen) · kookenergie: ECN 2014 en Milieu Centraal · kookverloop: RAMP-kookprofielen NL "
            "(2022), middagpiek verlaagd (aanname)"),
        5: ("e-bestelbussen en e-trucks per buurt (prognose min 2025; alleen de toename) · laadenergie per voertuigtype · "
            "laadprofiel per voertuigtype",
            "ElaadNL Outlook scenariotool (aantal e-bestelbussen en e-trucks per scenario en jaar) · invoer zijbalk · "
            "laadprofiel: ElaadNL Charging Profile Generator (simulatie 2025) · laadenergie: ElaadNL Outlook Logistiek 2025Q1"),
        4: ("prognose aantal EV's per buurt (scenario laag, middel of hoog; totaal) · aandeel publiek laden · aandeel slim laden thuis en "
            "publiek · laadenergie per auto · laadverloop en spreiding per laadpunt, thuis en publiek, standaard en slim",
            "ElaadNL Outlook scenariotool (aantal EV's per scenario en jaar) · laadenergie: ElaadNL Outlook Personenauto's 2024 · invoer zijbalk · ElaadNL gegenereerde "
            "laadpuntprofielen 2025 · slim thuis: aanname"),
        7: ("jaaropwek huidige zon op woningen en niet-woningen (vaste basis) · resterende dakpotentie zon per buurt, "
            "woningen en niet-woningen · benutting in %, apart voor woningen en niet-woningen (extra) · instraling op "
            "deze dag en per jaar",
            "Zonnedakje (huidige opwek) · Bewerkte data per buurt 1-1-2025 (resterende dakpotentie) · KNMI station 215 "
            "(instraling)"),
        6: (f"verbruik per bedrijfstak (gemeente) · aantal buurten · werkdagen · groei niet-huishoudelijk (MWh per jaar) · "
            f"alleen verbruik; zon van bedrijven in tab {t(7)}",
            "Dashboard energieverbruik Oegstgeest 2024 (diensten en industrie, 35,9 GWh; gelijk aan CBS) · CBS wijk- en buurtkaart 2025 · "
            "verloop verbruik: vlak, alleen werkdagen (aanname)"),
        3: ("woningen per buurt · aandeel woningen met nu al een warmtepomp (alleen de toename telt hier) · aandeel "
            "stadswarmte · gasverbruik "
            "per woning · gasverbruik en aantal gebouwen niet-woningen per buurt · aandeel ruimteverwarming niet-woningen · "
            "warmteoplossing en isolatie per buurt · graaddagen · verloop · COP · "
            "temperatuur, pompvermogen en netverlies warmtenet · warmtebron ZLT-net (aquathermie TEO/TEA, ondiepe geothermie, of buiten "
            "de buurt) · warmteproductie MT-net (collectieve warmtepomp of buiten de buurt) · aandeel gasgestuurde "
            "piek- en backupvoorziening",
            "Klimaatmonitor (gas per woningtype, woningen) · KNMI station 215 (graaddagen 2025) · "
            "buitentemperatuur: aanname −10 °C · verloop: vlak (onderbouwing samen met Heat Geek) · "
            "pompvermogen: simulatiesheet gemeente Oegstgeest · netverlies: PBL Startanalyse 2025 (Tabel 36) · COP: aanname · "
            "niet-woningen: Bewerkte data per buurt 1-1-2025 (gas, verdeeld naar m² BVO) en bebouwingsbestand gemeente (aantal gebouwen)"),
        1: (f"woningen en netto verbruik per woningtype · jaaropwek huidige zon bij woningen (alleen voor netto naar "
            f"bruto; de opwek zelf staat in tab {t(7)}) · NEDU-profiel · huidige warmtepompen en EV's zitten in het netto "
            "verbruik",
            "CBS (woningen per woningtype per buurt) · Klimaatmonitor (netto levering per woningtype, 2025) · NEDU "
            "standaardprofielen elektriciteit 2025 (E1A_AZI_A) · Zonnedakje (jaaropwek huidige zon bij woningen, alleen om netto naar bruto verbruik om te rekenen)"),
        8: (f"woningen · adoptiegraad · capaciteit en vermogen per batterij · rendement · batterijmodus · uit tab {t(1)}: "
            f"last per woning · uit tab {t(7)}: zon per kWp · day-ahead prijs",
            "CBS (woningen) · bereik capaciteit: marktaanbod en consumentensites (Selectra, Werkspot) · NL Flex · "
            "day-ahead prijs: EPEX NL, gemiddelde 5 koudste "
            "werkdagen winter 2025/26 (Energy Quantified)"),
        9: (f"profielen uit alle tabs (1 tot en met 8); verbruik min de opwek uit tab {t(7)} geeft het netto profiel",
            ""),  # geen eigen bronnen; de tab toont daarom een losse zin (zie ui/tabs.py, stapeling)
    }[kaart]


# Openstaande punten staan niet in de app maar in docs/openstaande_punten.md.


# Links bij de bronnen bovenaan een tab: (alleen als de bron dit bevat, tekst die de link wordt, url). Alle passende
# regels worden toegepast; de eerste keer dat de tekst voorkomt, wordt een link.
BRON_LINKS = [
    ("Klimaatmonitor", "Klimaatmonitor", "https://klimaatmonitor.databank.nl"),
    ("CBS wijk- en buurtkaart 2025", "CBS wijk- en buurtkaart 2025",
     "https://www.cbs.nl/nl-nl/dossier/nederland-regionaal/geografische-data/wijk-en-buurtkaart-2025"),
    ("NEDU", "NEDU standaardprofielen elektriciteit 2025", "https://www.nedu.nl/documenten/verbruiksprofielen/"),
    ("Zonnedakje", "Zonnedakje", "https://www.zonnedakje.nl"),
    ("(graaddagen", "KNMI station 215", "https://www.knmi.nl/nederland-nu/klimatologie/daggegevens"),
    ("(instraling", "KNMI station 215", "https://www.knmi.nl/nederland-nu/klimatologie/uurgegevens"),
    ("RAMP", "RAMP-kookprofielen NL (2022)", "https://zenodo.org/records/6579421"),
    ("Outlook", "ElaadNL Outlook scenariotool", "https://outlook.elaad.nl/scenariotool"),
    ("Outlook Logistiek", "ElaadNL Outlook Logistiek 2025Q1",
     "https://elaad.nl/wp-content/uploads/downloads/Outlook_Logistiek_2025Q1_def.pdf"),
    ("ElaadNL", "ElaadNL gegenereerde laadpuntprofielen 2025", "https://elaad.nl/data/"),
    ("PBL Startanalyse 2025", "PBL Startanalyse 2025",
     "https://www.pbl.nl/downloads/pbl-2025-concept-verdiepend-rapport-startanalyse-2025-5630pdf"),
    ("EPEX", "EPEX NL", "https://www.epexspot.com/en/market-results"),
    ("Energy Quantified", "Energy Quantified", "https://www.energyquantified.com"),
]
