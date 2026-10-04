# PRD — Universal Linear Guide Map Creator

## Original Problem Statement
Web app that turns a single US highway/road (start landmark → end landmark) into a clean, color-coded, subway-map-style linear strip diagram, exported as a multi-page vector PDF for guide books. Includes creator-placed custom markers (click / address / mile value; on-line vs off-line modes; preset icons; labels). React + FastAPI + MongoDB. USA only, single named road, both orientations (landscape/portrait), both page sizes (Letter 8.5×11 + 6×9 book trim), feature toggles (mile markers, speed changes, intersections major/all, streams, assets), label-collision handling with "more pages" nudge, projects saved in MongoDB.

## User Choices
- Real Overpass queries + Mongo caching; pre-cached demo road: Tongass Highway (AK-7), Ketchikan, AK, start = Ketchikan Creek
- PDFs generated on-demand, direct download (no object storage)
- Nominatim/geopy geocoding; JavaScript React (not TS)
- Light clean UI, blue + red accents
- v1 backend params: (1) zero-point bidirectional split (Page 1 Southbound / Page 2 Northbound from Ketchikan Creek), (2) smart label offsetting (lane stacking), (3) legend block on each page (Gray=Mile Markers, Red=MPH, Blue=Roads/Intersections)

## Architecture
- **Backend** (FastAPI, sync endpoints + pymongo):
  - `route_builder.py` — Nominatim geocode, Overpass fetch (name + dominant-ref expansion), way stitching by shared nodes + gap bridging (merge_chains ≤0.6mi), linear projection (geometry.py), feature extraction (intersections via shared nodes, streams via shapely intersection, assets via centroid projection, speed changes via maxspeed tags — shows "No speed data", never faked), directional labels from way-name prefixes (North/South Tongass)
  - `map_layout.py` — compute_pages (never cross mile 0, South/West-bound pages first), width-aware label lane stacking, crowding flag
  - `pdf_render.py` — matplotlib PdfPages vector export, both orientations/sizes, legend per page
  - `overpass_client.py` — 3-endpoint fallback + MongoDB response cache (overpass_cache, geocode_cache)
  - API: POST /api/routes/build, /api/pages, /api/export/pdf, /api/geocode, /api/routes/{id}/project, projects CRUD (/api/projects)
- **Frontend** (React JS): App.js (state), ControlPanel.jsx (form/toggles/markers/projects), StripCanvas.jsx (SVG pages mirroring PDF math, click-to-place), MarkerEditor.jsx (icon grid, mode, side, offset), lib/api.js, lib/mapTheme.js
- **Mongo collections**: routes, projects, overpass_cache, geocode_cache

## Implemented (Jun 2026 — MVP complete, all tests pass 10/10 backend, 11/11 frontend)
- Route build from live OSM with caching; demo AK-7 pre-cached (~5s)
- Bidirectional zero-point split (Page 1 Southbound 0→12.7, Page 2 Northbound 0→18.6)
- Live SVG preview, 2-pane UI, feature toggles, orientation/page-size/max-pages controls
- Custom markers: click-on-route, by address (geocode+project), by mile value; 8 preset icons; on-line/off-line with branch connector; edit/delete; label side
- Label collision lanes + dense-page nudge; auto legend each page
- Vector PDF export (direct download), projects save/load/delete
- No auth (personal use v1); no credentials needed

## Iteration 2 (Jun 2026 — tested 6/6 backend, 9/9 frontend)
- PDF cover page (title, region, total miles, zero-point motif, date, OSM attribution) + include_cover setting & UI toggle
- Print button → browser print dialog via hidden iframe (printer/paper/scale chosen there); vector PDF scales losslessly
- Large-format page sizes: Tabloid 11×17 and Poster Arch D 24×36 with scaled fonts (sc = short_side/8.5) in both PDF and SVG preview
- Marker drag along route line (pointer events, drag-vs-click threshold, live mile readout)
- Road candidate picker: build returns {candidates} when ≥2 sizable disconnected chains match; dialog lets user pick; rebuild with chain_index
- GitHub push: user-initiated via Emergent "Save to GitHub" (OAuth, no PAT) — instructions relayed to user

## Iteration 3 (Jun 2026 — tested 6/6 backend, 10/10 frontend)
- Batch export: select saved projects via checkboxes → combined guide-book PDF with book cover + contents list (POST /api/export/batch)
- Theme presets: classic / high_contrast / muted (THEMES in map_layout.py + mapTheme.js), applied to SVG preview and PDF
- Marker notes: note field per marker → unicode superscript on label + numbered NOTES footnote box per page (cap 6/page)
- Elevation profile band under route line (Open-Meteo elevation API, cached in Mongo, ~90 sample points, ft), toggleable (toggles.elevation)
- Fix: static SVG elements wrapped in pointer-events:none group so route-line clicks always reach the click target; markers remain interactive on top
- Known nits (low priority): X-Skipped-Projects header not CORS-exposed; >6 footnotes per page overflow not shown; strftime %-d is Linux-only

## Iteration 4 (Jun 2026 — verified via curl + PDF render + UI screenshot)
- Legend note / credit line: settings.legend_note prints italic inside each page's legend box (PDF + SVG); input in Document & Output
- Steepest-grade callouts: page_elevation computes sustained ≥5% grades, top 3 per page with 0.08-t min separation; rendered as "▲/▼ N% grade" amber callouts with dashed leader above the elevation band; ELEVATION caption moved top-right; band raised (u −0.175..−0.255) to clear legend box

## Iteration 5 (Jun 2026) — Desktop .exe packaging
- db_conn.py: USE_LOCAL_DB=1 switches Mongo → localstore.py (SQLite shim implementing the pymongo subset used: find_one/replace_one/insert_one/update_one/delete_one/find.sort.limit); cloud behavior unchanged (defaults to MONGO_URL)
- desktop.py: single-port entry (API + static frontend build at 127.0.0.1:8001, auto-opens browser); frontend api.js falls back to relative URL when REACT_APP_BACKEND_URL unset (desktop build)
- build_desktop.bat (repo root): yarn build + PyInstaller onefile → backend/dist/GuideMapCreator.exe; DESKTOP.md documents build/run; local data in %USERPROFILE%\guide_map_creator.db
- Verified: cloud mode regression (pages OK) + local mode (projects CRUD, live geocode with SQLite cache). The .exe itself must be built on the user's Windows PC (PyInstaller is not cross-platform)

## Iteration 6 (Jun 2026 — tested 7/7 backend, all frontend flows pass)
- App icon: backend/icon.ico (PIL-generated map-pin), build_desktop.bat --icon, desktop.py sets Windows console title "Guide Map Creator"
- Backup/restore: GET /api/projects/export (JSON incl. routes + share tokens), POST /api/projects/import (upsert by id); "Backup all" / "Restore from file" buttons in Saved Projects
- Share links: POST /api/projects/{id}/share → idempotent token; GET /api/share/{token} → read-only payload; frontend route /share/:token (SharePage.jsx) renders read-only viewer (readOnly prop on StripCanvas disables click/drag); share button per project row copies link
- Offline banner: navigator.onLine listeners show amber banner; network errors in build give a friendly toast
- App wrapped in BrowserRouter (/ creator, /share/:token viewer); demo shared project token a3ec29f5cf8f kept as sample
- Nits noted: /api/share scans projects linearly (fine at this scale); import doesn't validate version field

## Iteration 7 (Jun 2026 — verified via curl + UI automation)
- Share PDF: GET /api/share/{token}/pdf renders the project's PDF; "Download PDF" button on SharePage header; 404s once link revoked
- Revoke share: DELETE /api/projects/{id}/share nulls the token; list_projects returns `shared` flag; Link2Off button appears on shared project rows; old links return 404
- Marker list sorted by mile in ControlPanel (display-only sort)

## Iteration 8 (Jun 2026 — verified via curl + PDF render + UI automation)
- Marker colors: Marker.color field, 8-swatch picker in editor, color applied to circle/branch/label in SVG + PDF, color dot in marker list rows
- Page notes: settings.page_notes {page_num: caption}; dashed caption input under each preview page; italic caption rendered bottom-center of page in SVG + PDF (160-char cap via build_page "caption")

## Iteration 9 (Jun 2026 — verified via curl + PDF render + UI automation)
- Marker legend: build_page emits glyph_lines ("L = Lodging · F = Food …") from marker icons + asset subtypes actually on the page; rendered as extra rows inside the legend box (PDF _draw_legend extra_lines + SVG legLines), box auto-grows
- North arrow: build_page computes per-page chord bearing from the stored polyline ("bearing"); compass circle with N arrow top-right of each page in PDF (_draw_compass, aspect-corrected Ellipse) and SVG; portrait rotates −90°; approximate by design (schematic map)

## Iteration 10 (Jun 2026 — tested 16/16 backend, all frontend flows pass, iteration_8.json)
- Offline downloads: Pause / Resume / Cancel with per-tile checkpointing (region_cache.py rewritten around ckpt {phase, unit, seq}); paused/error downloads resume exactly where they stopped; stale 'loading' regions auto-flip to 'paused' on app restart; Retry button now resumes from checkpoint instead of restarting
- Region Packs (resale-ready): GET /api/regions/{rid}/export → .gmcregion.json (region + chunks); POST /api/regions/import restores it ready-to-serve on any machine (verified: delete + import keeps counts; offline area build served from imported pack with Overpass fully down)
- Demo Seed Pack: backend/demo_pack.json (0.11 MB, bundled into .exe via build_desktop.bat --add-data) with Tongass Hwy strip project (3 markers w/ notes) + Downtown Ketchikan area; POST /api/demo/seed idempotent; 'Load demo sample pack' button in Saved Projects
- Custom theming: settings.custom_theme (7 color keys, UI color pickers when theme='custom') + settings.font (sans/serif/mono → DejaVu families in PDF, matching stacks in SVG); applied across strip pages, area maps, covers, book export
- Inset Zoom Boxes: settings.zoom_boxes [{start_mile,end_mile,label}]; map_layout.page_zooms() builds magnified item layout per intersecting page (max 2/page); rendered as white detail box w/ mini strip + range ticks + dashed leader in both PDF (_draw_zoom) and SVG (renderZoomBox); UI accordion with from/to mile + direction + label
- Known upstream: all 3 public Overpass endpoints unreachable from pod during session — graceful (pause/resume/packs are the mitigation); demo + cached regions fully usable offline
- NEXT SESSION (user approved, see memory/TOMORROW.md): Guide Book Builder tab — page-by-page book authoring (Front Cover / Page / Map / Back Cover), sheet editor with text + draggable images, forced page sequence with back/forward editing, digital or print-ready PDF export

## Iteration 11 (Jun 2026 — bug fixes, tested 12/12 backend + frontend DOM check, iteration_9.json)
- Open-Meteo 429 fix: region preload elevation phase now uses _fetch_elev_batch with 429-aware backoff (waits 20/40/60/80s, pause/cancel stay responsive during waits), 1.5s pacing between batches, friendly "progress saved — hit Resume" error instead of raw URL; route_builder.fetch_elevations also retries 429 (12s/24s)
- Overpass "silent empty" fix: HTTP 200 responses carrying remark "runtime error/timed out" are now rejected and NEVER cached; overpass_cache key bumped to v2 so previously poisoned empty entries are orphaned (user's Sitka/Petersburg regions showed ready with 0 roads — must delete + re-download on their machine after pulling)
- Zero-roads guard: a preload finishing with 0 roads is marked error (ckpt reset for full restart on Resume), never ready
- UI: region error text wraps inside the card (min-w-0 break-all), Resume button stays visible
- USER ACTION REQUIRED: push → pull → rebuild .exe; delete bad Sitka/Petersburg regions locally and re-download

## Iteration 12 (Jun 2026 — GUIDE BOOK BUILDER, tested 7/7 backend + all frontend flows, iteration_10.json)
- 4th tab "Guide Book": author complete books — Front Cover → pages (forced sequence w/ back/forward arrows) → Back Cover
- Sheet editor: text blocks (live typing, title/heading/body sizes, align, color, width slider, drag to position) + image blocks (file import, client-side downscale to 1400px JPEG, drag + aspect-locked resize); blocks stored as fractions, autosaved (800ms debounce)
- Page types via chooser after "Save & Next": Text & Images / Map (inserts a saved strip/area project's fully rendered page(s) on export; missing projects render a placeholder) / Back Cover (finish)
- Export: digital PDF + print-ready PDF (pads interior so back cover lands even); per-book trim size (6×9 / Letter) + font (serif/sans/mono)
- Files: backend/book_render.py (render_book_pdf, _emit_blocks w/ textwrap + base64 imshow, _CountingPdf), server.py books CRUD + /api/books/{id}/export, frontend hooks/useBook.js + BookPanel.jsx + BookCanvas.jsx, App.js tab-book
- DB: new `books` collection {_id,name,page_size,font,front_cover{blocks},back_cover{blocks},pages[{id,type,blocks,project_id}]} — works in Mongo and desktop SQLite
- NEXT (Full-Circle Part 1, queued in TOMORROW.md): QR code stamping (cover/back/map placement, configurable URL) + .gmcguide digital guide export/import

## Iteration 12b (Jun 2026 — book editor UX, self-tested via UI automation screenshot)
- Text Composer card above the sheet: write text w/ style tools (size/align/color) first, then "Add to Page" drops it on the sheet ready to drag; selecting an existing text block switches the composer to live-edit mode with a "Done" button
- Selection toolbar with position presets: Center horizontally / Center vertically / Center on page (measures rendered block height) / Full width, plus width slider + delete
- data-testids: text-composer, composer-text-input, composer-save-btn, selection-toolbar, center-h-btn, center-v-btn, center-page-btn, full-width-btn

## Iteration 13 (Jun 2026 — elevation opt-in, self-tested: unit test + screenshot)
- Offline pre-load: "Include elevation grid" checkbox (default OFF — user request; elevation was the slow, rate-limited phase). Flag stored on region doc (include_elevation), respected by run_preload and Resume; ready card shows "no elevation" when skipped
- POST /api/regions/preload accepts include_elevation (default false); make_region_doc signature extended

## Iteration 14 (Jun 2026 — MAP PIN PICKER, tested 7/7 backend + 100% frontend, iteration_11.json)
- "Don't know the landmarks? Drop pins on a map": Leaflet (OSM tiles) picker dialog (MapPickerDialog.jsx)
  - Strip maps: Start (green) + End (red) pins, draggable, auto-switch after start; mile 0 at start pin; route trimmed start→end (reversal handled); landmark names become optional labels
  - Area maps (downtown mode): single Center (blue) pin; query optional → title "Selected Area"
- Backend: BuildRequest start_point/end_point, AreaBuildRequest center (typed Point model → 422 on bad shapes); build_route/build_area accept coordinate pins bypassing geocoding
- UI: pins-set-badge / area-pin-badge with edit + clear; pins persist through project save/load (both strip & area params)
- yarn add leaflet@1.9.4; POST /api/geocode reused to center picker on region
- NOTE: Overpass hosts unreachable from pod this session (tile.openstreetmap.org fine); strip pin logic covered by monkeypatched pytest (tests/test_iteration11.py)

## Iteration 15 (Jun 2026 — EXPLORER MAP + AREA-FIRST UX, tested 5/5 backend + 100% frontend, iteration_12.json)
- Area Map is now the primary tab (far-left, default on load); tab order: Area / Strip / Guide Book / Offline
- ExplorerMap.jsx: Area tab's empty state replaced with a full interactive Leaflet map (OSM tiles, geolocation attempt, US fallback) — chips to drop Center/Start/End pins, drag to adjust, Clear
- Pin transfer: "Use Center for this Area Map" → fills areaForm.center + auto-fills region via NEW POST /api/revgeocode (Nominatim reverse, cached in overpass_client.revgeocode); "Send Start/End to Strip Map" → fills strip form pins + region and switches tab
- pinIcon/PIN_COLORS exported from MapPickerDialog for reuse
- Clarified to user: strip builds never required start/end (region + road = full street)

## Iteration 16 (Jun 2026 — MAP VIEW PERSISTENCE + CAPTURE LIBRARY, self-tested via UI automation + curl)
- Explorer Map holds position/zoom/pins across tab switches: component stays mounted (CSS-hidden on other tabs), module-level `mem` backup, ResizeObserver + invalidateSize on reveal. Fixed leaflet `_leaflet_pos` crash (remove during tile-fade/zoom animation) by never unmounting.
- "Capture View for Guide Book" (ExplorerMap): POST /api/captures → backend/mapshot.py stitches OSM tiles (threaded), draws start/end/center pins + © attribution, auto-names via revgeocode, stores JPEG data-URL in `captures` collection. GET /api/captures, DELETE /api/captures/{id}.
- Guide Book composer: "Map capture" button (insert-capture-btn) opens CaptureLibrary.jsx dialog; picking one inserts a normal image block (drag/resize/presets, exports to PDF — verified 7-page export with capture on cover).

## Iteration 17 (Jun 2026 — QR STAMPING + SPONSOR QR BLOCKS + CAPTURE DECORATIONS, self-tested: PDF pixmap renders + UI automation)
- Capture decorations: optional north arrow (top-right) + US-unit scale bar (bottom-left) on map captures; "N arrow + scale bar" checkbox next to capture button (default on). `decorations` flag on POST /api/captures.
- Book-level QR stamp (Full-Circle Part 1): per-book `qr` field {url, on_front, on_back, on_maps, corner}. BookPanel "QR code stamp" section with live preview (GET /api/qr.png?url=). Stamped post-render via qr_stamp.py (qrcode + pymupdf insert_image) on front cover / every map page / back cover; page indices tracked in render_book_pdf (print-mode blank not stamped). WYSIWYG corner overlay on cover sheets.
- Sponsor QR blocks (user's monetization idea): "Add QR" button in page composer → dialog (URL + optional caption + live preview) → draggable/resizable block kind "qr" with rounded frame; caption centered below; "Edit URL / caption" in selection toolbar; renders in PDF via FancyBboxPatch frame + QR imshow in book_render._emit_blocks. Unlimited per page, each with own link.

## Iteration 18 (Jun 2026 — CAPTURE NOTES + SCAN TRACKING + SPONSOR INDEX, self-tested: curl + PDF renders + UI automation)
- Capture notes: PATCH /api/captures/{id} {name, caption}; CaptureLibrary has search box (filters name+caption) and pencil-edit (rename + caption inline).
- Scan tracking: track_links collection; POST/GET/PUT/DELETE /api/track-links; GET /api/s/{tid} 302-redirects to target and increments scans (read-then-$set, localstore-safe). "Track scans" toggle in Add QR dialog → QR encodes /api/s/{tid}, block stores target_url + track_id. "QR scan stats" button (BookPanel, both views) opens TrackStats.jsx dialog: scan counts, last scan, copy link, delete. NOTE: tracking links point at the deployed backend URL — desktop .exe prints would need the cloud app deployed for counts to work.
- Sponsor Index page: new book page type "sponsors" (4th chooser option, Handshake icon). Auto-collects every QR block (covers + pages) into "Our Sponsors" index: QR + caption/host + page ref; book_render._emit_sponsors (max 10 + overflow note). Live WYSIWYG preview in BookCanvas.
- "Test Road Guide" book retains demo sponsor QRs (Joe's Diner tracked d646adfa, Creek Lodge, Kayak Tours) + sponsors page as feature demo.

## Iteration 18b (Jun 2026 — VERSION + ABOUT, self-tested via screenshot)
- APP_VERSION "1.18.0" in /frontend/src/lib/version.js AND server.py (BUMP BOTH each iteration). GET /api/version returns {version, mode: cloud|desktop}. Header shows clickable "v1.18.0" → AboutDialog.jsx (app vs engine version, stale-build mismatch warning, OSM/Open-Meteo/Nominatim credits).
- build_desktop.bat updated: pip installs now include pymupdf, qrcode, pillow; added --collect-all pymupdf (REQUIRED for new features in the .exe).

## Iteration 19 (Jun 2026 — STRIP MAP PIN HAND-OFF REWORK, v1.19.0, self-tested: curl E2E + UI automation + PDF render)
- Pins visible on strip: route stores has_start_pin/has_end_pin (route_builder); map_layout emits "pin" items (start@0 green #059669, end@max red #DC2626; start pin replaces generic zero flag); rendered in StripCanvas (teardrop glyph, data-testid strip-pin-start/end), pdf_render main loop + zoom boxes.
- Range clipping between pins was pre-existing (verified: Tongass pins → 0→2.45mi, min=0).
- Auto chain pick: with a start pin and multiple road candidates, route_builder picks the chain nearest the pin (no CandidatePicker popup).
- Auto-build on send: POST /api/roadat (Nominatim reverse zoom=17 via overpass_client.revgeocode_road, cached) → sendPinsToStrip fills road+region and calls doBuild automatically; fallback toast when no road detected.
- Clear button: clear-strip-btn (eraser icon beside Demo) resets form/route/markers/pages/settings.
- NOTE: public Overpass mirrors were intermittently down during testing; builds of uncached roads can fail with 502 — existing retry toast covers it, succeeded when mirrors recovered.

## Iteration 20 (Jun 2026 — COMPOSER TOOLKIT, v1.20.0, self-tested: PDF pixel render + UI automation)
- New block kind "shape": line/arrow (length w, rot 0/90/180/270, color, stroke_w pt) and circle/rect (w, h, color, stroke_w, fill bool). Insert row in composer (insert-line/arrow/circle/rect-btn). SVG preview in SheetEditor; matplotlib render in book_render (annotate -|> arrows, Ellipse/Rectangle patches, aspect-corrected rotation & circles).
- Bullet lists: `bullets` flag on text blocks; List-icon toggle (bullets-toggle) in composer; "• " line prefixes in preview + PDF.
- Selection toolbar for shapes: color picker (shape-color-input), thickness slider (shape-stroke-slider), H slider + Fill toggle (circle/rect), Rotate 90° (line/arrow). Duplicate: right-click ANY block (onContextMenu) or toolbar button (block-duplicate-btn); offsets +0.04.
- Verified: PDF cover with all 7 element types rendered exactly; UI insert/select/duplicate/delete flows pass; demo book cover restored after tests.

## Iteration 21 (Jun 2026 — QR COLORS + INVOICE SHEETS + CREATOR ACCOUNTS/PUBLISH, v1.21.0, testing agent iteration_13: 17/17 pass)
- QR brand colors: qr_stamp._safe_fill (proportional darkening preserves hue, luminance ≤0.45 guard); color param on /api/qr.png; qr_color on QR blocks (picker in Add QR dialog); colored in preview, PDF, sponsor index.
- Sponsor invoice sheet: /api/s/{tid} now logs timestamps (log[], cap 2000); GET /api/track-links/{tid}/report?scan_url= → 1-page PDF (sponsor_report.py: totals, 30/7-day windows, first/last scan, QR, notes lines); FileDown button per row in TrackStats.
- Creator accounts (DUAL AUTH per playbooks): /app/backend/auth.py — email/password (bcrypt + JWT access 60min/refresh 7d httpOnly cookies, brute force 5/15min, seeded creator@guidemapcreator.com/creator123) AND Emergent Google (/api/auth/session exchange → user_sessions session_token cookie). get_current_user accepts cookies or Bearer (JWT or session token). JWT_SECRET in backend/.env.
- Publish online: POST/GET-status/DELETE /api/books/{bid}/publish (auth), public GET /api/guides/{token} (+views) and /pdf (+downloads), cover thumb via book_render.render_cover_png. Frontend: AuthContext/AuthDialog/AuthCallback (useLocation hash session_id routing), AccountMenu (My published guides dialog), PublishDialog (PublishButton in BookPanel), /guide/:token GuidePage. Demo publish token f1bac96c60.
- Docs: /app/auth_testing.md, /app/memory/test_credentials.md updated.

## Iteration 22 (Jun 2026 — HELP TAB + AUTO QR WIRE-UP, v1.22.0, self-tested via UI automation)
- "Use my published guide link" button (use-published-link-btn) in BookPanel QR stamp section: fetches publish-status, sets qr.url to {origin}/guide/{token}; toasts guide sign-in/publish-first paths.
- Help tab (tab-help, lifebuoy icon in sidebar tab row): HelpPanel.jsx in main area — accordion guide covering quick start, strip pins, composer, QR/sponsor sales, scan tracking/reports, publishing, offline/thumb-drive, troubleshooting.
- PENDING: production deploy awaiting user's "confirm deploy" (50 ECU first-deploy charge).

## Iteration 23 (Jun 2026 — PRODUCTION BUG FIXES, v1.23.0, testing agent iteration_14 + mocked 429 unit test)
- BUG 1 (prod-only 500 on preload): RCA via deployer debug — Nominatim rate-limits (429) the shared production egress IP; geopy GeocoderRateLimited was unhandled. Fix: overpass_client._nominatim_call retries (0/2/5s backoff) on RateLimited/Unavailable/TimedOut/ServiceError then raises clean RuntimeError; descriptive UA; applied to geocode/revgeocode/revgeocode_road; endpoints return 502/503 friendly messages. RCA doc: /app/deployer-agent-docs/RCA_3b003a74-*.MD. DURABLE option (future): keyed geocoder (LocationIQ/Mapbox) if 429s persist in prod.
- BUG 2 (120s edge proxy killed map builds in prod): background jobs + polling — POST /api/routes/build/start & /api/areas/build/start → {job_id}; GET /api/jobs/{id} → running|done|error (in-memory _jobs dict, 300 cap, lock). api.js buildRoute/buildArea poll every 2.5s, raise axios-shaped errors so existing toasts work. Old sync endpoints kept.
- Redeploy dispatched with both fixes (job 03c5eb31). In-memory jobs: fine single-pod; note for HA future.

## Backlog / Future (P1/P2)
### Approved next-session queue (Jun 2026 — see TOMORROW.md for full specs/decisions)
- P0: Guide Book composer element toolkit — bullets, arrows, lines (widths), shapes (circle/square, sized+colored), drag to place, right-click duplicate, click-select to edit/delete (user request)
- P0: Strip Map pin hand-off rework — pins visible on strip, start/end pins clip the range, auto-build when pins sent, Clear button to reset strip form (user request)
- P0: Custom QR colors (brand colors + scannability guard)
- P0: Sponsor invoice sheet (per-sponsor one-page PDF report; needs scan timestamp logging)
- P0: .gmcguide export/import bundles
- P0: Creator accounts (BOTH JWT email+password AND Emergent Google sign-in — integration_expert required) + publish-online hosted guide pages (re-confirm scope with user first)
- ✅ DONE (Jun 2026): True Road Shape view mode (schematic ↔ real curves, SVG + PDF) with smoothing slider
- ✅ DONE (Jun 2026): Places Along Route — OSM POI discovery (essentials auto + attractions/services/shopping chips), corridor slider, checkbox → auto-placed marker (mile/side/icon/name)
- ✅ DONE (Jun 2026): Grade Threshold (configurable steep %, input under Elevation toggle); Project Duplicate (clone button per project row); Places "Check all / Uncheck all" batch buttons; Place Notes Import (OSM opening hours + phone → marker footnote)
- P1 (queued, user approved): Grade Threshold setting (configurable steep %); Project Duplicate (clone saved project)
- ✅ DONE (Jun 2026): Compass Toggle (north arrow on/off per map); Mile Label Density (Auto / 1 / 2 / 5 mi tick spacing)
- ✅ DONE (Jun 2026): AREA MAPS — 2D top-down vector detail maps (new engine): Downtown/streets mode (center + radius slider/presets, all streets w/ names) and Park/trails mode (park name → trails, facilities: restrooms/parking/picnic/viewpoints). Full marker support (click/drag/address, icons, notes → NOTES box). Standalone area projects + attachable to strip-map PDFs + batch book + share links. Files: backend/area_builder.py, area_render.py; frontend AreaPanel/AreaCanvas/AreaMarkerEditor, tabs in App.js.
- ✅ DONE (Jun 2026): Quick add-ons — Area Inset Callout (strip pages show "See area map: X" square at the right mile for attached areas), Building Footprints (downtown toggle, graceful warning if OSM busy), Area Places Finder (POI chips + checkboxes on area maps → markers with notes), Custom Area Title/Subtitle (settings.area_title/area_subtitle, SVG+PDF). Portable desktop mode: packaged .exe now stores its SQLite DB next to the executable (thumb-drive friendly), falls back to home folder if read-only.
- ✅ DONE (Jun 2026): OFFLINE DATA system — third tab with region pre-loader (place + radius 1/5/10/custom mi), background download of roads/places/buildings/elevation into local DB with live progress, region manager (size/counts/delete/retry). Smart serving: route builds, area maps, places, features and elevation inside a ready region are served locally with zero internet (backend/region_cache.py; integrated into route_builder, area_builder, places). Overpass fallback when no region covers a request. App retitled "Guide Map Creator".
- ⚠️ PARTIAL VERIFICATION: preload pipeline verified through Roads→Places→Buildings phases live; a full end-to-end ready-region serve test was blocked by public Overpass throttling during the session. All serving paths fall back to the old Overpass behavior when cache is empty, so nothing regresses.
- P1: ambiguous road candidate picker UI; speed-limit demo coverage (demo road lacks OSM maxspeed)
- P2 (user idea, needs scoping): Area Detail Inset — 2D top-down inset pages: downtown all-streets blowup with selectable radius, and park mode (trails + facilities from OSM). New page type, medium-large.
- P2: accounts + libraries, payments, multi-road routing, custom icon uploads, theming, object storage for PDFs, self-hosted Overpass
- GitHub push to PirateAK/Guide-Map-Creator (user-initiated via platform)
