"""A felső sáv „Súgó” panelének tartalma (műveleti leírás). Megjelenítés: bsp_guard.help_html."""

CIM = "Körfuvar-elemzés"

BEVEZETO = (
    "Az app az InnoTMS-ből összerakott **körfuvar-fájlokból** kiszámolja, mennyit hozott egy-egy kör és "
    "viszonylat **EUR/km-ben**: bevétel, futással arányos és fix költség, fedezet, eredmény. Megmutatja a "
    "visszatérően veszteséges viszonylatokat, a legrosszabb köröket, hogy mit érdemes alvállalkozónak kiadni, "
    "és hogy mennyi lett volna az eredmény **teljes sofőrállománnyal**."
)

FEJEZETEK = [
    {
        "cim": "Tipikus menet",
        "szamozott": True,
        "pontok": [
            "Nyisd le a **Forrásfájlok és beállítások** részt, és töltsd fel a havi körfuvar-fájlokat "
            "(`korfuvarok_ÉÉÉÉ_HH.xlsx`), az export díjához a Fuvarnaplót is.",
            "A **szűrősávban** válaszd ki a hónapokat, országot, megbízót; a szűrés minden fülre érvényes.",
            "Az **Áttekintés** fülön nézd meg a havi díjszintet és költséget, majd a **Viszonylatok** és a "
            "**Legrosszabb körök** fülön keresd meg, hol vész el a pénz.",
            "A **Viszonylatok → Vállalkozói összevetés** adja a kiadási javaslatot; az **Összes fuvar** fülről "
            "Excelbe menthető a szűrt lista.",
        ],
    },
    {
        "cim": "Fogalmak",
        "pontok": [
            "**Fedezet** = bevétel − futással arányos költség (üzemanyag, útdíj, sofőrbér, napidíj, karbantartás…). "
            "Ha negatív, a kör a saját futását sem hozza be.",
            "**Eredmény** = bevétel − teljes költség (a fix költséggel együtt: amortizáció, biztosítás, általános).",
            "**Eredmény (szcenárió)**: ugyanez úgy, mintha minden autóra lett volna sofőr (lásd Szcenárió fül).",
            "**Viszonylat**: alapból az **export célállomás** (kifelé lerakó telephely), a visszfuvartól "
            "függetlenül. A beállításoknál cél régióra, célországra vagy régiópárra (ki → be) is váltható.",
            "**Visszatérő viszonylat**: a vizsgált időszakban legalább 3-szor (állítható) előfordult.",
            "**Nullszaldós díj** = teljes költség / km. **Szükséges díj** = az a díj/km, amellyel az eredmény "
            "elérte volna az elvárt %-ot.",
        ],
    },
    {
        "cim": "Forrásfájlok és beállítások",
        "tipus": "lenyíló rész",
        "szoveg": "Itt adod meg, miből számoljon az app. Alapból csukva van; feltöltés után az egész app frissül.",
        "pontok": [
            "**Körfuvar-fájlok**: egy vagy több havi xlsx. Ha egy kör két fájlban is szerepel, egyszer számít.",
            "**Fuvarnapló-export** (InnoTMS logbooks_list.xlsx): az export szakasz díjához és a megbízókhoz kell. "
            "A hónap eleji körök miatt az előző hónap végét is tartalmazza.",
            "**Létszám**: a „Fajlagos fuvarozási mutatók” Google-táblázatból jön (legfeljebb 10 percenként "
            "olvassa újra); a **Létszám frissítése** gomb azonnal újraolvassa. Ha nem érhető el, a "
            "**Szcenárió és létszám** fülön kézzel írható be.",
            "**Viszonylat =**: export célállomás, cél régió, célország vagy régiópár. **Besorolás alapja**: eredmény, fedezet vagy "
            "szcenárió szerinti eredmény döntse el, negatív-e egy kör.",
            "**Egyszeri, kiugró karbantartás kiszűrése** (alapból be): a medián többszörösét elérő nagyjavítást "
            "nem terheli a körre. A kiszűrt tételek az Összes fuvar fül alján, az Adatminőség részben látszanak.",
        ],
    },
    {
        "cim": "Szűrősáv és fő mutatók",
        "tipus": "minden fülre",
        "pontok": [
            "**Időszak**: a csúszka két végével állítható a kezdő és a záró hónap.",
            "**Célország, Export / Import megbízó**: a megbízók csak Fuvarnaplóval szűrhetők.",
            "**Visszatérő viszonylat, min. kör**: csak a legalább ennyiszer futott viszonylatok körei maradnak.",
            "**Fajlagos díj** és **Km-tartomány** csúszkák; **Elvárt eredmény (% árbevétel)**: 0 = nullszaldó, "
            "ebből számol minden „szükséges díj” oszlop.",
            "**Szűrők törlése**: mindent alapállapotba tesz. A sáv alatti sor mutatja, hány kör felel meg.",
        ],
    },
    {
        "cim": "Áttekintés",
        "tipus": "fül",
        "pontok": [
            "Felül négy **kártya**: eredmény/km (tény), eredmény/km teljes sofőrállománnyal, bevétel/km a "
            "költségbontással, és az értékelt körök száma.",
            "Havi **bevétel és költség EUR/km** oszlopdiagram, a teljes sofőrállományú nullszaldós díjjal.",
            "**Költségszerkezet**: melyik költségsor mennyi EUR/km a kiválasztott időszakban.",
            "**Díjszint és szükséges díj havonta**: mennyi díj hiányzott km-enként az elvárt eredményhez.",
            "**Havi részletek** táblázat: körök, km, üres km %, fedezet, eredmény, szcenárió havonta.",
            "Minden **€/km** az összes futott km-re vetít (menetlevél km = rakott + üres), vagyis az üres futás "
            "benne van. A **Díj / rakott km** oszlop (Havi részletek, Viszonylatok, Összes fuvar) csak a "
            "fuvarfeladatban rögzített km-mel oszt; a kettő különbsége mutatja az üres futás hatását.",
        ],
    },
    {
        "cim": "Összes fuvar",
        "tipus": "fül",
        "pontok": [
            "Minden szűrt kör soronként, az oszlopfejlécre kattintva rendezhető.",
            "**Keresés** viszonylatra, megbízóra, rendszámra vagy fuvarszámra (pl. DE65, AEBY409, 15410).",
            "**Excel letöltése**: a szűrt körök és az összesítők xlsx-ben (a gomb megnyomásakor készül el).",
            "Alul az **Adatminőség** lenyíló: körök státusz szerint havonta (mi került a kimutatásba, mi lett "
            "kizárva), a költségoszlopok fix / futással arányos besorolása, a kiszűrt egyszeri karbantartások "
            "és a kizárt körök listája.",
        ],
    },
    {
        "cim": "Legrosszabb körök",
        "tipus": "fül",
        "pontok": [
            "A leggyengébb N kör (5–50) eredmény, eredmény/km vagy a viszonylat átlagától való eltérés szerint.",
            "Minden kört a **saját viszonylata átlagához** mér; a **Hatás** oszlopok megmutatják, melyik tétel "
            "(díj, üzemanyag, útdíj, bér…) hány euróval rontotta. A **Fő okok** oszlop szövegesen összefoglalja.",
            "**Kör részletei**: egy kört kiválasztva vízesésdiagram mutatja, mitől lett ennyi az eredmény.",
            "Az **Oszlopok jelentése** lenyíló elmagyarázza az összes oszlopot.",
        ],
    },
    {
        "cim": "Viszonylatok",
        "tipus": "fül, 4 alfül",
        "pontok": [
            "**Besorolás**: a visszatérő viszonylatok 5 kategóriában (mindig negatív … mindig pozitív), "
            "fedezet–eredmény pontdiagramon és táblázatban, javaslattal. Egy viszonylat köreit is lenyithatod.",
            "**Trend havonta**: kiválasztott viszonylatok eredménye, díja vagy fedezete hónapról hónapra.",
            "**Import-párosítás**: egy exportcélhoz melyik visszfuvar hozza a legjobb teljes kört.",
            "**Vállalkozói összevetés**: a kiadási javaslat (lásd lent).",
        ],
    },
    {
        "cim": "Export / import",
        "tipus": "fül",
        "pontok": [
            "Körönként és viszonylatonként egymás mellett az **export** és a hozzá tartozó **import** ág díja, "
            "km-e, **díj €/km**-e és eredménye, így látszik, melyik ág volt mínuszos (**Mínuszos ág** oszlop).",
            "Az ágak **díja** a Fuvarnaplóból jön, fuvarszám és fuvarfeladat-típus alapján. Fuvarnapló nélkül "
            "az adott hónap körei nem bonthatók (a fül tetején látszik, mely hónapokhoz hiányzik).",
            "Az ágak **rakott km**-e a Fuvarnapló „Összes km (Pontosított)” oszlopából jön; ha hiányzik vagy nem "
            "egyezik a kör rakott km-ével, a címek irányítószámából becsüljük. Az **üres km** felosztása a fül "
            "tetején választható: alapból a **rakott km arányában** oszlik az ágak között; választható, hogy az "
            "import felrakójához vezető üres átállást teljesen az import viselje, vagy fele-fele az export és az import.",
            "Az **ág eredménye** = ág díja − a kör önköltsége/km × ág km. Az önköltség/km a kör teljes "
            "költsége (futással arányos + fix) osztva a kör km-ével, mindkét ágra ugyanaz.",
            "**Egyéb** ág: harmadik országos, EU körfuvar és egyéb fuvarok, ha vannak a körben.",
        ],
    },
    {
        "cim": "Partnerek",
        "tipus": "fül",
        "pontok": [
            "Megrendelőnként azok a körök, amelyekben a partner szerepel: díj, fedezet, eredmény/km, negatív körök "
            "aránya, hiányzó díj. A **Legalább ennyi kör** mezővel szűrhető.",
            "Egy körben export és import partner is van, ezért a partnerek összegei nem adhatók össze.",
        ],
    },
    {
        "cim": "Vállalkozói összevetés",
        "tipus": "a Viszonylatok alfüle",
        "pontok": [
            "A **mindig vagy többnyire negatív** viszonylatoknál **csak az exportot** javasolja kiadni "
            "alvállalkozónak (a felszabaduló autót más fuvar váltja ki).",
            "**Max. alvállalkozói díj** = az export fuvar díja (Fuvarnaplóból) − **elvárt többlet** (alapból "
            "50 €/export, állítható).",
            "Kártyák: hány viszonylat és kör javasolt kiadásra, mennyi most a saját eredményük, és hánynál ismert "
            "az export díja. A **Körök export díjjal** lenyíló körönként mutatja.",
        ],
    },
    {
        "cim": "Szcenárió és létszám",
        "tipus": "fül",
        "pontok": [
            "A fix költség km-arányosan oszlik a körökre; ha minden autóra lett volna sofőr, több km-re oszlott "
            "volna. Ezért a fix költséget **tény sofőrszám / cél sofőrszám** arányban csökkenti.",
            "Kártyák és diagramok: sofőrök és autók havonta, hiányzó sofőr, eredmény/km tényleges és teljes "
            "sofőrállománnyal. Fent látszik a létszám forrása (Google-táblázat és lekérés ideje, vagy kézi módosítás).",
            "A táblázatban havonta átírható a **cél sofőrszám** (alapból = autók száma) és a tény adatok; a "
            "**Szcenárió újraszámítása** gomb minden fülre érvényesíti, a **Kézi módosítások törlése** visszaállítja.",
        ],
    },
]

LABLEC = ""
