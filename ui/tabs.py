"""Eén renderfunctie per kaart. Stappen staan onder elkaar, in rekenvolgorde, in gewone taal.

Symbolen (N, E, v, P) staan alleen klein tussen haakjes; de tekst moet zonder die symbolen te volgen zijn.
"""
import numpy as np
import streamlit as st

from model import k1_basis, k2_koken, k3_warmtepomp, k4_laden_auto, k5_logistiek, k6_mkb, k7_zon, k8_batterij
from model import stapeling as stapeling_model
from model.common import nl
from model.data import WONINGTYPEN
from ui.charts import H_GROOT, KLEUR, MUTED, TIJD, balans, gestapeld, lijn, staven, staven_gestapeld, waterval
from ui.invoer import JAAR_WARMTEOPLOSSING
from ui.kaarten import kaartnaam, kleur, kn, meta
from ui import stappen
from ui.stappen import badge, formule, kop, met_links, p_en_checks, piek_kw, samenvatting, stap

VERLOOP = "% van de dag per kwartier"
MEERVOUD = {"E-bestelbus": "e-bestelbussen", "E-truck": "e-trucks"}
VASTE_WAARDEN = None  # parameters-tabel; gezet door app.py


def _piek_per_eenheid(E, v) -> float:
    """Vermogen per eenheid op het piekkwartier van deze kaart, in kW."""
    return 4 * E * float(np.max(np.abs(v)))


def _nw(r) -> np.ndarray:
    """Profiel van de niet-woningen in tab 3 (nul als er geen is)."""
    return r.P_nw if r.P_nw is not None else np.zeros_like(r.P)


def _pct(v) -> np.ndarray:
    """Verloop over de dag als percentage van de dagenergie per kwartier."""
    return np.asarray(v) * 100


def _hoogste(v) -> str:
    v = np.asarray(v)
    i = int(np.argmax(np.abs(v)))
    return TIJD[i]


def _getal(x: float) -> str:
    return nl(x) if float(x).is_integer() else nl(x, 2 if abs(x) >= 1 else 3)


def _vast(kaart: int) -> None:
    """Uitklaplijst onderaan de tab: de bron per stap, en de vaste waarden en aannames (niet instelbaar) met hun bron."""
    df = (VASTE_WAARDEN[(VASTE_WAARDEN["kaart"] == kaart) & (VASTE_WAARDEN["rol"] != "invoer")]
          if VASTE_WAARDEN is not None else None)
    bronnen = list(stappen.BRONNEN_STAP)
    if not bronnen and (df is None or df.empty):
        return
    with st.expander("Vaste waarden, aannames en bronnen"):
        if bronnen:
            st.markdown("<div style='font-size:.82rem;font-weight:600;margin-bottom:.2rem'>Bronnen per stap</div>"
                        "<table class='vast'>" + "".join(
                            f"<tr><td style='white-space:nowrap'>{nr} · {titel}</td><td>{met_links(bron)}</td></tr>"
                            for nr, titel, bron in bronnen) + "</table>", unsafe_allow_html=True)
        if df is not None and not df.empty:
            _vaste_tabel(df)


def _vaste_tabel(df) -> None:
    rijen = "".join(
        f"<tr><td>{r['label']}</td><td class='r'>{_getal(float(r['waarde']))}</td><td>{r['eenheid']}</td>"
        f"<td>{'data' if r['rol'] == 'data' else 'aanname'}{badge(r['status'])}"
        f"{' · ' + r['bron'] if isinstance(r['bron'], str) and r['bron'] else ''}</td></tr>"
        for _, r in df.iterrows())
    st.markdown(f"<div style='font-size:.82rem;font-weight:600;margin:.8rem 0 .2rem'>Vaste waarden en aannames "
                f"({len(df)})</div><table class='vast'>{rijen}</table>", unsafe_allow_html=True)


def _kop(kaart: int, extra: str = "") -> None:
    kop(*meta(kaart), extra=extra)


def kaart1(r: k1_basis.Resultaat, p, tag) -> None:
    k = kleur(1)
    _kop(1)
    samenvatting(piek_kw(r.P), f"<b>{nl(r.N)}</b> woningen")
    formule("Profiel = woningen × huishoudelijk verbruik per woning op deze dag × verloop over de dag (bruto, zonder "
             f"zon; alle opwek staat in tab {kn(7)})", "P[t] = 4 × N × E × v[t], Σ v = +1")
    t = r.types
    # A · jaarverbruik
    stap(1, "Aantal woningen", nl(r.N), "woningen", tag=tag("buurten"),
         reken=[" + ".join(nl(n) for n in t["woningen"]) + f" = {nl(r.N)} woningen"]
               + [f"{w}: {nl(nu)} nu {'+' if n >= nu else '−'} {nl(abs(n - nu))} {'extra' if n >= nu else 'gesloopt'} = {nl(n)}"
                  for w, nu, n in zip(t["woningtype"], t["nu"], t["woningen"]) if n != nu]
               + ([f"netneutrale woningen: {nl(r.netneutraal)}, geen netbelasting en niet in het totaal"]
                  if r.netneutraal else []),
         uitleg="Som van de woningen per woningtype in de buurt, inclusief de extra woningen (of sloop) uit de zijbalk.",
         bron="CBS (woningen per woningtype per buurt)")
    stap(2, "Netto jaarverbruik", nl(r.e_netto / 1e3), "MWh/jaar",
         tag=tag("buurten", *[f"e_netto_{k}" for k in WONINGTYPEN.values()]),
         reken=[f"{w}: {nl(n)} woningen × {nl(e)} kWh = {nl(n * e / 1e3)} MWh"
                for w, n, e in zip(t["woningtype"], t["woningen"], t["e_netto_kwh_per_woning"])]
               + [f"totaal: {nl(r.e_netto / 1e3)} MWh"],
         uitleg="Per woningtype: aantal woningen × netto verbruik per woning (levering min teruglevering). Het netto "
                "verbruik bevat ook de huidige warmtepompen en het thuisladen van de huidige EV's. Tab "
                f"{kn(3)} rekent alleen de toename; tab {kn(4)} rekent alle EV's, daarom gaat hun thuisladen er in "
                "stap 4 af.",
         bron="Klimaatmonitor (netto levering per woningtype, PC6, 2025) × CBS (woningen per woningtype)")
    stap(3, "Bruto zonopwek huidige panelen per jaar", nl(r.e_zon_bruto / 1e3), "MWh/jaar", tag=tag("buurten"),
         uitleg="Alle opwek van de huidige panelen bij woningen, ook wat de woningen zelf gebruiken. Dit jaargetal is "
                "alleen nodig om van netto naar bruto verbruik te gaan; de opwek zelf (huidig en extra) staat als "
                f"profiel in tab {kn(7)}.",
         bron="Zonnedakje (jaaropwek per pand, alleen woningen)")
    thuis = 100 - p["publiek_aandeel"]
    stap(4, "Bruto huishoudelijk jaarverbruik", nl(r.e_jaar_buurt / 1e3), "MWh/jaar",
         tag=tag("buurten", "ev_e_dag"),
         reken=[f"thuisladen huidige EV's: {nl(r.ev_huidig)} EV's × {nl(p['ev_e_dag'], 1)} kWh × 365 × {nl(thuis)} % "
                f"thuis = {nl(r.e_ev_thuis / 1e3)} MWh",
                f"{nl(r.e_netto / 1e3)} MWh netto + {nl(r.e_zon_bruto / 1e3)} MWh zon − {nl(r.e_ev_thuis / 1e3)} MWh "
                f"thuisladen = {nl(r.e_jaar_buurt / 1e3)} MWh",
                f"per woning: {nl(r.e_jaar_buurt / 1e3)} MWh ÷ {nl(r.N)} woningen = {nl(r.e_jaar)} kWh"],
         uitleg="In het netto verbruik is de zon over het hele jaar al afgetrokken. De volledige bruto opwek komt er "
                "weer bij; zo ontstaat het werkelijke verbruik. De opwek van deze winterdag telt in tab "
                f"{kn(7)} en gaat er pas in de stapeling (tab 9) af. Het thuisladen van de huidige EV's (stand 2025) gaat eraf, omdat tab {kn(4)} "
                "alle EV's rekent met hun eigen laadprofiel; aandeel thuis = 100 % min het aandeel publiek laden.",
         bron=f"stap 2 en 3 · huidige EV's: stand 2025 uit de ElaadNL Outlook scenariotool · laadenergie en aandeel publiek: tab {kn(4)}")
    # B · verbruik op deze dag
    stap(5, "Deel van het jaarverbruik op deze dag", nl(r.d * 100, 3), "%", tag=tag("nedu_e1a"),
         reken=[f"d = {nl(r.d * 100, 3)} % (som van NEDU E1A_AZI_A over 18-02-2025)",
                f"gemiddelde dag: 1 ÷ 365 = {nl(100 / 365, 3)} %",
                f"{nl(r.d * 100, 3)} % ÷ {nl(100 / 365, 3)} % = {nl(r.d * 365, 2)} × een gemiddelde dag"],
         uitleg="NEDU-profiel voor woningen zonder teruglevering, dus zonder zon in het verloop; dat past bij het "
                "bruto jaarverbruik. Aanname: de warmtepompen en EV's in de NEDU-steekproef (2021 tot 2023) zijn zo "
                "weinig dat deze fractie ook voor de buurt geldt.",
         bron="NEDU standaardprofielen elektriciteit 2025 (E1A_AZI_A, 18-02-2025)")
    p_en_checks(r.P / max(r.N, 1), k, r.checks, naam=f"Bruto verbruik per woning over de dag (zonder zon; de opwek staat in tab {kn(7)})",
                eenheid="kW per woning",
                reken=[f"{nl(r.e_jaar)} kWh × {nl(r.d * 100, 3)} % = {nl(r.E, 2)} kWh per woning op deze dag",
                       f"{nl(r.N)} woningen × {nl(r.E, 2)} kWh = {nl(r.e_dag)} kWh",
                       "groei van het huishoudelijk verbruik: het hele profiel schaalt mee (zelfde verloop)"])
    _vast(1)


def kaart3(r: k3_warmtepomp.Resultaat, varianten: dict, p, tag, p_isolatie: float, telt: bool = True,
           jaar: int | None = None) -> None:
    k = kleur(3)
    q_par = ("buurten", "gas_tapwater_koken_m3", "calorische_waarde", "ketelrendement")
    bron_zlt = r.oplossing == "ZLT" and not np.isnan(r.cop_bron)  # ZLT met een bronwarmtepomp in de buurt
    cop_par = {"geen": ("cop_ae",), "all-electric": ("cop_ae",),
               "ZLT": ("t_net_zlt", "cop_zlt_a", "cop_zlt_b")
                      + (("eta_bron", "cop_bron_max") if bron_zlt else ()),
               "MT": (k3_warmtepomp.MT_COP[r.mt_opwek], "mt_gas_pct") if r.mt_opwek in k3_warmtepomp.MT_COP else ()
               }[r.oplossing]
    net = r.oplossing in ("ZLT", "MT")
    _kop(3, extra=("" if telt else f"<b>In {jaar} telt de warmteoplossing niet mee in de stapeling (tab {kn(9)}), alleen "
                            f"in {JAAR_WARMTEOPLOSSING}. Deze tab rekent ter informatie door; nieuwbouw met eigen warmtepomp telt wel mee.</b>"))
    formule("Profiel = aantal woningen × stroom per woning op deze dag × verloop over de dag; "
             "stroom = warmtevraag ÷ COP" + (" + stroom voor de bronwarmtepomp" if bron_zlt else "")
             + (" + pompenergie van het warmtenet" if net else "") + "; plus nieuwbouw en niet-woningen",
             "P[t] = 4 × (N × E + N_nieuw × E_nieuw + E_nw) × v[t], E = Q_ref ÷ COP" + (" + E_bron" if bron_zlt else "")
             + (" + E_pomp" if net else ""))
    samenvatting(piek_kw(r.P), f"<b>{nl(r.N)}</b> woningen die overgaan naar de warmteoplossing",
                 f"<b>{nl(r.N_nieuw)}</b> nieuwbouwwoningen",
                 f"<b>{nl(r.nw_gebouwen)}</b> gebouwen niet-woningen")
    cop = "–" if np.isnan(r.cop) else nl(r.cop, 1)
    stap(1, "Woningen die overgaan naar de warmteoplossing", nl(r.N), "woningen", extra=[("warmteoplossing", r.oplossing)],
         tag=tag("buurten"),
         reken=["geen: 0 woningen"] if r.oplossing == "geen" else
               [f"{nl(r.woningen)} woningen × (100 % − {nl(r.wp_aandeel_huidig)} % met nu al een warmtepomp)"
                + (f" × (100 % − {nl(r.stadswarmte_pct)} % stadswarmte)" if r.stadswarmte_pct else "")
                + f" = {nl(r.N)} woningen"],
         uitleg="Alleen de toename: alle bestaande woningen in de buurt gaan over op de gekozen warmteoplossing, "
                f"behalve de woningen die nu al een warmtepomp hebben. Hun verbruik zit al in tab {kn(1)}. Woningen met "
                "stadswarmte blijven daarop: het profiel van de bestaande woningen gaat × (100 % − het aandeel "
                "stadswarmte). Bij 'geen' "
                f"komen er geen woningen bij. De extra woningen uit tab {kn(1)} tellen hier niet mee; nieuwbouw heeft "
                "een eigen invoer (stap 6).",
         bron="CBS (woningen) · warmteoplossing, huidig aandeel warmtepompen en stadswarmte: invoer zijbalk")
    stap(2, "Warmtevraag per woning per jaar, uit gas", nl(r.q_jaar_gas), "kWh warmte",
         waterval(["gas", "−tapwater en koken", "ruimteverwarming"], [r.gas, -r.gas_tapwater_koken, 0],
                  ["absolute", "relative", "total"], "m³"),
         extra=[("omrekening", f"× {nl(p['calorische_waarde'] * p['ketelrendement'], 2)} kWh warmte per m³ gas")],
         tag=tag(*q_par),
         uitleg="Gasverbruik per woning min een vast gemiddelde voor tapwater en koken, omgerekend naar nuttige warmte "
                "(calorische waarde × ketelrendement). Het gasverbruik per woning is een gewogen gemiddelde voor de "
                "buurt: per woningtype het gemiddelde gasverbruik in de gemeente × het aantal woningen van dat type in "
                "de buurt, opgeteld en gedeeld door alle woningen.",
         bron="Bewerkte data per buurt 1-1-2025 (Klimaatmonitor: gemiddeld gasverbruik per woningtype in de gemeente, "
              "gewogen met de woningen per type in de buurt) · 100 m³ tapwater en koken: projectaanname · calorische waarde: CBS (onderwaarde, 31,65 MJ per m³)")
    stap(3, "Warmtevraag per woning op deze dag", nl(r.q_ref, 1), "kWh warmte",
         tag=tag(*q_par, "t_ref", "t_stookgrens", "gd_jaar"),
         reken=[f"graaddagen: {nl(p['t_stookgrens'])} °C stookgrens − ({nl(p['t_ref'])} °C) = {nl(r.gd_ref, 1)}",
                f"{nl(r.q_jaar)} kWh × {nl(r.gd_ref, 1)} ÷ {nl(p['gd_jaar'])} graaddagen × (100 % − {nl(p_isolatie)} % "
                f"isolatie) = {nl(r.q_ref, 1)} kWh",
                f"{nl(r.q_ref, 1)} kWh ÷ ({nl(r.q_jaar)} kWh ÷ 365) = "
                + (f"{nl(r.q_ref * 365 / r.q_jaar, 2)} × een gemiddelde dag" if r.q_jaar else "–")],
         uitleg="Jaarlijkse warmtevraag × graaddagen van deze dag ÷ graaddagen per jaar, minus isolatie. We nemen een "
                f"constante buitentemperatuur van {nl(p['t_ref'])} °C aan voor deze dag.",
         bron="aanname (buitentemperatuur) · KNMI station 215 (graaddagen 2025) · isolatie: invoer zijbalk")
    wn = r.oplossing in ("ZLT", "MT")
    stap(4, "Verloop over de dag: vlak", None,
         lijn({"verloop": _pct(r.v)}, [k], VERLOOP, fmt=".2f"),
         extra=[("elk kwartier", f"{nl(r.v[0] * 100, 2)} % van de dag"),
                ("piek", f"{nl(_piek_per_eenheid(r.E, r.v), 2)} kW per woning")],
         uitleg=("Voor warmtenetten nemen we voorlopig een constant verloop aan. Mogelijke bron voor een profiel: "
                 "meetdata van warmtenetten of van de Installatiemonitor (RVO/BDH; nu alleen dagwaarden gepubliceerd)."
                 if wn else
                 "De warmtepompen draaien op deze koude dag gelijkmatig over de dag: met buffering in woning en "
                 "installatie valt er geen ochtendpiek."),
         bron="aanname (constant)" if wn else "onderbouwing samen met Heat Geek (november 2026)")
    extra6 = []
    if not np.isnan(r.cop):
        naam6 = {"ZLT": "booster", "MT": "collectieve warmtepomp"}.get(r.oplossing, "warmtepomp")
        extra6.append((naam6, f"{nl(r.e_warmtepomp, 2)} kWh (COP {nl(r.cop, 2)})"))
    if bron_zlt:
        extra6.append((f"bronwarmtepomp ({r.zlt_bron})", f"{nl(r.e_bron, 2)} kWh (COP {nl(r.cop_bron, 2)})"))
    if net:
        extra6.append(("pompen warmtenet", f"{nl(r.e_pomp, 2)} kWh ({nl(p['pomp_w_woning'])} W × 24 uur)"
                       if r.pomp_invoer == "per woning" else
                       f"{nl(r.e_pomp, 2)} kWh (totaal {nl(r.e_pomp * r.N / 24)} kW voor de buurt, "
                       f"verdeeld over {nl(r.N)} woningen)"))
    extra6.append(("piek", f"{nl(_piek_per_eenheid(r.E, r.v), 2)} kW per woning"))
    reken6 = None
    if bron_zlt:
        q_net = r.q_ref * (1 - 1 / r.cop) + r.q_verlies
        t_bron = p["t_bron_zlt"]
        reken6 = [f"booster: {nl(r.q_ref, 1)} kWh warmte ÷ COP {nl(r.cop, 2)} = {nl(r.e_warmtepomp, 2)} kWh stroom",
                  f"warmte uit het net: {nl(r.q_ref, 1)} kWh × (1 − 1 ÷ {nl(r.cop, 2)}) + {nl(r.q_verlies, 1)} kWh "
                  f"netverlies = {nl(q_net, 1)} kWh",
                  f"bronwarmtepomp ({nl(t_bron)} °C naar {nl(p['t_net_zlt'])} °C): {nl(p['eta_bron'] * 100)} % × "
                  f"{nl(p['t_net_zlt'] + 273.15, 1)} K ÷ {nl(max(p['t_net_zlt'] - t_bron, 0), 1)} K, begrensd op "
                  f"{nl(p['cop_bron_max'], 1)} = COP {nl(r.cop_bron, 2)}",
                  f"{nl(q_net, 1)} kWh ÷ COP {nl(r.cop_bron, 2)} = {nl(r.e_bron, 2)} kWh stroom"]
    if r.oplossing == "MT" and r.mt_opwek in k3_warmtepomp.MT_COP:
        g, piek = r.gas_pct, r.piek_warmte_kw
        q_mt = r.q_ref + r.q_verlies
        reken6 = [f"warmte per woning: {nl(r.q_ref, 1)} kWh + {nl(r.q_verlies, 1)} kWh netverlies "
                  f"({nl(p['netverlies_mt_gj'], 1)} GJ per jaar ÷ 365) = {nl(q_mt, 1)} kWh",
                  f"piekvraag warmte: {nl(r.N)} woningen × {nl(q_mt, 1)} kWh ÷ 24 uur = {nl(piek)} kW warmte",
                  f"piek- en backupvoorziening (gas): {nl(piek)} kW × {nl(g)} % = {nl(piek * g / 100)} kW warmte",
                  f"collectieve warmtepomp: {nl(piek)} kW × {nl(100 - g)} % = {nl(piek * (100 - g) / 100)} kW warmte "
                  f"÷ COP {nl(r.cop, 1)} = {nl(piek * (100 - g) / 100 / r.cop)} kW stroom",
                  f"per woning: {nl(q_mt, 1)} kWh × {nl(100 - g)} % ÷ COP {nl(r.cop, 1)} = {nl(r.e_warmtepomp, 2)} kWh"]
    stap(5, "Stroom per woning op deze dag", nl(r.E, 2), "kWh per woning", extra=extra6, reken=reken6,
         tag=tag(*cop_par, "pomp_w_woning", "netverlies_mt_gj" if r.oplossing == "MT" else "netverlies_zlt_gj", *q_par)
         if net else tag(*cop_par, *q_par),
         uitleg={"geen": "Warmtevraag op deze dag ÷ één COP voor de hele dag, als all-electric.",
                 "all-electric": "Warmtevraag op deze dag ÷ één COP voor de hele dag.",
                 "ZLT": f"De booster tilt het water van het warmtenet ({nl(p['t_net_zlt'])} °C) op: warmtevraag ÷ COP. "
                        "De COP hangt lineair af van de nettemperatuur (vaste term + per graad × temperatuur); later "
                        "beter: Carnot × rendement met de aanvoertemperatuur in de woning. "
                        + ("De rest van de warmte komt uit het net; de centrale bronwarmtepomp haalt die uit de bron "
                           f"({r.zlt_bron}, bronwater {nl(p['t_bron_zlt'])} °C) en tilt hem naar de nettemperatuur, plus het leidingverlies van het net "
                           "(vast per woning). COP = rendement × Carnot "
                           "(T_net ÷ (T_net − T_bron)), begrensd op een maximum; een hogere nettemperatuur geeft een "
                           "betere booster maar een slechtere bronwarmtepomp. Ondiepe geothermie is in de praktijk "
                           "beperkt beschikbaar. " if bron_zlt else
                           "De bron ligt buiten de buurt: de stroom voor de bron telt niet mee. ")
                        + "Daarbij een vast pompvermogen (per woning of als totaal voor de buurt), los van de "
                          "warmtevraag.",
                 "MT": "Geen warmtepomp per woning. Warmteproductie is buiten de buurt: alleen een vast "
                       "pompvermogen (per woning of als totaal voor de buurt)." if r.mt_opwek not in k3_warmtepomp.MT_COP
                       else "Een collectieve warmtepomp brengt de warmte op 70 °C (één systeem-COP). Een gasgestuurde "
                            "piek- en backupvoorziening vangt een instelbaar deel van de piekvraag op; de warmtepomp "
                            "levert de rest. De warmtevraag is op deze koude dag constant genomen (buffering in het "
                            "net), dus het deel van de piek is ook het deel van de energie. Daarbij een vast "
                            "pompvermogen. De collectieve warmtepomp levert ook het leidingverlies van het net in de "
                            "buurt: een vaste hoeveelheid warmte per woning, los van de warmtevraag."}[r.oplossing],
         bron={"geen": "stap 3 · COP: bron open", "all-electric": "stap 3 · COP: bron open",
               "ZLT": "stap 3 · nettemperatuur: projectaanname 25 °C · warmtebron: invoer zijbalk · COP-lijn, "
                      "bronwarmtepomp (brontemperatuur, rendement): bron open · pompvermogen: simulatiesheet gemeente Oegstgeest · "
                      "netverlies: PBL Startanalyse 2025",
               "MT": "stap 3 · warmteproductie en aandeel gas: invoer zijbalk · systeem-COP: aanname · "
                     "pompvermogen: simulatiesheet gemeente Oegstgeest · netverlies: PBL Startanalyse 2025"}[r.oplossing])
    vergelijk = {o: v for o, v in varianten.items() if o != "geen"}  # "geen": geen extra woningen
    onderdelen = {  # vlak verloop, dus vermogen = energie per dag ÷ 24 uur
        "warmtepomp, booster of collectieve warmtepomp": [v.e_warmtepomp / 24 for v in vergelijk.values()],
        "bronwarmtepomp (ZLT)": [v.e_bron / 24 for v in vergelijk.values()],
        "pompen warmtenet": [v.e_pomp / 24 for v in vergelijk.values()]}
    stap(6, "Nieuwbouwwoningen met eigen warmtepomp", nl(r.N_nieuw), "woningen", tag=tag("q_nieuwbouw", "cop_ae", "gd_jaar"),
         extra=[("stroom per woning", f"{nl(r.E_nieuw, 1)} kWh op deze dag"),
                ("vermogen per woning", f"{nl(r.E_nieuw / 24, 2)} kW, vlak")],
         reken=[f"{nl(p['q_nieuwbouw'])} kWh × {nl(r.gd_ref, 1)} ÷ {nl(p['gd_jaar'])} graaddagen = "
                f"{nl(r.q_nieuw_ref, 1)} kWh warmte op deze dag",
                f"{nl(r.q_nieuw_ref, 1)} kWh ÷ COP {nl(p['cop_ae'], 1)} = {nl(r.E_nieuw, 1)} kWh stroom per woning",
                f"{nl(r.N_nieuw)} woningen × {nl(r.E_nieuw, 1)} kWh = {nl(r.N_nieuw * r.E_nieuw)} kWh"],
         uitleg="Los van de gekozen warmteoplossing: elke nieuwbouwwoning krijgt een eigen warmtepomp (COP van "
                "all-electric) en een warmtevraag op het niveau van netbewuste nieuwbouw (alleen ruimteverwarming, "
                "zoals bij de bestaande woningen). Geen isolatiereductie: nieuwbouw is al goed geïsoleerd. Vlak verloop.",
         bron="beste inschatting voor netbewuste nieuwbouw (BENG-niveau), nog te onderbouwen · KNMI station 215 "
              "(graaddagen) · aantal: invoer zijbalk")
    nw = r.oplossing != "geen"
    reken_nw = [f"warmte per jaar: {nl(r.nw_gas)} m³ gas × {nl(p['nw_aandeel_rv'])} % ruimteverwarming × "
                f"{nl(p['calorische_waarde'] * p['ketelrendement'], 2)} kWh per m³ = {nl(r.nw_q_jaar)} kWh",
                f"op deze dag: {nl(r.nw_q_jaar)} kWh × {nl(r.gd_ref, 1)} ÷ {nl(p['gd_jaar'])} graaddagen = "
                f"{nl(r.nw_q_ref)} kWh warmte"]
    if nw and r.oplossing == "MT" and r.mt_opwek in k3_warmtepomp.MT_COP:
        q_nw_mt = r.nw_q_ref + r.nw_gebouwen * r.q_verlies
        reken_nw.append(f"collectieve warmtepomp: ({nl(r.nw_q_ref)} kWh + {nl(r.nw_gebouwen)} gebouwen × "
                        f"{nl(r.q_verlies, 1)} kWh netverlies) × {nl(100 - r.gas_pct)} % ÷ COP {nl(r.cop, 1)} = "
                        f"{nl(r.nw_e_warmtepomp)} kWh stroom ({nl(q_nw_mt)} kWh warmte)")
    elif nw and not np.isnan(r.cop):
        naam_nw = {"ZLT": "boosters"}.get(r.oplossing, "warmtepompen")
        reken_nw.append(f"{naam_nw}: {nl(r.nw_q_ref)} kWh ÷ COP {nl(r.cop, 2)} = {nl(r.nw_e_warmtepomp)} kWh stroom")
    if nw and bron_zlt:
        reken_nw.append(f"bronwarmtepomp: ({nl(r.nw_q_ref)} kWh × (1 − 1 ÷ {nl(r.cop, 2)}) + {nl(r.nw_gebouwen)} gebouwen × "
                        f"{nl(r.q_verlies, 1)} kWh netverlies) ÷ COP {nl(r.cop_bron, 2)} = {nl(r.nw_e_bron)} kWh stroom")
    if nw and net:
        reken_nw.append(f"pompen warmtenet: {nl(r.nw_gebouwen)} gebouwen × {nl(p['pomp_w_woning'])} W × 24 uur = "
                        f"{nl(r.nw_e_pomp)} kWh" if r.pomp_invoer == "per woning" else
                        "pompen warmtenet: het opgegeven totaal voor de buurt dekt ook de niet-woningen")
    reken_nw.append(f"totaal: {nl(r.nw_E)} kWh stroom ÷ 24 uur = {nl(r.nw_E / 24)} kW, vlak" if nw else
                    "geen: de niet-woningen gaan niet over, 0 kWh stroom")
    stap(7, "Niet-woningen: stroom op deze dag", nl(r.nw_E), "kWh voor de buurt",
         extra=[("gebouwen", nl(r.nw_gebouwen if nw else 0)), ("gas per jaar", f"{nl(r.nw_gas)} m³"),
                ("vermogen", f"{nl(r.nw_E / 24)} kW, vlak")],
         reken=reken_nw,
         tag=tag("niet_woningen", "nw_aandeel_rv", "calorische_waarde", "ketelrendement", "gd_jaar", *cop_par,
                 *(("pomp_w_woning", "netverlies_mt_gj" if r.oplossing == "MT" else "netverlies_zlt_gj") if net else ())),
         uitleg="Alle niet-woningen in de buurt (kantoren, winkels, scholen, zorg, sport, bedrijven) gaan over op de "
                "warmteoplossing van de buurt, met dezelfde COP als de woningen. We rekenen vanuit het huidige "
                "gasverbruik: gebouwen met stadswarmte of een warmtepomp gebruiken geen gas en tellen dus al niet mee. "
                "Van het gas is een vast deel ruimteverwarming; de rest (tapwater, koken, proces) blijft buiten "
                "beschouwing. Geen isolatiereductie. Bij een warmtenet tellen netverlies en pompvermogen per gebouw, "
                "zoals per woning. Vlak verloop, zoals bij de woningen.",
         bron="Bewerkte data per buurt 1-1-2025: gas niet-woningen per buurt (32 TJ publiek en 51 TJ commercieel, opdrachtgever 2025, verdeeld naar m² BVO per gebouwtype) · aantal gebouwen: bebouwingsbestand gemeente · aandeel ruimteverwarming: aanname · KNMI station 215 (graaddagen) · COP, netverlies en pompvermogen: zoals stap 5")
    stap(8, "Warmteoplossingen naast elkaar: vermogen per woning", None, kern=True,
         fig=staven_gestapeld(vergelijk, onderdelen, [k, KLEUR[0], MUTED], "kW per woning"),
         extra=[(o, f"{nl(_piek_per_eenheid(v.E, v.v), 2)} kW per woning; in de buurt {nl((v.P - _nw(v)).max())} kW "
                    f"woningen en {nl(_nw(v).max())} kW niet-woningen") for o, v in vergelijk.items()],
         tag=tag("t_ref", *q_par, "cop_ae", "cop_zlt_a", "cop_zlt_b", "eta_bron",
                 "cop_bron_max", "cop_mt_wp", "pomp_w_woning", "netverlies_mt_gj", "netverlies_zlt_gj"),
         uitleg="Dezelfde bestaande woning bij elke warmteoplossing, opgebouwd uit de onderdelen. Alle verlopen zijn vlak, dus "
                "het vermogen is de hele dag gelijk. ZLT en MT met de gekozen bron of warmteproductie; 'geen' staat er "
                "niet bij (geen extra woningen).",
         bron="stappen 1 tot en met 5, voor elke warmteoplossing")
    # per woning (genormaliseerd); zonder extra woningen ("geen") blijft het 0
    per_woning = {"bestaande woning": r.P_bestaand / r.N if r.N > 0 else r.P_bestaand}
    if r.N_nieuw > 0:
        per_woning["nieuwbouwwoning"] = 4 * r.E_nieuw * r.v
    p_en_checks(per_woning["bestaande woning"], k, r.checks, naam="Profiel per woning", eenheid="kW per woning",
                fig=lijn(per_woning, [k, KLEUR[0]], "kW per woning", H_GROOT, fmt=",.2f", vlak=len(per_woning) == 1))
    _vast(3)


def kaart4(r: k4_laden_auto.Resultaat, p, tag, scenario: str, jaar: int) -> None:
    k = kleur(4)
    _kop(4)
    samenvatting(piek_kw(r.P), f"<b>{nl(r.N)}</b> elektrische auto's")
    formule("Profiel = aantal elektrische auto's × laadenergie per auto op deze dag × laadverloop over de dag; het verloop mengt vier "
             "profielen (thuis of publiek, standaard of slim). 95 %-grens is bepaald op basis "
             "van het totale aantal laadpunten in de buurt (laadenergie ÷ energie per laadpunt)",
             "P[t] = 4 × N × E × v[t], v = Σ w × v_profiel; P95[t] = P[t] + Σ w × opslag_profiel[t]")
    stap(1, "Elektrische auto's in de buurt", nl(r.N), "auto's", tag=tag("buurten"),
         reken=[f"prognose {scenario}, {jaar}: {nl(r.N)} EV's"],
         uitleg="Het totale aantal elektrische personenauto's in de buurt volgens de gekozen prognose (zijbalk: laag, "
                f"middel of hoog). Het thuisladen van de huidige EV's haalt tab {kn(1)} van het netto verbruik af, "
                "zodat het niet dubbel telt. Het zichtjaar (zijbalk) kiest de prognosekolom en de standaardwaarden van de invoer.",
         bron="ElaadNL Outlook scenariotool (prognose per buurt, scenario's laag, middel en hoog)")
    e_tot = r.N * r.E
    stap(2, "Laadenergie op deze dag", nl(e_tot), "kWh", tag=tag("ev_e_dag"),
         reken=[f"{nl(r.N)} auto's × {nl(r.E, 1)} kWh = {nl(e_tot)} kWh",
                f"publiek: {nl(e_tot)} kWh × {nl(r.q * 100)} % = {nl(e_tot * r.q)} kWh",
                f"thuis: {nl(e_tot)} kWh × {nl(100 - r.q * 100)} % = {nl(e_tot * (1 - r.q))} kWh"],
         uitleg="Aantal elektrische auto's × laadenergie per auto per dag. Daarin zit ook laden bij het werk en "
                "snelladen. Auto's uit de buurt laden soms elders, en auto's van elders laden soms hier; we nemen aan "
                "dat dit ongeveer tegen elkaar wegvalt. Verdeeld met het aandeel publiek laden (zijbalk).",
         bron="laadenergie: ElaadNL Outlook Personenauto's, Update 2024 (2.880 kWh per auto per jaar in 2035, 7,9 kWh "
              "per dag, inclusief laden bij werk en snelladen; afgerond 8 kWh) · aandeel publiek: invoer zijbalk")
    g = {n: w * 100 for n, w in r.gewichten.items()}
    q, at, ap = r.q * 100, r.a_thuis * 100, r.a_publiek * 100
    stap(3, "Laadverloop: vier profielen en het mengsel", _hoogste(r.v), "hoogste kwartier",
         lijn({**{n: _pct(vv) for n, vv in r.vormen.items()}, "mengsel": _pct(r.v)},
              [KLEUR[0], KLEUR[1], KLEUR[2], KLEUR[3], MUTED], VERLOOP, fmt=".2f"),
         reken=[f"thuis standaard: (100 % − {nl(q)} %) × (100 % − {nl(at)} %) = {nl(g['thuis standaard'])} %",
                f"thuis slim: (100 % − {nl(q)} %) × {nl(at)} % = {nl(g['thuis slim'])} %",
                f"publiek standaard: {nl(q)} % × (100 % − {nl(ap)} %) = {nl(g['publiek standaard'])} %",
                f"publiek slim: {nl(q)} % × {nl(ap)} % = {nl(g['publiek slim'])} %"],
         tag=tag(*k4_laden_auto.KOLOM.values()),
         uitleg="Het mengsel weegt de vier profielen met het aandeel publiek laden en het aandeel slim laden per "
                "locatie. Hoe we aan de profielen komen: ElaadNL heeft per laadpunt profielen gegenereerd voor 2025 (50 "
                "thuislaadpunten, 100 publieke laadpunten, standaard en slim). Per kwartier nemen we het gemiddelde "
                "over alle laadpunten en de 261 werkdagen van 2025 en schalen dat tot een vorm van 100 %. Slim "
                "thuisladen is een aanname: vlak tussen 01:00 en 06:00.",
         bron="ElaadNL gegenereerde laadpuntprofielen 2025 (indicatief) · slim thuis: aanname · aandelen: invoer zijbalk")
    pub = r.laadpunten["publiek standaard"] + r.laadpunten["publiek slim"]
    stap(4, "Publieke laadpunten in de buurt (ter info)", nl(pub), "laadpunten", tag=tag("ev_ongestuurd_publiek", "ev_slim_publiek"),
         reken=[f"standaard: {nl(e_tot * r.gewichten['publiek standaard'])} kWh ÷ "
                f"{nl(r.e_punt['publiek standaard'], 1)} kWh per laadpunt = {nl(r.laadpunten['publiek standaard'], 1)}",
                f"slim: {nl(e_tot * r.gewichten['publiek slim'])} kWh ÷ {nl(r.e_punt['publiek slim'], 1)} kWh per "
                f"laadpunt = {nl(r.laadpunten['publiek slim'], 1)}"],
         uitleg="Hoeveel publieke laadpunten de publieke laadenergie vraagt, als elk laadpunt laadt zoals een "
                "gemiddeld ElaadNL-laadpunt op een werkdag. Een publiek laadpunt bedient meerdere auto's.",
         bron="ElaadNL gegenereerde laadpuntprofielen 2025 (energie per laadpunt per werkdag)")
    i, j = int(np.argmax(r.P)), int(np.argmax(r.P95))
    stap(5, "Gelijktijdigheid: 95 %-grens", nl(r.P95[j]), "kW", tag=tag(*[f"{c}_sd" for c in k4_laden_auto.KOLOM.values()]),
         fig=lijn({"verwacht": r.P, "95 %-grens": r.P95}, [k, k], "kW", fmt=",.0f", stippel=("95 %-grens",)),
         reken=[f"verwacht: {nl(r.P[i])} kW om {TIJD[i]}"]
               + [f"opslag {n} om {TIJD[j]}: {nl(r.opslag[n][j])} kW bij 100 % × {nl(r.gewichten[n] * 100)} % = "
                  f"{nl(r.opslag[n][j] * r.gewichten[n])} kW" for n in r.opslag if r.gewichten[n] > 0]
               + [f"95 %-grens: {nl(r.P[j])} kW + {nl(r.P95[j] - r.P[j])} kW opslag = {nl(r.P95[j])} kW om {TIJD[j]}"],
         uitleg="Elk laadpunt laadt anders; met weinig laadpunten valt de piek daardoor vaker hoger uit dan het "
                "gemiddelde. Per profiel bepalen we de opslag boven het gemiddelde als alle laadenergie dat profiel zou "
                "volgen: 1,645 × √(aantal laadpunten) × de spreiding per laadpunt uit de ElaadNL-data, met aantal "
                "laadpunten = laadenergie ÷ energie per laadpunt. De opslag van het mengsel is de som van die opslagen "
                "× het aandeel van elk profiel (zijbalk). Bij 100 % van één profiel is dat precies de 95 %-grens van "
                "dat profiel; bij een mix ligt de grens iets te hoog, alsof alle profielen tegelijk hun bovengrens "
                "halen. Slim thuis heeft geen spreiding (aanname).",
         bron="ElaadNL gegenereerde laadpuntprofielen 2025 (spreiding per laadpunt over laadpunten en werkdagen)")
    p_en_checks(r.P, k, r.checks,
                fig=lijn({"verwacht": r.P, "95 %-grens": r.P95}, [k, k], "kW", H_GROOT, fmt=",.1f", stippel=("95 %-grens",)))
    _vast(4)


def kaart7(r: k7_zon.Resultaat, p, tag) -> None:
    k = kleur(7)
    _kop(7)
    samenvatting(piek_kw(r.P, laagste=True), f"<b>{nl(r.N / p['zon_opbrengst'])} kWp</b>")
    formule("Profiel = (huidige + extra opwek, op woningen en niet-woningen) × deel van de jaaropwek op deze dag × "
             "verloop over de dag (negatief: opwek)",
             "P[t] = 4 × N × E × v[t], Σ v = −1")
    d = r.delen
    stap(1, "Jaaropwek zon in de buurt", nl(r.N / 1e3), "MWh/jaar", tag=tag("buurten", "zon_benutting_woningen_pct", "zon_benutting_overig_pct"),
         extra=[(n, f"{nl(e / 1e3)} MWh") for n, e in d.items()],
         reken=[*(f"extra {s}: {nl(r.potentie[s] / 1e3)} MWh resterende potentie × {nl(r.benutting[s])} % = "
                  f"{nl(d['extra ' + s] / 1e3)} MWh" for s in r.potentie),
                " + ".join(nl(e / 1e3) for e in d.values()) + f" = {nl(r.N / 1e3)} MWh"],
         uitleg="Alle zon in de buurt op één plek. De huidige opwek op woningen en op niet-woningen (overige daken) is "
                "een vaste basis uit de data. Extra is een deel van de resterende dakpotentie, apart voor woningen en "
                f"niet-woningen (benutting in de zijbalk, 0 tot 50 %). Tab {kn(1)} (woningen) en tab {kn(6)} "
                "(bedrijven) bevatten alleen verbruik.",
         bron="Zonnedakje (jaaropwek huidige panelen bij woningen en op overige daken) · Bewerkte data per buurt "
              "1-1-2025 (mogelijkheid extra pv bij woningen en bij niet-woningen) · benutting: invoer zijbalk")
    stap(2, "Deel van de jaaropwek op deze dag", nl(r.E * 100, 3), "%",
         lijn({"instraling": r.I}, [k], "W/m²", fmt=",.0f"), tag=tag("I", "i_jaar"),
         reken=[f"{nl(r.i_ref, 2)} kWh/m² ÷ {nl(p['i_jaar'])} kWh/m² = {nl(r.E * 100, 3)} %",
                f"{nl(r.E * 100, 3)} % ÷ {nl(100 / 365, 3)} % = {nl(r.E * 365, 2)} × een gemiddelde dag"],
         uitleg="Instraling op deze dag ÷ instraling per jaar (KNMI, horizontaal vlak).",
         bron="KNMI station 215 (instraling 18-02-2025; instraling per jaar)")
    i_zon = int(np.argmin(r.P))
    stap(3, "Opwek op deze dag", nl(r.N * r.E), "kWh", tag=tag("buurten", "I"), kern=True,
         fig=gestapeld(r.P_delen, KLEUR[:len(r.P_delen)], totaal=r.P),
         reken=[*(f"{n}: {nl(e / 1e3)} MWh × {nl(r.E * 100, 3)} % = {nl(e * r.E)} kWh" for n, e in r.delen.items()),
                f"totaal: {nl(r.N / 1e3)} MWh × {nl(r.E * 100, 3)} % = {nl(r.N * r.E)} kWh",
                *([f"meeste opwek {TIJD[i_zon]}: {nl(-r.P[i_zon])} kW"] if r.P[i_zon] < 0 else [])],
         uitleg="Het verloop volgt de gemeten instraling per uur (de vier kwartieren van een uur krijgen dezelfde waarde); negatief omdat het opwek is. Alle panelen "
                "volgen hetzelfde verloop (aanname: geen verschil in ligging).",
         bron="KNMI station 215 (instraling per uur, 18-02-2025)")
    p_en_checks(r.P, k, r.checks)
    _vast(7)


def _type_a(nr_kleur: int, r, zin: str, symbolen: str, n_titel: str, n_eenheid: str, n_uitleg: str, e_titel: str,
            e_eenheid: str, e_uitleg: str, v_uitleg: str, basis_label: str, basis_n: float, e_par: str, v_naam: str,
            n_tag, tag, bronnen: tuple[str, str, str]) -> None:
    """Eenvoudig profiel met dagwaarde: aantal, energie per stuk, verloop, profiel en checks."""
    k = kleur(nr_kleur)
    formule(zin, symbolen)
    stap(1, n_titel, nl(r.N), n_eenheid, tag=tag(*n_tag),
         reken=[f"{nl(basis_n)} {basis_label.lower()} × {nl(r.N / basis_n * 100 if basis_n else 0)} % = {nl(r.N)} {n_eenheid}"],
         uitleg=n_uitleg, bron=bronnen[0])
    stap(2, e_titel, nl(r.E, 2), e_eenheid, extra=[("× 365", f"{nl(r.E * 365)} kWh per jaar")],
         tag=tag(e_par), uitleg=e_uitleg, bron=bronnen[1])
    stap(3, "Verloop over de dag", _hoogste(r.v), "hoogste kwartier",
         lijn({"verloop": _pct(r.v)}, [k], VERLOOP, fmt=".2f"),
         extra=[("piek", f"{nl(_piek_per_eenheid(r.E, r.v), 2)} kW per {n_eenheid.split()[0].rstrip('s')}")],
         tag=tag(v_naam), uitleg=v_uitleg, bron=bronnen[2])
    eenheid = n_eenheid.split()[0].rstrip("s")  # bijv. huishouden
    p_en_checks(4 * r.E * np.asarray(r.v), k, r.checks, naam=f"Profiel per {eenheid}", eenheid=f"kW per {eenheid}")


def kaart2(r: k2_koken.Resultaat, tag) -> None:
    _kop(2)
    samenvatting(piek_kw(r.P), f"<b>{nl(r.N)}</b> extra huishoudens met elektrisch koken")
    _type_a(2, r, "Profiel = extra elektrisch kokende huishoudens × kookenergie per huishouden × verloop over de dag",
            "P[t] = 4 × N × E × v[t]",
            "Extra huishoudens met elektrisch koken", "huishoudens",
            f"Huishoudens × extra aandeel elektrisch koken (% van alle huishoudens, bovenop nu). Huidig elektrisch "
            f"koken zit al in tab {kn(1)}.",
            "Kookenergie per huishouden op deze dag", "kWh per huishouden",
            "200 kWh per jaar voor elektrisch koken ÷ 365. Koken verschilt nauwelijks per seizoen, dus het "
            "jaargemiddelde geldt ook voor een winterwerkdag.",
            "Kookprofiel van een groep huishoudens op een winterwerkdag; de gelijktijdigheid zit in het verloop. Hoe we "
            "eraan komen: de RAMP-kookprofielen voor Nederland (gesimuleerd met Nederlandse maaltijdtijden), "
            "gemiddeld over de werkdagen van december tot en met februari, omgezet van UTC naar wintertijd. RAMP "
            "neemt Italiaans kookgedrag over met elke dag een warme lunch; die middagpiek hebben we verlaagd tot "
            "12,5 % van de dag (aanname).",
            "Huishoudens", r.huishoudens, "koken_e_dag", "koken", ("buurten", "koken_penetratie_groei"), tag,
            ("woningen per buurt (aantal huishoudens = aantal woningen) · extra aandeel: invoer zijbalk",
             "ECN-notitie ECN-N--14-024 (ECN voor RVO, 2014): 211 kWh per jaar · Milieu Centraal: inductie 175 kWh per "
             "jaar · afgerond 200 kWh per jaar",
             "RAMP-kookprofielen NL (Lombardi en Pickering, TU Delft/ETH, Zenodo 6579421, 2022) · middagpiek: aanname"))
    _vast(2)


def kaart5(r: k5_logistiek.Resultaat, p, tag, totaal: dict, jaar: int) -> None:
    """totaal: aantal voertuigen per type in het zichtjaar (de berekening gebruikt alleen de toename t.o.v. 2025)."""
    kl = r.klassen
    kleuren = KLEUR[:len(kl)]
    _kop(5)
    samenvatting(piek_kw(r.P), *(f"<b>{nl(k.N)}</b> extra {n.lower()}{'s' if n.endswith('truck') else 'sen'}" for n, k in kl.items()))
    formule("Profiel = per voertuigtype: aantal elektrische voertuigen × laadenergie per voertuig × verloop over de dag",
             "P[t] = Σ 4 × N × E × v[t]")
    stap(1, "Extra elektrische voertuigen", nl(sum(k.N for k in kl.values())), "voertuigen", tag=tag("buurten"),
         extra=[(n, nl(k.N)) for n, k in kl.items()],
         uitleg="Alleen de toename: de prognose van het gekozen logistiek-scenario en zichtjaar min het aantal in 2025, apart voor "
                "e-bestelbussen en e-trucks. Wat "
                f"nu al bij bedrijven laadt, zit in het verbruik van tab {kn(6)}.",
         bron="ElaadNL Outlook scenariotool: elektrische bestelauto's en trucks per scenario en jaar")
    stap(2, "Laadenergie per voertuig per dag", None, tag=tag("log_e_dag_bestel", "log_e_dag_truck"),
         reken=[f"{n}: {nl(k.N, 1)} voertuigen × {nl(k.E, 1)} kWh = {nl(k.N * k.E)} kWh" for n, k in kl.items()],
         uitleg="Gemiddelde laadenergie per voertuigtype op een werkdag: jaarkilometrage × verbruik per km ÷ 261 "
                "werkdagen. We wijzen alle laadenergie van deze voertuigen toe aan de buurt, ook wat ze in werkelijkheid "
                "onderweg of bij een verzorgingsplaats laden.",
         bron="ElaadNL Outlook Logistiek 2025Q1, bijlage: bestelbus 20.275 km × 0,3 kWh/km, truck 68.698 km × "
              "1,1 kWh/km, ÷ 261 werkdagen")
    stap(3, "Laadprofiel per type", None,
         tag=tag("logistiek_bestel", "logistiek_truck", "logistiek_bestel_slim", "logistiek_truck_slim",
                 "slim_log"),
         reken=[f"{n}: {nl(k.slim * 100)} % slim, {nl((1 - k.slim) * 100)} % ongestuurd; "
                f"piek {nl(_piek_per_eenheid(k.E, k.v), 2)} kW per voertuig" for n, k in kl.items()],
         uitleg="Verloop van de laadenergie over de dag, gesimuleerd met ElaadNL en gladgemaakt over een uur. "
                "Bestelbussen laden op het werk, vooral in de ochtend (piek rond 09:30); slim laden is hier gelijk aan "
                "ongestuurd, omdat dat al buiten de avondpiek valt. Voor trucks volgt ongestuurd laden het "
                "laadpatroon van een verzorgingsplaats (vooral overdag) en slim laden dat van een depot ('s avonds en "
                "'s nachts, piek rond 22:30); de energie telt in beide gevallen in de buurt. Het aandeel slim laden "
                "stel je in de zijbalk in, voor bestelbussen en trucks samen.",
         bron="ElaadNL Charging Profile Generator (simulatie 2025, 100 laadpunten per profiel, gemiddelde over de "
              "werkdagen): bestelbus op het werk; truck ongestuurd op een verzorgingsplaats, slim op het depot")
    # per voertuig (genormaliseerd): het laadprofiel is ook te zien als er (nog) geen extra voertuigen zijn
    p_en_checks(r.P, kleur(5), r.checks, naam="Laadprofiel per voertuig",
                fig=lijn({n: 4 * k.E * k.v for n, k in kl.items()}, kleuren, "kW per voertuig", H_GROOT, fmt=",.1f"))
    _vast(5)


def kaart6(r: k6_mkb.Resultaat, p, tag) -> None:
    df = r.sectoren
    verbruik = df[df["teken"] > 0]
    _kop(6)
    samenvatting(piek_kw(r.P_tot), f"<b>{nl(verbruik['e_jaar'].sum() / 1e3)} MWh/jaar</b>")
    formule("Profiel = per bedrijfstak: jaarverbruik in de buurt ÷ werkdagen, vlak over de dag (alleen verbruik; de zon "
             f"van bedrijven staat in tab {kn(7)})", "P[t] = Σ 4 × E_s × v_s[t], E_s = E_gemeente,s ÷ buurten ÷ werkdagen")
    stap(1, "Jaarverbruik per bedrijfstak in de buurt", nl(verbruik["e_jaar"].sum() / 1e3), "MWh/jaar",
         tag=tag("bedrijfstakken", "buurten_gemeente", "groei_niet_huish"),
         reken=[f"{r.sector}: {nl(r.e_gemeente / 1e3)} MWh ÷ {nl(p['buurten_gemeente'])} buurten = {nl(r.e_jaar / 1e3)} MWh"
                for r in verbruik.itertuples()],
         uitleg="Verbruik per bedrijfstak voor de hele gemeente, voorlopig gelijk verdeeld over de buurten (elke buurt "
                "evenveel). Groei is een invoer in MWh per jaar voor de gemeente en wordt op dezelfde manier verdeeld.",
         bron="Dashboard energieverbruik Oegstgeest 2024: diensten 79 TJ = 21,9 GWh, industrie 14 miljoen kWh; gelijk aan CBS StatLine 82538NED, 2024 (diensten = SBI G tot en met S, industrie = A, C, E en F) · CBS wijk- en buurtkaart 2025 "
              "(15 buurten) · groei: invoer zijbalk")
    stap(2, "Verbruik op deze dag", nl(verbruik["E"].sum()), "kWh",
         tag=tag("bedrijfstakken", "werkdagen_jaar"),
         reken=[f"{nl(verbruik['e_jaar'].sum() / 1e3)} MWh ÷ {nl(p['werkdagen_jaar'])} werkdagen = "
                f"{nl(verbruik['E'].sum())} kWh",
                f"vlak over de dag: {nl(verbruik['E'].sum())} kWh ÷ 24 uur = {nl(verbruik['E'].sum() / 24)} kW"],
         uitleg="Elke werkdag hetzelfde verbruik en in het weekend niets; deze dinsdag krijgt dus een werkdagdeel. Over "
                "de dag nemen we een vlak verbruik aan.",
         bron="aanname (vlak, alleen werkdagen) · kalender 2025")
    p_en_checks(r.P_tot, kleur(6), r.checks, naam="Verbruik over de dag")
    _vast(6)


def _lichter(kleur_hex: str, f: float = 0.5) -> str:
    """Kleur gemengd met wit (f = 0: gelijk, f = 1: wit)."""
    rgb = [int(kleur_hex[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(c + (255 - c) * f):02x}" for c in rgb)


def stapeling(r: stapeling_model.Resultaat, kleuren: list[str], splits: dict | None = None,
              noot: str | None = None) -> None:
    """splits: kaartnaam -> {onderdeel: P[t]}; alleen in het profiel van de buurt (stap 5) als losse lagen getoond."""
    i = r.i_piek
    _kop(9, extra="Deze tab is slechts een optelsom van de profielen van de losse onderdelen."
                  + (f"<br><b>{noot}</b>" if noot else ""))
    samenvatting(piek_kw(r.P_tot))
    formule("Profiel van de buurt = de profielen van alle tabs opgeteld",
             "P_buurt[t] = Σ P[t]")
    j = r.i_piek95
    stap(1, "Piek van de buurt", nl(r.P_tot[i]), "kW", extra=[("om", TIJD[i]), ("laagste", f"{nl(r.P_tot.min())} kW")],
         reken=[f"verwacht: {nl(r.P_tot[i])} kW om {TIJD[i]}",
                f"95 %-grens: {nl(r.P95[j])} kW om {TIJD[j]} (+{nl(r.P95[j] - r.P_tot[j])} kW door de spreiding van "
                f"laden personenauto's)"],
         uitleg="Hoogste kwartier van het opgetelde profiel. De 95 %-grens telt de spreiding van het laden van "
                f"personenauto's op (tab {kn(4)}); de andere tabs hebben nog geen spreiding.",
         bron="de profielen van de tabs")
    stap(2, f"Bijdrage per tab op het piekkwartier ({TIJD[i]})", None, kern=True,
         fig=staven(r.tabel["kaart"], r.tabel["op_piek"], kleuren=kleuren, eenheid="kW"),
         uitleg="Welke tabs de piek bepalen.",
         bron="de profielen van de tabs")
    stap(3, "Eigen piek per tab en tijdstip", None,
         fig=staven([f"{k} · {TIJD[j]}" for k, j in zip(r.tabel["kaart"], r.tabel["i_extreem"])],
                    r.tabel["extreem"], kleuren=kleuren, eenheid="kW"),
         uitleg="Hoogste kwartier van elke tab apart; bij zon de grootste opwek. Vallen die samen, dan stapelt de "
                "piek.",
         bron="de profielen van de tabs")
    opwek = r.P[kaartnaam(7)]
    P_verbruik = r.P_tot - opwek
    i_min = int(np.argmin(r.P_tot))
    stap(4, "Netto profiel: verbruik − opwek", nl(r.P_tot.sum() / 4), "kWh netto op deze dag",
         fig=balans(P_verbruik, opwek, r.P_tot, [MUTED, kleur(7), KLEUR[0]],
                    namen=("verbruik (alle tabs behalve zon)", f"opwek (tab {kn(7)})", "netto")),
         reken=[f"{w} {TIJD[x]}: {nl(P_verbruik[x])} kW verbruik − {nl(-opwek[x])} kW opwek = {nl(r.P_tot[x])} kW"
                for w, x in (("hoogste", i), ("laagste", i_min))]
               + [f"dag: {nl(P_verbruik.sum() / 4)} kWh verbruik − {nl(-opwek.sum() / 4)} kWh opwek = "
                  f"{nl(r.P_tot.sum() / 4)} kWh"],
         uitleg=f"Hier komen verbruik en opwek voor het eerst samen. Verbruik is de som van alle tabs behalve tab {kn(7)} "
                f"(de thuisbatterij telt mee, met laden positief); opwek is alle zon uit tab {kn(7)}, huidig en extra.",
         bron="de profielen van de tabs")
    lagen, lagen_kleur = {}, []
    for (naam, P), kl in zip(r.P.items(), kleuren):
        delen = (splits or {}).get(naam)
        if delen:  # eerste onderdeel in de kleur van de tab, de volgende lichter
            for j, (deel, Pd) in enumerate(delen.items()):
                lagen[f"{naam} · {deel}"] = Pd
                lagen_kleur.append(_lichter(kl, 0.5 * j))
        else:
            lagen[naam] = P
            lagen_kleur.append(kl)
    p_en_checks(r.P_tot, KLEUR[0], r.checks, naam="Profiel van de buurt",
                fig=gestapeld(lagen, lagen_kleur, totaal=r.P_tot))
    _vast(9)


def kaart8(r: k8_batterij.Resultaat, p, tag) -> None:
    k = kleur(8)
    _kop(8)
    samenvatting(piek_kw(r.P, "Max laden"), piek_kw(r.P, "max ontladen", laagste=True),
                 f"<b>{nl(r.batterijen)}</b> batterijen")
    formule("Profiel = totale batterijcapaciteit × laad- en ontlaadvermogen per kWh batterij; positief is laden",
             "P[t] = N × v[t], v in kW per kWh")
    stap(1, "Totale batterijcapaciteit in de buurt", nl(r.N), "kWh",
         tag=tag("buurten", "bat_adoptie"),
         reken=[f"{nl(r.woningen)} woningen × {nl(p['bat_adoptie'])} % = {nl(r.batterijen)} batterijen",
                f"{nl(r.batterijen)} batterijen × {nl(p['bat_kwh'])} kWh = {nl(r.N)} kWh"],
         uitleg="Woningen × aandeel woningen met een batterij × capaciteit per batterij. De capaciteit is een keuze "
                "uit 5, 10 of 15 kWh, het gangbare bereik voor thuisbatterijen.",
         bron="CBS (woningen) · aandeel en capaciteit: invoer zijbalk · bereik 5 tot 15 kWh: marktaanbod en "
              "consumentensites (Selectra, Werkspot), geen onafhankelijke bron")
    stap(2, "Geen eigen verbruik", None,
         uitleg="Een batterij verschuift energie in de tijd en verbruikt netto alleen zijn verliezen. Daarom is er "
                "geen verbruik per stuk zoals op de andere tabs.")
    overschot = float(np.clip(r.pv - r.last, 0, None).sum() / 4)
    stap(3, "Verbruik en zon van een woning met batterij", nl(overschot, 2), "kWh zonoverschot op deze dag",
         lijn({f"verbruik (tab {kn(1)})": r.last, f"zon (tab {kn(7)})": r.pv}, [KLEUR[0], KLEUR[3]], "kW", fmt=".2f"),
         extra=[("zonnepanelen per batterijwoning", f"{nl(p['bat_kwp_woning'], 1)} kWp"),
                ("jaaropbrengst", f"{nl(p['zon_opbrengst'])} kWh per kWp")],
         tag=tag("nedu_e1a", "I", "bat_kwp_woning", "zon_opbrengst"),
         uitleg=f"Gemiddelde woning uit tab {kn(1)} met de zon van één batterijwoning (kWp × jaaropbrengst per kWp, verloop als tab {kn(7)}). Alleen het "
                "overschot kan de batterij met zelfconsumptie laden.",
         bron=f"tab {kn(1)} (verbruik per woning) · tab {kn(7)} (verloop zon) · zonnepanelen per batterijwoning: invoer zijbalk")
    goedkoop, duur = r.prijs[r.goedkoop].mean(), r.prijs[r.duur].mean()
    stap(4, "Day-ahead prijs: aansturing van de batterij", f"{int(r.goedkoop.sum())}",
         "goedkoopste en duurste kwartieren",
         lijn({"prijs": r.prijs}, [KLEUR[1]], "€/MWh", fmt=",.0f"), tag=tag("prijs"),
         reken=[f"laden: {', '.join(TIJD[i] for i in np.flatnonzero(r.goedkoop))} (gemiddeld {nl(goedkoop)} €/MWh)",
                f"ontladen: {', '.join(TIJD[i] for i in np.flatnonzero(r.duur))} (gemiddeld {nl(duur)} €/MWh)",
                f"verschil {nl(duur - goedkoop)} €/MWh; het rendementsverlies kost {nl(goedkoop * (1 / p['bat_eta'] - 1))} €/MWh"],
         uitleg="Alleen voor zelfconsumptie + day-ahead: laden uit het net in de goedkoopste kwartieren en op vol "
                "vermogen ontladen in de duurste; zoveel kwartieren als nodig om vol of leeg te gaan. De prijs is het "
                "gemiddelde per kwartier van de 5 koudste werkdagen van winter 2025/26 (5, 6, 7 en 29 januari en 3 "
                "februari 2026), omdat de echte prijs van 18-02-2025 niet bij een koude ontwerpdag past.",
         bron="EPEX day-ahead NL per kwartier (Energy Quantified), gemiddelde van de 5 koudste werkdagen winter "
              "2025/26 (bevolkingsgewogen temperatuur)")
    stap(5, "Laden en ontladen per kWh batterij", r.modus, "gebruikt (keuze in de zijbalk)",
         lijn({m: md.v for m, md in r.modi.items()}, [KLEUR[0], KLEUR[1]], "kW per kWh", fmt=".3f"),
         extra=[(m, f"verlies {nl(md.v.sum() / 4, 3)} kWh per kWh batterij") for m, md in r.modi.items()],
         tag=tag("bat_c", "bat_eta", "prijs"),
         uitleg="Zelfconsumptie: zonoverschot laden, eigen tekort dekken uit zonnestroom. Plus day-ahead: daarnaast "
                "laden uit het net in de goedkoopste kwartieren en in de duurste kwartieren op vol vermogen ontladen (eigen "
                "tekort dekken, de rest terugleveren). Ingekochte stroom blijft staan tot de duurste kwartieren, zodat "
                "zonnestroom voor eigen gebruik blijft. Positief is laden; de batterij eindigt de dag zo vol als hij "
                "begon (v).",
         bron="stap 3 en 4 · vermogen en rendement: invoer zijbalk")
    stap(6, "Laadtoestand", None,
         fig=lijn({**{m: md.soc * 100 for m, md in r.modi.items()},
                   f"{k8_batterij.MODI[1]}: waarvan ingekocht": r.modi[k8_batterij.MODI[1]].soc_net * 100},
                  [KLEUR[0], KLEUR[1], MUTED], "% vol", fmt=".0f"),
         tag=tag("bat_c", "bat_eta", "prijs"),
         uitleg="Hoe vol de batterij is over de dag; de grijze lijn is het deel dat uit het net is ingekocht.",
         bron="stap 5")
    p_en_checks(r.P, k, r.checks)
    _vast(8)
