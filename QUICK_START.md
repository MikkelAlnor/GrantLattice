# GrantLattice

GrantLattice lists grants for PhD research stays abroad, conferences, courses and PhD projects. The default focus is biochemistry, molecular biology and natural sciences at SDU. It also includes grants open to all fields.

- `START_HERE.html`: Short guide. Open it in your browser.
- `dashboard.html`: Interactive dashboard with deadlines, a timeline, a network graph, filters and search. Group the network by foundation, category or destination.
- `grants.csv`: The same data for Excel.
- `settings.md`: Research fields, planned stay, destinations, grant types, search scope and notifications. Tell OpenCode what to change.
- `WEEKLY_SCAN.md` and `SETUP.md`: Instructions for OpenCode. The weekly scan runs on Monday at 07:00.
- `data/*.json`: Data for each foundation group. `build.py` builds the dashboard. `report.py` writes the weekly report.
