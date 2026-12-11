"""Netbelasting Oegstgeest: rekenkaarten per buurt op de referentiedag."""
import pandas as pd
import streamlit as st

from model import k1_basis, k2_koken, k3_warmtepomp, k4_laden_auto, k5_logistiek, k6_mkb, k7_zon, k8_batterij, stapeling
from model.data import DATA, EV_SCENARIOS, LOG_TYPEN, WARMTEOPLOSSINGEN, WONINGTYPEN, DataFout, laad
from ui import invoer, tabs
from ui.kaarten import ROOD, VOLGORDE, kaartnaam, kleur

st.set_page_config(page_title="Netbelasting Oegstgeest", layout="wide")
st.markdown("<style>.block-container{padding-top:2.2rem;padding-bottom:1rem}"
            "[data-testid='stMetricValue']{font-size:1.4rem}"
            # tabel in de uitklaplijst Vaste waarden, aannames en bronnen (ui/tabs.py)
            ".vast{width:100%;border-collapse:collapse;font-size:.76rem;color:#52514e}"
            ".vast td{border-bottom:1px solid #e1e0d9;padding:3px 6px;vertical-align:top}"
            ".vast .r{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}</style>", unsafe_allow_html=True)



TABLABEL = {k: f":red[{kaartnaam(k)}]" if k in ROOD else kaartnaam(k) for k in VOLGORDE} | {9: "9 Stapeling"}
# De gekozen tab (uit de vorige run) bepaalt welke groep in de zijbalk open staat
ACTIEF = {v: k for k, v in TABLABEL.items()}.get(st.session_state.get("tabkeuze"), VOLGORDE[0])


@st.cache_data
def _laad(bron: str, stempel: float):  # stempel telt mee in de cachesleutel
    return laad(bron)


def _stempel(bron: str) -> float:
    """Laatste wijziging van de CSV's van deze bron; een aangepast bestand laadt zo opnieuw in plaats van uit de cache."""
    return max((p.stat().st_mtime for p in (DATA / bron).glob("*.csv")), default=0.0)


# Sidebar: databron en buurt gelden voor alle tabs; de rest staat in de groep van de tab waar het bij hoort
with st.sidebar:
    echt = st.toggle("Echte data", value=True)
    bron = "real" if echt else "mock"
    try:
        data = _laad(bron, _stempel(bron))
    except DataFout as e:
        st.error(str(e))
        st.stop()
    if data.buurten.empty:
        st.error(f"data/{bron}/buurten.csv bevat geen buurten.")
        st.stop()
    code = st.selectbox("Buurt", data.buurten.index, format_func=lambda c: data.buurten.loc[c, "buurt_naam"])
    jaar = st.radio("Zichtjaar", invoer.JAREN, horizontal=True, key="zichtjaar",
                    help="Zet de invoer in de zijbalk op de standaardwaarden van dat jaar; eigen wijzigingen vervallen bij "
                         "een jaarwissel. De warmteoplossing wisselt niet mee. Waarden voor 2035 en 2050 zijn voorlopige "
                         "aannames.")
    st.caption("Bij het kiezen van een jaar worden de huidige instellingen in de zijbalk overschreven door de "
                   "standaardwaarden van dat jaar (de warmteoplossing blijft staan).")
    b = data.buurten.loc[code].copy()
    buurt = b["buurt_naam"]
    bij = f" ({buurt})"
    keuzes = {}
    # Streamlit wist de waarde van een veld dat even niet getoond wordt (andere warmteoplossing, andere buurt). Daarom
    # bewaren we elke waarde ook zelf; een veld start met de bewaarde waarde en verborgen velden rekenen ermee door.
    bewaard = st.session_state.setdefault("bewaard", {})

    def _onthoud(sleutel: str, waarde):
        bewaard[sleutel] = waarde
        return waarde

    def _keuze(widget, label: str, opties, standaard, sleutel: str, toon: bool = True, **kw):
        """Radio of selectbox die de keuze onthoudt; verborgen (toon=False): de bewaarde keuze of de standaard."""
        gekozen = bewaard.get(sleutel, standaard)
        if not toon:
            return gekozen
        return _onthoud(sleutel, widget(label, opties, index=list(opties).index(gekozen), key=sleutel, **kw))

    def _sleutel(naam: str, per_buurt: bool) -> str:
        return f"{bron}:{jaar}:{naam}:{code}" if per_buurt else f"{bron}:{jaar}:{naam}"

    def _veld(naam: str, v: invoer.Veld, per_buurt: bool = False, standaard: float | None = None) -> float:
        """Eén invoerveld; per-buurt-velden hebben de buurtnaam in het label en een eigen sleutel per buurt.
        De standaardwaarde hangt af van het zichtjaar; het jaar zit in de sleutel, dus een jaarwissel geeft een
        vers veld met de standaardwaarde van dat jaar (Streamlit wist de status van velden die niet meer getoond worden)."""
        label = f"{v.label} {buurt} ({v.eenheid})" if per_buurt else f"{v.label} ({v.eenheid})"
        uitleg = v.uitleg
        start = invoer.standaard(naam, v, jaar) if standaard is None else standaard
        sleutel = _sleutel(naam, per_buurt)
        return _onthoud(sleutel, st.number_input(label, float(v.min), float(v.max), float(bewaard.get(sleutel, start)),
                                                 float(v.stap), key=sleutel, help=uitleg or None))

    def _keuzes(kaart: int) -> None:
        """Keuzes en per-buurt-invoer die bij één tab horen, bovenaan de groep van die tab."""
        for naam, v in invoer.PER_BUURT.items():
            if v.kaart == kaart and kaart != 3:
                b[naam] = _veld(naam, v, per_buurt=True)
        if kaart == 3:
            b["warmteoplossing"] = _keuze(st.selectbox, f"Warmteoplossing{bij}", WARMTEOPLOSSINGEN,
                                          invoer.WARMTEOPLOSSING, f"{bron}:warmteoplossing:{code}")
            for naam in ("stadswarmte_pct", "extra_nieuwbouw", "wp_aandeel_huidig", "isolatie_reductie"):
                b[naam] = _veld(naam, invoer.PER_BUURT[naam], per_buurt=True)
            wo = b["warmteoplossing"]
            keuzes["mt_opwek"] = _keuze(st.radio, f"Warmteproductie MT-net 70 °C{bij}", k3_warmtepomp.MT_OPWEK,
                                        k3_warmtepomp.MT_STANDAARD, f"{bron}:mtopwek:{code}", toon=wo == "MT",
                                        format_func=lambda o: {"buiten beschouwing": "warmteproductie is buiten "
                                                               "de buurt"}.get(o, f"{o} naar 70 °C"))
            keuzes["zlt_bron"] = _keuze(st.radio, f"Warmtebron ZLT-net{bij}", k3_warmtepomp.ZLT_BRON,
                                        k3_warmtepomp.ZLT_STANDAARD, f"{bron}:zltbron:{code}", toon=wo == "ZLT",
                                        format_func=lambda o: {"buiten beschouwing": "bron is buiten de buurt "
                                                               "(bronstroom telt niet mee)"}.get(o, f"{o} + "
                                                                                                    "centrale bronwarmtepomp"))
            net = wo in ("ZLT", "MT")  # alleen bij een warmtenet
            keuzes["pomp_invoer"] = _keuze(st.radio, "Pompvermogen warmtenet opgeven als", k3_warmtepomp.POMPINVOER,
                                           k3_warmtepomp.POMPINVOER[0], f"{bron}:pompinvoer", toon=net, horizontal=True)
            sleutel = f"{bron}:pomp_kw_buurt:{code}"  # standaard: het pompvermogen per woning × woningen
            b["pomp_kw_buurt"] = bewaard.get(sleutel, invoer.ALGEMEEN["pomp_w_woning"].standaard * b["woningen"] / 1000)
            if net and keuzes["pomp_invoer"] == "totaal buurt":
                b["pomp_kw_buurt"] = _onthoud(sleutel, st.number_input(
                    f"Totaal pompvermogen warmtenet {buurt} (kW, constant)", 0.0, 5000.0, float(b["pomp_kw_buurt"]), 5.0,
                    key=sleutel))
        elif kaart == 4:  # prognose: totaal aantal EV's in de buurt, één scenario voor alle buurten
            keuzes["ev_scenario"] = st.radio("Prognose elektrische personenauto's", EV_SCENARIOS, horizontal=True,
                                             index=EV_SCENARIOS.index(invoer.EV_SCENARIO), key=f"{bron}:ev_scenario")
            b["ev_aantal"] = float(b[f"ev_{keuzes['ev_scenario']}_{jaar}"])
            b["ev_huidig"] = float(b[f"ev_{keuzes['ev_scenario']}_2025"])
        elif kaart == 5:  # logistiek: eigen scenario, alleen de toename t.o.v. 2025
            keuzes["log_scenario"] = st.radio("Prognose elektrische bestelbussen en trucks", EV_SCENARIOS, horizontal=True,
                                              index=EV_SCENARIOS.index(invoer.EV_SCENARIO), key=f"{bron}:log_scenario")
            for t in LOG_TYPEN:
                b[f"log_{t}_totaal"] = float(b[f"{t}_{keuzes['log_scenario']}_{jaar}"])  # alleen voor de kerncijfers
                b[f"log_{t}_extra"] = max(0.0, float(b[f"{t}_{keuzes['log_scenario']}_{jaar}"]) - float(b[f"{t}_{keuzes['log_scenario']}_2025"]))
        elif kaart == 8:
            keuzes["bat_modus"] = st.radio("Batterijmodus", k8_batterij.MODI, key=f"{bron}:batmodus")
            keuzes["bat_kwh"] = st.radio("Capaciteit per thuisbatterij", k8_batterij.GROOTTES, index=1, horizontal=True,
                                         format_func=lambda x: f"{x:.0f} kWh", key=f"{bron}:batkwh")

    def _relevant(naam: str) -> bool:
        """Invoer van de warmtepomptab alleen tonen als die bij de gekozen warmteoplossing hoort."""
        if naam == "cop_ae":  # ook bij "geen" (de vergelijking toont all-electric) en voor de warmtepompen in nieuwbouw
            return b["warmteoplossing"] in ("geen", "all-electric") or b["extra_nieuwbouw"] > 0
        if naam == "cop_mt_wp":
            return b["warmteoplossing"] == "MT" and keuzes["mt_opwek"] in k3_warmtepomp.MT_COP
        if naam == "t_net_zlt":
            return b["warmteoplossing"] == "ZLT"
        if naam == "mt_gas_pct":
            return b["warmteoplossing"] == "MT" and keuzes["mt_opwek"] in k3_warmtepomp.MT_COP
        if naam == "netverlies_mt_gj":
            return b["warmteoplossing"] == "MT" and keuzes["mt_opwek"] in k3_warmtepomp.MT_COP
        if naam == "netverlies_zlt_gj":
            return b["warmteoplossing"] == "ZLT" and keuzes["zlt_bron"] in k3_warmtepomp.ZLT_T_BRON
        if naam == "pomp_w_woning":
            return b["warmteoplossing"] in ("ZLT", "MT") and keuzes["pomp_invoer"] == "per woning"
        return True

    p = {naam: float(r["waarde"]) for naam, r in data.parameters.iterrows()}  # data en aannames, onderaan de tab
    met_keuzes = {v.kaart for v in invoer.PER_BUURT.values()} | {3, 4, 5, 8}
    for kaart in VOLGORDE:
        velden = {n: v for n, v in invoer.ALGEMEEN.items() if v.kaart == kaart}
        if not velden and kaart not in met_keuzes:
            continue
        with st.expander(kaartnaam(kaart).replace(" ", " · ", 1), expanded=kaart == ACTIEF):
            _keuzes(kaart)
            for naam, v in velden.items():
                start = p[naam] if naam in invoer.UIT_DATA else None  # standaard uit parameters.csv
                if _relevant(naam):
                    p[naam] = _veld(naam, v, standaard=start)
                else:  # verborgen: de bewaarde waarde (telt mee in de vergelijking), anders de standaard
                    p[naam] = bewaard.get(_sleutel(naam, False), invoer.standaard(naam, v, jaar) if start is None else start)

    for k in WONINGTYPEN.values():  # extra woningen (of sloop) per type: alle tabs rekenen met het totaal
        b[f"woningen_{k}_nu"] = float(b[f"woningen_{k}"])
        b[f"woningen_{k}"] = max(0.0, b[f"woningen_{k}_nu"] + b[f"extra_woningen_{k}"])
    b["woningen"] = sum(b[f"woningen_{k}"] for k in WONINGTYPEN.values())
    b["woningen_nu"] = sum(b[f"woningen_{k}_nu"] for k in WONINGTYPEN.values())  # tab 3: zonder de extra woningen

    def _status(*namen: str) -> str:
        """Status van data en aannames; invoervelden zijn keuzes en tellen niet mee."""
        return data.status(*[n for n in namen if n not in invoer.NAMEN])

    bat_modus = keuzes["bat_modus"]
    p["bat_kwh"] = keuzes["bat_kwh"]

dag, prof = data.dag, data.profielen
tabs.VASTE_WAARDEN = data.parameters
r1 = k1_basis.bereken(b, p, prof)

datum = pd.Timestamp(dag["datum"].iloc[0])
kop = f"#### Netbelasting · {b['buurt_naam']} · {['ma', 'di', 'wo', 'do', 'vr', 'za', 'zo'][datum.weekday()]} {datum:%d-%m-%Y}"
st.markdown(kop + ("  :gray-badge[mockdata]" if bron == "mock" else ""))

# Tabkeuze met rerun: de zijbalk opent de groep van de gekozen tab, en alleen die tab wordt opgebouwd
# warmteoplossing: pas vanaf JAAR_WARMTEOPLOSSING in de stapeling; nieuwbouw (eigen warmtepomp) telt altijd
warmte_telt = jaar >= invoer.JAAR_WARMTEOPLOSSING
t = dict(zip(TABLABEL, st.tabs(list(TABLABEL.values()), key="tabkeuze", on_change="rerun")))
r3 = k3_warmtepomp.bereken(b, p, dag, prof, pomp_invoer=keuzes["pomp_invoer"], mt_opwek=keuzes["mt_opwek"],
                            zlt_bron=keuzes["zlt_bron"])
varianten = {o: k3_warmtepomp.bereken(b, p, dag, prof, o, keuzes["pomp_invoer"], keuzes["mt_opwek"], keuzes["zlt_bron"])
             for o in WARMTEOPLOSSINGEN}
r4 = k4_laden_auto.bereken(b, p, prof)
r7 = k7_zon.bereken(b, p, dag)
r2 = k2_koken.bereken(b, p, prof)
r5 = k5_logistiek.bereken(b, p, prof)
r6 = k6_mkb.bereken(p, dag, data.bedrijfstakken)

if t[3].open:
    with t[3]:
        tabs.kaart3(r3, varianten, p, _status, b["isolatie_reductie"], warmte_telt, jaar)
if t[4].open:
    with t[4]:
        tabs.kaart4(r4, p, _status, keuzes["ev_scenario"], jaar)
if t[7].open:
    with t[7]:
        tabs.kaart7(r7, p, _status)
if t[1].open:
    with t[1]:
        tabs.kaart1(r1, p, _status)
if t[2].open:
    with t[2]:
        tabs.kaart2(r2, _status)
if t[5].open:
    with t[5]:
        tabs.kaart5(r5, p, _status, {"E-bestelbus": b["log_bestel_totaal"], "E-truck": b["log_truck_totaal"]}, jaar)
if t[6].open:
    with t[6]:
        tabs.kaart6(r6, p, _status)
r8 = k8_batterij.bereken(b, p, dag, r1.P / r1.N, r7.per_kwp, bat_modus)

# Stapeling van alle tabs, in tabvolgorde
alle = {1: r1, 2: r2, 3: r3, 4: r4, 5: r5, 6: r6, 7: r7, 8: r8}
IN_STAPEL = {k: alle[k] for k in VOLGORDE if k in alle}
P3_nw = r3.P_nw if warmte_telt else 0 * r3.P_nw
P3_won = r3.P - r3.P_nw - (0 if warmte_telt else r3.P_bestaand)  # woningen, inclusief nieuwbouw
P_kaart = {kaartnaam(k): (r.P_tot if k == 6 else P3_won + P3_nw if k == 3 else r.P) for k, r in IN_STAPEL.items()}
e_kaart = {kaartnaam(k): (float((r.sectoren["teken"] * r.sectoren["E"]).sum()) if k == 6 else
                          float(r.N * r.v.sum() / 4) if k == 8 else
                          r.e_dag if k == 1 else
                          sum(kl.N * kl.E for kl in r.klassen.values()) if k == 5 else
                          r.N_nieuw * r.E_nieuw + (r.N * r.E + r.nw_E if warmte_telt else 0) if k == 3 else
                          (-1 if k == 7 else 1) * r.N * r.E) for k, r in IN_STAPEL.items()}
rs = stapeling.bereken(P_kaart, e_kaart, sigma=r4.sigma)  # spreiding: alleen laden personenauto's
if t[8].open:
    with t[8]:
        tabs.kaart8(r8, p, _status)
if t[9].open:
    with t[9]:
        # profiel van de buurt: warmteoplossing apart voor woningen en niet-woningen
        tabs.stapeling(rs, [kleur(k) for k in IN_STAPEL],
                       splits={kaartnaam(3): {"woningen": P3_won, "niet-woningen": P3_nw}},
                       noot=None if warmte_telt else
                       f"In {jaar} telt de warmteoplossing niet mee (alleen in {invoer.JAAR_WARMTEOPLOSSING}); "
                       f"tab {kaartnaam(3)[0]} bevat dan alleen eventuele nieuwbouwwoningen met een eigen warmtepomp.")
