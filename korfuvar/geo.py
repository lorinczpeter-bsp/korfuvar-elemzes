"""Címek koordinátája irányítószám alapján, és közúti távolság becslése.

A körfuvar-fájlban csak a teljes kör km-e (menetlevél) van, az export és az import szakaszé nincs.
A szakaszok km-ét a címek légvonalbeli távolságából becsüljük, majd a kör tényleges rakott és üres
km-ére arányosítjuk (lásd data.ag_bontas).

Forrás: config/iranyitoszamok.csv.gz – GeoNames irányítószám-adatbázis (CC BY 4.0, geonames.org),
országonként irányítószám → átlagos koordináta.
"""
from __future__ import annotations

import math
import re
from functools import lru_cache
from pathlib import Path

import pandas as pd

TABLA = Path(__file__).resolve().parent.parent / "config" / "iranyitoszamok.csv.gz"
KANYARGOSSAG = 1.25  # közúti km ≈ légvonal × ennyi (európai átlag)

_ORSZAG_NEV = {
    "MAGYARORSZÁG": "HU", "HUNGARY": "HU", "DEUTSCHLAND": "DE", "GERMANY": "DE", "NÉMETORSZÁG": "DE",
    "FRANCE": "FR", "FRANCIAORSZÁG": "FR", "ITALIA": "IT", "ITALY": "IT", "OLASZORSZÁG": "IT",
    "BELGIUM": "BE", "BELGIË": "BE", "BELGIQUE": "BE", "ÖSTERREICH": "AT", "AUSTRIA": "AT", "AUSZTRIA": "AT",
    "NEDERLAND": "NL", "NETHERLANDS": "NL", "HOLLANDIA": "NL", "LUXEMBOURG": "LU", "LUXEMBURG": "LU",
    "ESPAÑA": "ES", "SPAIN": "ES", "SPANYOLORSZÁG": "ES", "SCHWEIZ": "CH", "SVÁJC": "CH",
}
_BETUKOD = {"D": "DE", "F": "FR", "I": "IT", "A": "AT", "B": "BE", "L": "LU", "H": "HU", "E": "ES",
            "NL": "NL", "CH": "CH", "CZ": "CZ", "SK": "SK", "PL": "PL", "SI": "SI", "HR": "HR", "RO": "RO",
            "DK": "DK", "HU": "HU", "DE": "DE", "FR": "FR", "IT": "IT", "AT": "AT", "BE": "BE", "LU": "LU",
            "ES": "ES"}
_ELEJE = re.compile(r"^\s*([A-Za-zÁÉÍÓÖŐÚÜŰáéíóöőúüű]+)?[\s\-]*(?:[A-Za-z]{1,2}-)?(\d{2,3}(?:\s?\d{2,3}|\*+)?\**)(?![\d])")


@lru_cache(maxsize=1)
def _tabla() -> tuple[dict, dict, dict]:
    if not TABLA.exists():
        return {}, {}, {}
    t = pd.read_csv(TABLA, dtype={"zip": str})
    pont = {(o, z): (la, lo) for o, z, la, lo in t[["orszag", "zip", "lat", "lon"]].itertuples(index=False)}
    elotag = {}
    for n in (3, 2):
        g = t.assign(p=t["zip"].str[:n]).groupby(["orszag", "p"])[["lat", "lon"]].mean()
        elotag[n] = {k: (v.lat, v.lon) for k, v in g.iterrows()}
    return pont, elotag[3], elotag[2]


def orszag_irsz(cim, alap_orszag: str | None = None) -> tuple[str, str] | None:
    """'FR 56500 Naizin …' -> ('FR', '56500'); 'Magyarország 2364 Ócsa' -> ('HU', '2364')."""
    if not isinstance(cim, str):
        return None
    m = _ELEJE.match(cim)
    if not m:
        return None
    kod = (m.group(1) or "").upper()
    orszag = _BETUKOD.get(kod) or _ORSZAG_NEV.get(kod) or (alap_orszag if not kod else None)
    irsz = re.sub(r"\D", "", m.group(2))  # 'SK 929 01' -> 92901, 'DE 767**' -> 767 (csak előtag)
    return (orszag, irsz) if orszag and len(irsz) >= 2 else None


def koordinata(cim, alap_orszag: str | None = None) -> tuple[float, float] | None:
    oi = orszag_irsz(cim, alap_orszag)
    if not oi:
        return None
    pont, e3, e2 = _tabla()
    o, z = oi
    return pont.get((o, z)) or e3.get((o, z[:3])) or e2.get((o, z[:2]))


def legvonal(a, b) -> float:
    (la1, lo1), (la2, lo2) = a, b
    p1, p2 = math.radians(la1), math.radians(la2)
    d = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lo2 - lo1) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(d))


def kozuti_km(a, b) -> float | None:
    """Becsült közúti km két koordináta között; None, ha valamelyik ismeretlen."""
    if a is None or b is None:
        return None
    return legvonal(a, b) * KANYARGOSSAG
