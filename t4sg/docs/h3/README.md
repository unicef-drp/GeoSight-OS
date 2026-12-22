# H3 Documentation

Documentation for the UNICEF GeoSight H3 hexagonal-grid work developed by Harvard Tech for Social Good (Fall 2026).

## Guides and reference

- [Mapping H3 data in GeoSight](user-guide.md) — how to create an H3 layer, import indicator values, and use the map. **This existing guide predates the later CSV/API-importer and regular-user area-selection changes and should be updated before it is treated as a current client walkthrough.**
- [H3 widgets](widgets.md) — detailed summary-widget behavior, data flow, limitations, and focused tests. The baseline section was recorded on November 29, 2026; recheck it against the final dataset and zoom integration.

## Weekly engineering notes

- [October 18, 2026](development-notes/2026-10-18.md) — H3 validation, reference-layer models, import, values API, and map rendering.
- [October 25, 2026](development-notes/2026-10-25.md) — project editor, clipping / hexagon rendering, and importer UI.
- [November 15, 2026](development-notes/2026-11-15.md) — area selection and storage, GeoRepo country integration, and map styling.
- [November 22, 2026](development-notes/2026-11-22.md) — zoom-aware resolution, H3 summary widgets, project-area editing, and CSV/API importing.

These notes document **week-by-week implementation and decisions**, not a continuously updated specification. Earlier notes may describe limitations fixed in later weeks. The November 15 and November 22 sections attributed to Amy were **reconstructed from the assignment specifications and checked against the supplied `h3-dev` repository**; they are marked as such in the files and should be confirmed by the contributor before client sign-off.
