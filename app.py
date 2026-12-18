"""Körfuvar-elemzés · Bábolna Sped (A2 design: navy felső sáv, teljes szélesség)."""
from __future__ import annotations

import base64
import io
import re
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from korfuvar import data as kd
from korfuvar import sheets
from korfuvar import sugo
# Streamlit Cloud frissítés után a régi korfuvar-modulok a memóriában maradhatnak: ilyenkor újratöltjük őket
if not hasattr(kd, "ures_felosztas") or not hasattr(sugo, "FEJEZETEK"):
    import importlib
    for _m in (kd, sheets, sugo):
        importlib.reload(_m)
import bsp_guard
if not hasattr(bsp_guard, 'help_html'):  # Streamlit Cloud frissítés után a régi modul maradhat a memóriában
    import importlib
    importlib.reload(bsp_guard)
from bsp_guard import help_html, portal_link_html, require_access

ROOT = Path(__file__).parent
NAVY, YELLOW, BG, BORDER, MUTED = "#2A3756", "#F2E47D", "#F4F5F8", "#E3E6EC", "#5B6475"
# negatív = narancs, pozitív = kék (világosságban is eltérnek)
KAT_SZIN = {
    "Mindig negatív": "#B54708",
    "Többnyire negatív": "#F5A35C",
    "Vegyes": "#B8BEC9",
    "Többnyire pozitív": "#7E93C9",
    "Mindig pozitív": NAVY,
}
EUR = "{:,.0f} €"
EURKM = "{:,.3f} €/km"

st.set_page_config(page_title="Körfuvar-elemzés | Bábolna Sped",
                   page_icon=str(ROOT / "assets" / "logo_ui.png"), layout="wide",
                   initial_sidebar_state="collapsed")


# --------------------------------------------------------------------------- arculat
@st.cache_data(show_spinner=False)
def asset64(name: str) -> str:
    return base64.b64encode((ROOT / "assets" / name).read_bytes()).decode()


def brand():
    fonts = "".join(
        f"@font-face{{font-family:{fam};src:url(data:font/ttf;base64,{asset64(fn)})}}"
        for fam, fn in [("Fira", "FiraSans-Regular.ttf"), ("Montserrat", "Montserrat.ttf")])
    st.markdown("<style>" + fonts + f"""
    html,body,.stApp{{font-family:Fira,sans-serif;color:#1F2937}}
    .stApp{{background:{BG}}}
    header[data-testid="stHeader"]{{display:none}}
    [data-testid="stSidebar"],[data-testid="collapsedControl"]{{display:none}}
    .block-container{{padding-top:0;max-width:1360px}}
    h1,h2,h3,h4{{font-family:Montserrat,sans-serif!important;color:{NAVY}}}
    .topbar{{background:{NAVY};color:#fff;margin:0 calc(50% - 50vw) 16px;padding:0 calc(50vw - 50% + 1rem)}}
    .topbar-in{{min-height:64px;display:flex;flex-wrap:wrap;align-items:center;gap:12px 20px}}
    .topbar img{{height:40px;background:#fff;border-radius:8px;padding:2px}}
    .crumb{{display:flex;align-items:center;gap:10px;font-size:14px}}
    .crumb .apps{{background:rgba(255,255,255,.08);padding:9px 14px;border-radius:10px}}
    .crumb .sep{{color:#7D88A3}} .crumb .cur{{color:{YELLOW};font-weight:600}}
    .pagehead{{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 16px;margin-bottom:10px}}
    .pagehead h1{{margin:0;padding:0;font-size:24px;letter-spacing:-.01em}}
    .pagehead p{{margin:0;color:{MUTED};font-size:14px}}
    .kpi{{background:#fff;border:1px solid {BORDER};border-radius:14px;padding:18px 20px;height:100%;
          display:flex;flex-direction:column;gap:8px}}
    .kpi.dark{{background:{NAVY};border-color:{NAVY};color:#fff}}
    .kpi .l{{font-size:13px;color:{MUTED}}} .kpi.dark .l{{color:#C9D0DF}}
    .kpi .v{{font-family:Montserrat,sans-serif;font-weight:700;font-size:30px;color:{NAVY};
             font-variant-numeric:tabular-nums;letter-spacing:-.02em}}
    .kpi.dark .v{{color:#fff}}
    .kpi .s{{font-size:12px;color:{MUTED}}} .kpi.dark .s{{color:#C9D0DF}}
    .pill{{align-self:flex-start;font-size:12px;font-weight:600;color:{NAVY};background:{YELLOW};
           padding:3px 10px;border-radius:999px}}
    .note{{background:#FBF7D9;border:1px solid #E9DC7A;border-radius:12px;padding:12px 16px;
           font-size:14px;color:{NAVY};margin:6px 0 14px}}
    .card{{background:#fff;border:1px solid {BORDER};border-radius:14px;padding:16px 18px}}
    [data-testid="stTabs"] button[role="tab"]{{font-size:15px;height:44px}}
    [data-testid="stTabs"] [aria-selected="true"]{{color:{NAVY};font-weight:600}}
    [data-testid="stTabs"] [data-baseweb="tab-highlight"]{{background:{NAVY}}}
    div.stDownloadButton>button,div.stButton>button[kind="primary"]{{background:{YELLOW};color:{NAVY};
        border:0;border-radius:10px;font-weight:600;min-height:44px}}
    [data-testid="stExpander"],[data-testid="stFileUploader"]{{background:#fff;border-radius:12px}}
    .st-key-szurosav{{background:#fff;border:1px solid {BORDER};border-radius:14px;padding:14px 18px 6px}}
    .st-key-szurosav h5{{margin:0;font-size:15px}}
    .talalat{{font-size:14px;color:{MUTED};margin:2px 0 10px}} .talalat b{{color:{NAVY}}}
    .htab-wrap{{overflow-x:auto;background:#fff;border:1px solid {BORDER};border-radius:10px;margin-bottom:14px}}
    table.htab{{border-collapse:collapse;width:100%;font-size:14px;font-variant-numeric:tabular-nums}}
    table.htab th{{background:#F8F9FB;color:{MUTED};font-weight:500;text-align:right;vertical-align:bottom;
        white-space:normal;line-height:1.25;padding:8px 10px;border-bottom:1px solid {BORDER};min-width:70px}}
    table.htab td{{text-align:right;padding:7px 10px;border-bottom:1px solid #EEF0F4;white-space:nowrap}}
    table.htab th:first-child,table.htab td:first-child{{text-align:left}}
    table.htab tr:last-child td{{border-bottom:0}}
    </style>""", unsafe_allow_html=True)
    st.markdown(f"""<div class="topbar"><div class="topbar-in">
      <img src="data:image/png;base64,{asset64('logo_ui.png')}" alt="Bábolna Sped">
      <div class="crumb">{portal_link_html()}<span class="sep">/</span>
      <span class="cur">Körfuvar-elemzés</span></div>
      {help_html(sugo.CIM, sugo.BEVEZETO, sugo.FEJEZETEK, sugo.LABLEC)}</div></div>""", unsafe_allow_html=True)


def kpi(col, label, value, sub="", dark=False, pill=None):
    col.markdown(
        f'<div class="kpi{" dark" if dark else ""}"><span class="l">{label}</span>'
        f'<span class="v">{value}</span>'
        + (f'<span class="pill">{pill}</span>' if pill else "")
        + (f'<span class="s">{sub}</span>' if sub else "") + "</div>", unsafe_allow_html=True)


def fmt(x, f=EURKM):
    return "–" if pd.isna(x) else f.format(x).replace(",", " ").replace(".", ",")


def szam_hu(s: str) -> float:
    """Magyar formátumú szöveg -> szám: '1 234,5' -> 1234.5; üres -> NaN. Pontot is elfogad tizedesnek."""
    s = str(s).replace("\u00a0", "").replace(" ", "").replace(",", ".")
    return np.nan if s == "" else float(s)


def _printf_py(f: str) -> str:
    """Streamlit/printf formátum -> Python formátum ezres tagolással: '%.0f €' -> '{:,.0f} €'."""
    return re.sub(r"%\.(\d)f", r"{:,.\1f}", f).replace("%%", "%")


def tabla(hely, df: pd.DataFrame, column_config: dict | None = None, **kw):
    """st.dataframe magyar számformátummal: ezres tagolás szóközzel, tizedesvessző (1 234,56).

    A NumberColumn/ProgressColumn printf-formátumát Styler-formázásra cseréli (a rendezés a
    számértéken marad). Formátum nélküli számoszlop: egész → 0 tizedes, tört → 2 tizedes.
    Az azonosító oszlopok (… ID) tagolás nélkül maradnak.
    """
    cc = {k: (dict(v, type_config=dict(v["type_config"])) if isinstance(v, dict) and "type_config" in v else v)
          for k, v in (column_config or {}).items()}
    formatum = {}
    for c in df.columns:
        if not pd.api.types.is_numeric_dtype(df[c]) or pd.api.types.is_bool_dtype(df[c]):
            continue
        if "ID" in str(c).split():
            formatum[c] = lambda v: "" if pd.isna(v) else f"{v:.0f}"
            continue
        v = cc.get(c)
        tc = v.get("type_config") if isinstance(v, dict) else None
        if tc and tc.get("type") == "progress":
            continue
        if tc and tc.get("format"):
            f = _printf_py(tc["format"])
            if tc.get("type") == "number":
                tc.pop("format")
        else:
            egesz = pd.api.types.is_integer_dtype(df[c]) or bool(
                (df[c].dropna() % 1 == 0).all()) if len(df[c].dropna()) else True
            f = "{:,.0f}" if egesz else "{:,.2f}"
        formatum[c] = (lambda f_: lambda x: fmt(x, f_))(f)
    if isinstance(df.columns, pd.MultiIndex) or not df.columns.is_unique:
        return hely.dataframe(df, column_config=cc, **kw)
    return hely.dataframe(df.style.format(formatum, na_rep="–"), column_config=cc, **kw)


def html_table(df: pd.DataFrame, formatumok: dict[str, str], fejlec: dict[str, str] | None = None):
    """Kis összesítő táblák HTML-ként: a fejléc több sorba törhet, így nem csúszik szét a táblázat."""
    fejlec = fejlec or {}
    th = "".join(f"<th>{fejlec.get(c, c)}</th>" for c in df.columns)
    sorok = "".join("<tr>" + "".join(
        f"<td>{fmt(v, formatumok[c]) if c in formatumok else v}</td>" for c, v in r.items()) + "</tr>"
        for _, r in df.iterrows())
    st.markdown(f'<div class="htab-wrap"><table class="htab"><thead><tr>{th}</tr></thead>'
                f'<tbody>{sorok}</tbody></table></div>', unsafe_allow_html=True)


def style_fig(fig, h=380):
    fig.update_layout(height=h, margin=dict(l=8, r=8, t=36, b=8), paper_bgcolor="#fff",
                      plot_bgcolor="#fff", font=dict(family="Fira, sans-serif", color="#1F2937"),
                      legend=dict(orientation="h", y=-0.18, title=None), separators=", ")
    # tengelyfeliratok: teljes szám ezres tagolással (20 000, nem 20k), a separators=", " miatt szóközzel
    fig.update_xaxes(showgrid=False, linecolor=BORDER, separatethousands=True, exponentformat="none")
    fig.update_yaxes(gridcolor="#EDEFF3", zerolinecolor="#9CA3AF", separatethousands=True, exponentformat="none")
    return fig


def excel_formatum(oszlop: str, s: pd.Series) -> str | None:
    """Excel-számformátum oszlopnév alapján. A magyar Excel ezt 1 234,567 alakban mutatja."""
    if not pd.api.types.is_numeric_dtype(s) or pd.api.types.is_bool_dtype(s):
        return None
    n = str(oszlop)
    if "ID" in n.split():
        return "0"
    if "/ km" in n or "€/km" in n or "/ rakott km" in n:
        return "#,##0.000"
    if "%" in n:
        return "#,##0.0"
    if re.search(r"díj|eredmény|hatás|ktg|bevétel|eltérés|fedezet|karbantartás|\bkm\b", n.lower()):
        return "#,##0"  # euróösszeg és km: egészre
    if (s.dropna() % 1 == 0).all():
        return "#,##0"
    return "#,##0" if s.abs().median() >= 100 else "#,##0.0"  # összeg / km egész, nap, l/100km 1 tizedes


def excel_lap(xw, df: pd.DataFrame, lap: str):
    """DataFrame Excel-lapra, számformátummal, rögzített fejléccel és olvasható oszlopszélességgel."""
    df.to_excel(xw, sheet_name=lap, index=False)
    ws = xw.sheets[lap]
    ws.freeze_panes = "A2"
    for j, c in enumerate(df.columns, start=1):
        betu = ws.cell(row=1, column=j).column_letter
        ws.column_dimensions[betu].width = min(max(len(str(c)) + 2, 10), 40)
        f = excel_formatum(c, df[c])
        if f:
            for cella in ws[betu][1:]:
                cella.number_format = f


# --------------------------------------------------------------------------- adatok
def secret(kulcs, alap=None):
    try:
        return st.secrets.get(kulcs, alap)
    except Exception:  # nincs secrets.toml
        return alap


@st.cache_data(ttl=600, show_spinner="Létszámadatok lekérése a Google-táblázatból…")
def flotta_google(url: str, evek: tuple[int, ...], creds: tuple | None) -> tuple[pd.DataFrame, str]:
    """A létszám-táblázat legfeljebb 10 percig tárolva (a „Létszám frissítése” gomb azonnal újraolvassa)."""
    df = sheets.load_flotta_google(url, list(evek), dict(creds) if creds else None)
    return df, f"{pd.Timestamp.now(tz='Europe/Budapest'):%Y.%m.%d. %H:%M}"


@st.cache_data(show_spinner="Körfuvarok betöltése…")
def betolt(files: tuple[tuple[str, bytes], ...]) -> pd.DataFrame:
    frames = [kd.read_korfuvar_file(b, nev) for nev, b in files]
    return pd.concat(frames, ignore_index=True).drop_duplicates(subset=["Kör ID", "Fuvarszámok"])


def forrasfajlok(feltoltott, minta: str = "korfuvarok_*.xlsx") -> tuple[tuple[str, bytes], ...]:
    if feltoltott:
        return tuple((f.name, f.getvalue()) for f in feltoltott)
    helyi = sorted((ROOT / "data").glob(minta))
    return tuple((p.name, p.read_bytes()) for p in helyi)


@st.cache_data(show_spinner="Fuvarnapló betöltése…")
def betolt_naplo(files: tuple[tuple[str, bytes], ...]) -> pd.DataFrame | None:
    if not files:
        return None
    n = pd.concat([kd.read_fuvarnaplo(b, nev) for nev, b in files], ignore_index=True)
    # több napló esetén az a sor maradjon, amelyikben van km (újabb export)
    return n.sort_values("km", na_position="last", key=lambda s: s.isna()).drop_duplicates("fuvar")


@st.cache_data(show_spinner="Fuvarnapló összekapcsolása a körökkel…")
def naplo_kapcsolas(files: tuple, naplo_files: tuple) -> pd.DataFrame:
    """Megbízók, ágak díja és km-e körönként. Csak új fájl feltöltésekor számol újra."""
    return kd.fuvarnaplo_adatok(betolt(files), betolt_naplo(naplo_files))


@st.cache_data(show_spinner="Mutatók számítása…", max_entries=4)
def elokeszit(files: tuple, naplo_files: tuple, flotta: pd.DataFrame, cel: dict | None, egyszeri: bool,
              szint: str) -> tuple[pd.DataFrame, list[str]]:
    """Minden kör minden számolt mezővel. Csak fájl- vagy beállításváltáskor számol újra, szűréskor nem."""
    adat = kd.prepare(betolt(files), kd.load_besorolas(), flotta, cel, egyszeri_szures=egyszeri)
    korok = adat.korok.merge(naplo_kapcsolas(files, naplo_files), on=["Kör ID", "Hónap"], how="left")
    return kd.set_viszonylat(korok, szint), adat.besorolatlan


def letszam(sheet_url: str, evek: tuple[int, ...]) -> tuple[pd.DataFrame, str, str | None]:
    """Havi létszám: a Google-táblázatból; ha nincs megadva vagy nem érhető el, a config/ mappából
    (helyi futtatás). Visszaad: tábla, forrás leírása, hibaüzenet."""
    hiba = None
    if sheet_url:
        try:
            creds = secret("gcp_service_account") or secret("google_service_account")
            df, mikor = flotta_google(sheet_url, evek, tuple(dict(creds).items()) if creds else None)
            return df, f"Google-táblázat ({', '.join(map(str, evek))}), lekérve: {mikor}", None
        except Exception as e:  # noqa: BLE001 – bármilyen hiba esetén jelzünk és tartalékra váltunk
            hiba = f"{type(e).__name__}: {e}"[:300]
    df = kd.load_flotta()
    return df, ("config/ mappa" if len(df) else "nincs létszámadat"), hiba


brand()
USER = require_access("korfuvar")  # Google-belépés + jogosultság a portál táblájából
st.markdown('<div class="pagehead"><h1>Körfuvar-elemzés</h1>'
            '<p>Visszatérő viszonylatok eredménye EUR/km-ben, tényleges és teljes sofőrállományú szcenárióval</p></div>',
            unsafe_allow_html=True)

with st.expander("Forrásfájlok és beállítások", expanded=False):
    c1, c2 = st.columns([3, 2])
    feltoltott = c1.file_uploader("Körfuvar-fájlok (korfuvarok_ÉÉÉÉ_HH.xlsx)", type="xlsx",
                                  accept_multiple_files=True,
                                  help="Ha nem töltesz fel semmit, a data/ mappában lévő fájlokat használja.")
    c1.caption("Forrás: a körfuvar-fájlokat egyelőre Gyarmati Viktor küldi.")
    szint = c2.selectbox("Viszonylat = ", list(kd.VISZONYLAT_SZINTEK), index=0,
                         help="Export célállomás: a kifelé lerakó telephely, bármilyen import jön is vissza.")
    min_kor = c2.number_input("Besorolás: visszatérőnek számít legalább ennyi kör", 2, 20, 3,
                              help="A Viszonylatok és a Vállalkozói összevetés besorolásához. A körök szűréséhez "
                                   "a felső szűrősáv „Visszatérő viszonylat” mezőjét használd.")
    alap = c2.radio("Besorolás alapja", ["Eredmény", "Fedezet", "Eredmény (szcenárió)"], horizontal=True,
                    help="Eredmény = bevétel − teljes költség. Fedezet = bevétel − futással arányos költség.")
    egyszeri = c2.checkbox("Egyszeri, kiugró karbantartás kiszűrése", value=True,
                           help="Ha egy kör karbantartási költsége a medián €/km több mint 3-szorosa és legalább "
                                "300 €-val több annál, a többletet (pl. nagyjavítás) nem terheljük a körre. "
                                "A kiszűrt tételek az Összes fuvar fül alján (Adatminőség) láthatók.")
    sheet_url = c1.text_input("Létszám: „Éves fajlagos fuvarozási mutatók” Google-táblázat hivatkozása",
                              value=secret("flotta_sheet_url", ""),
                              help="Streamlit Cloudon a secrets „flotta_sheet_url” kulcsában tárold, így nem kell beírni.")
    if c1.button("Létszám frissítése a Google-táblázatból"):
        flotta_google.clear()
    naplo_fajlok = c1.file_uploader("Fuvarnapló-export(ok) az export díjához (InnoTMS logbooks_list.xlsx)", type="xlsx",
                                    accept_multiple_files=True,
                                    help="Fuvarszám, fuvarfeladat típusa, vállalási díj és km. Ebből számolja a körök "
                                         "export és import ágának díját és km-ét. Több hónap egyszerre is "
                                         "feltölthető; a hónap eleji körök miatt az előző hónap vége is kell.")
    c1.caption("Forrás: InnoTMS, a „09-24-08 Sped – Új fuvarfeladat – Fuvarnapló” oldalról tölthető le.")
    st.caption("Költségbesorolás (fix / futással arányos): config/koltseg_besorolas.csv. "
               "A havi létszám és a cél-sofőrszám a „Szcenárió és létszám” fülön kézzel is átírható.")

files = forrasfajlok(feltoltott)
if not files:
    st.info("Tölts fel legalább egy körfuvar-fájlt, vagy másold őket a data/ mappába.")
    st.stop()

naplo_files = forrasfajlok(naplo_fajlok, "fuvarnaplo_*.xlsx")
try:
    naplo = betolt_naplo(naplo_files)
    naplo_hiba = None
except Exception as e:  # noqa: BLE001
    naplo, naplo_hiba, naplo_files = None, f"{type(e).__name__}: {e}"[:300], ()

evek = tuple(sorted({int(h[:4]) for h in betolt(files)["Hónap"].dropna().astype(str) if h[:4].isdigit()}))
flotta, flotta_forras, flotta_hiba = letszam(sheet_url, evek)
if st.session_state.get("flotta_kezi") is not None:  # a Szcenárió és létszám fülön kézzel átírt értékek
    flotta = st.session_state["flotta_kezi"].combine_first(flotta.set_index("honap")).reset_index()
    flotta_forras += " · kézzel módosítva"
if flotta_hiba:
    st.warning(f"**A létszám Google-táblázata most nem érhető el**, ezért "
               f"{'a config/ mappában lévő fájlt használom' if len(flotta) else 'nincs létszámadat (a szcenárió nem módosít, a Szcenárió és létszám fülön kézzel beírható)'}. "
               f"Ok: {flotta_hiba}")
elif not sheet_url and not len(flotta):
    st.info("Nincs megadva a létszám Google-táblázata (secrets: flotta_sheet_url). "
            "A havi létszám a „Szcenárió és létszám” fülön kézzel is beírható.")
korok, besorolatlan = elokeszit(files, naplo_files, flotta, st.session_state.get("cel"), egyszeri, szint)
honapok = sorted(korok["Hónap"].dropna().unique())

# --------------------------------------------------------------------------- globális szűrősáv
pk = korok[korok["Pénzügyi körben"]]
dij_max = float(np.ceil(pk["Bevétel / km"].quantile(0.995) * 10) / 10) if len(pk) else 3.0
km_max = float(np.ceil(pk["Km"].max() / 500) * 500) if len(pk) else 10000.0
# select_slider: a feliratok magyar formátumúak lehetnek (a sima slider csak printf-formátumot tud)
DIJ_OPCIOK = [round(x / 100, 2) for x in range(0, int(round(dij_max * 100)) + 1)]
KM_OPCIOK = [float(x) for x in range(0, int(km_max) + 1, 100)]
ELVART_OPCIOK = [x / 2 for x in range(0, 61)]
SZURO_ALAP = {"sz_honap": (honapok[0], honapok[-1]), "sz_orszag": [], "sz_exp": [], "sz_imp": [], "sz_ism": 1,
              "sz_dij": (0.0, dij_max), "sz_km": (0.0, km_max), "sz_elvart": 0.0}
for kulcs, ertek in SZURO_ALAP.items():
    st.session_state.setdefault(kulcs, ertek)
# ha új adat miatt a hónapok megváltoztak, érvénytelen időszaknál a teljes tartomány
_hv = st.session_state.get("sz_honap")
if not (isinstance(_hv, (tuple, list)) and len(_hv) == 2 and all(h in honapok for h in _hv)):
    st.session_state["sz_honap"] = SZURO_ALAP["sz_honap"]


def _illeszt(v, opciok, alap):
    """A régi értéket a legközelebbi választható értékre igazítja (pl. új adat után).

    Bármilyen érvénytelen állapotnál (None, régi formátum, nem szám) az alapértéket adja vissza.
    """
    try:
        return min(opciok, key=lambda o: abs(o - float(v)))
    except (TypeError, ValueError):
        return alap


def _tartomany(kulcs, opciok):
    alap = SZURO_ALAP[kulcs]
    v = st.session_state.get(kulcs)
    if not isinstance(v, (tuple, list)) or len(v) != 2:
        return alap
    return tuple(sorted(_illeszt(x, opciok, a) for x, a in zip(v, alap)))


st.session_state["sz_dij"] = _tartomany("sz_dij", DIJ_OPCIOK)
st.session_state["sz_km"] = _tartomany("sz_km", KM_OPCIOK)
st.session_state["sz_elvart"] = _illeszt(st.session_state.get("sz_elvart"), ELVART_OPCIOK, 0.0)


def szurok_torlese():
    for kulcs, ertek in SZURO_ALAP.items():
        st.session_state[kulcs] = ertek


van_naplo = naplo is not None
nincs_naplo_help = "Ehhez Fuvarnapló kell (Forrásfájlok és beállítások)."
with st.container(key="szurosav"):
    fa = st.columns([2.6, 1.1, 2, 2])
    if len(honapok) > 1:
        h_tol, h_ig = fa[0].select_slider("Időszak (hónap)", honapok, key="sz_honap")
    else:
        h_tol = h_ig = honapok[0]
        fa[0].markdown(f"**Időszak:** {h_tol}")
    valasztott = [h for h in honapok if h_tol <= h <= h_ig]
    orszag = fa[1].multiselect("Célország", sorted(korok["Célország"].dropna().unique()), key="sz_orszag",
                               placeholder="Mind")
    exp_megb = fa[2].multiselect("Export megbízó", kd.megbizo_lista(korok["Export megbízó"]) if van_naplo else [],
                                 key="sz_exp", placeholder="Mind" if van_naplo else "Nincs fuvarnapló",
                                 disabled=not van_naplo, help=None if van_naplo else nincs_naplo_help)
    imp_megb = fa[3].multiselect("Import megbízó", kd.megbizo_lista(korok["Import megbízó"]) if van_naplo else [],
                                 key="sz_imp", placeholder="Mind" if van_naplo else "Nincs fuvarnapló",
                                 disabled=not van_naplo, help=None if van_naplo else nincs_naplo_help)
    fb = st.columns([1.5, 2, 2, 1.7, 1], vertical_alignment="bottom")
    min_ism = fb[0].number_input("Visszatérő viszonylat, min. kör", 1, 50, key="sz_ism",
                                 help="Csak azok a körök, amelyek viszonylata a kiválasztott hónapokban legalább "
                                      "ennyiszer fordult elő. 1 = minden kör. A viszonylat definíciója a "
                                      "„Forrásfájlok és beállítások” részben állítható.")
    dij_tol, dij_ig = fb[1].select_slider("Fajlagos díj (€/km)", DIJ_OPCIOK, key="sz_dij",
                                          format_func=lambda v: fmt(v, "{:,.2f}"),
                                          help="A kör bevétele / menetlevél km.")
    km_tol, km_ig = fb[2].select_slider("Km-tartomány (kör)", KM_OPCIOK, key="sz_km",
                                        format_func=lambda v: fmt(v, "{:,.0f}"))
    elvart_pct = fb[3].select_slider("Elvárt eredmény (% árbevétel)", ELVART_OPCIOK, key="sz_elvart",
                                     format_func=lambda v: fmt(v, "{:,.1f}%"),
                                     help="0 = nullszaldó. Pl. 5 esetén azt a díjat számolja, amellyel az eredmény "
                                          "az árbevétel 5%-a lett volna.")
    fb[4].button("Szűrők törlése", on_click=szurok_torlese, width="stretch")
elvart = elvart_pct / 100

alap_p = korok[korok["Pénzügyi körben"] & korok["Hónap"].isin(valasztott)]
p = alap_p
if orszag:
    p = p.loc[p["Célország"].isin(orszag)]
if exp_megb:
    p = p.loc[kd.van_kozos(p["Export megbízó"], exp_megb)]
if imp_megb:
    p = p.loc[kd.van_kozos(p["Import megbízó"], imp_megb)]
if min_ism > 1:
    gyakorisag = alap_p["Viszonylat"].value_counts()
    p = p.loc[p["Viszonylat"].map(gyakorisag).fillna(0).ge(min_ism) & ~p["Viszonylat"].astype(str).str.startswith("–")]
if (dij_tol, dij_ig) != (0.0, dij_max):
    p = p.loc[p["Bevétel / km"].between(dij_tol, dij_ig if dij_ig < dij_max else np.inf)]
if (km_tol, km_ig) != (0.0, km_max):
    p = p.loc[p["Km"].between(km_tol, km_ig)]
st.markdown(f'<div class="talalat">A szűrésnek megfelel: <b>{fmt(len(p), "{:,.0f}")} kör</b> · <b>{fmt(p["Km"].sum(), "{:,.0f} km")}</b> '
            f'(a kiválasztott hónapok {fmt(len(alap_p), "{:,.0f}")} értékelt köréből). A szűrés minden fülre érvényes.</div>',
            unsafe_allow_html=True)
if p.empty:
    st.warning("A szűrésnek nincs értékelhető köre. A „Szűrők törlése” gombbal visszaállíthatod az alapállapotot.")
    st.stop()

# key + on_change: a Streamlit tudja, melyik fül van nyitva, így csak annak a tartalma számolódik
t_att, t_kor, t_rossz, t_visz, t_ag, t_part, t_szc = st.tabs(
    ["Áttekintés", "Összes fuvar", "Legrosszabb körök", "Viszonylatok", "Export / import", "Partnerek",
     "Szcenárió és létszám"], key="ful", on_change="rerun")
# a besorolást több fül és az Excel is használja: egyszer számoljuk
b_all = kd.besorol(p, alap=alap, min_kor=int(min_kor), elvart=elvart)

# --------------------------------------------------------------------------- Áttekintés
if t_att.open:  # csak a megnyitott fül számol (gyorsabb)
    with t_att:
        ossz = kd.osszesit(p.assign(_=1), ["_"]).iloc[0]
        k = st.columns(4)
        kpi(k[0], "Eredmény / km (tény)", fmt(ossz["Eredmény / km"]), dark=True,
            pill=f"{fmt(ossz['Eredmény'], EUR)} összesen",
            sub=(f"egyszeri karbantartás nélkül (kiszűrve: {fmt(p['Egyszeri karbantartás (kiszűrve)'].sum(), EUR)})"
                 if p["Egyszeri karbantartás (kiszűrve)"].sum() > 0 else ""))
        kpi(k[1], "Eredmény / km teljes sofőrállománnyal", fmt(ossz["Eredmény (szcenárió) / km"]),
            f"különbség: {fmt(ossz['Eredmény (szcenárió) / km'] - ossz['Eredmény / km'])} · "
            f"{fmt(ossz['Eredmény (szcenárió)'] - ossz['Eredmény'], EUR)}")
        kpi(k[2], "Bevétel / km", fmt(ossz["Bevétel / km"]),
            f"futással arányos ktg {fmt(ossz['Futással arányos ktg / km'])} · fix {fmt(ossz['Fix ktg / km'])}")
        kpi(k[3], "Értékelt körök", fmt(ossz['Körök'], "{:,.0f}"),
            f"{fmt(ossz['Km'], '{:,.0f} km')} · {len(korok) - len(korok[korok['Pénzügyi körben']])} kör kizárva (Összes fuvar → Adatminőség)")
        st.write("")
        h = kd.osszesit(p, ["Hónap"], elvart)
        c1, c2 = st.columns([3, 2])
        fig = go.Figure()
        fig.add_bar(x=h["Hónap"], y=h["Futással arányos ktg / km"], name="Futással arányos ktg", marker_color="#7E93C9")
        fig.add_bar(x=h["Hónap"], y=h["Fix ktg / km"], name="Fix ktg (tény)", marker_color=NAVY)
        fig.add_scatter(x=h["Hónap"], y=h["Bevétel / km"], name="Bevétel", mode="lines+markers",
                        line=dict(color="#B54708", width=3), hovertemplate="%{x}: %{y:.3f} €/km<extra>Bevétel</extra>")
        fig.add_scatter(x=h["Hónap"], y=h["Futással arányos ktg / km"] + h["Fix ktg (szcenárió) / km"],
                        name="Nullszaldós díj teljes sofőrállománnyal", mode="lines",
                        line=dict(color="#C9A400", width=3, dash="dash", shape="hvh"),
                        hovertemplate="%{x}: %{y:.3f} €/km<extra>Nullszaldós (szcenárió)</extra>")
        fig.update_layout(barmode="stack", title="Havi fajlagos bevétel és költség (EUR/km)", hovermode="x unified",
                          yaxis_range=[0, max(h["Bevétel / km"].max(), (h["Futással arányos ktg / km"] + h["Fix ktg / km"]).max()) * 1.1])
        fig.update_xaxes(type="category")
        c1.plotly_chart(style_fig(fig, 420), width="stretch")

        g = [c for c in p.columns if c.startswith("ktg · ")]
        s = (p[g].sum() / p["Km"].sum()).rename(lambda c: c.replace("ktg · ", "")).sort_values()
        fig2 = px.bar(s, orientation="h", title="Költségszerkezet (EUR/km, kiválasztott időszak)",
                      color_discrete_sequence=[NAVY], text=[fmt(v, "{:.3f}") for v in s])
        fig2.update_traces(textposition="outside", cliponaxis=False)
        fig2.update_layout(showlegend=False, yaxis_title=None, xaxis_title=None,
                           xaxis_range=[0, float(s.max()) * 1.2 if len(s) else 1])
        c2.plotly_chart(style_fig(fig2, 420), width="stretch")

        st.markdown(f"#### Díjszint és szükséges díj havonta (elvárt eredmény: {elvart_pct:.1f}%)".replace(".", ","))
        st.caption("Nullszaldós díj = teljes költség / km. Szükséges díj = nullszaldós díj / (1 − elvárt eredmény %): "
                   "ennyi fajlagos díj kellett volna az elvárt árbevétel-arányos eredményhez. Ha a tényleges díj "
                   "magasabb volt, nincs hiány.")
        nsz = h[["Hónap", "Bevétel / km", "Árbevétel-arányos eredmény %", "Nullszaldós díj / km",
                 "Szükséges díj / km", "Hiányzó díj / km", "Szükséges díjemelés %",
                 "Szükséges díj / km (szcenárió)", "Hiányzó díj / km (szcenárió)"]]
        html_table(nsz, {**{c: "{:,.3f}" for c in nsz.columns if c.endswith("/ km") or c.endswith("(szcenárió)")},
                         "Árbevétel-arányos eredmény %": "{:,.1f}%", "Szükséges díjemelés %": "{:,.1f}%"},
                   {"Bevétel / km": "Tényleges díj €/km", "Árbevétel-arányos eredmény %": "Tény eredmény %",
                    "Nullszaldós díj / km": "Nullszaldós díj €/km", "Szükséges díj / km": "Szükséges díj €/km",
                    "Hiányzó díj / km": "Hiányzó €/km", "Szükséges díjemelés %": "Szükséges emelés",
                    "Szükséges díj / km (szcenárió)": "Szükséges díj €/km teljes sofőrállománnyal",
                    "Hiányzó díj / km (szcenárió)": "Hiányzó €/km teljes sofőrállománnyal"})
        st.markdown("#### Havi részletek")
        havi = h[["Hónap", "Körök", "Km", "Üres km %", "Bevétel / km", "Díj / rakott km", "Futással arányos ktg / km",
                   "Fix ktg / km", "Fedezet / km", "Eredmény / km", "Fix ktg (szcenárió) / km",
                   "Eredmény (szcenárió) / km", "Eredmény", "Eredmény (szcenárió)"]]
        html_table(havi, {**{c: "{:,.3f}" for c in havi.columns if c.endswith("/ km") or c == "Díj / rakott km"},
                           "Körök": "{:,.0f}", "Km": "{:,.0f}", "Üres km %": "{:,.1f}%", "Eredmény": EUR,
                           "Eredmény (szcenárió)": EUR},
                   {**{c: c.replace(" / km", " €/km") for c in havi.columns},
                    "Bevétel / km": "Díj €/km (összes km)", "Díj / rakott km": "Díj €/rakott km (üres nélkül)"})
        st.caption("Minden €/km az összes futott km-re (menetlevél: rakott + üres) vetít. A „Díj €/rakott km” "
                   "csak a fuvarfeladatban rögzített km-mel oszt; a kettő különbsége az üres futás hatása.")

# --------------------------------------------------------------------------- Legrosszabb körök
if t_rossz.open:  # csak a megnyitott fül számol (gyorsabb)
    with t_rossz:
        o = kd.okok(p, min_kor=int(min_kor))
        r1, r2 = st.columns([1, 2])
        n_db = r1.number_input("Hány kör", 5, 50, 10)
        rang = r2.radio("Rangsor", ["Eredmény (EUR)", "Eredmény / km", "Eltérés a viszonylat átlagától (EUR)"],
                        horizontal=True)
        rcol = {"Eredmény (EUR)": "Eredmény", "Eredmény / km": "Eredmény / km",
                "Eltérés a viszonylat átlagától (EUR)": "Eltérés (EUR)"}[rang]
        top = o.nsmallest(int(n_db), rcol)
        st.caption("Minden kör a saját viszonylata többi körének átlagához mérve; a Hatás oszlopok összege = eltérés "
                   "az átlagtól. Részletek: Súgó, illetve az Oszlopok jelentése.")
        hat_cols = [c for c in o.columns if c.startswith("Hatás: ")]
        cols = ["Kör ID", "Hónap", "Viszonylat", "Eredmény", "Eltérés (EUR)", "Fő okok", "Eredmény / km",
                "bm Eredmény / km", "Bevétel / km", "bm Bevétel / km", "Km", "Napok", "Km / nap", "Rakott km %",
                "Reláció", "Megbízók", "Egyszeri karbantartás (kiszűrve)"] + hat_cols + ["Összehasonlítás"]
        with st.expander("Oszlopok jelentése"):
            st.markdown("""
| Oszlop | Jelentés |
|---|---|
| **Eredmény** | A kör eredménye: bevétel − futással arányos költség − fix költség (EUR). Az egyszeri, kiugró karbantartás nélkül, ha a szűrés be van kapcsolva. |
| **Eltérés az átlagtól** | Mennyivel rosszabb (−) vagy jobb (+) a kör, mint egy átlagos kör ugyanezen a viszonylaton, ugyanennyi km-re vetítve (EUR). |
| **Fő okok** | A legnagyobb negatív tételek euróban, plusz jelzések: hosszú kör (≥30%-kal több nap), lassú (≥20%-kal kevesebb km/nap), sok üres km (rakott arány ≥5 százalékponttal kisebb), rövid kör (<60% km). |
| **Eredmény / km**, **(átlag)** | A kör, illetve a viszonylat többi körének eredménye EUR/km-ben. |
| **Díj / km**, **(átlag)** | A kör fuvardíja (bevétele) EUR/km-ben, és ugyanez a viszonylat többi körére. |
| **Km**, **Napok**, **Km / nap** | Menetlevél szerinti km, napok száma és napi átlagos futás. |
| **Rakott km %** | A megtett km rakottan futott aránya; minél kisebb, annál több az üres futás. |
| **Reláció**, **Megbízók** | A kör országsorrendje és a megbízók. |
| **Egyszeri karbantartás (kiszűrve)** | A körből kivett kiugró karbantartási többlet (EUR); nem rontja az eredményt. |
| **Hatás · Díj** | (Díj/km − átlagos díj/km) × km. Negatív: alacsonyabb díjon ment, mint az átlag. |
| **Hatás · Üzemanyag, Útdíj, Sofőrbér, Karbantartás, Egyéb futás** | (Átlagos költség/km − a kör költsége/km) × km. Negatív: ez a tétel drágább volt az átlagnál. |
| **Hatás · Fix költség** | Ugyanez a fix költségre. Negatív általában azt jelenti, hogy az autó abban a hónapban keveset futott, így a havi fix költsége kevés km-re oszlott. |
| **Összehasonlítás** | Mihez hasonlítunk: a viszonylat többi köréhez, vagy ha abból kevés van, az összes kör átlagához. |
""")
    tabla(st, top[cols], hide_index=True, width="stretch", height=420, column_config={
        "Km": st.column_config.NumberColumn(format="%.0f"),
        "Napok": st.column_config.NumberColumn(format="%.0f"),
        "Km / nap": st.column_config.NumberColumn(format="%.0f"),
        "Rakott km %": st.column_config.NumberColumn(format="%.0f%%", help="Rakott km a menetlevél km arányában"),
        "Bevétel / km": st.column_config.NumberColumn("Díj / km", format="%.3f", help="A kör fuvardíja EUR/km"),
        "bm Bevétel / km": st.column_config.NumberColumn("Díj / km (átlag)", format="%.3f",
                                                         help="A viszonylat többi körének díja EUR/km"),
        "Eredmény / km": st.column_config.NumberColumn(format="%.3f"),
        "bm Eredmény / km": st.column_config.NumberColumn("Eredmény / km (átlag)", format="%.3f"),
        "Eredmény": st.column_config.NumberColumn(format="%.0f €", help="Bevétel − futással arányos − fix költség"),
        "Eltérés (EUR)": st.column_config.NumberColumn("Eltérés az átlagtól", format="%.0f €",
                                                       help="A kör eredménye − átlagos kör eredménye ugyanennyi km-re"),
        "Fő okok": st.column_config.TextColumn(width="large"),
        "Egyszeri karbantartás (kiszűrve)": st.column_config.NumberColumn(format="%.0f €"),
        **{c: st.column_config.NumberColumn(c.replace("Hatás: ", "Hatás · "), format="%.0f €",
                                            help="Negatív: ennyivel rontotta az eredményt az átlaghoz képest")
           for c in hat_cols}})

    kor_id = st.selectbox("Kör részletei", top["Kör ID"], index=None, placeholder="Válassz kört…",
                          format_func=lambda i: f"{i} · {top.set_index('Kör ID').at[i, 'Viszonylat']} · "
                                                f"{fmt(top.set_index('Kör ID').at[i, 'Eredmény'], EUR)}")
    if kor_id is not None:
        r = o.set_index("Kör ID").loc[kor_id]
        st.markdown(f"**{r['Viszonylat']}** · {r['Reláció']} · {r['Megbízók']} · {r['Vontatmány']} · "
                    f"{pd.to_datetime(r['Kör kezdete dátum']):%Y.%m.%d.} – {pd.to_datetime(r['Kör vége dátum']):%Y.%m.%d.} "
                    f"· összehasonlítás: {r['Összehasonlítás']}")
        d1, d2 = st.columns([2, 3])
        sorok = [("Km", r["Km"], r["bm Km"], "{:,.0f}"), ("Időtartam (nap)", r["Napok"], r["bm Napok"], "{:,.1f}"),
                 ("Km / nap", r["Km / nap"], r["bm Km / nap"], "{:,.0f}"),
                 ("Rakott km %", r["Rakott km %"], r["bm Rakott km %"], "{:,.1f}"),
                 ("Fogyasztás l/100km", r["Tankolás l/100km"], r["bm Tankolás l/100km"], "{:,.1f}"),
                 ("Díj €/km", r["Bevétel / km"], r["bm Bevétel / km"], "{:,.3f}")]
        for c, nev in kd.OK_KTG:
            sorok.append((f"{nev} €/km", r[c] / r["Km"], r[f"bm {c} / km"], "{:,.3f}"))
        sorok.append(("Eredmény €/km", r["Eredmény / km"], r["bm Eredmény / km"], "{:,.3f}"))
        tabla(d1, pd.DataFrame([{"Mutató": m, "Ez a kör": fmt(a, f), "Átlag": fmt(b_, f),
                                    "Eltérés": fmt(a - b_, f) if pd.notna(a) and pd.notna(b_) else "–"}
                                   for m, a, b_, f in sorok]), hide_index=True, width="stretch", height=460)
        wf = go.Figure(go.Waterfall(
            x=["Átlagos eredmény"] + [c.replace("Hatás: ", "") for c in hat_cols] + ["Ez a kör"],
            measure=["absolute"] + ["relative"] * len(hat_cols) + ["total"],
            y=[r["bm Eredmény / km"] * r["Km"]] + [r[c] for c in hat_cols] + [0],
            text=[fmt(v, EUR) for v in [r["bm Eredmény / km"] * r["Km"]] + [r[c] for c in hat_cols] + [r["Eredmény"]]],
            increasing=dict(marker_color="#7E93C9"), decreasing=dict(marker_color="#B54708"),
            totals=dict(marker_color=NAVY), connector=dict(line=dict(color="#C9D0DF"))))
        wf.update_layout(title="Mitől lett ennyi az eredmény? (EUR, átlagos kör ugyanennyi km-re vetítve)",
                         showlegend=False)
        d2.plotly_chart(style_fig(wf, 460), width="stretch")

# --------------------------------------------------------------------------- Viszonylatok
if t_visz.open:  # csak a megnyitott fül számol (gyorsabb)
    with t_visz:
        vb, vtr, vip, t_vall = st.tabs(["Besorolás", "Trend havonta", "Import-párosítás", "Vállalkozói összevetés"],
                                   key="visz_ful", on_change="rerun")
        with vb:
            b = b_all
            st.markdown(f'<div class="note"><strong>{len(b)} visszatérő viszonylat</strong> ({szint.lower()}, '
                        f'legalább {int(min_kor)} kör). Besorolás alapja: <strong>{alap}</strong>, '
                        f'a negatív körök aránya szerint.</div>', unsafe_allow_html=True)
            kc = st.columns(5)
            for i, kat in enumerate(kd.KATEGORIAK):
                bb = b[b["Kategória"] == kat]
                kpi(kc[i], kat, fmt(len(bb), "{:,.0f}"), f"{fmt(bb['Körök'].sum(), '{:,.0f}')} kör · {fmt(bb['Eredmény'].sum(), EUR)}")
            st.write("")

            fig = px.scatter(b, x="Fedezet / km", y="Eredmény / km", size="Körök", color="Kategória",
                             color_discrete_map=KAT_SZIN, category_orders={"Kategória": kd.KATEGORIAK},
                             hover_name="Viszonylat", size_max=36,
                             hover_data={"Körök": True, "Negatív körök %": ":.0f", "Bevétel / km": ":.3f",
                                         "Eredmény (szcenárió) / km": ":.3f", "Javaslat": True},
                             title="Viszonylatok: fedezet és teljes eredmény (EUR/km)")
            fig.add_vline(x=0, line_dash="dot", line_color="#9CA3AF")
            fig.add_hline(y=0, line_dash="dot", line_color="#9CA3AF")
            st.plotly_chart(style_fig(fig, 460), width="stretch")
            st.caption("Bal oldalt (negatív fedezet) a futással arányos költséget sem hozza be: vállalkozónak adható. "
                       "Jobb alsó negyed: fedezetet termel, de a fix költséget nem fedezi; eladásakor a fix költség nálunk marad.")

            kat_szuro = st.multiselect("Kategória", kd.KATEGORIAK, default=kd.KATEGORIAK)
            bt = b[b["Kategória"].isin(kat_szuro)]
            cols = ["Viszonylat", "Kategória", "Körök", "Hónapok", "Negatív körök %", "Fedezet negatív %",
                    "Nap / kör", "Km / nap", "Üres km %",
                    "Bevétel / km", "Díj / rakott km", "Árbevétel-arányos eredmény %", "Nullszaldós díj / km",
                    "Szükséges díj / km", "Hiányzó díj / km", "Szükséges díjemelés %", "Szükséges díj / km (szcenárió)",
                    "Futással arányos ktg / km", "Fix ktg / km", "Fedezet / km",
                    "Eredmény / km", "Eredmény (szcenárió) / km", "Eredmény", "Javaslat"]
            tabla(st, bt[cols], hide_index=True, width="stretch", height=460, column_config={
                **{c: st.column_config.NumberColumn(format="%.3f") for c in cols if c.endswith("/ km")},
                "Negatív körök %": st.column_config.ProgressColumn(format="%.0f%%", min_value=0, max_value=100),
                "Fedezet negatív %": st.column_config.NumberColumn(format="%.0f%%"),
                "Nap / kör": st.column_config.NumberColumn(format="%.1f", help="Menetlevél szerinti napok átlagosan"),
                "Km / nap": st.column_config.NumberColumn(format="%.0f", help="Alacsony érték: sok állás / várakozás"),
                "Üres km %": st.column_config.NumberColumn(format="%.1f%%", help="Üresen futott km aránya (km-súlyozott)"),
                "Bevétel / km": st.column_config.NumberColumn("Díj / km", format="%.3f",
                                                              help="Díj / összes km (rakott + üres, menetlevél szerint)"),
                "Díj / rakott km": st.column_config.NumberColumn(
                    format="%.3f", help="Díj csak a fuvarfeladatban rögzített (rakott) km-re vetítve, üres futás nélkül. "
                                        "A különbség a Díj / km-hez képest az üres futás hatása."),
                "Szükséges díjemelés %": st.column_config.NumberColumn(format="%.1f%%"),
                "Árbevétel-arányos eredmény %": st.column_config.NumberColumn("Eredmény %", format="%.1f%%"),
                "Eredmény": st.column_config.NumberColumn(format="%.0f €")})

            vis = st.selectbox("Viszonylat körei", b["Viszonylat"], index=None, placeholder="Válassz viszonylatot…")
            if vis:
                kk = p[p["Viszonylat"] == vis]
                tabla(st, kk[["Kör ID", "Hónap", "Reláció", "Megbízók", "Vontatmány", "Kör kezdete dátum",
                                 "Kör vége dátum", "Km", "Bevétel / km", "Fedezet / km", "Eredmény / km",
                                 "Eredmény (szcenárió) / km", "Eredmény"]],
                             hide_index=True, width="stretch", column_config={
                                 **{c: st.column_config.NumberColumn(format="%.3f") for c in kk.columns if c.endswith("/ km")},
                                 "Km": st.column_config.NumberColumn(format="%.0f"),
                                 "Eredmény": st.column_config.NumberColumn(format="%.0f €"),
                                 "Kör kezdete dátum": st.column_config.DateColumn(format="YYYY.MM.DD"),
                                 "Kör vége dátum": st.column_config.DateColumn(format="YYYY.MM.DD")})


        with vtr:
            tr = kd.trend(p)
            gyak = p["Viszonylat"].value_counts()
            gyak = gyak[~gyak.index.astype(str).str.startswith("–")]
            alap_v = list(gyak[gyak >= int(min_kor)].index[:6])
            tv = st.multiselect("Viszonylatok", list(gyak.index), default=alap_v, key="trend_v")
            mut = st.radio("Mutató", ["Eredmény / km", "Bevétel / km", "Fedezet / km", "Eredmény (szcenárió) / km"],
                           horizontal=True, key="trend_m")
            tt = tr[tr["Viszonylat"].isin(tv)]
            if len(tt):
                fig = px.line(tt, x="Hónap", y=mut, color="Viszonylat", markers=True, hover_data={"Körök": True},
                              title=f"{mut} havonta (EUR/km)")
                fig.add_hline(y=0, line_dash="dot", line_color="#9CA3AF")
                fig.update_xaxes(type="category")
                st.plotly_chart(style_fig(fig, 440), width="stretch")
                piv = tt.pivot_table(index="Viszonylat", columns="Hónap", values=mut).round(3)
                piv["Körök"] = tt.groupby("Viszonylat")["Körök"].sum()
                tabla(st, piv, width="stretch", column_config={
                    c: st.column_config.NumberColumn(format="%.3f") for c in piv.columns if c != "Körök"})
            st.caption("Egy hónapban kevés kör esetén egyetlen kör is nagyot mozdíthat az értéken; a Körök oszlop mutatja a mintát.")
        with vip:
            st.caption("Egy exportcélhoz melyik visszfuvar (import felrakó) hozza a legjobb teljes kört.")
            ipd = kd.import_parositas(p, elvart)
            celok = [v for v in gyak.index if v in set(ipd["Viszonylat"])]
            cel = st.selectbox("Exportcél", celok, key="ip_cel")
            it = ipd[ipd["Viszonylat"] == cel].sort_values("Eredmény / km", ascending=False)
            icol = ["Import felrakó", "Körök", "Km", "Bevétel / km", "Fedezet / km", "Eredmény / km", "Nap / kör",
                    "Km / nap", "Üres km %", "Eredmény"]
            tabla(st, it[icol], hide_index=True, width="stretch", column_config={
                **{c: st.column_config.NumberColumn(format="%.3f") for c in icol if c.endswith("/ km")},
                "Bevétel / km": st.column_config.NumberColumn("Díj / km", format="%.3f"),
                "Km": st.column_config.NumberColumn(format="%.0f"),
                "Nap / kör": st.column_config.NumberColumn(format="%.1f"),
                "Km / nap": st.column_config.NumberColumn(format="%.0f"),
                "Üres km %": st.column_config.NumberColumn(format="%.1f%%"),
                "Eredmény": st.column_config.NumberColumn(format="%.0f €")})
            if len(it):
                fig = px.bar(it.head(15), x="Eredmény / km", y="Import felrakó", orientation="h",
                             color=np.where(it.head(15)["Eredmény / km"] >= 0, "pozitív", "negatív"),
                             color_discrete_map={"pozitív": NAVY, "negatív": "#B54708"},
                             text=[fmt(v, "{:.3f}") for v in it.head(15)["Eredmény / km"]],
                             title=f"{cel}: eredmény / km visszfuvaronként")
                fig.update_layout(showlegend=False, yaxis=dict(autorange="reversed", title=None))
                st.plotly_chart(style_fig(fig, max(300, 34 * min(len(it), 15) + 120)), width="stretch")

# --------------------------------------------------------------------------- Export / import bontás
if t_ag.open:  # csak a megnyitott fül számol (gyorsabb)
    with t_ag:
        st.caption("Körönként az export és az import ág díja, km-e és eredménye (ág díja − a kör önköltsége/km × "
                   "ág km). Díj és rakott km a Fuvarnaplóból; a km számítását a Súgó írja le.")
        ures_mod = st.radio("Üres km felosztása az ágak között", list(kd.URES_MODOK), key="ures_mod",
                            horizontal=True,
                            help="Rakott km arányában: az export és az import a saját rakott km-e arányában viseli "
                                 "a kör üres km-ét. Import viseli: az export lerakójától az import felrakójához vezető "
                                 "üres átállás teljes egészében az importot terheli. Fele-fele: ezt az átállást "
                                 "félig az export, félig az import viseli. A kör üres km-e mindhárom esetben ugyanannyi.")
        ab = kd.ag_bontas(p, ures_mod)
        bonthato = ab[ab["Bontható"]]
        hianyzo_dij = ab[ab["Ágak díja forrás"].eq("hiányzik a fuvarnaplóból") | ab["Ágak díja forrás"].eq("nincs fuvarnapló")]
        nincs_km = ab[ab["Ágak km forrás"].astype(str).str.startswith("nincs")]
        becsult_km = ab[ab["Ágak km forrás"].astype(str).str.startswith("becslés")]
        st.caption(f"Bontható: {fmt(len(bonthato), '{:,.0f}')} kör a {fmt(len(ab), '{:,.0f}')}-ből. "
                   + (f"Ágak díja hiányzik (nincs Fuvarnapló): "
                      + ", ".join(f"{h}: {fmt(n, '{:,.0f}')} kör" for h, n in hianyzo_dij.groupby("Hónap").size().items())
                      + ". " if len(hianyzo_dij) else "")
                   + (f"Km nem becsülhető (ismeretlen cím): {fmt(len(nincs_km), '{:,.0f}')} kör. " if len(nincs_km) else "")
                   + (f"Rakott km címekből becsülve (nincs Fuvarnapló-km): {fmt(len(becsult_km), '{:,.0f}')} kör."
                      if len(becsult_km) else ""))
        if bonthato.empty:
            st.info("Nincs bontható kör. Az ágak díjához tölts fel Fuvarnaplót a kiválasztott hónapokra "
                    "(Forrásfájlok és beállítások).")
        else:
            ossz_ag = kd.ag_osszesit(bonthato.assign(_=1), ["_"]).iloc[0]
            ak = st.columns(4)
            kpi(ak[0], "Export díj / km", fmt(ossz_ag["Export díj / km"]),
                f"eredmény {fmt(ossz_ag['Export eredmény / km'])} · {fmt(ossz_ag['Export eredmény'], EUR)}", dark=True)
            kpi(ak[1], "Import díj / km", fmt(ossz_ag["Import díj / km"]),
                f"eredmény {fmt(ossz_ag['Import eredmény / km'])} · {fmt(ossz_ag['Import eredmény'], EUR)}")
            kpi(ak[2], "Önköltség / km", fmt(ossz_ag["Önköltség / km"]),
                f"kör díja {fmt(ossz_ag['Kör díj / km'])}")
            mn = bonthato["Mínuszos ág"].value_counts()
            kpi(ak[3], "Mínuszos ág (körök)", f"{fmt(mn.get('Import', 0), '{:,.0f}')} import",
                f"export: {fmt(mn.get('Export', 0), '{:,.0f}')} · mindkettő: {fmt(mn.get('Export és import', 0), '{:,.0f}')}"
                f" · egyik sem: {fmt(mn.get('Egyik sem', 0), '{:,.0f}')}")
            st.write("")

            av = kd.ag_osszesit(bonthato, ["Viszonylat"])
            av = av[~av["Viszonylat"].astype(str).str.startswith("–")]
            f1, f2 = st.columns([1, 3])
            av_min = f1.number_input("Legalább ennyi bontható kör", 1, 50, int(min_kor), key="ag_min")
            ag_szuro = f2.multiselect("Mínuszos ág", ["Export", "Import", "Export és import", "Egyik sem"],
                                      placeholder="Mind", key="ag_szuro")
            av = av[av["Körök"] >= av_min]
            if ag_szuro:
                av = av[av["Mínuszos ág"].isin(ag_szuro)]
            if len(av):
                sz = av.assign(**{"Ág": av["Mínuszos ág"]})
                fig = px.scatter(sz, x="Export eredmény / km", y="Import eredmény / km", size="Körök", color="Ág",
                                 hover_name="Viszonylat", size_max=34,
                                 color_discrete_map={"Export és import": "#B54708", "Import": "#F5A35C",
                                                     "Export": "#C9A400", "Egyik sem": NAVY},
                                 hover_data={"Körök": True, "Export díj / km": ":.3f", "Import díj / km": ":.3f",
                                             "Önköltség / km": ":.3f", "Ág": False},
                                 title="Viszonylatok: export és import ág eredménye (EUR/km)")
                fig.add_vline(x=0, line_dash="dot", line_color="#9CA3AF")
                fig.add_hline(y=0, line_dash="dot", line_color="#9CA3AF")
                st.plotly_chart(style_fig(fig, 440), width="stretch")
                st.caption("Bal oldalt az export, lent az import mínuszos (a kör önköltségéhez mérve). "
                           "Bal alsó negyed: mindkét ág veszteséges.")
            acol = ["Viszonylat", "Körök", "Mínuszos ág", "Export díj / km", "Import díj / km", "Kör díj / km",
                    "Önköltség / km", "Export eredmény / km", "Import eredmény / km", "Export km / kör",
                    "Import km / kör", "Export üres km %", "Import üres km %", "Export eredmény", "Import eredmény",
                    "Export negatív %", "Import negatív %"]
            if av["Egyéb körök"].sum() > 0:
                acol += ["Egyéb körök", "Egyéb díj / km", "Egyéb eredmény"]
            tabla(st, av.sort_values("Eredmény")[acol], hide_index=True, width="stretch", height=460, column_config={
                **{c: st.column_config.NumberColumn(format="%.3f") for c in acol if c.endswith("/ km")},
                **{c: st.column_config.NumberColumn(format="%.0f") for c in acol if c.endswith("km / kör")},
                **{c: st.column_config.NumberColumn(format="%.0f €") for c in acol if c.endswith("eredmény")},
                **{c: st.column_config.NumberColumn(format="%.0f%%", help="Az ág hány körben volt mínuszos")
                   for c in acol if c.endswith("negatív %")},
                "Kör díj / km": st.column_config.NumberColumn("Teljes kör díj / km", format="%.3f"),
                "Önköltség / km": st.column_config.NumberColumn(
                    format="%.3f", help="A kör teljes költsége / km (futással arányos + fix); mindkét ág ezzel számol"),
                "Export km / kör": st.column_config.NumberColumn(
                    format="%.0f", help="Rakott km (Fuvarnapló) + az ágra jutó üres km, a választott felosztás szerint"),
                "Import km / kör": st.column_config.NumberColumn(
                    format="%.0f", help="Rakott km (Fuvarnapló) + az ágra jutó üres km, a választott felosztás szerint"),
                "Export üres km %": st.column_config.NumberColumn(format="%.1f%%"),
                "Import üres km %": st.column_config.NumberColumn(format="%.1f%%")})

            st.markdown("#### Körök export és import ágai")
            av_lista = list(av.sort_values("Körök", ascending=False)["Viszonylat"])
            ag_vis = st.selectbox("Viszonylat", av_lista, index=None, placeholder="Minden viszonylat", key="ag_vis")
            kk = bonthato if ag_vis is None else bonthato[bonthato["Viszonylat"] == ag_vis]
            kcol = ["Kör ID", "Hónap", "Viszonylat", "Export megbízó", "Import megbízó", "Mínuszos ág",
                    "Export díj", "Export km", "Export üres km", "Export díj / km", "Import díj", "Import km",
                    "Import üres km",
                    "Import díj / km", "Önköltség / km", "Export eredmény", "Import eredmény", "Egyéb díj", "Egyéb km",
                    "Eredmény", "Ágak díja forrás", "Ágak km forrás"]
            tabla(st, kk.sort_values("Eredmény")[kcol], hide_index=True, width="stretch", height=460, column_config={
                **{c: st.column_config.NumberColumn(format="%.3f") for c in kcol if c.endswith("/ km")},
                **{c: st.column_config.NumberColumn(format="%.0f") for c in kcol if c.endswith(" km") and "/" not in c},
                **{c: st.column_config.NumberColumn(format="%.0f €") for c in kcol
                   if c.endswith("díj") or c.endswith("eredmény") or c == "Eredmény"},
                "Export üres km": st.column_config.NumberColumn(format="%.0f", help="Az exportra jutó üres km (választott felosztás)"),
                "Import üres km": st.column_config.NumberColumn(format="%.0f", help="Az importra jutó üres km (választott felosztás)"),
                "Eredmény": st.column_config.NumberColumn("Kör eredménye", format="%.0f €")})

# --------------------------------------------------------------------------- Partnerek
if t_part.open:  # csak a megnyitott fül számol (gyorsabb)
    with t_part:
        st.caption("Megrendelőnként azok a körök, amelyekben a partner szerepel. Egy kör több partnernél is "
                   "megjelenhet, ezért az összegek nem adhatók össze.")
        pa = kd.partnerek(p, elvart)
        min_p = st.number_input("Legalább ennyi kör", 1, 50, 3, key="part_min")
        pa = pa[pa["Körök"] >= min_p].sort_values("Eredmény / km")
        pcol = ["Partner", "Körök", "Hónapok", "Km", "Negatív körök %", "Bevétel / km", "Fedezet / km",
                "Eredmény / km", "Szükséges díj / km", "Hiányzó díj / km", "Nap / kör", "Km / nap", "Üres km %",
                "Eredmény"]
        tabla(st, pa[pcol], hide_index=True, width="stretch", height=520, column_config={
            **{c: st.column_config.NumberColumn(format="%.3f") for c in pcol if c.endswith("/ km")},
            "Bevétel / km": st.column_config.NumberColumn("Díj / km", format="%.3f"),
            "Negatív körök %": st.column_config.ProgressColumn(format="%.0f%%", min_value=0, max_value=100),
            "Km": st.column_config.NumberColumn(format="%.0f"),
            "Nap / kör": st.column_config.NumberColumn(format="%.1f"),
            "Km / nap": st.column_config.NumberColumn(format="%.0f"),
            "Üres km %": st.column_config.NumberColumn(format="%.1f%%"),
            "Eredmény": st.column_config.NumberColumn("Eredmény (érintett körök)", format="%.0f €")})

# --------------------------------------------------------------------------- Vállalkozói összevetés
if t_visz.open and t_vall.open:  # csak a megnyitott fül számol (gyorsabb)
    with t_vall:
        st.caption("Mindig vagy többnyire negatív viszonylatoknál csak az exportot adjuk ki. Max. alvállalkozói díj "
                   "= az export díja (Fuvarnapló) − elvárt többlet. A háttér a Súgóban.")
        if naplo_hiba:
            st.warning(f"A Fuvarnapló nem olvasható be: {naplo_hiba}")
        elif naplo is None:
            st.info("Az export díjához tölts fel Fuvarnapló-exportot (InnoTMS logbooks_list.xlsx) a "
                    "„Forrásfájlok és beállítások” részben.")
        ismert = int(p["Export díj"].gt(0).sum())
        hianyzo = p[p["Ágak díja forrás"].eq("hiányzik a fuvarnaplóból")]
        if naplo is not None:
            hh = hianyzo.groupby("Hónap").size()
            st.caption(f"Export díj ismert: {fmt(ismert, '{:,.0f}')} kör a {fmt(len(p), '{:,.0f}')}-ből. Hiányzik a fuvarnaplóból: "
                       + (", ".join(f"{h}: {n} kör" for h, n in hh.items()) or "egy sem")
                       + ". Ezekhez a hónapokhoz (és az előző hónap végéhez) tölts fel Fuvarnaplót.")
        tobblet = st.number_input("Elvárt többlet kiadásnál (EUR / export)", 0, 1000, 50, 10)
        bv = kd.vallalkozoi(p, b_all, float(tobblet))
        ki = bv[bv["Javaslat"] == "Kiadni"]
        vk = st.columns(3)
        kpi(vk[0], "Kiadásra javasolt", f"{fmt(len(ki), '{:,.0f}')} viszonylat", f"{fmt(ki['Körök'].sum(), '{:,.0f}')} kör", dark=True)
        kpi(vk[1], "Saját eredményük most", fmt(ki["Eredmény"].sum(), EUR), "a teljes körökön, a vizsgált időszakban")
        kpi(vk[2], "Export díj ismert", f"{int((ki['Export díjas körök'] > 0).sum())} / {len(ki)} viszonylat",
            f"{fmt(ki['Export díjas körök'].sum(), '{:,.0f}')} kör export díja a Fuvarnaplóból")
        st.write("")
        vcol = ["Viszonylat", "Javaslat", "Kategória", "Körök", "Saját eredmény / kör", "Díj / kör",
                "Export díjas körök", "Export díj / kör", "Export díj aránya %", "Max. alvállalkozói díj / export",
                "Km / kör"]
        tabla(st, bv[vcol], hide_index=True, width="stretch", height=560, column_config={
            "Km / kör": st.column_config.NumberColumn("Km / kör (teljes kör)", format="%.0f"),
            "Díj / kör": st.column_config.NumberColumn("Teljes kör díja", format="%.0f €"),
            "Saját eredmény / kör": st.column_config.NumberColumn("Saját eredmény / kör", format="%.0f €",
                                                                  help="A teljes kör eredménye saját autóval"),
            "Export díjas körök": st.column_config.NumberColumn(help="Ennyi körnél ismert az export díja a Fuvarnaplóból"),
            "Export díj / kör": st.column_config.NumberColumn("Export díja", format="%.0f €",
                                                              help="Átlagos export fuvardíj (megbízói díj) körönként"),
            "Export díj aránya %": st.column_config.NumberColumn("Export a kör díjából", format="%.0f%%"),
            "Max. alvállalkozói díj / export": st.column_config.NumberColumn(
                format="%.0f €", help="Export díja − elvárt többlet: legfeljebb ennyit fizethetünk az alvállalkozónak")})
        if naplo is not None:
            with st.expander("Körök export díjjal"):
                tabla(st, p[["Kör ID", "Hónap", "Viszonylat", "Megbízók", "Fuvarszámok", "Bevétel", "Export díj",
                                "Import és egyéb díj", "Ágak díja forrás", "Eredmény"]],
                             hide_index=True, width="stretch", column_config={
                                 c: st.column_config.NumberColumn(format="%.0f €")
                                 for c in ["Bevétel", "Export díj", "Import és egyéb díj", "Eredmény"]})

# --------------------------------------------------------------------------- Szcenárió és létszám
if t_szc.open:  # csak a megnyitott fül számol (gyorsabb)
    with t_szc:
        st.caption("A fix költség a forrásban jármű-havonta km-arányosan oszlik a körökre. Ha minden autóra lett volna "
                   "sofőr, ugyanaz a fix költség több km-re jutott volna, ezért a szcenárió a fix költséget "
                   "tény sofőrszám / cél sofőrszám arányban csökkenti. "
                   f"Létszám forrása: {flotta_forras}.")
        if len(flotta) and "nemz_gkv" in flotta and flotta["nemz_gkv"].notna().any():
            fl = flotta.sort_values("honap").copy()
            fl["Hiányzó sofőr"] = (fl["nemz_gjmu"] - fl["nemz_gkv"]).clip(lower=0)
            fl["Lefedettség %"] = fl["nemz_gkv"] / fl["nemz_gjmu"] * 100
            u = fl.dropna(subset=["nemz_gkv"]).iloc[-1]
            lk = st.columns(4)
            kpi(lk[0], f"Nemzetközi sofőr · {u['honap']}", fmt(u["nemz_gkv"], "{:,.1f}"),
                f"{fmt(u['nemz_gjmu'], '{:,.0f}')} autóra", dark=True)
            kpi(lk[1], "Hiányzó sofőr", fmt(u["Hiányzó sofőr"], "{:,.1f}"), f"lefedettség {fmt(u['Lefedettség %'], '{:,.1f}')}%")
            kpi(lk[2], "Átlag hiány az időszakban", fmt(fl["Hiányzó sofőr"].mean(), "{:,.1f}"),
                f"{fl['honap'].iloc[0]} – {fl['honap'].iloc[-1]}")
            kpi(lk[3], "Eredmény / km teljes sofőrállománnyal",
                fmt(kd.osszesit(p.assign(_=1), ["_"]).iloc[0]["Eredmény (szcenárió) / km"]), "a szűrt körökön")
            st.write("")
            l1, l2 = st.columns(2)
            fig = go.Figure()
            fig.add_bar(x=fl["honap"], y=fl["Hiányzó sofőr"], name="Hiányzó sofőr", marker_color="#F5A35C",
                        text=[fmt(v, "{:.1f}") for v in fl["Hiányzó sofőr"]], textposition="outside", cliponaxis=False)
            fig.add_scatter(x=fl["honap"], y=fl["nemz_gjmu"], name="Nemzetközi autó", mode="lines",
                            line=dict(color="#9CA3AF", dash="dash", width=2))
            fig.add_scatter(x=fl["honap"], y=fl["nemz_gkv"], name="Nemzetközi sofőr", mode="lines+markers",
                            line=dict(color=NAVY, width=3))
            fig.update_layout(title="Autók és sofőrök havonta", yaxis=dict(title="fő / db", rangemode="tozero"))
            fig.update_xaxes(type="category")
            l1.plotly_chart(style_fig(fig, 360), width="stretch")
            h = kd.osszesit(p, ["Hónap"])
            hh = h.melt(id_vars="Hónap", value_vars=["Eredmény / km", "Eredmény (szcenárió) / km"],
                        var_name="Változat", value_name="EUR/km")
            hh["Változat"] = hh["Változat"].map({"Eredmény / km": "Tény", "Eredmény (szcenárió) / km": "Teljes sofőrállomány"})
            fig2 = px.bar(hh, x="Hónap", y="EUR/km", color="Változat", barmode="group",
                          color_discrete_map={"Tény": NAVY, "Teljes sofőrállomány": YELLOW},
                          title="Eredmény / km: tény és teljes sofőrállomány")
            fig2.update_traces(hovertemplate="%{x}: %{y:.3f} €/km")
            fig2.update_xaxes(type="category")
            l2.plotly_chart(style_fig(fig2, 360), width="stretch")
        else:
            st.info("Nincs létszámadat: a szcenárió nem módosít. Az alábbi táblázatban kézzel beírható.")

        st.markdown("#### Havi létszám és cél sofőrszám")
        oszl = ["nemz_gjmu", "nemz_gkv", "atl_ledolg_nap", "km_per_ledolg_nap", "szabadsag_nap", "tappenz_nap"]
        fl = pd.DataFrame({"honap": honapok}).merge(flotta, on="honap", how="left")
        for c in oszl:
            if c not in fl:
                fl[c] = np.nan
        fl["nemz_gjmu"] = fl["nemz_gjmu"].fillna(70)
        fl["cel_sofor"] = fl["honap"].map(lambda m: (st.session_state.get("cel") or {}).get(m)).fillna(fl["nemz_gjmu"])
        # A data_editor számoszlopa csak pontos tizedest tud, ezért magyar formátumú szövegként jelenik meg
        # (63,1 · 1 234), mentéskor visszaalakítjuk. A változatlan cellák az eredeti, kerekítetlen értéket tartják.
        szerk_oszl = ["nemz_gjmu", "nemz_gkv", "cel_sofor"] + oszl[2:]
        szerk_fmt = {"nemz_gjmu": "{:,.0f}", "nemz_gkv": "{:,.1f}", "cel_sofor": "{:,.1f}",
                     "atl_ledolg_nap": "{:,.1f}", "km_per_ledolg_nap": "{:,.0f}",
                     "szabadsag_nap": "{:,.0f}", "tappenz_nap": "{:,.0f}"}
        fl_szam = fl[["honap"] + szerk_oszl].reset_index(drop=True)
        fl_szam[szerk_oszl] = fl_szam[szerk_oszl].apply(pd.to_numeric, errors="coerce").astype(float)
        fl_szov = fl_szam.copy()
        for c in szerk_oszl:
            fl_szov[c] = fl_szam[c].map(lambda v, f=szerk_fmt[c]: "" if pd.isna(v) else
                                        fmt(v, "{:,.0f}" if c == "cel_sofor" and float(v).is_integer() else f))
        szoveg_oszlop = (lambda cim, **kw: st.column_config.TextColumn(cim, alignment="right", **kw))
        szerk_szov = st.data_editor(
            fl_szov, hide_index=True, width="stretch", disabled=["honap"],
            column_config={"honap": "Hónap", "nemz_gjmu": szoveg_oszlop("Nemz. autó (db)"),
                           "nemz_gkv": szoveg_oszlop("Nemz. sofőr (tény)"),
                           "cel_sofor": szoveg_oszlop("Cél sofőrszám", help="Alapból = autók száma"),
                           "atl_ledolg_nap": szoveg_oszlop("Átl. ledolg. nap"),
                           "km_per_ledolg_nap": szoveg_oszlop("Km / ledolg. nap"),
                           "szabadsag_nap": szoveg_oszlop("Szabadság (nap)"),
                           "tappenz_nap": szoveg_oszlop("Táppénz (nap)")})
        szerk, hibas = fl_szam.copy(), []
        for c in szerk_oszl:
            for i in szerk.index:
                uj = str(szerk_szov.at[i, c] if pd.notna(szerk_szov.at[i, c]) else "").strip()
                if uj == fl_szov.at[i, c]:
                    continue  # nem írták át: az eredeti érték marad
                try:
                    szerk.at[i, c] = szam_hu(uj)
                except ValueError:
                    hibas.append(f"{szerk.at[i, 'honap']} · {uj}")
        if hibas:
            st.warning("Ezek nem értelmezhetők számként, az eredeti érték maradt: " + ", ".join(hibas))
        g1, g2, _ = st.columns([1.3, 1.3, 3])
        if g1.button("Szcenárió újraszámítása", type="primary", width="stretch",
                     help="A táblázatban átírt értékekkel számol újra minden fülön."):
            st.session_state["cel"] = dict(zip(szerk["honap"], szerk["cel_sofor"]))
            st.session_state["flotta_kezi"] = szerk.drop(columns=["cel_sofor"]).set_index("honap")
            st.rerun()
        if st.session_state.get("flotta_kezi") is not None or st.session_state.get("cel"):
            if g2.button("Kézi módosítások törlése", width="stretch"):
                st.session_state.pop("flotta_kezi", None)
                st.session_state.pop("cel", None)
                st.rerun()
        st.caption("Korlát: a teljesen álló autók fix költsége nem szerepel a körfuvar-fájlokban, így a tényleges "
                   "fix költségteher ennél nagyobb lehet. Ehhez járművenkénti havi fix költség kell.")

# --------------------------------------------------------------------------- Összes fuvar
if t_kor.open:  # csak a megnyitott fül számol (gyorsabb)
    with t_kor:
        st.caption("Minden kör soronként, a felső szűrősáv szerint. Az oszlopfejlécre kattintva rendezhető; "
                   "az Excel a szűrt köröket tartalmazza.")
        cols = ["Kör ID", "Hónap", "Kör kezdete dátum", "Kör vége dátum", "Viszonylat", "Régiópár", "Reláció",
                "Célország", "Export megbízó", "Import megbízó", "Fuvarszámok", "Vontatmány", "Státusz",
                "Km", "Rakott km", "Üres km", "Rakott km %", "Bevétel", "Futással arányos ktg", "Fix ktg", "Fedezet",
                "Eredmény", "Bevétel / km", "Díj / rakott km", "Fedezet / km", "Eredmény / km",
                "Eredmény (szcenárió) / km", "Export díj"]
        keres = st.text_input("Keresés (viszonylat, megbízó, rendszám, fuvarszám)",
                              placeholder="pl. DE65, HARTMANN, AEBY409, 15410")
        kt = p[cols]
        if keres:
            m = kt[["Viszonylat", "Reláció", "Export megbízó", "Import megbízó", "Vontatmány", "Fuvarszámok"]] \
                .astype(str) \
                .apply(lambda s: s.str.contains(keres, case=False, regex=False)).any(axis=1)
            kt = kt[m]
        tabla(st, kt, hide_index=True, width="stretch", height=560, column_config={
            **{c: st.column_config.NumberColumn(format="%.3f") for c in cols if c.endswith("/ km")},
            **{c: st.column_config.NumberColumn(format="%.0f €") for c in
               ["Bevétel", "Futással arányos ktg", "Fix ktg", "Fedezet", "Eredmény", "Export díj"]},
            "Km": st.column_config.NumberColumn(format="%.0f", help="Menetlevél km = rakott + üres"),
            "Rakott km": st.column_config.NumberColumn(format="%.0f", help="Fuvarfeladatban rögzített km"),
            "Üres km": st.column_config.NumberColumn(format="%.0f"),
            "Bevétel / km": st.column_config.NumberColumn("Díj / km", format="%.3f", help="Díj / összes km (rakott + üres)"),
            "Díj / rakott km": st.column_config.NumberColumn(format="%.3f", help="Díj / rakott km, üres futás nélkül"),
            "Rakott km %": st.column_config.NumberColumn(format="%.1f%%"),
            "Kör kezdete dátum": st.column_config.DateColumn("Kezdete", format="YYYY.MM.DD"),
            "Kör vége dátum": st.column_config.DateColumn("Vége", format="YYYY.MM.DD")})
        st.caption(f"{fmt(len(kt), '{:,.0f}')} kör látszik.")

        def excel_fajl(kt=kt) -> bytes:
            """Csak a letöltés gomb megnyomásakor készül el (nem minden kattintásnál)."""
            buf = io.BytesIO()
            with pd.ExcelWriter(buf, engine="openpyxl") as xw:
                excel_lap(xw, b_all, "Viszonylatok")
                excel_lap(xw, kd.osszesit(p, ["Hónap"], elvart), "Havi összesítő")
                excel_lap(xw, kt, "Összes fuvar (szűrt)")
                ab_x = kd.ag_bontas(p, st.session_state.get("ures_mod", kd.URES_ALAP))
                excel_lap(xw, kd.ag_osszesit(ab_x, ["Viszonylat"]), "Export-import viszonylatok")
                excel_lap(xw, ab_x[ab_x["Bontható"]][["Kör ID", "Hónap", "Viszonylat", "Mínuszos ág"] + [
                    f"{a} {m}" for a in kd.AGAK for m in ["díj", "km", "üres km", "díj / km", "eredmény"]] + ["Önköltség / km"]],
                    "Export-import körök")
                oo = kd.okok(p, min_kor=int(min_kor)).nsmallest(50, "Eredmény")
                excel_lap(xw, oo[["Kör ID", "Hónap", "Viszonylat", "Reláció", "Megbízók", "Km", "Napok", "Eredmény",
                                  "Eredmény / km", "bm Eredmény / km", "Eltérés (EUR)", "Fő okok"]
                                 + [c for c in oo.columns if c.startswith("Hatás: ")]], "Legrosszabb körök")
            return buf.getvalue()

        st.download_button("Excel letöltése", excel_fajl, "korfuvar_elemzes.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

# --------------------------------------------------------------------------- Adatminőség (Összes fuvar alján)
if t_kor.open:  # csak a megnyitott fül számol (gyorsabb)
    with t_kor:
        with st.expander("Adatminőség: kizárt körök, kiszűrt karbantartás, költségbesorolás"):
            c1, c2 = st.columns(2)
            st_tab = korok.groupby(["Hónap", "Státusz"]).size().unstack(fill_value=0)
            c1.markdown("#### Körök státusz szerint")
            tabla(c1, st_tab, width="stretch")
            c1.caption("Pénzügyi kimutatásban: Teljes kör + Részleges / hibás. Kizárva: hiányos költségadat "
                       "(hiányzó előző havi költségfájl), időszak határán csonkolt (a következő hónapban záruló) "
                       "és futásadat nélküli körök.")
            c2.markdown("#### Költségoszlopok besorolása")
            tabla(c2, kd.load_besorolas(), hide_index=True, width="stretch", height=360)
            if besorolatlan:
                c2.warning("Besorolás nélküli költségoszlop (fixként számolva): " + ", ".join(besorolatlan))
            st.markdown("#### Kiszűrt egyszeri karbantartás")
            ek = korok[korok["Egyszeri karbantartás (kiszűrve)"] > 0][
                ["Kör ID", "Hónap", "Viszonylat", "Vontatmány", "Km", "Egyszeri karbantartás (kiszűrve)", "ktg · Karbantartás"]]
            if len(ek):
                tabla(st, ek, hide_index=True, width="stretch", column_config={
                    "Km": st.column_config.NumberColumn(format="%.0f"),
                    "Egyszeri karbantartás (kiszűrve)": st.column_config.NumberColumn(format="%.0f €"),
                    "ktg · Karbantartás": st.column_config.NumberColumn("Bent hagyott karbantartás", format="%.0f €")})
            else:
                st.caption("Nincs kiszűrt tétel (vagy a szűrés ki van kapcsolva).")
            st.markdown("#### Kizárt körök")
            kiz = korok[~korok["Pénzügyi körben"]][["Kör ID", "Hónap", "Státusz", "Reláció", "Megbízók", "Magyarázat"]]
            tabla(st, kiz, hide_index=True, width="stretch", height=320)
