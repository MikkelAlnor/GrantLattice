# GrantSeeker

**Find legater til dit ph.d.-forløb. Få besked hver uge om nye opslag og kommende frister.**

GrantSeeker samler legater, som ph.d.-studerende kan søge til:
- forskningsophold i udlandet
- konferencer
- kurser og sommerskoler
- ph.d.-projektet, herunder stipendier og driftsmidler.

Et interaktivt dashboard viser alle opslag lokalt i browseren. En ugentlig scanning i [OpenCode](https://opencode.ai) opdaterer data.

Standardprofilen fokuserer på biokemi, molekylærbiologi og naturvidenskab ved Syddansk Universitet (SDU). **Du kan ændre både fagområde og universitet.** Du kan for eksempel søge inden for humaniora, samfundsvidenskab eller jura. Søgningen omfatter også fagneutrale danske, nordiske, europæiske og internationale ordninger.

Skriv i OpenCode-sessionen for at ændre søgeprofilen. Eksempel:

> Jeg er ph.d.-studerende i historie ved Aarhus Universitet. Tilpas søgningen til humaniora i stedet for naturvidenskab. Udelad SDU-interne puljer. Søg bredt efter relevante fonde.

Du kan også tilpasse søgningen til et konkret ophold:

> Jeg skal til USA i 4 måneder i efteråret 2027. Find legater til forskningsopholdet. Udelad ph.d.-stipendier, da jeg allerede er indskrevet.

![Overblik over dashboardet](docs/overblik.png)

---

## Funktioner

### Overblik over de næste frister
Øverst viser dashboardet din aktuelle søgeprofil og kort med de næste frister. Det viser også disse nøgletal:
- frister inden for 30 dage
- frister inden for 3 måneder
- nye opslag
- antal fonde.

### Tidslinje for de næste 12 måneder
Én prik viser ét opslag. Prikkens størrelse viser det maksimale beløb. Tidslinjen grupperer opslagene efter støttetype, så du kan se perioder med mange frister.

![Tidslinje over frister](docs/tidslinje.png)

### Netværksgraf
Se sammenhængen mellem fonde og opslag, opdelt efter fond, kategori eller destination. Klik på en fond for at filtrere listen.

![Netværksgraf over fonde og opslag](docs/netvaerk.png)

### Søgbar liste over alle opslag
Søg efter fond, program, land eller fagområde. Brug filtrene til at vælge tidshorisont, kategori, nye eller ændrede opslag samt verificerede opslag. Eksportér dit udvalg til en CSV-fil, som du kan åbne i Excel.

Hvert opslag viser beløb, målgruppe og varighed. Det har også et direkte link til fondens officielle side.

![Liste over opslag](docs/opslag.png)

### Ugentlig scanning
Hver mandag kl. 07:00 starter OpenCode flere AI-agenter. Agenterne:
1. Kontrollerer fondenes officielle sider.
2. Opdaterer frister og beløb.
3. Finder nye opslag.
4. Bygger dashboardet igen.

Du får en kort rapport med:
- nye legater
- ændrede frister
- frister inden for de næste 30 dage

---

## Installation

### Krav
- **[OpenCode](https://opencode.ai)** (desktop-app) med en AI-model, der kan søge på nettet. Den automatiske ugentlige scanning virker kun i OpenCode.
- **Python 3**, som følger med macOS. Du behøver ikke installere Python-pakker.
- **Git** (valgfrit).

### 1. Hent projektet
```bash
git clone https://github.com/MikkelAlnor/GrantSeeker.git ~/GrantSeeker
```
Uden Git:
1. Klik på **Code → Download ZIP** øverst på siden.
2. Pak filen ud i din hjemmemappe.

### 2. Opsæt i OpenCode (ca. 5 min.)
1. Åbn OpenCode.
2. Klik på **Open project**.
3. Vælg mappen `GrantSeeker`.
4. Start en ny session.
5. Skriv:
   ```
    Læs OPSAETNING.md. Opsæt den ugentlige scanning.
   ```
6. Svar på spørgsmålene om fagområde, planlagt ophold og støttetyper. Du kan også springe spørgsmålene over.

OpenCode bygger dashboardet og opretter den ugentlige scanning. OpenCode viser derefter tidspunktet for den næste scanning.

> **Behold sessionen.** OpenCode sender de ugentlige rapporter til denne session.

### 3. Åbn dashboardet
Åbn `fondsoversigt.html` i browseren. OpenCode bygger filen under opsætningen. Derfor er filen ikke med i GitHub-repositoriet. Du kan også bygge filen selv:
```bash
python3 build.py
```

### 4. Prøvekørsel (valgfrit)
```
Kør ugentlig scanning ifølge UGENTLIG_SCAN.md
```
En scanning tager typisk 10–20 minutter.

---

## Daglig brug

| Du vil … | Gør sådan |
|---|---|
| Se alle legater | Åbn `fondsoversigt.html` |
| Finde legater til ét land | Skriv landet i søgefeltet, eller vælg *Efter destination* i netværksgrafen |
| Læse ugens rapport | Se OpenCode-sessionen eller mappen `rapporter/` |
| Ændre søgningen | Skriv det i sessionen, fx *"Jeg skal til Japan i 3 måneder i foråret 2027"* eller *"Kun konferencer og kurser"* |
| Søge bredere | *"Søg bredere. Find også nye fonde, der ikke er på listen."* |
| Ændre varslingen | *"Varsl mig 60 dage før"* |
| Sætte scanningen på pause eller genoptage den | *"Sæt den ugentlige scanning på pause"* / *"Genoptag scanningen"* |

---

## Søgeindstillinger

Filen `indstillinger.md` bestemmer, hvad den ugentlige scanning søger efter. Du behøver ikke redigere filen selv. Skriv de ønskede ændringer i OpenCode-sessionen. OpenCode opdaterer filen og viser ændringerne.

Ændringerne gælder fra næste scanning. Dashboardet viser den aktuelle søgeprofil øverst.

### Profil

| Indstilling | Betydning | Standard |
|---|---|---|
| **Fagområder** | Hvilke fag legaterne skal passe til. Fagneutrale legater kommer altid med. | Biokemi, molekylærbiologi, biomedicin, cellebiologi, mikrobiologi, strukturbiologi og bred naturvidenskab |
| **Universitet / fakultet** | Bruges til at finde interne puljer og ph.d.-skolernes egne ordninger | SDU – Det Naturvidenskabelige og Det Sundhedsvidenskabelige Fakultet |
| **Ph.d.-status** | Om du allerede er indskrevet, eller om du søger et ph.d.-stipendium | Indskrevet (alle år) og kommende ph.d.-studerende |
| **Planlagt ophold** | Land, periode og længde. Når du angiver et ophold, prioriterer agenterne ordninger, der passer til opholdet. Agenterne noterer også, om fristen kan nås før afrejse. | Ikke angivet |

### Hvad skal med

| Indstilling | Mulige værdier | Standard |
|---|---|---|
| **Støttetyper** | Udlandsophold, Konference/rejse, Kursus/sommerskole, Ph.d.-stipendium, Driftsmidler, Andet | Alle |
| **Destinationer** | Lande eller regioner | Hele verden |
| **Opholdslængde** | Fra få dage til 12 måneder | Alle |
| **SDU-interne puljer** | ja / nej | ja |
| **Legater, der kræver medlemskab** (fx faglige selskaber) | ja / nej | ja |
| **Minimumsbeløb** | Beløb i kr. Mindre legater udelades. | Intet |
| **Søgebredde** | *smal*, *normal* eller *bred* (se nedenfor) | normal |

**Søgebredde:**
- **smal:** Scanningen opdaterer kun de fonde, der allerede er på listen.
- **normal:** Scanningen opdaterer kendte fonde og finder nye relevante opslag inden for fondsgrupperne.
- **bred:** Scanningen søger aktivt efter nye legater og ordninger, også uden for de kendte fondsgrupper, for eksempel via Legatbogen.dk.

### Fondsgrupper

En særskilt AI-agent søger i hver fondsgruppe. Du kan aktivere eller deaktivere hver gruppe.

| Gruppe | Indhold |
|---|---|
| `dk_store` | Større danske fonde, fx Knud Højgaard, William Demant/Oticon og Hede Nielsen |
| `dk_legater` | Mindre danske legater og faglige selskaber |
| `sdu` | SDU's ph.d.-skoler og fakulteter, OUH og Region Syddanmark |
| `phd_projekt` | Ph.d.-stipendier og driftsmidler, fx sygdomsfonde og DDSA |
| `bilaterale` | Landespecifikke ordninger, fx Fulbright, DAAD, JSPS og Sasakawa |
| `eu` | Erasmus+, COST, EMBO, FEBS, FEMS, Instruct m.fl. |
| `international` | Boehringer Ingelheim Fonds, Company of Biologists, Biochemical Society, Keystone m.fl. |

### Øvrige indstillinger

- **Fonde, der altid skal med:** Scanningen medtager disse fonde uanset de øvrige filtre.
- **Fonde, der skal udelades:** Scanningen fjerner disse fonde fra listen.
- **Varsel (dage):** hvor langt i forvejen rapporten advarer om en frist. Standard er 30 dage.

### Eksempler på ændringer

```
Jeg skal til USA i 4 måneder i efteråret 2027. Find kun legater til dette ophold.
Udelad ph.d.-stipendier. Jeg er allerede ansat.
Medtag kun konferencer og kurser.
Udelad SDU-interne puljer.
Medtag altid Knud Højgaards Fond.
Udelad legater under 5.000 kr.
Søg bredere.
Varsl mig 60 dage før.
```

Brug filtrene i `fondsoversigt.html`, hvis du kun vil skjule opslag i dashboardet. Filtrene ændrer ikke selve søgningen.

> **Bemærk:** Computeren og OpenCode skal være tændt mandag morgen. Hvis en planlagt scanning ikke kører, starter OpenCode den næste gang, du åbner OpenCode.

> **Kontrollér altid** frist, beløb og krav på fondens officielle side, før du søger. Mange rejselegater kræver, at du søger *før* afrejse.

---

## Projektets indhold

| Fil | Indhold |
|---|---|
| `fondsoversigt.html` | Interaktivt dashboard (bygges af `build.py`) |
| `fonde.csv` | Samme data til Excel (bygges af `build.py`) |
| `data/*.json` | Rådata pr. fondsgruppe: `dk_store`, `dk_legater`, `sdu`, `phd_projekt`, `bilaterale`, `eu`, `international` |
| `indstillinger.md` | Din søgeprofil |
| `build.py` | Bygger dashboard og CSV ud fra `data/` |
| `report.py` | Sammenligner med sidste uge og skriver rapporten |
| `template.html` | Skabelon for dashboardet |
| `OPSAETNING.md`, `UGENTLIG_SCAN.md` | Instrukser til OpenCode |
| `START_HER.html` | Trin-for-trin-vejledning (engelsk) |

AI-agenter indsamler data fra fondenes officielle sider. Dashboardet markerer opslag som *ikke verificeret*, hvis ingen officiel kilde bekræfter dem.
