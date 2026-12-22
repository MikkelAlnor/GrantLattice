# Ugentlig scanning – instruks til OpenCode

Denne fil læses af OpenCode, når automationen kører (mandag kl. 07). Du (agenten) er orkestrator. Projektet finder legater og fonde til **ph.d.-studerendes udlandsophold, konferencer, kurser og ph.d.-projekter**.

## Trin

0. **Læs `indstillinger.md`.** Den er brugerens søgeprofil og har forrang over standardomfanget nedenfor:
   - Fondsgrupper med "nej": start ingen agent, og skriv `[]` til gruppens `data/<fil>.json`.
   - Indsæt afsnittene *Profil*, *Hvad skal med*, *Fonde der altid skal med* og *Fonde der skal udelades* i hver subagents instruks under overskriften "BRUGERENS INDSTILLINGER".
   - Hvis *Planlagt ophold* er udfyldt (fx "USA, sep.–dec. 2027"), skal agenterne prioritere ordninger, der passer til destination og tidspunkt, og nævne i `deadline_note`, om fristen kan nås før afrejse.
   - Søgebredde *smal*: agenterne må kun opdatere eksisterende opslag og tilføje nye opslag fra fonde, der allerede er i filen. *normal*: som beskrevet nedenfor. *bred*: agenterne skal desuden aktivt søge (websearch, fx Legatbogen.dk) efter nye legater, der matcher profilen.
1. **Find modeller.** Slå tilgængelige modeller op (opencode models-værktøjet). Brug den billigste Haiku-model til `dk_store`, `dk_legater`, `sdu`, `phd_projekt` og `bilaterale`, og en Sonnet-model til `eu` og `international`. Findes de ikke, brug den billigste model, der kan bruge webfetch/websearch.
2. **Start subagenter parallelt** (agent: `general`), én pr. aktiv fondsgruppe i tabellen nedenfor. Giv hver subagent FÆLLES INSTRUKS + dens omfang + BRUGERENS INDSTILLINGER, med `FIL` erstattet af den absolutte sti til `data/<fil>.json` i denne mappe.
3. **Vent**, til alle er færdige. Hvis en agent melder mange uverificerede opslag, så send den én opfølgning om at verificere med websearch.
4. **Kør** `python3 report.py` og derefter `python3 build.py`. Rapporten markerer nye og ændrede opslag, som dashboardet viser.
5. **Fjern dubletter**, hvis samme ordning optræder i flere filer (fx EMBO/FEBS i både `eu` og `international`). Behold den mest komplette, og kør `python3 build.py` igen (IKKE report.py igen).
6. **Svar brugeren** med én linje om den aktive søgeprofil og derefter indholdet af den nye rapport i `rapporter/` (frister inden for varslingsgrænsen, nye opslag, ændrede frister). Nævn, at `fondsoversigt.html` er opdateret. Hold svaret kort. Send intet ud af maskinen (ingen mail/GitHub).

## Fælles instruks (til hver subagent)

> Du er research-agent. Dags dato: [DAGENS DATO]. Opgave: OPDATÉR filen FIL med fonde og legater, som PH.D.-STUDERENDE ved et dansk universitet kan søge til (a) forskningsophold/udveksling i udlandet, (b) konferencer og rejser, (c) kurser og sommerskoler, eller (d) selve ph.d.-projektet (stipendium/driftsmidler). Fagområde: biokemi, molekylærbiologi, biomedicin og bred naturvidenskab; fagneutrale legater skal med.
> Følg BRUGERENS INDSTILLINGER nedenfor; de har forrang over omfanget. Fjern opslag, der ikke passer til indstillingerne (forkert støttetype, destination, fagområde, beløb under minimum, udeladte fonde). Medtag altid fondene under "altid med", hvis de hører til din gruppe. Medtag KUN ordninger, som ph.d.-studerende reelt kan søge (ikke kun postdocs/PI'er).
> Læs den eksisterende fil først. For hvert opslag: tjek fondens officielle side og opdatér frist, beløb og link. Tilføj NYE relevante opslag. Fjern desuden opslag, der er nedlagt, eller som ph.d.-studerende ikke kan søge. Behold `fond` og `program` uændret for eksisterende opslag (bruges til at spotte nye opslag).
> Brug webfetch/websearch. Opfind ALDRIG frister eller beløb. Næste frist ikke offentliggjort: `deadline: null` og forklar i `deadline_note`. Løbende ansøgning (fx "senest 6 uger før afrejse"): `deadline: null` og skriv det i noten. Udledt af en fast årlig dato: skriv "udledt" i noten. Notér medlemskrav i `maalgruppe`.
> Format pr. element: `{"fond","program","kategori":"Udlandsophold|Konference/rejse|Kursus/sommerskole|Ph.d.-stipendium|Driftsmidler|Andet","deadline":"YYYY-MM-DD|null","deadline_note","beloeb_tekst","beloeb_max_dkk":tal|null (EUR×7,46, USD×6,9, GBP×8,6, CHF×7,9, JPY×0,046),"varighed","destination":"lande/regioner, fx 'hele verden' eller 'USA'","maalgruppe","fagomraade","beskrivelse","link","kilde_verificeret":true|false}`.
> Skriv hele arrayet tilbage til FIL. Returnér kort: antal opslag, nye opslag, ændrede frister, problemer.

## Fondsgrupper

| Fil | Model | Omfang |
|---|---|---|
| `dk_store` | Haiku | Større danske private fonde med ph.d.-rejse/ophold: Knud Højgaards Fond, William Demant/Oticon Fonden, Familien Hede Nielsens Fond, Christian og Ottilia Brorsons Rejselegat, Viet-Jacobsen, Torben og Alice Frimodts Fond, Julie von Müllens Fond, Direktør Ib Henriksens Fond, Otto Mønsteds Fond, Louis-Hansen, Dagmar Marshall m.fl. |
| `dk_legater` | Haiku | Mindre danske legater og faglige selskaber: DSBMB, Kemisk Forening, Pasteur-selskabet, Fiedlers legat, Frænkels Mindefond, Niels Bohr Fondet, Zonta, Foght, Erichsens Mindefond, DANEMO m.fl. (find nye via Legatbogen.dk) |
| `sdu` | Haiku | SDU-interne og lokale midler: NAT og SUND ph.d.-skoler (forskningsophold, studierejsekonto, kursustilskud), institutpuljer (fx BMB/Fuhrmann-fonden), Erasmus+ via SDU, OUH og Region Syddanmarks ph.d.-pulje |
| `phd_projekt` | Haiku | Ph.d.-stipendier og driftsmidler: Boehringer Ingelheim Fonds PhD Fellowships, DDSA, DDEA, Innovationsfonden Erhvervsforsker, Region Syddanmark, sygdomsfonde (Kræftens Bekæmpelse, Gigtforeningen, Diabetesforeningen, Scleroseforeningen m.fl.), Lundbeck/NAD |
| `bilaterale` | Haiku | Landespecifikke ordninger: Fulbright Denmark, American-Scandinavian Foundation, DAAD, JSPS, Scandinavia-Japan Sasakawa, Swiss Government Excellence Scholarships, Mitacs, Kulturfonden Sverige-Danmark, Nordplus, Anglo-Danish Society, Sino-Danish Center m.fl. |
| `eu` | Sonnet | Erasmus+ (ph.d.-mobilitet), COST STSM og Training Schools, EMBO (Scientific Exchange Grants, kurser), EMBL kurser, FEBS (Short-Term Fellowships, Youth Travel Fund, bursaries), FEMS (Research and Training Grants, Meeting Attendance Grants), Instruct-ERIC, EBSA, IUBMB |
| `international` | Sonnet | Boehringer Ingelheim Fonds Travel Grants, Company of Biologists Travelling Fellowships, Biochemical Society, Protein Society, Keystone, Cold Spring Harbor, Gordon Research Conferences, ASM, Biophysical Society, IUCr, RMS, Wellcome Connecting Science, SEB m.fl. Ikke EMBO/FEBS (ligger i `eu`) |

## Bemærk
`tilfoejet.json` husker, hvornår hvert opslag første gang kom på listen ("Tilføjet"-datoen i dashboardet). Den vedligeholdes automatisk af `build.py`. Slet eller nulstil den ikke.
