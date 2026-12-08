# Körfuvar-elemzés · Bábolna Sped

Streamlit alkalmazás a „Bábolna Körfuvar Generálás” havi xlsx kimeneteinek elemzéséhez (A2 design).

## Futtatás

```
pip install -r requirements.txt
streamlit run app.py
```

A repó publikus, ezért **üzleti adat nincs benne**. Az appban a „Forrásfájlok és beállítások” résznél
töltsd fel a havi körfuvar-fájlokat (`korfuvarok_ÉÉÉÉ_HH.xlsx`) és a Fuvarnaplót. Helyi futtatásnál a fájlok a
`data/` mappába is tehetők, a létszám tartaléka pedig `config/flotta_ÉÉÉÉ.csv` lehet (formátum:
`config/flotta_minta.csv`); ezeket a `.gitignore` kizárja a repóból.

## Belépés (Bábolna Sped portál)

Az app csak Google-belépés után, a portál jogosultságtáblájában engedélyezett fiókkal nyílik meg
(app kulcs: `korfuvar`). A felső sáv „Alkalmazások” eleme a portál főoldalára visz vissza.
A közös `bsp_guard.py` a `bsp-portal` repóból származik. Szükséges Secrets (a repóba soha):

```toml
[auth]
redirect_uri = "https://<EZ-AZ-APP>.streamlit.app/oauth2callback"
cookie_secret = "..."
client_id = "..."
client_secret = "..."
server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"

[portal]
sheet_id = "..."
admin_emails = ["..."]
portal_url = "https://bsp-app.streamlit.app"
```

A `[gcp_service_account]` blokk (lásd lent) a jogosultságtábla olvasásához is kell.

## Létszám a Google-táblázatból

Az app automatikusan beolvassa a havi autó- és sofőrlétszámot az „Éves fajlagos fuvarozási mutatók”
Google-táblázat éves munkalapjaiból (pl. `2026`), legfeljebb 10 percenként újraolvasva. Ha nem érhető el,
figyelmeztet; ilyenkor a „Szcenárió és létszám” fülön kézzel írható be (helyi futtatásnál a `config/` CSV a tartalék). Beállítás a Streamlit Cloudon,
az app **Settings → Secrets** részében (a repóba soha):

```toml
flotta_sheet_url = "https://docs.google.com/spreadsheets/d/…/edit"
```

Hozzáférés, két lehetőség közül:

1. **Szolgáltatásfiókkal (javasolt, a táblázat privát marad):** ugyanaz a `[gcp_service_account]` blokk,
   amely a jutalék-app Secrets részében van (Drive API elég), és a táblázatot meg kell osztani olvasásra
   a szolgáltatásfiók `client_email` címével.
2. **Link-megosztással:** a táblázat megosztása „Bárki, akinek megvan a link – Megtekintő”. Ilyenkor
   szolgáltatásfiók nem kell, de a link birtokában bárki olvashatja.

## Mit számol

- **Fedezet** = bevétel − futással arányos költség; **Eredmény** = bevétel − teljes költség. Minden EUR/km-ben is.
- **Viszonylat** = alapból az export célállomás (kifelé lerakó telephely: ország + irányítószám + település), bármilyen import jön vissza. Választható: export cél régió, célország, régiópár.
- **Nullszaldós / szükséges díj**: teljes költség / km, illetve ez / (1 − elvárt árbevétel-arányos eredmény %), havonta és viszonylatonként.
- **Legrosszabb körök**: a kör eltérése a viszonylat többi körének átlagától, tételenként (díj, üzemanyag, útdíj, bér, karbantartás, fix), plusz időtartam, km/nap, üres km.
- **Besorolás** (legalább N kör): Mindig negatív / Többnyire negatív (≥2/3) / Vegyes / Többnyire pozitív (≤1/3) / Mindig pozitív,
  a negatív körök aránya szerint. Alap választható: Eredmény, Fedezet vagy szcenárió.
- **Teljes sofőrállomány szcenárió**: a fix költség a forrásban jármű-havonta km-arányosan oszlik, ezért
  fix × (tény sofőr / cél sofőr). Cél alapból = nemzetközi autók száma (70).
- Kizárva: hiányos költségadat, időszak határán csonkolt, futásadat nélküli körök.

## Beállítások

- `config/koltseg_besorolas.csv`: melyik költségoszlop fix és melyik futással arányos (csoportokkal).
- `config/flotta_ÉÉÉÉ.csv` (nincs a repóban, csak helyi futtatáshoz): a létszám tartaléka.

## Gyorsaság

- A fájlok beolvasása, a Fuvarnapló-párosítás és a körök mutatói tárolva maradnak (`st.cache_data`): szűréskor
  nem számolódnak újra, csak új fájl vagy beállítás esetén.
- Csak a megnyitott fül tartalma számolódik (`st.tabs(..., on_change="rerun")`, `.open`); ehhez Streamlit 1.68+ kell.
- Az Excel a letöltés gomb megnyomásakor készül el.
- **Viszonylatok**: besorolás (nap/kör, km/nap, üres km % is), havi trend viszonylatonként, import-párosítás
  (egy exportcélhoz melyik visszfuvar hozza a legjobb kört).
- **Partnerek**: megrendelőnként az érintett körök eredménye (egy kör több partnernél is szerepelhet).
- **Vállalkozói összevetés** (a Viszonylatok alfüle): a mindig/többnyire negatív viszonylatok kiadása; max. alvállalkozói díj = átlagos díj/kör − elvárt többlet (alap 50 €/kör). A felszabaduló autót másik export váltja ki.

## Számformátum

Minden szám magyar formátumú: ezres tagolás szóközzel, tizedesvessző (pl. `1 234,56 €`). A táblázatok az
`app.py` `tabla()` függvényén keresztül jelennek meg, amely a `column_config` formátumát (pl. `%.3f`) erre
fordítja; új táblázatnál is ezt használd `st.dataframe` helyett.

## Export / import bontás

Az ágak díja a Fuvarnaplóból jön (fuvarszám → fuvarfeladat típusa, vállalási díj), a rakott km a Fuvarnapló „Összes km (Pontosított)” oszlopából, ennek hiányában becslés: a címek
irányítószámának koordinátájából (légvonal × 1,25), a kör tényleges rakott és üres km-ére arányosítva.
Irányítószám-koordináták: `config/iranyitoszamok.csv.gz`, forrás: [GeoNames](https://www.geonames.org)
(CC BY 4.0).

