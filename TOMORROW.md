# 📦 Ideas Box

## ✅ Shipped (Jun 2026)
1. **True Road View** — line style switch (schematic / true road shape) in SVG preview + PDF
2. **Shape Smoothing** — 0–100 slider, raw GPS trace → gentle curves
3. **Grade Threshold** — configurable steep-grade % (input under Elevation toggle)
4. **Project Duplicate** — clone button per saved project row
5. **Places Along Route** — OSM POI finder with corridor slider, category chips, checkbox placement
6. **Select All Nearby** — Check all / Uncheck all batch buttons in Places panel
7. **Place Notes Import** — OSM opening hours + phone auto-fill the marker's printed footnote
8. **Compass Toggle** — north arrow on/off (Feature Layers)
9. **Mile Label Density** — Auto / every 1 / 2 / 5 mi tick spacing
10. **Area Maps** — 2D downtown-streets + park-trails detail maps, markers, attach-to-PDF, share, book export
11. **Area add-ons** — inset callouts on strip pages, building footprints toggle, area places finder, custom title/subtitle
12. **Portable desktop DB** — .exe keeps its database beside the executable (thumb-drive ready)

## Known constraint
- Public Overpass API throttles after heavy use — new area/route builds can 502; retry later (responses are cached permanently once fetched). Self-hosted Overpass remains the long-term fix (P2).

## CONFIRMED QUEUE (user approved Jun 2026, build next run)

1. **Demo Seed Pack** — bundle polished sample projects into the .exe so customer demos look great instantly
2. **App Branding** — business name, logo, license/about screen in the desktop app before selling
3. **Inset Zoom Box** — draw the actual area-map rectangle on the strip map instead of just a callout marker
4. **Preload Verify** — USER is testing this himself: building the .exe locally and running an offline-region download on his PC. Collect his feedback (success/errors/speed) at next session before any fixes.
5. Self-Hosted Map Server — deferred; partially addressed by the pre-loader, still an option for high-volume selling

## Other ideas (not yet queued)

0. **Area Detail Inset (user idea, Jun 2026 — needs scoping)** — a 2D top-down inset page/panel: (a) "downtown blowup" showing ALL streets within a selectable radius (feet/blocks) around a chosen point, (b) "park mode" showing trails, facilities (restrooms, picnic areas) inside a park boundary from OSM. New page type, not a strip-engine change. Medium-large feature.
3. **Compass Toggle** — option to hide the north arrow on pages where it's clutter
4. **Mile Label Density** — choose mile-tick spacing (every 1 / 2 / 5 miles) per map
5. **Revoke-safe share tweaks** — expose skipped-projects header, validate backup file version
6. **Elevation Markers extras** — label the single highest/lowest point on the band
7. **Marker Reorder (drag in list)** — manual ordering override in the side panel
8. **Offline retry queue** — auto-retry a failed build when connection returns

## From the original roadmap (bigger items)
- Accounts + saved guide-book libraries
- Payments (Stripe/Razorpay), shareable templates
- Multi-road routing, multi-lane rendering, worldwide support
- Custom icon uploads, map theming/branding
- Self-hosted Overpass for scale

## Honest known nits (low priority)
- `/api/share` scans projects linearly (fine at current scale)
- Footnotes cap at 6 per page, overflow not indicated
- PDF date format `%-d` is Linux/Mac only — **FIXED** (now uses platform-safe formatting)
