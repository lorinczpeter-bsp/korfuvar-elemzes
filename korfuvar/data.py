"""Körfuvar-adatok betöltése és mutatószámítás.

Bemenet: a "Bábolna Körfuvar Generálás" script havi xlsx kimenetei (körfuvarok lap).
Minden összeg EUR. A fix költségek a forrásban jármű-havonta km-arányosan vannak
a körökre osztva, ezért a teljes sofőrállomány szcenárió havi szorzóval skálázható.
"""
from __future__ import annotations

import io
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config"

BEVETEL = "Összes díj részarány (EUR)"
TELJES = "Teljes költség"
EREDMENY = "Járati eredmény"
ELSO_KTG = "Adminisztráció amortizáció"

KATEGORIAK = ["Mindig negatív", "Többnyire negatív", "Vegyes", "Többnyire pozitív", "Mindig pozitív"]


# --------------------------------------------------------------------------- konfiguráció
def load_besorolas(path: Path | None = None) -> pd.DataFrame:
    return pd.read_csv(path or CONFIG / "koltseg_besorolas.csv", sep=";")


FLOTTA_OSZLOPOK = ["honap", "nemz_gjmu", "nemz_gkv", "atl_ledolg_nap", "km_per_ledolg_nap",
                   "szabadsag_nap", "tappenz_nap"]


def load_flotta(src=None) -> pd.DataFrame:
    """Havi autó- és sofőrlétszám. src: elérési út / feltöltött fájl; None = config/flotta_*.csv.

    A fájl nincs a (publikus) repóban; ha hiányzik, üres táblát ad, és a szcenárió szorzója 1.
    """
    if src is None:
        talalt = sorted(p for p in CONFIG.glob("flotta_*.csv") if "minta" not in p.name)
        if not talalt:
            return pd.DataFrame(columns=FLOTTA_OSZLOPOK)
        src = talalt[-1]
    if isinstance(src, (bytes, bytearray)):
        src = io.BytesIO(src)
    df = pd.read_csv(src, sep=";")
    df["honap"] = df["honap"].astype(str)
    for c in FLOTTA_OSZLOPOK[1:]:
        if c in df:
            df[c] = pd.to_numeric(df[c].astype(str).str.replace(",", "."), errors="coerce")
    return df


# --------------------------------------------------------------------------- segédek
_CIM = re.compile(r"^\s*([A-Za-z]{1,2})[\s\-]*(?:[A-Za-z]{1,2}-)?(\d{4,5})\s*(?:[A-Z]{2}\s)?\s*(.*)$")
_ORSZAG_ALIAS = {"D": "DE", "F": "FR", "I": "IT", "A": "AT", "B": "BE", "L": "LU", "H": "HU"}
_ELOTAG = {"san", "santa", "santo", "st", "ste", "sankt", "saint", "sainte", "bad", "le", "la", "les", "l'",
           "den", "de", "het", "s", "mont", "port", "villa", "castel", "porto", "monte", "val", "bois", "neu"}
_KOTOSZO = {"am", "an", "bei", "der", "im", "in", "de", "di", "la", "le", "les", "en", "sur", "sous",
            "del", "della", "d'", "aan", "den", "op", "sul"}


def _cim_reszek(cim):
    if not isinstance(cim, str):
        return None
    m = _CIM.match(cim)
    if not m:
        return None
    orszag = m.group(1).upper()
    orszag = _ORSZAG_ALIAS.get(orszag, orszag)
    szavak = re.split(r"[\s,]+", m.group(3).strip())
    varos = []
    for i, w in enumerate(szavak):
        if not w:
            continue
        elozo = varos[-1] if varos else ""
        if (i == 0 or w.lower() in _KOTOSZO or elozo.lower() in _KOTOSZO
                or (i == 1 and elozo.lower().rstrip(".") in _ELOTAG) or w[:1].islower() and "'" in w):
            varos.append(w)
        else:
            break
    return orszag, m.group(2), " ".join(varos)


def regio(cim) -> str | None:
    """'FR 56500 Naizin …' -> 'FR56'; 'AT-4550 …' -> 'AT45'."""
    r = _cim_reszek(cim)
    return f"{r[0]}{r[1][:2]}" if r else None


def telephely(cim) -> str | None:
    """'DE 65203 Wiesbaden Kasteler Straße' -> 'DE 65203 Wiesbaden'."""
    r = _cim_reszek(cim)
    return f"{r[0]} {r[1]} {r[2]}".strip() if r else None


VISZONYLAT_SZINTEK = {
    "Export célállomás (település)": "Export cél",
    "Export cél régió (irsz. 2 jegy)": "Export cél régió",
    "Export célország": "Célország",
    "Régiópár (ki → be)": "Régiópár",
}


def honap_fajlnevbol(nev: str) -> str | None:
    m = re.search(r"(20\d{2})_(\d{1,2})", nev)
    return f"{m.group(1)}-{int(m.group(2)):02d}" if m else None


def statusz(row) -> str:
    magy = str(row.get("Magyarázat") or "")
    if pd.isna(row.get(TELJES)):
        return "Hiányos költségadat"
    if not (row.get("Km") or 0) > 0:
        return "Nincs futásadat"
    if "Időszak után" in magy or "Időszak előtt" in magy:
        return "Időszak határán csonkolt"
    if magy.startswith("Részleges") or "Hibás" in magy:
        return "Részleges / hibás"
    return "Teljes kör"


# --------------------------------------------------------------------------- betöltés
def read_korfuvar_file(src, nev: str | None = None) -> pd.DataFrame:
    """src: elérési út vagy feltöltött fájl (bytes / file-like)."""
    nev = nev or getattr(src, "name", None) or str(src)
    if isinstance(src, (bytes, bytearray)):
        src = io.BytesIO(src)
    df = pd.read_excel(src, sheet_name="körfuvarok")
    df = df[pd.to_numeric(df["Kör ID"], errors="coerce").notna()].copy()  # ÖSSZESEN sor ki
    df["Kör ID"] = df["Kör ID"].astype(int)
    df["Hónap"] = honap_fajlnevbol(Path(nev).name) or df["Kör kezdete hónap"].astype(str)
    df["Forrásfájl"] = Path(nev).name
    return df


@dataclass
class Adat:
    korok: pd.DataFrame          # minden kör, számolt mezőkkel
    koltseg_oszlopok: list[str]
    besorolatlan: list[str]      # költségoszlopok, amelyek nincsenek a besorolásban


def prepare(raw: pd.DataFrame, besorolas: pd.DataFrame, flotta: pd.DataFrame,
            cel_letszam: dict[str, float] | None = None, egyszeri_szures: bool = True,
            egyszeri_szorzo: float = 3.0, egyszeri_min_eur: float = 300.0) -> Adat:
    df = raw.copy()
    start, stop = df.columns.get_loc(ELSO_KTG), df.columns.get_loc(TELJES)
    ktg_cols = list(df.columns[start:stop])
    df[ktg_cols] = df[ktg_cols].apply(pd.to_numeric, errors="coerce").fillna(0.0)
    for c in ["Km", BEVETEL, TELJES, EREDMENY, "Menetlevél ∑ nap", "Rakott km %"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    tip = dict(zip(besorolas["oszlop"], besorolas["tipus"]))
    csop = dict(zip(besorolas["oszlop"], besorolas["csoport"]))
    besorolatlan = [c for c in ktg_cols if c not in tip]
    futas_cols = [c for c in ktg_cols if tip.get(c) == "futás"]
    fix_cols = [c for c in ktg_cols if tip.get(c) == "fix" or c in besorolatlan]

    df["Futással arányos ktg"] = df[futas_cols].sum(axis=1)
    df["Fix ktg"] = df[fix_cols].sum(axis=1)
    for g in sorted(set(csop.values()) - {"Részösszeg (nem számít bele)"}):
        cols = [c for c in ktg_cols if csop.get(c) == g]
        df[f"ktg · {g}"] = df[cols].sum(axis=1)

    # Egyszeri, kiugró karbantartás (pl. nagyjavítás) kiszűrése: ha a kör karbantartása a
    # medián €/km többszöröse és legalább egyszeri_min_eur-val több, a többletet kivesszük a körből.
    df["Egyszeri karbantartás (kiszűrve)"] = 0.0
    if egyszeri_szures and "ktg · Karbantartás" in df:
        km = pd.to_numeric(df["Km"], errors="coerce")
        arany = df["ktg · Karbantartás"] / km.where(km > 0)
        med = arany.median()
        tobblet = df["ktg · Karbantartás"] - med * km
        kiugro = (arany > egyszeri_szorzo * med) & (tobblet > egyszeri_min_eur)
        df.loc[kiugro, "Egyszeri karbantartás (kiszűrve)"] = tobblet[kiugro]
        df["ktg · Karbantartás"] -= df["Egyszeri karbantartás (kiszűrve)"]
        df["Futással arányos ktg"] -= df["Egyszeri karbantartás (kiszűrve)"]

    df["Státusz"] = df.apply(statusz, axis=1)
    df["Pénzügyi körben"] = df["Státusz"].isin(["Teljes kör", "Részleges / hibás"])

    # Régiópár: kifelé lerakó régió → befelé felrakó régió
    ki = df["Kifelé záró cím"].map(regio).fillna(df["Nemzetközi (semleges) kezdő cím"].map(regio))
    be = df["Befelé kezdő cím"].map(regio).fillna(df["Nemzetközi (semleges) záró cím"].map(regio))
    df["Kifelé régió"], df["Befelé régió"] = ki, be
    df["Régiópár"] = ki.fillna("–") + " → " + be.fillna("–")
    # Export célállomás: a kifelé (export) lerakó telephely, a visszfuvartól függetlenül
    df["Export cél"] = df["Kifelé záró cím"].map(telephely) \
        .fillna(df["Nemzetközi (semleges) kezdő cím"].map(telephely)).fillna("– (nincs export)")
    df["Export cél régió"] = ki.fillna("– (nincs export)")
    df["Viszonylat"] = df["Export cél"]

    # Eredmények
    df["Fedezet"] = df[BEVETEL] - df["Futással arányos ktg"]
    df["Eredmény"] = df[BEVETEL] - df["Futással arányos ktg"] - df["Fix ktg"]

    # Teljes sofőrállomány szcenárió: a jármű-havi fix költség km-arányosan oszlik,
    # teljes létszámnál ugyanaz a fix költség (cél/tény) arányban több km-re jutna.
    fl = flotta.set_index("honap")
    cel = cel_letszam or {}
    tény = df["Hónap"].map(fl["nemz_gkv"])
    célsz = df["Hónap"].map(lambda h: cel.get(h, fl["nemz_gjmu"].get(h, np.nan)))
    df["Sofőr (tény)"] = tény
    df["Sofőr (cél)"] = célsz
    df["Fix szorzó"] = (tény / célsz).clip(upper=1.0).fillna(1.0)
    df["Fix ktg (szcenárió)"] = df["Fix ktg"] * df["Fix szorzó"]
    df["Eredmény (szcenárió)"] = df["Fedezet"] - df["Fix ktg (szcenárió)"]

    km = df["Km"].where(df["Km"] > 0)
    for c in [BEVETEL, "Futással arányos ktg", "Fix ktg", "Fix ktg (szcenárió)",
              "Fedezet", "Eredmény", "Eredmény (szcenárió)"]:
        df[f"{c} / km"] = df[c] / km
    df.rename(columns={f"{BEVETEL} / km": "Bevétel / km"}, inplace=True)
    df["Bevétel"] = df[BEVETEL]
    # Km = menetlevél km = rakott + üres. A fuvarfeladatban rögzített (rakott) km-re vetített díj külön látszik,
    # hogy kiderüljön, mennyit „szépítene” az üres futás kihagyása.
    for c in ["Rakott km", "Üres km"]:
        df[c] = pd.to_numeric(df[c], errors="coerce") if c in df else np.nan
    df["Díj / rakott km"] = df["Bevétel"] / df["Rakott km"].where(df["Rakott km"] > 0)
    return Adat(df, ktg_cols, besorolatlan)


def load(paths_or_files, besorolas=None, flotta=None, cel_letszam=None) -> Adat:
    raw = pd.concat([read_korfuvar_file(p) for p in paths_or_files], ignore_index=True)
    raw = raw.drop_duplicates(subset=["Kör ID", "Fuvarszámok"])
    return prepare(raw, besorolas if besorolas is not None else load_besorolas(),
                   flotta if flotta is not None else load_flotta(), cel_letszam)


# --------------------------------------------------------------------------- aggregálás
def osszesit(df: pd.DataFrame, by: list[str], elvart: float = 0.0) -> pd.DataFrame:
    """elvart: elvárt árbevétel-arányos eredmény (0,05 = 5%)."""
    df = df.assign(_napok=pd.to_numeric(df.get("Menetlevél ∑ nap"), errors="coerce"),
                   _rakott_km=df["Km"] * pd.to_numeric(df.get("Rakott km %"), errors="coerce") / 100,
                   _km_rakottal=df["Km"].where(pd.to_numeric(df.get("Rakott km %"), errors="coerce").notna()),
                   _bev_rakottal=df["Bevétel"].where(pd.to_numeric(df.get("Rakott km %"), errors="coerce").notna()))
    g = df.groupby(by, dropna=False)
    out = g.agg(**{
        "Napok": ("_napok", "sum"),
        "_rakott_km": ("_rakott_km", "sum"),
        "_km_rakottal": ("_km_rakottal", "sum"),
        "_bev_rakottal": ("_bev_rakottal", "sum"),
        "Körök": ("Kör ID", "size"),
        "Hónapok": ("Hónap", "nunique"),
        "Km": ("Km", "sum"),
        "Bevétel": ("Bevétel", "sum"),
        "Futással arányos ktg": ("Futással arányos ktg", "sum"),
        "Fix ktg": ("Fix ktg", "sum"),
        "Fedezet": ("Fedezet", "sum"),
        "Eredmény": ("Eredmény", "sum"),
        "Eredmény (szcenárió)": ("Eredmény (szcenárió)", "sum"),
        "Fix ktg (szcenárió)": ("Fix ktg (szcenárió)", "sum"),
    })
    for c in ["Bevétel", "Futással arányos ktg", "Fix ktg", "Fix ktg (szcenárió)",
              "Fedezet", "Eredmény", "Eredmény (szcenárió)"]:
        out[f"{c} / km"] = out[c] / out["Km"].where(out["Km"] > 0)
    out["Nap / kör"] = out["Napok"] / out["Körök"]
    out["Km / nap"] = out["Km"] / out["Napok"].where(out["Napok"] > 0)
    out["Üres km %"] = (1 - out["_rakott_km"] / out["_km_rakottal"].where(out["_km_rakottal"] > 0)) * 100
    out["Üres km"] = out["_km_rakottal"] - out["_rakott_km"]
    out["Díj / rakott km"] = out["_bev_rakottal"] / out["_rakott_km"].where(out["_rakott_km"] > 0)
    out = out.drop(columns=["_rakott_km", "_km_rakottal", "_bev_rakottal"])
    # Nullszaldós díj: az a fajlagos díj, amelynél az eredmény 0 (= teljes költség / km)
    out["Nullszaldós díj / km"] = out["Futással arányos ktg / km"] + out["Fix ktg / km"]
    out["Nullszaldós díj / km (szcenárió)"] = out["Futással arányos ktg / km"] + out["Fix ktg (szcenárió) / km"]
    # Szükséges díj az elvárt árbevétel-arányos eredményhez: díj × (1 − elvárt) = költség/km
    out["Szükséges díj / km"] = out["Nullszaldós díj / km"] / (1 - elvart)
    out["Szükséges díj / km (szcenárió)"] = out["Nullszaldós díj / km (szcenárió)"] / (1 - elvart)
    out["Hiányzó díj / km"] = (out["Szükséges díj / km"] - out["Bevétel / km"]).clip(lower=0)
    out["Hiányzó díj / km (szcenárió)"] = (out["Szükséges díj / km (szcenárió)"] - out["Bevétel / km"]).clip(lower=0)
    out["Szükséges díjemelés %"] = out["Hiányzó díj / km"] / out["Bevétel / km"] * 100
    out["Árbevétel-arányos eredmény %"] = out["Eredmény"] / out["Bevétel"] * 100
    return out.reset_index()


def besorol(df: pd.DataFrame, alap: str = "Eredmény", min_kor: int = 3, elvart: float = 0.0) -> pd.DataFrame:
    """Visszatérő viszonylatok besorolása a negatív körök aránya szerint.

    alap: 'Eredmény' | 'Fedezet' | 'Eredmény (szcenárió)'
    """
    df = df[~df["Viszonylat"].astype(str).str.startswith("–")]
    agg = osszesit(df, ["Viszonylat"], elvart)
    neg = df.assign(_neg=df[alap] < 0).groupby("Viszonylat")["_neg"].mean()
    agg["Negatív körök %"] = agg["Viszonylat"].map(neg) * 100
    fedezet_neg = df.assign(_n=df["Fedezet"] < 0).groupby("Viszonylat")["_n"].mean()
    agg["Fedezet negatív %"] = agg["Viszonylat"].map(fedezet_neg) * 100
    agg = agg[agg["Körök"] >= min_kor].copy()

    # 100% neg / ≥2/3 / (1/3, 2/3) / ≤1/3 / 0%
    def kat(p):
        if p >= 100: return KATEGORIAK[0]
        if p <= 0: return KATEGORIAK[4]
        if p >= 200 / 3: return KATEGORIAK[1]
        if p <= 100 / 3: return KATEGORIAK[3]
        return KATEGORIAK[2]

    agg["Kategória"] = pd.Categorical(agg["Negatív körök %"].map(kat), KATEGORIAK, ordered=True)

    def javaslat(r):
        if r["Kategória"] in KATEGORIAK[:2]:
            if r["Fedezet"] < 0:
                return "Vállalkozónak adni (a futással arányos költséget sem fedezi)"
            return "Tartani / árazni (fedezetet termel, a fix költséget nem fedezi)"
        if r["Kategória"] in KATEGORIAK[3:]:
            return "Megtartani, erősíteni"
        return "Figyelni"

    agg["Javaslat"] = agg.apply(javaslat, axis=1)
    return agg.sort_values(["Kategória", "Eredmény / km"]).reset_index(drop=True)


def set_viszonylat(df: pd.DataFrame, szint: str) -> pd.DataFrame:
    df = df.copy()
    df["Viszonylat"] = df[VISZONYLAT_SZINTEK.get(szint, "Export cél")].fillna("–")
    return df


# --------------------------------------------------------------------------- eltérés-okok
OK_MUTATOK = [  # (oszlop, név, egység, "magas rossz?")
    ("Km", "Km", "km", None),
    ("Napok", "Időtartam", "nap", True),
    ("Km / nap", "Km / nap", "km", False),
    ("Rakott km %", "Rakott km", "%", False),
    ("Tankolás l/100km", "Fogyasztás", "l/100km", True),
]
OK_KTG = [  # (oszlop, név)
    ("ktg · Üzemanyag", "Üzemanyag"),
    ("ktg · Útdíj", "Útdíj"),
    ("ktg · Sofőrbér és napidíj", "Sofőrbér, napidíj"),
    ("ktg · Karbantartás", "Karbantartás"),
    ("ktg · Egyéb futás", "Egyéb futás"),
    ("Fix ktg", "Fix költség"),
]


def _kiegeszit(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["Napok"] = pd.to_numeric(df["Menetlevél ∑ nap"], errors="coerce").where(lambda x: x > 0)
    df["Km / nap"] = df["Km"] / df["Napok"]
    df["Tankolás l/100km"] = pd.to_numeric(df.get("Menetlevél tankolás / 100 km"), errors="coerce")
    df["Eredmény / nap"] = df["Eredmény"] / df["Napok"]
    return df


def benchmark(df: pd.DataFrame, min_kor: int = 3) -> pd.DataFrame:
    """Minden körhöz összehasonlítási alap: a viszonylat többi körének km-súlyozott átlaga
    (ha legalább min_kor-1 másik kör van), különben a kiválasztott összes kör átlaga."""
    df = _kiegeszit(df)
    sum_cols = ["Km", "Bevétel", "Napok"] + [c for c, _ in OK_KTG]
    tot = df[sum_cols].sum()
    grp = df.groupby("Viszonylat")[sum_cols].transform("sum")
    n = df.groupby("Viszonylat")["Kör ID"].transform("size")
    sajat = (n - 1) >= max(min_kor - 1, 1)
    # a kör saját magát kihagyja a viszonylat-átlagból
    alap = (grp - df[sum_cols]).where(sajat, other=pd.DataFrame([tot] * len(df), index=df.index))
    out = pd.DataFrame(index=df.index)
    out["Összehasonlítás"] = np.where(sajat, "viszonylat (" + (n - 1).astype(str) + " másik kör)",
                                      "összes kör (kevés azonos viszonylatú)")
    km = alap["Km"]
    out["bm Bevétel / km"] = alap["Bevétel"] / km
    for c, _ in OK_KTG:
        out[f"bm {c} / km"] = alap[c] / km
    out["bm Napok"] = np.where(sajat, alap["Napok"] / (n - 1).where(n > 1), tot["Napok"] / len(df))
    out["bm Km"] = np.where(sajat, km / (n - 1).where(n > 1), tot["Km"] / len(df))
    out["bm Km / nap"] = alap["Km"] / alap["Napok"]
    for c in ["Rakott km %", "Tankolás l/100km"]:
        w = df["Km"]
        if sajat.any():
            g_num = (df[c] * w).groupby(df["Viszonylat"]).transform("sum") - df[c].fillna(0) * w
            g_den = w.where(df[c].notna(), 0).groupby(df["Viszonylat"]).transform("sum") - w.where(df[c].notna(), 0)
            v = g_num / g_den
        else:
            v = pd.Series(np.nan, index=df.index)
        osszes = (df[c] * w).sum() / w.where(df[c].notna(), 0).sum()
        out[f"bm {c}"] = v.where(sajat, osszes)
    return pd.concat([df, out], axis=1)


def okok(df: pd.DataFrame, min_kor: int = 3) -> pd.DataFrame:
    """Körönként az eredmény eltérésének felbontása (EUR) a benchmarkhoz képest."""
    b = benchmark(df, min_kor)
    b["Hatás: Díj"] = (b["Bevétel"] / b["Km"] - b["bm Bevétel / km"]) * b["Km"]
    for c, nev in OK_KTG:
        b[f"Hatás: {nev}"] = -(b[c] / b["Km"] - b[f"bm {c} / km"]) * b["Km"]
    b["bm Eredmény / km"] = b["bm Bevétel / km"] - sum(b[f"bm {c} / km"] for c, _ in OK_KTG)
    b["Eltérés (EUR)"] = (b["Eredmény / km"] - b["bm Eredmény / km"]) * b["Km"]

    def szoveg(r):
        hat = {"Díj": r["Hatás: Díj"], **{n: r[f"Hatás: {n}"] for _, n in OK_KTG}}
        rossz = sorted([(v, k) for k, v in hat.items() if v < -20], key=lambda x: x[0])[:3]
        t = []
        for v, k in rossz:
            if k == "Díj":
                t.append(f"alacsony díj {r['Bevétel / km']:.2f} vs {r['bm Bevétel / km']:.2f} €/km ({v:,.0f} €)")
            elif k == "Fix költség":
                t.append(f"magas fix ktg/km {r['Fix ktg / km']:.2f} vs {r['bm Fix ktg / km']:.2f} – "
                         f"az autó keveset futott a hónapban ({v:,.0f} €)")
            else:
                col = [c for c, n in OK_KTG if n == k][0]
                t.append(f"magas {k.lower()} {r[col] / r['Km']:.2f} vs {r[f'bm {col} / km']:.2f} €/km ({v:,.0f} €)")
        if pd.notna(r["Napok"]) and pd.notna(r["bm Napok"]) and r["Napok"] >= r["bm Napok"] * 1.3 and r["Napok"] - r["bm Napok"] >= 1:
            t.append(f"hosszú kör: {r['Napok']:.0f} vs {r['bm Napok']:.1f} nap")
        if pd.notna(r["Km / nap"]) and pd.notna(r["bm Km / nap"]) and r["Km / nap"] < r["bm Km / nap"] * 0.8:
            t.append(f"lassú: {r['Km / nap']:.0f} vs {r['bm Km / nap']:.0f} km/nap")
        if pd.notna(r["Rakott km %"]) and pd.notna(r["bm Rakott km %"]) and r["Rakott km %"] < r["bm Rakott km %"] - 5:
            t.append(f"sok üres km: rakott {r['Rakott km %']:.0f}% vs {r['bm Rakott km %']:.0f}%")
        if r["Km"] < 0.6 * r["bm Km"]:
            t.append(f"rövid kör: {r['Km']:,.0f} vs {r['bm Km']:,.0f} km")
        return "; ".join(t).replace(",", " ").replace(".", ",") if t else "nincs kiugró eltérés"

    b["Fő okok"] = b.apply(szoveg, axis=1)
    return b


# --------------------------------------------------------------------------- további nézetek
def import_parositas(df: pd.DataFrame, elvart: float = 0.0) -> pd.DataFrame:
    """Exportcélonként: melyik import-felrakó (visszfuvar) hozza a legjobb kört."""
    d = df.assign(**{"Import felrakó": df["Befelé kezdő cím"].map(telephely)
                     .fillna(df["Nemzetközi (semleges) záró cím"].map(telephely)).fillna("– (nincs import)")})
    return osszesit(d, ["Viszonylat", "Import felrakó"], elvart)


def partnerek(df: pd.DataFrame, elvart: float = 0.0) -> pd.DataFrame:
    """Megrendelőnként: azok a körök, amelyekben a partner szerepel (egy kör több partnernél is számít)."""
    d = df.assign(Partner=df["Megbízók"].fillna("–").astype(str).str.split(r"\s*\|\s*")).explode("Partner")
    d["Partner"] = d["Partner"].str.strip()
    out = osszesit(d, ["Partner"], elvart)
    neg = d.assign(_n=d["Eredmény"] < 0).groupby("Partner")["_n"].mean() * 100
    out["Negatív körök %"] = out["Partner"].map(neg)
    return out


def trend(df: pd.DataFrame) -> pd.DataFrame:
    return osszesit(df, ["Viszonylat", "Hónap"])


EXPORT_TIPUSOK = {"Export", "Nemzetközi áruszállítás (exportőr részére)"}
IMPORT_TIPUSOK = {"Import"}
NINCS_NAPLO = "– (nincs fuvarnapló)"


def read_fuvarnaplo(src, nev: str | None = None) -> pd.DataFrame:
    """InnoTMS „Fuvarnapló” export (logbooks_list): fuvarszám, típus, vállalási díj.

    A részfeladatok (15750-1, 15750-2 …) ugyanazt a fuvardíjat ismétlik, ezért fuvaronként
    (a kötőjel előtti szám) egyszer számít.
    """
    if isinstance(src, (bytes, bytearray)):
        src = io.BytesIO(src)
    df = pd.read_excel(src)
    if "Fuvarszám" not in df or "Fuvarfeladat típusa" not in df:
        raise ValueError("Ez nem Fuvarnapló-export (hiányzik a Fuvarszám vagy a Fuvarfeladat típusa oszlop).")
    dij, pnem = "Pontosított vállalási díj", "Pontosított vállalási díj pénznem"
    d = pd.to_numeric(df[dij], errors="coerce")
    elo = pd.to_numeric(df.get("Előkalkulált vállalási díj"), errors="coerce")
    pn = df[pnem].astype(str)
    nem_pont = ~pn.isin(["EUR", "HUF"])  # „Nem pontosított!” -> előkalkulált díj
    d = d.where(~nem_pont, elo)
    pn = pn.where(~nem_pont, df.get("Előkalkulált vállalási díj pénznem", "EUR").astype(str))
    o = pd.DataFrame({
        "fuvar": df["Fuvarszám"].astype(str).str.strip().str.split("-").str[0],
        "tipus": df["Fuvarfeladat típusa"].astype(str).str.strip(),
        "megbizo": df["Megbízó"].astype(str).str.strip() if "Megbízó" in df else np.nan,
        "dij_eur": d.where(pn == "EUR"),
        "penznem": pn,
        "felvetel": pd.to_datetime(df.get("Első Felvételi állomás időkapu (dátum)"), errors="coerce"),
    })
    # Fuvaronkénti rakott km (újabb exportokban: „Összes km (Pontosított)” részfeladatonként) -> törzsenként összeg
    km_oszlop = "Összes km (Pontosított)"
    if km_oszlop in df:
        k = pd.DataFrame({"fuvar": o["fuvar"], "resz": df["Fuvarszám"].astype(str).str.strip(),
                          "km": pd.to_numeric(df[km_oszlop], errors="coerce")}).drop_duplicates("resz")
        k["rossz"] = k["km"].isna() | (k["km"] < 0) | (k["km"] > 6000)  # hiányzó / nyilvánvalóan hibás érték
        kg = k.groupby("fuvar").agg(km=("km", "sum"), rossz=("rossz", "any"))
        o["km"] = o["fuvar"].map(kg["km"].where(~kg["rossz"]))
    else:
        o["km"] = np.nan
    o["Forrás"] = Path(nev or getattr(src, "name", "") or "").name
    return o.drop_duplicates("fuvar")


def kor_fuvarok(korok: pd.DataFrame, naplo: pd.DataFrame) -> pd.DataFrame:
    """Kör × fuvar párosítás a Fuvarnaplóval: a kör „Fuvarszámok” oszlopa szétbontva, fuvaronként egyszer.

    A részfeladatok (15750-1, 15750-2 …) a törzsszámra (15750) képződnek le. Ezt használja minden
    Fuvarnapló-alapú számítás (megbízók, ágak díja és km-e), hogy a párosítás egy helyen legyen.
    """
    n = naplo.drop_duplicates("fuvar").set_index("fuvar")
    e = korok[["Kör ID", "Hónap", "Fuvarszámok", BEVETEL]].copy()
    e["fuvar"] = e["Fuvarszámok"].astype(str).str.split(",")
    e = e.explode("fuvar")
    e["fuvar"] = e["fuvar"].str.strip().str.split("-").str[0]
    e = e[e["fuvar"].str.fullmatch(r"\d+", na=False)].drop_duplicates(["Kör ID", "Hónap", "fuvar"])
    e["tipus"] = e["fuvar"].map(n["tipus"])
    e["ag"] = e["tipus"].map(_ag)
    e["megbizo"] = e["fuvar"].map(n["megbizo"]) if "megbizo" in n else np.nan
    e["dij"] = e["fuvar"].map(n["dij_eur"])
    e["km"] = e["fuvar"].map(n["km"]) if "km" in n else np.nan
    return e


def fuvarnaplo_adatok(korok: pd.DataFrame, naplo: pd.DataFrame | None) -> pd.DataFrame:
    """Körönként minden, ami a Fuvarnaplóból jön (egyszer számolva, a szűréstől függetlenül).

    Visszaad: Kör ID, Hónap + Export / Import megbízó, '<ág> díj', 'Ágak díja forrás', '<ág> km',
    '<ág> üres km', 'Ágak km forrás', valamint Export díj aránya % és Import és egyéb díj.
    A korok lehet a nyers (prepare előtti) tábla is: csak azonosítók, km és címek kellenek belőle.
    """
    k = korok.copy()
    for c in ["Km", "Rakott km", "Üres km", BEVETEL]:
        k[c] = pd.to_numeric(k[c], errors="coerce")
    e = kor_fuvarok(k, naplo) if naplo is not None and not naplo.empty else None
    kulcs = ["Kör ID", "Hónap"]
    out = kor_megbizok(k[kulcs + ["Fuvarszámok"]], naplo, e)[kulcs + ["Export megbízó", "Import megbízó"]]
    out = out.merge(ag_dijak(k, naplo, e), on=kulcs, how="left").merge(ag_km(k, naplo, e), on=kulcs, how="left")
    bev = out[kulcs].merge(k[kulcs + [BEVETEL]], on=kulcs, how="left")[BEVETEL]
    out["Import és egyéb díj"] = bev - out["Export díj"]
    out["Export díj aránya %"] = out["Export díj"] / bev.where(bev > 0) * 100
    return out


def vallalkozoi(p: pd.DataFrame, b: pd.DataFrame, tobblet_kor: float = 50.0) -> pd.DataFrame:
    """Csak az EXPORT szakasz kiadása alvállalkozónak a szerződéses (kiutalt) fuvaroknál.

    Feltevés: több az export, mint az import, így a felszabaduló saját autót másik fuvar váltja ki;
    a fix költség nem marad parlagon. A cél, hogy minden fuvar pluszos legyen: kiadva legalább
    `tobblet_kor` EUR többlet maradjon az exporton.
    Max. alvállalkozói díj / export = átlagos export díj − elvárt többlet (a Fuvarnaplóból).
    Kiadás javasolt: a mindig / többnyire negatív viszonylatoknál.
    p: körök (Export díj oszloppal), b: besorol() eredménye.
    """
    o = b.copy()
    o["Km / kör"] = o["Km"] / o["Körök"]
    o["Díj / kör"] = o["Bevétel"] / o["Körök"]
    o["Saját eredmény / kör"] = o["Eredmény"] / o["Körök"]
    pe = p[p["Viszonylat"].isin(o["Viszonylat"])]
    if "Export díj" in pe:
        ismert = pe[pe["Export díj"].notna() & (pe["Export díj"] > 0)]
        ex = ismert.groupby("Viszonylat").agg(**{"Export díjas körök": ("Kör ID", "size"),
                                                  "Export díj / kör": ("Export díj", "mean"),
                                                  "_bev": ("Bevétel", "sum"), "_exp": ("Export díj", "sum")})
        ex["Export díj aránya %"] = ex["_exp"] / ex["_bev"] * 100
        o = o.merge(ex.drop(columns=["_bev", "_exp"]).reset_index(), on="Viszonylat", how="left")
    else:
        o["Export díjas körök"], o["Export díj / kör"], o["Export díj aránya %"] = 0, np.nan, np.nan
    o["Export díjas körök"] = o["Export díjas körök"].fillna(0).astype(int)
    o["Elvárt többlet / kör"] = tobblet_kor
    o["Max. alvállalkozói díj / export"] = o["Export díj / kör"] - tobblet_kor
    o["Kiadott exportok többlete (EUR)"] = np.where(o["Export díj / kör"].notna(), tobblet_kor * o["Körök"], np.nan)
    neg = o["Kategória"].isin(KATEGORIAK[:2])
    o["Javaslat"] = np.where(neg, "Kiadni", np.where(o["Kategória"] == KATEGORIAK[2], "Figyelni", "Megtartani"))
    rend = {"Kiadni": 0, "Figyelni": 1, "Megtartani": 2}
    return o.sort_values(["Javaslat", "Saját eredmény / kör"], key=lambda c: c.map(rend) if c.name == "Javaslat" else c)


def kor_megbizok(korok: pd.DataFrame, naplo: pd.DataFrame | None, e: pd.DataFrame | None = None) -> pd.DataFrame:
    """Körönként az export és az import megbízó(k) a Fuvarnaplóból (fuvarszám alapján).

    A körfuvar-fájl „Megbízók” oszlopa nem mondja meg, melyik megbízó melyik irány, ezért ez a
    Fuvarnapló „Megbízó” + „Fuvarfeladat típusa” oszlopából jön. Több megbízó esetén „ | ”-vel elválasztva.
    """
    df = korok.copy()
    if naplo is None or naplo.empty or "megbizo" not in naplo or naplo["megbizo"].isna().all():
        df["Export megbízó"] = df["Import megbízó"] = NINCS_NAPLO
        return df
    e = (kor_fuvarok(df, naplo) if e is None else e).assign(van=lambda x: x["tipus"].notna())

    def osszefuz(sor: pd.DataFrame, tipusok: set[str]) -> pd.Series:
        x = sor[sor["tipus"].isin(tipusok) & sor["megbizo"].notna()]
        return x.groupby(["Kör ID", "Hónap"])["megbizo"].agg(lambda v: " | ".join(sorted(set(v))))

    s = pd.DataFrame({"van": e.groupby(["Kör ID", "Hónap"])["van"].any(),
                      "Export megbízó": osszefuz(e, EXPORT_TIPUSOK),
                      "Import megbízó": osszefuz(e, IMPORT_TIPUSOK)})
    for c, nincs in [("Export megbízó", "– (nincs export)"), ("Import megbízó", "– (nincs import)")]:
        s[c] = s[c].where(s[c].notna(), np.where(s["van"], nincs, "– (hiányzik a fuvarnaplóból)"))
    df = df.merge(s[["Export megbízó", "Import megbízó"]].reset_index(), on=["Kör ID", "Hónap"], how="left")
    df[["Export megbízó", "Import megbízó"]] = df[["Export megbízó", "Import megbízó"]].fillna(
        "– (hiányzik a fuvarnaplóból)")
    return df


def megbizo_lista(s: pd.Series) -> list[str]:
    """Egyedi megbízók egy „ | ”-vel összefűzött oszlopból (szűrő opciói)."""
    return sorted(set(s.dropna().astype(str).str.split(r"\s*\|\s*").explode()))


def van_kozos(s: pd.Series, valasztott: list[str]) -> pd.Series:
    """Igaz, ha a kör megbízói között van a kiválasztottak közül legalább egy."""
    v = set(valasztott)
    # mindig bool típus: üres bemenetnél object típusú Series oszlopválasztásnak számítana a df[...]-ben
    return s.fillna("").astype(str).str.split(r"\s*\|\s*").map(lambda x: bool(v.intersection(x))).astype(bool)


# --------------------------------------------------------------------------- export / import bontás
AGAK = ["Export", "Import", "Egyéb"]  # Egyéb: harmadik országos, EU körfuvar, nem exportőr részére, belföldi


def _ag(tipus) -> str | None:
    if not isinstance(tipus, str):
        return None
    if tipus in EXPORT_TIPUSOK:
        return "Export"
    if tipus in IMPORT_TIPUSOK:
        return "Import"
    return "Egyéb"


def ag_dijak(korok: pd.DataFrame, naplo: pd.DataFrame | None, e: pd.DataFrame | None = None) -> pd.DataFrame:
    """Körönként az export, az import és az egyéb fuvarok díja a Fuvarnaplóból (EUR).

    Megosztott körnél a kör díja részarány, ezért az ágak díját ugyanilyen arányban vesszük.
    Ha pontosan egy ág díja ismeretlen (pl. HUF-os fuvar), az = kör díja − a többi ág díja.
    Visszaad: Kör ID, Hónap + '<ág> díj' oszlopok és 'Ágak díja forrás'.
    """
    kulcs = korok[["Kör ID", "Hónap", "Fuvarszámok", BEVETEL]].copy()
    ures = kulcs[["Kör ID", "Hónap"]].copy()
    for a in AGAK:
        ures[f"{a} díj"] = np.nan
    ures["Ágak díja forrás"] = "nincs fuvarnapló"
    if naplo is None or naplo.empty:
        return ures
    e = kor_fuvarok(kulcs, naplo) if e is None else e
    g = e.groupby(["Kör ID", "Hónap"])
    s = pd.DataFrame({"kor_dij": g[BEVETEL].first(), "mind": g["ag"].apply(lambda v: v.notna().all())})
    for a in AGAK:
        x = e[e["ag"] == a].groupby(["Kör ID", "Hónap"])["dij"]
        s[f"{a} db"] = x.size()
        s[f"{a} díj"] = x.sum(min_count=1).where(x.apply(lambda v: v.notna().all()))
    db = s[[f"{a} db" for a in AGAK]].fillna(0)
    s[[f"{a} db" for a in AGAK]] = db
    for a in AGAK:  # ha nincs ilyen fuvar a körben, az ág díja 0
        s.loc[s[f"{a} db"].eq(0) & s["mind"], f"{a} díj"] = 0.0
    dijak = s[[f"{a} díj" for a in AGAK]]
    ismeretlen = dijak.isna().sum(axis=1)
    osszes = dijak.sum(axis=1, min_count=1)
    # megosztott kör: kör díja / fuvarok díja arány (csak ha minden ág ismert)
    arany = (s["kor_dij"] / osszes).where(s["mind"] & ismeretlen.eq(0) & (osszes > 0))
    megosztott = arany.notna() & ((arany - 1).abs() > 0.01) & (arany < 1)
    for a in AGAK:
        s[f"{a} díj"] = s[f"{a} díj"] * arany.where(megosztott, 1.0)
    # egy ismeretlen ág: maradék
    egy = s["mind"] & ismeretlen.eq(1)
    maradek = s["kor_dij"] - s[[f"{a} díj" for a in AGAK]].sum(axis=1)
    for a in AGAK:
        m = egy & s[f"{a} díj"].isna()
        s.loc[m, f"{a} díj"] = maradek[m].clip(lower=0)
    teljes = s[[f"{a} díj" for a in AGAK]].notna().all(axis=1) & s["mind"]
    s["Ágak díja forrás"] = np.select(
        [teljes & megosztott, teljes & egy, teljes],
        ["fuvarnapló (megosztott kör, arányosítva)", "fuvarnapló (egy ág a kör díjából számolva)", "fuvarnapló"],
        "hiányzik a fuvarnaplóból")
    for a in AGAK:
        s.loc[~teljes, f"{a} díj"] = np.nan
    out = ures[["Kör ID", "Hónap"]].merge(
        s[[f"{a} díj" for a in AGAK] + ["Ágak díja forrás"]].reset_index(), on=["Kör ID", "Hónap"], how="left")
    out["Ágak díja forrás"] = out["Ágak díja forrás"].fillna("hiányzik a fuvarnaplóból")
    return out


def _naplo_ag_km(korok: pd.DataFrame, naplo: pd.DataFrame | None, e: pd.DataFrame | None = None) -> pd.DataFrame:
    """Körönként az ágak rakott km-e a Fuvarnapló „Összes km (Pontosított)” oszlopából (ha van)."""
    if naplo is None or naplo.empty or "km" not in naplo or naplo["km"].isna().all():
        return pd.DataFrame(columns=["Kör ID", "Hónap"] + AGAK)
    e = kor_fuvarok(korok, naplo) if e is None else e
    ok = e.groupby(["Kör ID", "Hónap"]).apply(lambda g: g["ag"].notna().all() and g["km"].notna().all())
    t = e.pivot_table(index=["Kör ID", "Hónap"], columns="ag", values="km", aggfunc="sum")
    t = t.reindex(columns=AGAK).fillna(0.0)
    return t[ok.reindex(t.index).fillna(False).astype(bool)].reset_index()


def ag_km(korok: pd.DataFrame, naplo: pd.DataFrame | None = None, e: pd.DataFrame | None = None) -> pd.DataFrame:
    """Körönként az export, egyéb (semleges) és import szakasz km-e.

    0. Ha a Fuvarnaplóban van fuvaronkénti km („Összes km (Pontosított)”), és ezek összege egyezik
       a kör rakott km-ével (±3%), az ágak rakott km-e ebből jön (tény), csak az üres km becsült.
    1. Különben becslés címekből (irányítószám → koordináta, légvonal × 1,25):
       rakott: export = kifelé kezdő → kifelé záró, egyéb = semleges kezdő → záró,
       import = befelé kezdő → befelé záró;
       üres rávezetés: egyéb = kifelé záró → semleges kezdő, import = előző lerakó → befelé kezdő.
    2. Arányosítás a kör tényleges km-ére: a rakott becslések a kör rakott km-ére, a rávezetések
       az üres km-re. Az üres km-et annak az ágnak számoljuk, amelyik felrakójához vezetett
       (pl. a hosszú üres rávezetés az importot terheli). Ha nincs becsült rávezetés, az üres km
       a rakott km arányában oszlik.
    """
    from . import geo

    def pont(cim, alap=None):
        return geo.koordinata(cim, alap)

    naplo_km = _naplo_ag_km(korok, naplo, e).set_index(["Kör ID", "Hónap"])
    sorok = []
    for r in korok[["Kör ID", "Hónap", "Km", "Rakott km", "Üres km",
                    "Kifelé kezdő cím", "Kifelé záró cím", "Nemzetközi (semleges) kezdő cím",
                    "Nemzetközi (semleges) záró cím", "Befelé kezdő cím", "Befelé záró cím"]].itertuples(index=False):
        kk, kz = pont(r[5], "HU"), pont(r[6])
        sk, sz = pont(r[7]), pont(r[8])
        bk, bz = pont(r[9]), pont(r[10], "HU")
        van = {"Export": isinstance(r[5], str) or isinstance(r[6], str),
               "Egyéb": isinstance(r[7], str) or isinstance(r[8], str),
               "Import": isinstance(r[9], str) or isinstance(r[10], str)}
        rakott = {"Export": geo.kozuti_km(kk, kz) if van["Export"] else 0.0,
                  "Egyéb": geo.kozuti_km(sk, sz) if van["Egyéb"] else 0.0,
                  "Import": geo.kozuti_km(bk, bz) if van["Import"] else 0.0}
        elozo = kz if van["Export"] else None
        raves = {"Export": 0.0,
                 "Egyéb": (geo.kozuti_km(elozo, sk) or 0.0) if van["Egyéb"] else 0.0}
        if van["Egyéb"] and sz is not None:
            elozo = sz
        raves["Import"] = (geo.kozuti_km(elozo, bk) or 0.0) if van["Import"] else 0.0
        hiany = any(v is None for v in rakott.values())
        km = float(r[2]) if pd.notna(r[2]) else np.nan
        rk = float(r[3]) if pd.notna(r[3]) else np.nan
        uk = float(r[4]) if pd.notna(r[4]) else np.nan
        if pd.isna(rk) or pd.isna(uk) or abs((rk + uk) - km) > max(5.0, 0.02 * km):
            rk, uk = km, 0.0  # nincs rakott/üres bontás: minden km rakottként oszlik
        sor = {"Kör ID": r[0], "Hónap": r[1]}
        forras = "becslés címekből, a kör km-ére arányosítva"
        if (r[0], r[1]) in naplo_km.index and rk > 0:
            nk = naplo_km.loc[(r[0], r[1])]
            if abs(float(nk.sum()) - rk) <= 0.03 * rk:
                rakott = {a: float(nk[a]) for a in AGAK}
                hiany = False
                forras = "Fuvarnapló km (rakott) + becsült üres km"
        ossz_r = sum(v or 0.0 for v in rakott.values())
        ossz_u = sum(raves.values())
        for a in AGAK:
            if hiany or ossz_r <= 0 or pd.isna(km):
                sor[f"{a} km"] = sor[f"{a} üres km"] = np.nan
                continue
            r_km = rk * (rakott[a] or 0.0) / ossz_r
            u_km = uk * (raves[a] / ossz_u if ossz_u > 0 else (rakott[a] or 0.0) / ossz_r)
            sor[f"{a} km"] = r_km + u_km
            sor[f"{a} üres km"] = u_km
        sor["Ágak km forrás"] = "nincs becslés (ismeretlen cím)" if hiany or ossz_r <= 0 else forras
        sorok.append(sor)
    return pd.DataFrame(sorok)


# Az üres km felosztása az ágak között (Peti döntése 2026-12-18: alapból a rakott km arányában)
URES_MODOK = {
    "Rakott km arányában": "aranyos",
    "Import viseli (átállás az import felrakóhoz)": "import",
    "Fele-fele export és import": "fele",
}
URES_ALAP = "Rakott km arányában"


def ures_felosztas(df: pd.DataFrame, mod: str = URES_ALAP) -> pd.DataFrame:
    """Az ágak km-ét az üres km választott felosztásával adja vissza ('<ág> km', '<ág> üres km').

    A betöltéskor számolt ág_km() az üres rávezetést annak az ágnak adja, amelyik felrakójához vezetett
    (ez az „Import viseli” mód). A rakott km nem változik, csak az üres km oszlik másként; a kör üres km-e
    összesen ugyanannyi marad.
    """
    m = URES_MODOK.get(mod, mod)
    rakott = {a: (df[f"{a} km"] - df[f"{a} üres km"]) for a in AGAK}
    ures = {a: df[f"{a} üres km"] for a in AGAK}
    if m == "aranyos":
        ossz_r = sum(rakott.values())
        ossz_u = sum(ures.values())
        ures = {a: ossz_u * (rakott[a] / ossz_r.where(ossz_r > 0)) for a in AGAK}
    elif m == "fele":
        van_exp = rakott["Export"] > 0
        fel = ures["Import"] / 2
        ures = {"Export": ures["Export"] + fel.where(van_exp, 0.0),
                "Import": ures["Import"] - fel.where(van_exp, 0.0),
                "Egyéb": ures["Egyéb"]}
    out = {}
    for a in AGAK:
        out[f"{a} üres km"] = ures[a]
        out[f"{a} km"] = rakott[a] + ures[a]
    return pd.DataFrame(out, index=df.index)


def ag_bontas(korok: pd.DataFrame, ures_mod: str = URES_ALAP) -> pd.DataFrame:
    """Körönként export és import (és egyéb) ág: díj, km, €/km és eredmény.

    A díjak és km-ek már a körökön vannak (fuvarnaplo_adatok, betöltéskor egyszer számolva).
    Az üres km az ágak között `ures_mod` szerint oszlik (URES_MODOK).
    Költség: a kör teljes költsége (futással arányos + fix) km-arányosan oszlik az ágakra, vagyis
    minden ág a kör önköltség/km-ével számol. Ág eredménye = ág díja − önköltség/km × ág km.
    """
    df = korok
    if df.empty or f"{AGAK[0]} km" not in df:
        return df.assign(**{f"{a} {m}": np.nan for a in AGAK for m in ["díj", "km", "eredmény"]}, Bontható=False,
                         **{"Mínuszos ág": "–"})
    fk = ures_felosztas(df, ures_mod)
    df = pd.concat([df.drop(columns=list(fk.columns)), fk], axis=1)
    uj = {"Önköltség / km": (df["Futással arányos ktg"] + df["Fix ktg"]) / df["Km"].where(df["Km"] > 0)}
    futas_km = df["Futással arányos ktg"] / df["Km"].where(df["Km"] > 0)
    for a in AGAK:
        km = df[f"{a} km"].where(df[f"{a} km"] > 0)
        uj[f"{a} díj / km"] = df[f"{a} díj"] / km
        uj[f"{a} eredmény"] = df[f"{a} díj"] - uj["Önköltség / km"] * df[f"{a} km"]
        uj[f"{a} fedezet"] = df[f"{a} díj"] - futas_km * df[f"{a} km"]
    df = pd.concat([df.drop(columns=[c for c in uj if c in df]), pd.DataFrame(uj, index=df.index)], axis=1)
    df["Bontható"] = df[[f"{a} díj" for a in AGAK]].notna().all(axis=1) & \
        df[[f"{a} km" for a in AGAK]].notna().all(axis=1)

    neg = {a: (df[f"{a} km"] > 0) & (df[f"{a} eredmény"] < 0) for a in AGAK}
    lista = pd.Series("", index=df.index)
    for a in AGAK:
        lista = lista.mask(neg[a], np.where(lista.eq(""), a, lista + " + " + a))
    df["Mínuszos ág"] = np.select(
        [~df["Bontható"], neg["Export"] & neg["Import"], lista.eq("")], ["–", "Export és import", "Egyik sem"], lista)
    return df


def ag_osszesit(df: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    """Ág-bontás összesítése (pl. viszonylatonként), csak a bontható körökből."""
    d = df[df["Bontható"]].copy()
    if d.empty:
        return pd.DataFrame(columns=by + ["Körök"])
    d["_ktg"] = d["Futással arányos ktg"] + d["Fix ktg"]
    agg = {"Körök": ("Kör ID", "size"), "Km": ("Km", "sum"), "Bevétel": ("Bevétel", "sum"), "_ktg": ("_ktg", "sum"),
           "Eredmény": ("Eredmény", "sum")}
    for a in AGAK:
        agg[f"{a} körök"] = (f"{a} km", lambda v: int((v > 0).sum()))
        agg[f"{a} díj"] = (f"{a} díj", "sum")
        agg[f"{a} km"] = (f"{a} km", "sum")
        agg[f"{a} üres km"] = (f"{a} üres km", "sum")
        agg[f"{a} eredmény"] = (f"{a} eredmény", "sum")
        agg[f"{a} neg"] = (f"{a} eredmény", lambda v: int((v < -0.5).sum()))
    o = d.groupby(by, dropna=False).agg(**agg)
    o["Önköltség / km"] = o["_ktg"] / o["Km"].where(o["Km"] > 0)
    o["Kör díj / km"] = o["Bevétel"] / o["Km"].where(o["Km"] > 0)
    for a in AGAK:
        o[f"{a} díj / km"] = o[f"{a} díj"] / o[f"{a} km"].where(o[f"{a} km"] > 0)
        o[f"{a} eredmény / km"] = o[f"{a} eredmény"] / o[f"{a} km"].where(o[f"{a} km"] > 0)
        o[f"{a} km / kör"] = o[f"{a} km"] / o[f"{a} körök"].where(o[f"{a} körök"] > 0)
        o[f"{a} üres km %"] = o[f"{a} üres km"] / o[f"{a} km"].where(o[f"{a} km"] > 0) * 100
        o[f"{a} negatív %"] = o[f"{a} neg"] / o[f"{a} körök"].where(o[f"{a} körök"] > 0) * 100

    def minuszos(r):
        neg = [a for a in ["Export", "Import"] if r[f"{a} körök"] > 0 and r[f"{a} eredmény"] < 0]
        if r["Egyéb körök"] > 0 and r["Egyéb eredmény"] < 0:
            neg.append("Egyéb")
        if not neg:
            return "Egyik sem"
        if {"Export", "Import"} <= set(neg):
            return "Export és import"
        return " + ".join(neg)

    o["Mínuszos ág"] = o.apply(minuszos, axis=1)
    return o.drop(columns=["_ktg"]).reset_index()
