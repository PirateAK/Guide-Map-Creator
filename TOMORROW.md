# 📦 Ideas Box — for tomorrow

Suggested but not yet built, in rough priority order:

0. **⭐ True Road Shape View (user request, top priority)** — a view-mode switch: "Schematic" (current straight subway line) vs "True Shape" (actual road geometry with curves/bends). Needs: render real lat/lon polyline (scaled + rotated to fit the strip), keep markers/labels anchored to real positions, apply to both SVG preview and PDF export. Consider a simplification slider (raw GPS trace vs smoothed curves).
1. **Grade Threshold** — let the creator set what % grade counts as "steep" (currently fixed at 5%)
2. **Project Duplicate** — clone a saved project as a starting point for a variant map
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
