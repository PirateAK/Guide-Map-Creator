# Next Session Queue (Guide Map Creator)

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

