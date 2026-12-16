# Next Session Queue (Guide Map Creator)

## P0 — Guide Book composer element toolkit (user request, queued)
More tools/elements to place on a page while editing in the Guide Book tab:
- **Bullet points** (bulleted list text block)
- **Arrows** and **lines** of different widths
- **Basic shapes**: circle, square (and similar) — resizable and colorable (fill/outline)
- Interactions: after picking an element, **drag it into position**; **right-click an element to spawn another copy** to place elsewhere; **click to select/highlight** then edit (color/size/width) or delete
- Implementation notes: new block kinds ("shape": {shape: circle|rect|line|arrow, color, stroke_w, w, h, rotation?}, bullets as text block variant with list markers). Must render identically in SheetEditor preview AND book_render._emit_blocks (matplotlib patches: Circle/Rectangle/FancyArrow/Line2D). Reuse existing drag/select/slider toolbar; add color + stroke-width controls; context-menu (onContextMenu) for duplicate.

## P0 — Approved queue (user confirmed Jun 2026, build next session)
1. **Custom QR Colors** — sponsor QR codes take brand colors with a scannability guard
   (keep fill dark enough / contrast check; color picker in Add QR dialog; color stored on block;
   applies in preview, PDF, and sponsor index via qr_png_bytes fill_color).
2. **Sponsor Invoice Sheet** — APPROVED SPEC: "Download report" button on each row in QR scan stats →
   one-page PDF: sponsor name, their QR, total scans, scans last 30/7 days, first/last scan dates,
   space for pricing notes. (Needs scan timestamps: start logging per-scan timestamps on /api/s/{tid},
   capped list, so 30/7-day windows work.)
3. **.gmcguide Export/Import** — bundle book doc + referenced projects/routes/areas (+ images already
   embedded in blocks) into one downloadable file; import recreates with fresh ids. Reuse region-pack
   export/import patterns.
4. **Creator Accounts + Publish Online** — USER CHOSE AUTH: **BOTH email+password (JWT) AND
   Emergent-managed Google sign-in**. MUST call integration_expert for both before writing auth code.
   v1 scope (proposed, user hasn't finalized — re-confirm "publish online" scope when they return):
   sign in → "Publish online" on a book → public hosted guide page (cover, description, Read/Download
   PDF) → QR/scan-tracking point at real hosted URLs; creator dashboard with view counts.
   Payments/membership deferred (Part 4).


## P0 — Guide Book Builder tab (user spec, Jun 2026)
A 4th tab "Guide Book" to author complete printable/digital guide books, not just maps.
- Page type picker: **Front Cover / Page (text+images) / Map / Back Cover**
- After picking a type: a sheet editor with the page layout
  - Type text directly on the sheet (title/body blocks)
  - Import an image and **drag it** to position on the page
  - Map page type: pick one of the saved map projects (strip or area) to place as the page
- **Forced sequence**: pages build in order (1, 2, 3, …); "Save page" auto-loads the next blank page
- Back/forward arrows to revisit & edit any earlier page
- Re-select Front or Back cover any time to edit them
- Export: digital PDF or print-ready PDF (existing matplotlib vector pipeline + page size/trim settings)
- Storage: book document in projects DB (works in cloud Mongo AND desktop SQLite / thumb drive)
- Images: desktop = store in local DB/folder next to exe; cloud = object storage (ask user) or embed
  (chunked upload if cloud)

## Carry-over backlog
- Demo Seed Pack — DONE (this session)
- App Branding / Map Theming — DONE (custom colors + fonts, this session)
- Inset Zoom Box — DONE (this session)
- Pause/Resume/Cancel offline downloads — DONE (this session)
- Region pack export/import (preload regions for clients / downloadable packs) — DONE (this session)
- P2: self-hosted Overpass for scale; accounts + libraries; payments; custom icon uploads

## "Full-Circle" sales ecosystem (user approved concept, Jun 2026 — start only if time/credits after Guide Book Builder)
User's vision: creator makes guide books with this tool → QR code stamped into the book/maps →
customer scans QR → lands on hosted guide page (WEB APP, explicitly NOT App Store/Play Store) →
buys/downloads digital guide → reads it in a mobile web reader with offline library.
Business model decision: **creator membership fee** (flat subscription), NOT sales commission —
creators keep 100%, avoids Stripe Connect/KYC/payout complexity for v1.

Agreed build order (each part independently shippable):
- Part 1 (pairs with Guide Book Builder): QR code stamping — creator-choosable placement
  (front cover / back cover / each map page), configurable target URL (can point anywhere now,
  platform later). Vector QR rendered in existing matplotlib PDF pipeline. EASY.
  Plus `.gmcguide` digital guide export/import (bundle: book doc + maps + images) — reuse
  region-pack/export patterns. EASY-MEDIUM.
- Part 2: Creator accounts + built-in uploader + hosted guide catalog pages (QR URLs resolve here). MEDIUM-LARGE.
- Part 3: Customer mobile web reader (PWA-style): scan → preview → buy → offline library. MEDIUM-LARGE.
- Part 4: Payments — Stripe membership subscription for creators (commission/payouts deferred). MEDIUM.


## Feature Brief audit from old "mapguide-generator" project (Dec 2026, user pasted before deleting old copy)
Checked against this codebase (v1.23.0) — almost everything was already built here:
- Feature 1 Custom Markers (click / address / mile placement, online vs offline mode w/ branch
  line + offset_miles, preset icons, labels, saved with project, collision stacking): DONE
  (MarkerEditor.jsx, ControlPanel.jsx lines ~398-410, map_layout.py)
- Feature 2 Orientation toggle (Landscape/Portrait, preview + PDF): DONE (ControlPanel.jsx)
- Feature 3 Page size selector (Letter 8.5x11 + 6x9 trim, auto page-split adapts): DONE
  - Future idea from brief: add more trims (5x8, 5.5x8.5) — NOT done, trivial if wanted
- Feature 4 Version/Copy-ID stamp: PARTIAL
  - UI version footer/About dialog: DONE (lib/version.js = APP_VERSION, AboutDialog.jsx, HelpPanel.jsx)
  - NOT done: printing "Guide Map Creator vX.Y.Z + short build/copy ID" in the exported PDF
    corner (pdf_render.py / book_render.py have no version stamp). Low effort, high payoff —
    candidate for next session.
- Edge cases from brief (far-from-route snap warning, geocode failure fallback, density nudge):
  already handled in existing marker/geocode/layout logic.
