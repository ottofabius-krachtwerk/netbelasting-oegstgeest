"""Kaart 3: Warmtepomp, alleen de toename. E = Q_ref ÷ COP, met Q_ref uit gas en graaddagen.

De huidige warmtepompen zitten in het netto verbruik van kaart 1 (woningen basis); woningen die er nu al een
hebben gaan niet nog eens over.
"""
from dataclasses import dataclass

import numpy as np

from model.common import Check, checks_standaard, nl, p_kw

TECH = {"geen": "ae", "all-electric": "ae", "ZLT": "zlt"}
POMPINVOER = ["per woning", "totaal buurt"]
# MT (70 °C): warmteproductie buiten de buurt (alleen pompen), of een collectieve warmtepomp naar 70 °C
MT_OPWEK = ["buiten beschouwing", "collectieve warmtepomp"]
MT_STANDAARD = MT_OPWEK[1]  # standaard met warmteproductie, zodat de warmtevraag meetelt in de vergelijking met andere oplossingen
MT_COP = {"collectieve warmtepomp": "cop_mt_wp"}
# ZLT: laagwaardige bron (aquathermie, ondiepe geothermie) met een centrale bronwarmtepomp naar de nettemperatuur; de booster
# per woning tilt het water daarna op naar de aanvoertemperatuur. "buiten beschouwing": de bronstroom telt niet mee.
ZLT_BRON = ["buiten beschouwing", "aquathermie TEO", "aquathermie TEA", "ondiepe geothermie"]
ZLT_STANDAARD = ZLT_BRON[1]  # standaard met bronstroom, zodat de vergelijking met andere oplossingen eerlijk is
ZLT_IN_BUURT = ZLT_BRON[1:]  # bron in de buurt: de bronwarmtepomp tilt het bronwater (t_bron_zlt) naar de nettemperatuur
# Verloop all-electric: vlak over de dag (onderbouwing samen met Heat Geek, november 2026)


def q_jaar_gas(b, p) -> float:
    """Warmtevraag per woning uit gas, in kWh."""
    return (b["gas_m3_per_woning"] - p["gas_tapwater_koken_m3"]) * p["calorische_waarde"] * p["ketelrendement"]


def q_jaar(b, p) -> float:
    """Jaarlijkse warmtevraag per woning, in kWh (energielabels gebruiken we niet: data incompleet)."""
    return q_jaar_gas(b, p)


def n_woningen(oplossing: str, b) -> float:
    """Bestaande woningen die overgaan op de warmteoplossing: alle woningen van nu min die nu al een warmtepomp hebben,
    daarna × (1 − aandeel stadswarmte): het profiel van de bestaande woningen schaalt met dat aandeel. Bij "geen" 0.
    De extra woningen uit tab 1 tellen hier niet mee; nieuwbouw heeft een eigen invoer (extra_nieuwbouw)."""
    if oplossing == "geen":
        return 0.0
    return b["woningen_nu"] * (1 - b["wp_aandeel_huidig"] / 100) * (1 - b.get("stadswarmte_pct", 0.0) / 100)


def netverlies_dag(oplossing: str, p, mt_opwek: str, zlt_bron: str) -> float:
    """Leidingverlies van het warmtenet in de buurt per aansluiting (woning of gebouw) per dag, in kWh warmte (PBL Startanalyse 2025,
    Tabel 36: vast per aansluiting, los van de warmtevraag). Alleen als de warmte in de buurt wordt opgewekt: MT met
    collectieve warmtepomp, ZLT met een bron in de buurt. Warmte van buiten de buurt: het verlies telt hier niet mee."""
    if oplossing == "MT" and mt_opwek in MT_COP:
        gj = p["netverlies_mt_gj"]
    elif oplossing == "ZLT" and zlt_bron in ZLT_IN_BUURT:
        gj = p["netverlies_zlt_gj"]
    else:
        return 0.0
    return gj * 1000 / 3.6 / 365


def cop_dag(oplossing: str, p, mt_opwek: str = MT_STANDAARD) -> float:
    """Eén COP voor de referentiedag; MT zonder meegerekende warmteproductie heeft geen opwek (dan nan).

    "geen": geen extra woningen; de COP van all-electric wordt alleen getoond.
    ZLT: COP van de booster lineair met de temperatuur van het warmtenet (a + b × T_net).
    Verbetering voor later: Carnot × rendement met de aanvoertemperatuur in de woning.
    """
    if oplossing in ("geen", "all-electric"):
        return p["cop_ae"]
    if oplossing == "ZLT":
        return p["cop_zlt_a"] + p["cop_zlt_b"] * p["t_net_zlt"]
    if oplossing == "MT" and mt_opwek in MT_COP:  # systeem-COP van de collectieve warmtepomp naar 70 °C
        return p[MT_COP[mt_opwek]]
    return float("nan")  # MT met warmteproductie buiten de buurt


def cop_bron(zlt_bron: str, p) -> float:
    """Systeem-COP van de centrale bronwarmtepomp van een ZLT-net: van de temperatuur van het bronwater naar de nettemperatuur.

    COP = rendement × Carnot, met Carnot = T_net[K] ÷ (T_net − T_bron); het rendement is het systeemrendement inclusief
    bronpompen. Begrensd op een maximum (pompenergie, warmtewisselaar). Ligt de bron op of boven de nettemperatuur, dan is
    er geen warmtepomp nodig en geldt het maximum. Nan: de bron ligt buiten de buurt en telt niet mee.
    """
    if zlt_bron not in ZLT_IN_BUURT:
        return float("nan")
    t_net, t_bron = p["t_net_zlt"], p["t_bron_zlt"]
    carnot = (t_net + 273.15) / (t_net - t_bron) if t_net > t_bron else float("inf")
    return min(p["cop_bron_max"], p["eta_bron"] * carnot)


def stroom_warmte(q: float, n: float, oplossing: str, c: float, c_bron: float, q_v: float, gas: float) -> tuple[float, float]:
    """Stroom voor q kWh warmte bij n aansluitingen op deze dag: (warmtepomp, booster of collectieve warmtepomp; centrale
    bronwarmtepomp). Woningen rekenen per woning (q per woning, n = 1), niet-woningen voor de hele buurt (n gebouwen).

    MT: de collectieve warmtepomp levert de warmte plus het netverlies, min het deel van de gasgestuurde piek- en
    backupvoorziening. ZLT: de booster tilt q op (÷ COP); de bronwarmtepomp levert de rest van de warmte aan het net
    (q × (1 − 1/COP)) plus het netverlies.
    """
    q_inst = q + n * q_v if oplossing == "MT" else q  # warmte die de warmtepomp(en) leveren
    e_wp = 0.0 if np.isnan(c) else q_inst * (1 - gas) / c
    e_bron = 0.0 if np.isnan(c_bron) or np.isnan(c) else (q * (1 - 1 / c) + n * q_v) / c_bron
    return e_wp, e_bron


def e_pomp(oplossing: str, p, b, N: float, invoer: str = "per woning") -> float:
    """Pompenergie van het warmtenet per aangesloten woning per dag, in kWh; vast, los van de warmtevraag.

    Invoer per woning (W) of als totaal pompvermogen voor de buurt (kW), dat over de woningen wordt verdeeld.
    """
    if oplossing not in ("ZLT", "MT"):
        return 0.0
    if invoer == "totaal buurt":
        return b["pomp_kw_buurt"] * 24 / N if N else 0.0
    return p["pomp_w_woning"] / 1000 * 24


@dataclass
class Resultaat:
    oplossing: str
    N: float
    gas: float
    gas_tapwater_koken: float
    q_jaar_gas: float
    q_jaar: float
    gd_ref: float
    q_ref: float
    T: np.ndarray
    vorm_bron: str
    cop: float
    e_warmtepomp: float  # kWh stroom per woning per dag voor warmtepomp of booster
    e_pomp: float        # kWh stroom per woning per dag voor de pompen van het warmtenet
    E: float
    v: np.ndarray
    P: np.ndarray
    checks: list[Check]
    pomp_invoer: str = "per woning"
    woningen: float = 0.0           # alle woningen in de buurt
    wp_aandeel_huidig: float = 0.0  # % woningen met nu al een warmtepomp
    mt_opwek: str = MT_STANDAARD
    gas_pct: float = 0.0       # % van de piekvraag uit de gasgestuurde piek- en backupvoorziening
    piek_warmte_kw: float = 0.0  # piekvraag warmte van het net op deze dag
    zlt_bron: str = ZLT_STANDAARD
    cop_bron: float = float("nan")  # systeem-COP van de centrale bronwarmtepomp (ZLT); nan = buiten beschouwing
    e_bron: float = 0.0        # kWh stroom per woning per dag voor de centrale bronwarmtepomp (ZLT)
    q_verlies: float = 0.0     # kWh warmte per woning per dag: leidingverlies van het warmtenet in de buurt
    stadswarmte_pct: float = 0.0  # % woningen op stadswarmte; profiel bestaande woningen × (1 − aandeel)
    # nieuwbouw: eigen warmtepomp (COP all-electric), warmtevraag volgens netbewuste nieuwbouw; telt mee in P
    N_nieuw: float = 0.0
    q_nieuw_ref: float = 0.0   # kWh warmte per nieuwbouwwoning op deze dag
    E_nieuw: float = 0.0       # kWh stroom per nieuwbouwwoning op deze dag
    P_bestaand: np.ndarray | None = None  # profiel van de bestaande woningen; P = P_bestaand + nieuwbouw + niet-woningen
    # niet-woningen in de buurt (totaal, niet per gebouw): gaan helemaal over op de warmteoplossing van de buurt (geen
    # stadswarmte, geen isolatie); netverlies en pompenergie per gebouw zoals per woning
    nw_gebouwen: float = 0.0   # aangesloten gebouwen (0 bij "geen")
    nw_gas: float = 0.0        # m³ gas per jaar, alle niet-woningen in de buurt
    nw_q_jaar: float = 0.0     # kWh warmte per jaar (ruimteverwarming)
    nw_q_ref: float = 0.0      # kWh warmte op deze dag
    nw_e_warmtepomp: float = 0.0  # kWh stroom op deze dag
    nw_e_bron: float = 0.0
    nw_e_pomp: float = 0.0
    nw_E: float = 0.0          # kWh stroom op deze dag, alle niet-woningen samen
    P_nw: np.ndarray | None = None


def bereken(b, p, dag, prof, oplossing: str | None = None,
            pomp_invoer: str = "per woning", mt_opwek: str = MT_STANDAARD, zlt_bron: str = ZLT_STANDAARD) -> Resultaat:
    oplossing = oplossing or b["warmteoplossing"]
    N = float(n_woningen(oplossing, b))
    T = np.full(len(dag), p["t_ref"])  # aanname: constante buitentemperatuur op de referentiedag
    Q = q_jaar(b, p)
    gd_ref = max(0.0, p["t_stookgrens"] - T.mean())
    q_ref = Q * gd_ref / p["gd_jaar"] * (1 - b["isolatie_reductie"] / 100)
    c = cop_dag(oplossing, p, mt_opwek)
    # MT: de gasgestuurde piek- en backupvoorziening levert een deel van de piekvraag; de warmtevraag is op deze dag
    # constant genomen, dus dat deel geldt ook voor de energie. De collectieve warmtepomp levert de rest.
    gas = p["mt_gas_pct"] / 100 if oplossing == "MT" and mt_opwek in MT_COP else 0.0
    # leidingverlies per aansluiting: MT bovenop de warmte van de collectieve warmtepomp, ZLT bovenop die van de bronwarmtepomp
    q_v = netverlies_dag(oplossing, p, mt_opwek, zlt_bron)
    q_mt = q_ref + q_v if oplossing == "MT" else q_ref  # warmte die de MT-installatie per woning levert
    c_bron = cop_bron(zlt_bron, p) if oplossing == "ZLT" else float("nan")
    e_wp, e_bron = stroom_warmte(q_ref, 1, oplossing, c, c_bron, q_v, gas)  # per woning
    e_p = e_pomp(oplossing, p, b, N, pomp_invoer)
    E = e_wp + e_bron + e_p
    # nieuwbouw, los van de gekozen warmteoplossing: eigen warmtepomp, geen isolatiereductie (al op nieuwbouwniveau)
    N_nieuw = float(b.get("extra_nieuwbouw", 0.0))
    q_nieuw_ref = p["q_nieuwbouw"] * gd_ref / p["gd_jaar"]
    E_nieuw = q_nieuw_ref / p["cop_ae"]
    v = np.full(len(T), 1 / len(T))  # vlak: all-electric (Heat Geek) en warmtenetten (voorlopig)
    vorm_bron = "vlak" if oplossing in ("geen", "all-electric") else "constant"
    P = p_kw(N, E, v)
    checks = checks_standaard(P, N, E, v, +1) + [  # checks op de bestaande woningen
        Check("Warmtevraag per jaar positief (Q_jaar > 0)", f"{nl(Q)} kWh", "> 0", Q > 0),
    ]
    if oplossing in TECH:
        t = TECH[oplossing]
        lo, hi = p[f"cop_min_{t}"], p[f"cop_max_{t}"]
        checks.append(Check(f"COP {oplossing} binnen controlebereik", nl(c, 2), f"{nl(lo, 1)} tot {nl(hi, 1)}", lo <= c <= hi))
    if not np.isnan(c_bron):
        lo, hi = p["cop_min_bron"], p["cop_max_bron"]
        checks.append(Check(f"COP bronwarmtepomp ({zlt_bron}) binnen controlebereik", nl(c_bron, 2),
                            f"{nl(lo, 1)} tot {nl(hi, 1)}", lo <= c_bron <= hi))
    # niet-woningen: gas × aandeel ruimteverwarming → warmte op deze dag → zelfde rekenregel als woningen, voor de hele buurt
    nw_n = 0.0 if oplossing == "geen" else float(b.get("nw_gebouwen", 0.0))
    nw_gas = float(b.get("nw_gas_m3", 0.0))
    nw_q_jaar = nw_gas * p["nw_aandeel_rv"] / 100 * p["calorische_waarde"] * p["ketelrendement"]
    nw_q_ref = 0.0 if oplossing == "geen" else nw_q_jaar * gd_ref / p["gd_jaar"]
    nw_wp, nw_bron = stroom_warmte(nw_q_ref, nw_n, oplossing, c, c_bron, q_v, gas)
    # pompen: hetzelfde vermogen per gebouw als per woning; een opgegeven totaal voor de buurt dekt de gebouwen al
    nw_p = nw_n * p["pomp_w_woning"] / 1000 * 24 if oplossing in ("ZLT", "MT") and pomp_invoer == "per woning" else 0.0
    nw_E = nw_wp + nw_bron + nw_p
    P_nw = p_kw(1.0, nw_E, v)  # vlak, zoals de woningen
    P_bestaand, P = P, P + p_kw(N_nieuw, E_nieuw, v) + P_nw  # nieuwbouw ook vlak
    return Resultaat(oplossing, N, b["gas_m3_per_woning"], p["gas_tapwater_koken_m3"], q_jaar_gas(b, p),
                     Q, gd_ref,
                     q_ref, T, vorm_bron, c, e_wp, e_p, E, v, P, checks, pomp_invoer,
                     float(b["woningen_nu"]), float(b["wp_aandeel_huidig"]), mt_opwek, gas * 100, N * q_mt / 24,
                     zlt_bron, c_bron, e_bron, q_v, float(b.get("stadswarmte_pct", 0.0)), N_nieuw, q_nieuw_ref, E_nieuw, P_bestaand,
                     nw_n, nw_gas, nw_q_jaar, nw_q_ref, nw_wp, nw_bron, nw_p, nw_E, P_nw)
