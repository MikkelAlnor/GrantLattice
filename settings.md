# Search settings

This file holds the default search profile that ships with GrantLattice. Your own profile goes in `settings.local.md`, which Git ignores, so it never reaches GitHub. If `settings.local.md` exists, it replaces this file. You do not need to edit either file yourself. Tell OpenCode what to change.

Example: "I will visit the USA for 4 months in autumn 2027. Find grants only for this stay."

Last changed: 2026-12-25

## Profile

- **Research fields:** biochemistry, molecular biology, biomedicine, cell biology, microbiology, structural biology and general natural sciences (include grants open to all fields)
- **University / faculty:** University of Southern Denmark (SDU) – Faculty of Science and Faculty of Health Sciences
- **PhD status:** enrolled PhD students (all years) and prospective PhD students (scholarships)
- **Planned stay:** (not specified)
- **Goal:** (not specified)

## What to include

- **Grant types:** Research stay abroad, Conference/travel, Course/summer school, PhD scholarship, Project costs, Other
- **Destinations:** worldwide
- **Stay duration:** all (a few days to 12 months)
- **Internal university funds:** yes
- **Grants that require membership (for example, in a society):** yes
- **Minimum amount:** none
- **Search scope:** normal

Search scope:
- **narrow:** Update only the foundations in the lists below. The search for new foundations adds at most 3 per scan.
- **normal:** Update the foundations in the lists. Also add new programs within each group. The search for new foundations adds at most 10 per scan.
- **broad:** Like normal. The search for new foundations uses more sources and adds at most 25 per scan.

## Foundation groups

- **Foundation list:** standard

*standard* is the list below. It is made for biochemistry and natural sciences in Denmark. *custom* means that OpenCode built the lists from your goal. Each group has one research agent and one file in `data/`. Set a group to "no" to switch it off. The group names are fixed. The description and the foundations can change.

- **dk_major** (major Danish private foundations that support PhD travel and stays): yes
  - Foundations: Knud Højgaard, William Demant/Oticon, Hede Nielsen, Brorson, Viet-Jacobsen, Frimodt, Julie von Müllen, Ib Henriksen, Otto Mønsted, Louis-Hansen, Dagmar Marshall
- **dk_grants** (smaller Danish grants and professional societies): yes
  - Foundations: DSBMB, Danish Chemical Society, Danish Pasteur Society, Fiedler, Frænkel, Niels Bohr, Zonta, Foght, Erichsen, DANEMO
  - Note: Find new grants through Legatbogen.dk.
- **sdu** (internal funds of your university): yes
  - Foundations: SDU Faculty of Science and Faculty of Health Sciences graduate schools (research stays, travel funds, course grants), BMB/Fuhrmann and other department funds, Erasmus+ through SDU, OUH, Region of Southern Denmark PhD fund
  - Note: For another university, search its graduate school, faculty and department funds instead.
- **phd_project** (PhD scholarships and project costs): yes
  - Foundations: BIF PhD Fellowships, DDSA, DDEA, Innovation Fund Denmark Industrial Researcher, Region of Southern Denmark, Lundbeck/NAD, Danish Cancer Society, Danish Rheumatism Association, Danish Diabetes Association, Danish Multiple Sclerosis Society
- **bilateral** (programs for stays in one specific country): yes
  - Foundations: Fulbright Denmark, ASF, DAAD, JSPS, Sasakawa, Swiss Government Excellence Scholarships, Mitacs, Sweden-Denmark Cultural Foundation, Nordplus, Anglo-Danish Society, Sino-Danish Center
- **eu** (European programs): yes
  - Foundations: Erasmus+ PhD mobility, COST (STSM and Training Schools), EMBO (exchange grants and courses), EMBL courses, FEBS (fellowships and bursaries), FEMS (research, training and meeting grants), Instruct-ERIC, EBSA, IUBMB
- **international** (international societies and conferences): yes
  - Foundations: BIF Travel Grants, Company of Biologists, Biochemical Society, Protein Society, Keystone, Cold Spring Harbor, Gordon Research Conferences, ASM, Biophysical Society, IUCr, RMS, Wellcome Connecting Science, SEB
  - Note: EMBO and FEBS belong in eu.
- **discovered** (new foundations that the scan finds outside the lists above): yes

## Foundations to always include

- (none)

## Foundations to exclude

- (none)

## Schedule

- **Scan day:** Monday
- **Scan time:** 07:00
- **Time zone:** Europe/Copenhagen

OpenCode updates the automation when these change.

## Notifications

- **Notice (days):** 30
