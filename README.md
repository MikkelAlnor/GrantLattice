# GrantSeeker

**Find legater og fonde til dit ph.d.-forløb, og få besked hver uge, når der kommer nye opslag eller en frist nærmer sig.**

GrantSeeker samler legater, som ph.d.-studerende kan søge til forskningsophold i udlandet, konferencer, kurser og sommerskoler samt selve ph.d.-projektet (stipendier og driftsmidler). Alt vises i ét interaktivt dashboard, der kører lokalt i browseren. En ugentlig scanning i [OpenCode](https://opencode.ai) holder data opdateret.

Standardprofilen fokuserer på biokemi, molekylærbiologi og naturvidenskab ved SDU, men **du kan ændre både fagområde og universitet** – for eksempel til humaniora, samfundsvidenskab eller jura. Fagneutrale danske, nordiske, europæiske og internationale ordninger er også med. Søgeprofilen kan tilpasses ved at skrive i OpenCode-sessionen, for eksempel:

> Jeg er ph.d.-studerende i historie ved Aarhus Universitet. Tilpas søgningen til humaniora i stedet for naturvidenskab, fjern SDU-interne puljer, og søg bredt efter relevante fonde.

Du kan også tilpasse søgningen til et konkret ophold:

> Jeg skal til USA i 4 måneder i efteråret 2027. Find legater til forskningsopholdet, og udelad ph.d.-stipendier, da jeg allerede er indskrevet.

![Overblik over dashboardet](docs/overblik.png)

---

## Hvad kan den?

### Overblik over de næste frister
Nøgletal øverst (frister inden for 30 dage og 3 måneder, nye opslag, antal fonde), din aktuelle søgeprofil og kort med de næste frister.

### Tidslinje for de næste 12 måneder
Én prik er ét opslag, og prikkens størrelse viser det maksimale beløb. Opslagene er fordelt på støttetype, så du kan se, hvornår der er travlt.

![Tidslinje over frister](docs/tidslinje.png)

### Netværksgraf
Se sammenhængen mellem fonde og opslag, opdelt efter fond, kategori eller destination. Klik på en fond for at filtrere listen.

![Netværksgraf over fonde og opslag](docs/netvaerk.png)

### Søgbar liste over alle opslag
Fritekstsøgning (fond, program, land, fagområde), filtre for tidshorisont, kategori, nye/ændrede og verificerede opslag, samt eksport af dit udvalg til CSV/Excel. Hvert opslag har beløb, målgruppe, varighed og et direkte link til fondens officielle side.

![Liste over opslag](docs/opslag.png)

### Ugentlig scanning
Hver mandag kl. 07:00 starter OpenCode en række research-agenter, som tjekker fondenes officielle sider, opdaterer frister og beløb, finder nye opslag og bygger dashboardet igen. Du får en kort rapport med:
- nye legater
- ændrede frister
- frister inden for de næste 30 dage

---

## Installation

### Krav
- **[OpenCode](https://opencode.ai)** (desktop-app) med en AI-model, der kan søge på nettet. Den ugentlige automation virker kun i OpenCode.
- **Python 3**, som følger med macOS. Der skal ikke installeres pakker.
- **Git** (valgfrit).

### 1. Hent projektet
```bash
git clone https://github.com/MikkelAlnor/GrantSeeker.git ~/GrantSeeker
```
Uden git: klik **Code → Download ZIP** øverst på siden, og pak filen ud i din hjemmemappe.

### 2. Opsæt i OpenCode (ca. 5 min.)
1. Åbn OpenCode, klik **Open project**, og vælg mappen `GrantSeeker`.
2. Start en ny session, og skriv:
   ```
   Læs OPSAETNING.md og opsæt den ugentlige scanning.
   ```
3. Svar på de korte spørgsmål om fagområde, planlagt ophold og støttetyper (eller spring dem over).
4. OpenCode bygger dashboardet, opretter den ugentlige scanning og fortæller, hvornår den næste kører.

> **Behold sessionen.** De ugentlige rapporter bliver sendt dertil.

### 3. Åbn dashboardet
Åbn `fondsoversigt.html` i browseren. Filen bliver bygget under opsætningen og er derfor ikke med i repoet. Du kan også bygge den selv:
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
| Søge bredere | *"Søg bredere, find også nye fonde, der ikke er på listen"* |
| Ændre varslingen | *"Varsl mig 60 dage før"* |
| Sætte scanningen på pause eller genoptage den | *"Sæt den ugentlige scanning på pause"* / *"Genoptag scanningen"* |

---

## Søgeindstillinger

Hvad den ugentlige scanning leder efter, bestemmes af `indstillinger.md`. Du behøver ikke redigere filen selv: skriv bare, hvad du vil ændre, i OpenCode-sessionen, så opdaterer OpenCode filen og viser dig, hvad der er ændret. Ændringen gælder fra næste scanning, og den aktuelle profil vises også øverst i dashboardet.

### Profil

| Indstilling | Betydning | Standard |
|---|---|---|
| **Fagområder** | Hvilke fag legaterne skal passe til. Fagneutrale legater kommer altid med. | Biokemi, molekylærbiologi, biomedicin, cellebiologi, mikrobiologi, strukturbiologi og bred naturvidenskab |
| **Universitet / fakultet** | Bruges til at finde interne puljer og ph.d.-skolernes egne ordninger | SDU – Det Naturvidenskabelige og Det Sundhedsvidenskabelige Fakultet |
| **Ph.d.-status** | Om du allerede er indskrevet, eller om du søger et ph.d.-stipendium | Indskrevet (alle år) og kommende ph.d.-studerende |
| **Planlagt ophold** | Land, periode og længde. Når den er udfyldt, prioriterer agenterne ordninger, der passer, og noterer, om fristen kan nås før afrejse. | Ikke angivet |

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
- **smal:** opdaterer kun de fonde, der allerede er på listen.
- **normal:** kendte fonde plus nye relevante opslag inden for fondsgrupperne.
- **bred:** aktiv jagt på nye legater og ordninger, også uden for de kendte grupper (fx via Legatbogen.dk).

### Fondsgrupper

Hver gruppe søges af sin egen research-agent og kan slås til eller fra.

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

- **Fonde, der altid skal med:** medtages uanset de øvrige filtre.
- **Fonde, der skal udelades:** fjernes fra listen.
- **Varsel (dage):** hvor langt i forvejen rapporten advarer om en frist. Standard er 30 dage.

### Eksempler på ændringer

```
Jeg skal til USA i 4 måneder i efteråret 2027, find kun legater til det.
Drop ph.d.-stipendier, jeg er allerede ansat.
Kun konferencer og kurser.
Drop SDU-interne puljer.
Medtag altid Knud Højgaards Fond.
Udelad legater under 5.000 kr.
Søg bredere.
Varsl mig 60 dage før.
```

Vil du kun skjule noget i dashboardet uden at ændre selve søgningen, så brug filtrene i `fondsoversigt.html` i stedet.

> **Bemærk:** Computeren og OpenCode skal være tændt mandag morgen. En kørsel, der er gået glip af, kører næste gang OpenCode starter.

> **Tjek altid** frist, beløb og krav på fondens officielle side, før du søger. Mange rejselegater skal søges *før* afrejse.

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

Data indsamles af AI-agenter fra fondenes officielle sider. Opslag, der ikke er bekræftet på en officiel kilde, er markeret som *ikke verificeret*.
