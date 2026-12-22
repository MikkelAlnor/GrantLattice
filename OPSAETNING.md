# Opsætning – ugentlig scanning efter legater til udlandsophold og ph.d.-projekter

Projektet finder legater og fonde, som ph.d.-studerende kan søge til **forskningsophold i udlandet, konferencer, kurser og selve ph.d.-projektet**. Hver mandag får du besked om **nye opslag** og **frister, der nærmer sig**.

## Første gang (ca. 5 min.)

1. Pak ZIP-filen ud, fx til `~/phd-udlandsophold`.
2. Åbn mappen som projekt i OpenCode (desktop-app: *Open project* → vælg mappen).
3. Start en ny session i projektet, og skriv:

   > Læs OPSAETNING.md og opsæt den ugentlige scanning.

4. Åbn `fondsoversigt.html` i browseren for at se oversigten.

Krav: Python 3 (følger med macOS) og en OpenCode-model med websøgning. Der skal ikke installeres pakker.

## Hvad automationen gør

Hver **mandag kl. 07:00 (Europe/Copenhagen)** får sessionen beskeden *"Kør ugentlig scanning ifølge UGENTLIG_SCAN.md"*. OpenCode starter så research-agenter (Haiku/Sonnet), opdaterer `data/`, genbygger dashboardet og svarer i sessionen med en rapport. Rapporten gemmes også i `rapporter/`.

Computeren og OpenCode skal være tændt. En kørsel, der er gået glip af, kører ved næste start.

## Ændre hvad der søges efter

Skriv det i sessionen med almindelige ord, fx *"Jeg skal til Japan i 3 måneder i foråret 2027"*, *"Drop ph.d.-stipendier, jeg er allerede ansat"* eller *"Varsl mig 60 dage før"*. OpenCode opdaterer `indstillinger.md`, og ændringen gælder fra næste scanning. Du kan se de aktuelle indstillinger i `indstillinger.md` eller i toppen af `fondsoversigt.html`.

---

## Til OpenCode-agenten: sådan opsættes det

1. Kør `python3 build.py` og derefter `python3 report.py --baseline` i projektmappen. Det bygger dashboardet og gemmer de nuværende data som udgangspunkt.
2. Opret automationen med `automation.create` (Code Mode):
   ```js
   await tools.automation.create({
     name: "Ugentlig scanning – udlandsophold & ph.d.-midler",
     trigger: { type: "cron", cron: "0 7 * * 1", tz: "Europe/Copenhagen" },
     action: { type: "prompt", prompt: "Kør ugentlig scanning ifølge UGENTLIG_SCAN.md i projektmappen. Svar med rapporten." }
   })
   ```
   Prompten sendes til den session, der opretter automationen. Brugeren skal derfor beholde den session.
3. **Spørg ind til søgeprofilen** (brug question-værktøjet, hvis det findes; ellers almindelige spørgsmål). Hold det kort, og lad brugeren springe over (så beholdes standarden i `indstillinger.md`):
   - Fagområde og universitet/fakultet?
   - Planlagt ophold: land/region, periode og længde (eller "ved ikke endnu")?
   - Hvilke støttetyper er relevante (Udlandsophold, Konference/rejse, Kursus/sommerskole, Ph.d.-stipendium, Driftsmidler)?
   - Er du allerede indskrevet som ph.d.-studerende, eller søger du et ph.d.-stipendium?
   - Søgebredde: smal, normal eller bred?

   Opdatér `indstillinger.md` med svarene.
4. Bekræft over for brugeren: den valgte søgeprofil, næste kørselstidspunkt, og at man kan pause, ændre eller slette automationen og ændre søgningen ved at skrive det i sessionen.
5. Tilbyd at lave en prøvekørsel med det samme ("Kør ugentlig scanning ifølge UGENTLIG_SCAN.md").

---

## Til OpenCode-agenten: når brugeren vil ændre søgningen

Brugeren kan når som helst skrive fx *"Jeg skal til USA i efteråret 2027"*, *"Kun konferencer og kurser"*, *"Drop SDU-interne puljer"*, *"Medtag altid Knud Højgaards Fond"*, *"Varsl mig 60 dage før"* eller *"Søg bredere"*.

1. Opdatér de relevante linjer i `indstillinger.md` (og datoen *Sidst ændret*). Ændr ikke `UGENTLIG_SCAN.md` eller agentinstrukserne. Alt brugerspecifikt hører til i `indstillinger.md`.
2. Vis kort, hvad der er ændret (før → efter).
3. Ændringen gælder fra næste scanning. Tilbyd at køre scanningen nu ("Kør ugentlig scanning ifølge UGENTLIG_SCAN.md").
4. Hvis brugeren kun vil skjule ting i oversigten (ikke ændre søgningen), så henvis til filtrene i `fondsoversigt.html` (fx søg på et land, eller vælg en kategori).
5. Hvis brugeren vil ændre tidspunktet for scanningen, så opdatér automationen med `automation.update` (find id med `automation.list`).

Varselsgrænsen læses fra `indstillinger.md` (*Varsel (dage)*).
