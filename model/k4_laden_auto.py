"""Kaart 4: Laden personenauto's, alle EV's in de buurt (prognose). Vier laadprofielen: thuis/publiek, standaard/slim.

Energie op deze dag = aantal EV's (scenario en jaar) × laadenergie per auto per dag (ElaadNL), verdeeld naar publiek (q) en thuis (1 − q), en per locatie naar slim (a_thuis, a_publiek) en standaard. Het verloop
mengt de vier ElaadNL-vormen met die gewichten.
95 %-grens (aanpak A): per profiel de opslag boven het gemiddelde als alle laadenergie dat profiel zou volgen:
1,645 × √n × σ per laadpunt, met n = energie ÷ ElaadNL-energie per laadpunt. De opslag van het mengsel is de som van
die opslagen × het aandeel van elk profiel. Bij 100 % van één profiel is dat precies de grens van dat profiel; bij een
mix ligt hij wat hoog (alsof alle profielen tegelijk hun bovengrens halen).
Het thuisladen van de huidige EV's zit in het netto verbruik; kaart 1 (woningen basis) haalt het daar af.
"""
from dataclasses import dataclass

import numpy as np

from model.common import TOL, Check, checks_standaard, nl, p_kw, vorm

Z95 = 1.645  # eenzijdig 95 %
PROFIELEN = ["thuis standaard", "thuis slim", "publiek standaard", "publiek slim"]
KOLOM = {"thuis standaard": "ev_ongestuurd_thuis", "thuis slim": "ev_slim_thuis",
         "publiek standaard": "ev_ongestuurd_publiek", "publiek slim": "ev_slim_publiek"}


@dataclass
class Resultaat:
    N: float          # aantal EV's in de buurt
    E: float          # kWh per auto op deze dag
    q: float          # aandeel publiek (fractie van de laadenergie)
    a_thuis: float    # aandeel slim bij thuisladen
    a_publiek: float  # aandeel slim bij publiek laden
    vormen: dict      # profiel -> v, elk Σ = 1
    gewichten: dict   # profiel -> deel van de laadenergie, samen 1
    e_punt: dict      # profiel -> kWh per laadpunt per dag (ElaadNL)
    laadpunten: dict  # profiel -> aantal laadpunten (energie ÷ e_punt)
    v: np.ndarray
    P: np.ndarray
    sigma: np.ndarray  # opslag ÷ 1,645, kW: zo telt de stapeling dezelfde 95 %-grens
    P95: np.ndarray
    checks: list[Check]
    opslag: dict       # profiel -> opslag boven het gemiddelde bij 100 % van dat profiel, kW per kwartier


def bereken(b, p, prof) -> Resultaat:
    N = float(b["ev_aantal"])  # totaal aantal EV's in de buurt: prognose van het gekozen scenario
    E = p["ev_e_dag"]
    e_dag = N * E
    q, at, ap = p["publiek_aandeel"] / 100, p["slim_thuis"] / 100, p["slim_publiek"] / 100
    gewichten = {"thuis standaard": (1 - q) * (1 - at), "thuis slim": (1 - q) * at,
                 "publiek standaard": q * (1 - ap), "publiek slim": q * ap}
    mu = {n: prof[KOLOM[n]].to_numpy(float) for n in PROFIELEN}
    sd = {n: prof[f"{KOLOM[n]}_sd"].to_numpy(float) for n in PROFIELEN}
    vormen = {n: vorm(mu[n]) for n in PROFIELEN}
    e_punt = {n: float(mu[n].sum() / 4) for n in PROFIELEN}
    laadpunten = {n: e_dag * gewichten[n] / e_punt[n] if e_punt[n] else 0.0 for n in PROFIELEN}
    v = np.sum([gewichten[n] * vormen[n] for n in PROFIELEN], axis=0)
    P = p_kw(N, E, v)
    # aanpak A: opslag per profiel bij 100 % van de energie, gewogen opgeteld
    opslag = {n: Z95 * np.sqrt(e_dag / e_punt[n] if e_punt[n] else 0.0) * sd[n] for n in PROFIELEN}
    extra = np.sum([gewichten[n] * opslag[n] for n in PROFIELEN], axis=0)
    P95 = P + extra
    sigma = extra / Z95
    checks = checks_standaard(P, N, E, v, +1) + [
        Check("Gewichten van de vier profielen tellen op tot 100 %", nl(sum(gewichten.values()), 6), "1",
              abs(sum(gewichten.values()) - 1) <= TOL),
        Check("95 %-grens ligt overal op of boven het verwachte profiel", nl(float((P95 - P).min()), 2), "≥ 0",
              bool(np.all(P95 >= P - TOL))),
    ] + [Check(f"Verloop {n} telt op tot 100 % (Σ v)", nl(vv.sum(), 6), "1", abs(vv.sum() - 1) <= TOL)
         for n, vv in vormen.items()]
    return Resultaat(N, E, q, at, ap, vormen, gewichten, e_punt, laadpunten, v, P, sigma, P95, checks, opslag)
