"""Leidt de laadprofielen logistiek af uit gesimuleerde ElaadNL-laadprofielen en zet ze in data/real/profielen.csv.

Los script, geen onderdeel van de app. Gebruik:
    .venv/bin/python data/maak_logistiek.py <map met de ElaadNL-zips>

De map bevat de zips zoals de ElaadNL Charging Profile Generator (charging.elaad.nl) ze levert, elk met profile.csv:
een kolom datetime (CET/CEST, begin van het kwartier) en per gesimuleerd laadpunt het vermogen in kW, heel 2025.

Werkwijze per profiel:
1. gemiddeld vermogen per kwartier van de dag, over alle laadpunten en alle werkdagen (ma t/m vr) van 2025;
2. gladmaken met een gecentreerd voortschrijdend gemiddelde over een uur (gewichten ½, 1, 1, 1, ½), rondlopend over
   middernacht zodat de dagsom gelijk blijft;
3. normaliseren tot een som van 1 over de dag. Alleen de vorm telt; de laadenergie per voertuig komt uit de app.

Bestelbussen: slim laden is gelijk aan ongestuurd, omdat ongestuurd laden op het werk al buiten de avondpiek valt.
Schrijft data/bron/elaad_logistiek_2025.csv (ruw en glad, per profiel) en de kolommen logistiek_* in
data/real/profielen.csv.
"""
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(__file__).parent
BRON = DATA / "bron"
PROFIELEN = DATA / "real" / "profielen.csv"
# kolom in profielen.csv -> zip van ElaadNL
ZIPS = {"logistiek_bestel": "vans_work_notsmart_and_smart_elaad.zip",
        "logistiek_bestel_slim": "vans_work_notsmart_and_smart_elaad.zip",
        "logistiek_truck": "trucks_reststop_notsmart_elaad.zip",
        "logistiek_truck_slim": "trucks_truckparking_depot_smart_elaad.zip"}
GLAD = np.array([0.5, 1, 1, 1, 0.5]) / 4  # gecentreerd gemiddelde over een uur


def gemiddeld_per_kwartier(zip_pad: Path) -> tuple[np.ndarray, int]:
    """Gemiddeld vermogen per laadpunt per kwartier van de dag over de werkdagen van 2025, in kW."""
    with zipfile.ZipFile(zip_pad) as z, z.open("profile.csv") as f:
        df = pd.read_csv(f)
    t = pd.to_datetime(df["datetime"].str[:19])  # lokale kloktijd
    X = df.drop(columns="datetime").astype(float)
    werkdag = (t.dt.day_of_week < 5).to_numpy()
    X, t = X[werkdag], t[werkdag]
    k = (t.dt.hour * 4 + t.dt.minute // 15).to_numpy()
    assert (pd.Series(k).value_counts() == werkdag.sum() / 96).all(), "niet elk kwartier even vaak"
    return X.groupby(k).mean().mean(axis=1).to_numpy(), X.shape[1]


def glad(x: np.ndarray) -> np.ndarray:
    """Voortschrijdend gemiddelde, rondlopend over middernacht."""
    n = len(GLAD) // 2
    rond = np.concatenate([x[-n:], x, x[:n]])
    return np.convolve(rond, GLAD, mode="valid")


def main(map_zips: Path) -> None:
    bron = pd.DataFrame({"kwartier": range(96), "tijd": [f"{i // 4:02d}:{i % 4 * 15:02d}" for i in range(96)]})
    vormen = {}
    for kolom, naam in ZIPS.items():
        mu, n = gemiddeld_per_kwartier(map_zips / naam)
        v = glad(mu)
        v = v / v.sum()
        bron[f"{kolom}_kw"], bron[kolom] = mu.round(6), v.round(8)
        vormen[kolom] = v
        i = int(np.argmax(v))
        print(f"{kolom}: {naam}, {n} laadpunten, {mu.sum() / 4:.1f} kWh per laadpunt per werkdag, "
              f"piek {i // 4:02d}:{i % 4 * 15:02d} ({v.max() * 100:.2f} % van de dag)")
    bron.to_csv(BRON / "elaad_logistiek_2025.csv", index=False)
    prof = pd.read_csv(PROFIELEN)
    for kolom, v in vormen.items():
        prof[kolom] = v.round(8)
    prof.to_csv(PROFIELEN, index=False)
    print("geschreven:", BRON / "elaad_logistiek_2025.csv", "en", PROFIELEN)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
