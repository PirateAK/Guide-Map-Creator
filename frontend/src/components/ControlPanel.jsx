import React, { useState } from "react";
import { Input } from "./ui/input";
import { Label } from "./ui/label";
import { Button } from "./ui/button";
import { Switch } from "./ui/switch";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "./ui/select";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "./ui/accordion";
import { Separator } from "./ui/separator";
import { Checkbox } from "./ui/checkbox";
import { Slider } from "./ui/slider";
import { Loader2, MapPin, Search, Milestone, Trash2, FolderOpen, Save, BookOpen, Link2, Link2Off, Upload, Download, CopyPlus, Sparkles, ZoomIn, Plus, MapPinned, Eraser } from "lucide-react";
import { ICON_LABELS, THEME_COLOR_KEYS, COLORS } from "../lib/mapTheme";
import { geocodePlace } from "../lib/api";
import { toast } from "sonner";
import { MapPickerDialog } from "./MapPickerDialog";
import { PlacesPanel } from "./PlacesPanel";

const TOGGLE_DEFS = [
  ["mile_markers", "Mile markers"],
  ["speed_limits", "Speed-limit changes"],
  ["intersections", "Intersections"],
  ["major_only", "Major roads only"],
  ["streams", "Stream / river crossings"],
  ["assets", "Airports, hospitals, parks"],
  ["elevation", "Elevation profile"],
  ["compass", "North arrow (compass)"],
];

const THEME_OPTIONS = [
  ["classic", "Classic"],
  ["high_contrast", "High contrast"],
  ["muted", "Muted"],
  ["custom", "Custom colors"],
];

const FONT_OPTIONS = [
  ["sans", "Clean sans-serif"],
  ["serif", "Book serif"],
  ["mono", "Typewriter"],
];

export const ControlPanel = ({
  form, setForm, settings, setSettings, route, building,
  onBuild, onLoadDemo, onAddByAddress, onAddByMile,
  markers, onEditMarker, onDeleteMarker,
  projects, onSaveProject, onLoadProject, onDeleteProject, savingProject,
  onBatchExport, batchExporting, onShareProject, onExportProjects, onImportProjects, onRevokeShare,
  onTogglePlace, onTogglePlaces, onDuplicateProject, onLoadDemoPack, onClearStrip,
}) => {
  const [address, setAddress] = useState("");
  const [mileVal, setMileVal] = useState("");
  const [mileDir, setMileDir] = useState("pos");
  const [projectName, setProjectName] = useState("");
  const [addrBusy, setAddrBusy] = useState(false);
  const [selected, setSelected] = useState([]);
  const [bookTitle, setBookTitle] = useState("");
  const [zoomFrom, setZoomFrom] = useState("");
  const [zoomTo, setZoomTo] = useState("");
  const [zoomLabel, setZoomLabel] = useState("");
  const [zoomDir, setZoomDir] = useState("pos");
  const [seedingDemo, setSeedingDemo] = useState(false);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [pickerCenter, setPickerCenter] = useState(null);
  const [pickerBusy, setPickerBusy] = useState(false);

  const openPicker = async () => {
    setPickerBusy(true);
    try {
      const g = await geocodePlace(form.region, "USA");
      setPickerCenter({ lat: g.lat, lon: g.lon });
    } catch {
      setPickerCenter(null);
      toast.warning("Couldn't zoom to that region", { description: "Showing the whole US — scroll/zoom to your area, or check the region spelling." });
    } finally {
      setPickerBusy(false);
    }
    setPickerOpen(true);
  };

  const hasNeg = route && route.min_mile < -0.1;
  const zoomBoxes = settings.zoom_boxes || [];

  const addZoomBox = () => {
    const sgnZ = hasNeg && zoomDir === "neg" ? -1 : 1;
    const a = parseFloat(zoomFrom) * sgnZ;
    const b = parseFloat(zoomTo) * sgnZ;
    if (isNaN(a) || isNaN(b) || Math.abs(b - a) < 0.05) return;
    const zb = { id: Math.random().toString(36).slice(2, 8), start_mile: a, end_mile: b, label: zoomLabel.trim() };
    setSettings({ ...settings, zoom_boxes: [...zoomBoxes, zb] });
    setZoomFrom(""); setZoomTo(""); setZoomLabel("");
  };

  return (
    <div className="flex h-full flex-col overflow-y-auto bg-white" data-testid="control-panel">
      <div className="p-5 space-y-4">
        <div>
          <h2 className="font-heading text-lg font-bold text-slate-900">Route</h2>
          <p className="text-xs text-slate-500">Single US road, mile zero at your start landmark.</p>
        </div>
        <div className="space-y-3">
          <div className="space-y-1.5">
            <Label htmlFor="region">Region (city, state)</Label>
            <Input id="region" data-testid="region-input" placeholder="Ketchikan, Alaska" value={form.region} onChange={(e) => setForm({ ...form, region: e.target.value })} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="road">Road name</Label>
            <Input id="road" data-testid="road-name-input" placeholder="Tongass Highway" value={form.road_name} onChange={(e) => setForm({ ...form, road_name: e.target.value })} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1.5">
              <Label htmlFor="start">Start landmark (mile 0)</Label>
              <Input id="start" data-testid="start-landmark-input" placeholder="Ketchikan Creek" value={form.start_landmark} onChange={(e) => setForm({ ...form, start_landmark: e.target.value })} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="end">End landmark (optional)</Label>
              <Input id="end" data-testid="end-landmark-input" placeholder="Leave blank = full road" value={form.end_landmark} onChange={(e) => setForm({ ...form, end_landmark: e.target.value })} />
            </div>
          </div>
          {form.start_point || form.end_point ? (
            <div className="flex items-center justify-between rounded-md border border-emerald-200 bg-emerald-50 px-2.5 py-1.5" data-testid="pins-set-badge">
              <span className="text-xs text-emerald-700 font-medium">
                <MapPinned size={12} className="inline mr-1" />
                {form.start_point && form.end_point ? "Start & End pins set" : form.start_point ? "Start pin set" : "End pin set"} — landmark names above are optional labels
              </span>
              <div className="flex gap-2 shrink-0">
                <button type="button" className="text-xs text-emerald-700 underline" data-testid="edit-pins-btn" onClick={openPicker}>edit</button>
                <button type="button" className="text-xs text-slate-500 underline" data-testid="clear-pins-btn"
                  onClick={() => setForm({ ...form, start_point: null, end_point: null })}>clear</button>
              </div>
            </div>
          ) : (
            <Button variant="outline" size="sm" className="w-full text-xs" data-testid="pick-on-map-btn"
              disabled={!form.region || pickerBusy} onClick={openPicker}>
              {pickerBusy ? <Loader2 size={13} className="mr-1 animate-spin" /> : <MapPinned size={13} className="mr-1" />}
              Don't know the landmarks? Drop pins on a map
            </Button>
          )}
          <div className="flex gap-2">
            <Button className="flex-1 bg-blue-600 hover:bg-blue-700 text-white" data-testid="build-route-btn" disabled={building || !form.region || !form.road_name} onClick={onBuild}>
              {building ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Search className="mr-2 h-4 w-4" />}
              {building ? "Building…" : "Build Map"}
            </Button>
            <Button variant="outline" data-testid="load-demo-btn" onClick={onLoadDemo} disabled={building}>
              Demo: AK-7
            </Button>
            <Button variant="outline" size="icon" title="Clear everything — start a new strip" data-testid="clear-strip-btn"
              onClick={onClearStrip} disabled={building}>
              <Eraser className="h-4 w-4 text-slate-500" />
            </Button>
          </div>
        </div>

        <Separator />

        <Accordion type="multiple" defaultValue={["output", "layers"]} className="w-full">
          <AccordionItem value="output">
            <AccordionTrigger className="text-sm font-semibold text-slate-800">Document & Output</AccordionTrigger>
            <AccordionContent className="space-y-3 pt-1">
              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1.5">
                  <Label>Orientation</Label>
                  <Select value={settings.orientation} onValueChange={(v) => setSettings({ ...settings, orientation: v })}>
                    <SelectTrigger data-testid="orientation-select"><SelectValue /></SelectTrigger>
                    <SelectContent className="bg-white">
                      <SelectItem value="landscape">Landscape</SelectItem>
                      <SelectItem value="portrait">Portrait</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-1.5">
                  <Label>Page size</Label>
                  <Select value={settings.page_size} onValueChange={(v) => setSettings({ ...settings, page_size: v })}>
                    <SelectTrigger data-testid="page-size-select"><SelectValue /></SelectTrigger>
                    <SelectContent className="bg-white">
                      <SelectItem value="letter">Letter 8.5 × 11</SelectItem>
                      <SelectItem value="book">Guide book 6 × 9</SelectItem>
                      <SelectItem value="tabloid">Tabloid 11 × 17</SelectItem>
                      <SelectItem value="archd">Poster 24 × 36</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="maxpages">Max page count</Label>
                <Input id="maxpages" data-testid="max-pages-input" type="number" min="1" max="12" value={settings.max_pages}
                  onChange={(e) => setSettings({ ...settings, max_pages: Math.max(1, Math.min(12, parseInt(e.target.value) || 2)) })} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="legendnote">Legend note / credit line</Label>
                <Input
                  id="legendnote"
                  data-testid="legend-note-input"
                  placeholder="e.g. © 2026 Jane's Alaska Guides"
                  maxLength={90}
                  value={settings.legend_note || ""}
                  onChange={(e) => setSettings({ ...settings, legend_note: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <Label>Color theme</Label>
                <Select value={settings.theme || "classic"} onValueChange={(v) => setSettings({ ...settings, theme: v })}>
                  <SelectTrigger data-testid="theme-select"><SelectValue /></SelectTrigger>
                  <SelectContent className="bg-white">
                    {THEME_OPTIONS.map(([val, label]) => (
                      <SelectItem key={val} value={val}>{label}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              {settings.theme === "custom" && (
                <div className="grid grid-cols-2 gap-x-3 gap-y-1.5 rounded-md border border-dashed border-slate-300 p-2.5" data-testid="custom-theme-editor">
                  {THEME_COLOR_KEYS.map(([key, label]) => (
                    <label key={key} className="flex items-center justify-between gap-2 text-xs text-slate-600">
                      {label}
                      <input
                        type="color"
                        data-testid={`theme-color-${key}`}
                        className="h-6 w-9 cursor-pointer rounded border border-slate-200 bg-white p-0.5"
                        value={(settings.custom_theme || {})[key] || COLORS[key]}
                        onChange={(e) => setSettings({ ...settings, custom_theme: { ...(settings.custom_theme || {}), [key]: e.target.value } })}
                      />
                    </label>
                  ))}
                </div>
              )}
              <div className="space-y-1.5">
                <Label>Map font</Label>
                <Select value={settings.font || "sans"} onValueChange={(v) => setSettings({ ...settings, font: v })}>
                  <SelectTrigger data-testid="font-select"><SelectValue /></SelectTrigger>
                  <SelectContent className="bg-white">
                    {FONT_OPTIONS.map(([val, label]) => (
                      <SelectItem key={val} value={val}>{label}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-1.5">
                <Label>Line style</Label>
                <Select value={settings.view_mode || "schematic"} onValueChange={(v) => setSettings({ ...settings, view_mode: v })}>
                  <SelectTrigger data-testid="view-mode-select"><SelectValue /></SelectTrigger>
                  <SelectContent className="bg-white">
                    <SelectItem value="schematic">Schematic (straight line)</SelectItem>
                    <SelectItem value="true">True road shape</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              {settings.view_mode === "true" && (
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between">
                    <Label>Shape smoothing</Label>
                    <span className="text-xs text-slate-500">{settings.smoothing ?? 40}</span>
                  </div>
                  <Slider
                    data-testid="smoothing-slider"
                    value={[settings.smoothing ?? 40]}
                    min={0} max={100} step={5}
                    onValueChange={([v]) => setSettings({ ...settings, smoothing: v })}
                  />
                  <p className="text-[11px] text-slate-400">0 = raw GPS trace · 100 = gentle curves</p>
                </div>
              )}
              <div className="flex items-center justify-between">
                <span className="text-sm text-slate-700">PDF cover page</span>
                <Switch
                  data-testid="toggle-include-cover"
                  checked={settings.include_cover}
                  onCheckedChange={(v) => setSettings({ ...settings, include_cover: v })}
                />
              </div>
              {route && projects.some((p) => p.type === "area") && (
                <div className="space-y-1.5 rounded-md border border-dashed border-slate-300 p-2.5">
                  <Label className="text-xs font-semibold text-slate-600">Attach area maps to this PDF</Label>
                  {projects.filter((p) => p.type === "area").map((p) => (
                    <label key={p.id} className="flex items-center gap-2 text-sm text-slate-700">
                      <Checkbox
                        data-testid={`attach-area-${p.id}`}
                        checked={(settings.attached_area_ids || []).includes(p.area_id)}
                        onCheckedChange={(v) => {
                          const cur = settings.attached_area_ids || [];
                          setSettings({
                            ...settings,
                            attached_area_ids: v ? [...cur, p.area_id] : cur.filter((x) => x !== p.area_id),
                          });
                        }}
                      />
                      {p.name}
                    </label>
                  ))}
                </div>
              )}
            </AccordionContent>
          </AccordionItem>

          <AccordionItem value="layers">
            <AccordionTrigger className="text-sm font-semibold text-slate-800">Feature Layers</AccordionTrigger>
            <AccordionContent className="space-y-2.5 pt-1">
              {TOGGLE_DEFS.map(([key, label]) => (
                <React.Fragment key={key}>
                  <div className={`flex items-center justify-between ${key === "major_only" ? "pl-4" : ""}`}>
                    <span className="text-sm text-slate-700">{label}</span>
                    <Switch
                      data-testid={`toggle-${key}`}
                      checked={settings.toggles[key]}
                      disabled={key === "major_only" && !settings.toggles.intersections}
                      onCheckedChange={(v) => setSettings({ ...settings, toggles: { ...settings.toggles, [key]: v } })}
                    />
                  </div>
                  {key === "mile_markers" && settings.toggles.mile_markers && (
                    <div className="flex items-center justify-between pl-4">
                      <span className="text-sm text-slate-700">Mile tick spacing</span>
                      <Select value={settings.mile_step || "auto"} onValueChange={(v) => setSettings({ ...settings, mile_step: v })}>
                        <SelectTrigger className="h-8 w-32" data-testid="mile-step-select"><SelectValue /></SelectTrigger>
                        <SelectContent className="bg-white">
                          <SelectItem value="auto">Auto</SelectItem>
                          <SelectItem value="1">Every 1 mi</SelectItem>
                          <SelectItem value="2">Every 2 mi</SelectItem>
                          <SelectItem value="5">Every 5 mi</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                  )}
                </React.Fragment>
              ))}
              {settings.toggles.elevation && (
                <div className="flex items-center justify-between pl-4">
                  <span className="text-sm text-slate-700">Steep grade ≥ (%)</span>
                  <Input
                    data-testid="grade-threshold-input"
                    type="number"
                    className="h-8 w-20 text-right"
                    min="1" max="20" step="0.5"
                    value={settings.grade_threshold ?? 5}
                    onChange={(e) => setSettings({ ...settings, grade_threshold: Math.max(1, Math.min(20, parseFloat(e.target.value) || 5)) })}
                  />
                </div>
              )}
            </AccordionContent>
          </AccordionItem>

          <AccordionItem value="zoom">
            <AccordionTrigger className="text-sm font-semibold text-slate-800">
              Inset Zoom Boxes {zoomBoxes.length > 0 && <span className="ml-1 rounded-full bg-slate-200 px-2 text-xs text-slate-700">{zoomBoxes.length}</span>}
            </AccordionTrigger>
            <AccordionContent className="space-y-3 pt-1">
              {!route ? (
                <p className="text-xs text-slate-500">Build a route first — then magnify a busy stretch as a detail box on its page.</p>
              ) : (
                <>
                  <p className="text-xs text-slate-500 flex items-center gap-1"><ZoomIn size={12} /> A magnified detail strip appears on the page covering those miles (max 2 boxes per page).</p>
                  <div className="grid grid-cols-2 gap-2">
                    <div className="space-y-1">
                      <Label className="text-xs">From mile</Label>
                      <Input data-testid="zoom-from-input" type="number" step="0.1" min="0" placeholder="0.5" value={zoomFrom} onChange={(e) => setZoomFrom(e.target.value)} />
                    </div>
                    <div className="space-y-1">
                      <Label className="text-xs">To mile</Label>
                      <Input data-testid="zoom-to-input" type="number" step="0.1" min="0" placeholder="1.5" value={zoomTo} onChange={(e) => setZoomTo(e.target.value)} />
                    </div>
                  </div>
                  {hasNeg && (
                    <Select value={zoomDir} onValueChange={setZoomDir}>
                      <SelectTrigger data-testid="zoom-dir-select"><SelectValue /></SelectTrigger>
                      <SelectContent className="bg-white">
                        <SelectItem value="pos">{route.pos_direction || "Forward"}</SelectItem>
                        <SelectItem value="neg">{route.neg_direction || "Back"}</SelectItem>
                      </SelectContent>
                    </Select>
                  )}
                  <div className="flex gap-2">
                    <Input data-testid="zoom-label-input" placeholder="Box title (optional)" maxLength={48} value={zoomLabel} onChange={(e) => setZoomLabel(e.target.value)} />
                    <Button variant="outline" size="icon" data-testid="zoom-add-btn" disabled={zoomFrom === "" || zoomTo === ""} onClick={addZoomBox}>
                      <Plus className="h-4 w-4" />
                    </Button>
                  </div>
                  {zoomBoxes.map((z) => (
                    <div key={z.id} className="flex items-center justify-between rounded-md border border-slate-200 px-2.5 py-1.5 text-sm" data-testid={`zoom-row-${z.id}`}>
                      <span className="text-slate-800">
                        <span className="font-medium">mi {Math.abs(z.start_mile).toFixed(1)} – {Math.abs(z.end_mile).toFixed(1)}</span>
                        {z.start_mile < 0 && <span className="ml-1 text-xs text-slate-500">({route?.neg_direction || "back"})</span>}
                        {z.label && <span className="ml-2 text-xs text-slate-500">{z.label}</span>}
                      </span>
                      <button className="text-slate-400 hover:text-red-600" data-testid={`zoom-delete-${z.id}`}
                        onClick={() => setSettings({ ...settings, zoom_boxes: zoomBoxes.filter((x) => x.id !== z.id) })}>
                        <Trash2 size={14} />
                      </button>
                    </div>
                  ))}
                </>
              )}
            </AccordionContent>
          </AccordionItem>

          <AccordionItem value="markers">
            <AccordionTrigger className="text-sm font-semibold text-slate-800">
              Custom Markers {markers.length > 0 && <span className="ml-1 rounded-full bg-amber-100 px-2 text-xs text-amber-700">{markers.length}</span>}
            </AccordionTrigger>
            <AccordionContent className="space-y-3 pt-1">
              {!route && <p className="text-xs text-slate-500">Build a route first, then click the route line in the preview — or add by address / mile below.</p>}
              {route && (
                <>
                  <p className="text-xs text-slate-500 flex items-center gap-1"><MapPin size={12} /> Tip: click anywhere on the route line in the preview.</p>
                  <div className="space-y-1.5">
                    <Label>By address / place name</Label>
                    <div className="flex gap-2">
                      <Input data-testid="marker-address-input" placeholder="e.g. Creek Street, Ketchikan" value={address} onChange={(e) => setAddress(e.target.value)} />
                      <Button variant="outline" size="icon" data-testid="marker-address-btn" disabled={!address || addrBusy}
                        onClick={async () => { setAddrBusy(true); await onAddByAddress(address); setAddrBusy(false); }}>
                        {addrBusy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
                      </Button>
                    </div>
                  </div>
                  <div className="space-y-1.5">
                    <Label>By mile value</Label>
                    <div className="flex gap-2">
                      <Input data-testid="marker-mile-value-input" type="number" step="0.1" min="0" placeholder="3.2" value={mileVal} onChange={(e) => setMileVal(e.target.value)} />
                      {hasNeg && (
                        <Select value={mileDir} onValueChange={setMileDir}>
                          <SelectTrigger className="w-40" data-testid="marker-mile-dir-select"><SelectValue /></SelectTrigger>
                          <SelectContent className="bg-white">
                            <SelectItem value="pos">{route.pos_direction || "Forward"}</SelectItem>
                            <SelectItem value="neg">{route.neg_direction || "Back"}</SelectItem>
                          </SelectContent>
                        </Select>
                      )}
                      <Button variant="outline" size="icon" data-testid="marker-mile-btn" disabled={mileVal === ""}
                        onClick={() => onAddByMile(parseFloat(mileVal) * (hasNeg && mileDir === "neg" ? -1 : 1))}>
                        <Milestone className="h-4 w-4" />
                      </Button>
                    </div>
                  </div>
                  {markers.length > 0 && (
                    <div className="space-y-1.5">
                      {[...markers].sort((a, b) => a.mile - b.mile).map((m) => (
                        <div key={m.id} className="flex items-center justify-between rounded-md border border-slate-200 px-2.5 py-1.5 text-sm" data-testid={`marker-row-${m.id}`}>
                          <button className="text-left flex-1 hover:text-blue-700 flex items-center gap-2" data-testid={`marker-edit-${m.id}`} onClick={() => onEditMarker(m.id)}>
                            <span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ backgroundColor: m.color || "#D97706" }} />
                            <span>
                              <span className="font-medium text-slate-800">{m.label || ICON_LABELS[m.icon]}</span>
                              <span className="ml-2 text-xs text-slate-500">mi {Math.abs(m.mile).toFixed(1)}{m.mile < 0 ? " (back)" : ""} · {m.mode === "offline" ? "off-line" : "on-line"}</span>
                            </span>
                          </button>
                          <button className="text-slate-400 hover:text-red-600" data-testid={`marker-delete-${m.id}`} onClick={() => onDeleteMarker(m.id)}>
                            <Trash2 size={14} />
                          </button>
                        </div>
                      ))}
                    </div>
                  )}
                </>
              )}
            </AccordionContent>
          </AccordionItem>

          <AccordionItem value="places">
            <AccordionTrigger className="text-sm font-semibold text-slate-800">Places Along Route</AccordionTrigger>
            <AccordionContent className="pt-1">
              {!route ? (
                <p className="text-xs text-slate-500">Build a route first — then I'll find gas, food, lodging and more along it.</p>
              ) : (
                <PlacesPanel route={route} markers={markers} onTogglePlace={onTogglePlace} onTogglePlaces={onTogglePlaces} />
              )}
            </AccordionContent>
          </AccordionItem>

          <AccordionItem value="projects">
            <AccordionTrigger className="text-sm font-semibold text-slate-800">Saved Projects</AccordionTrigger>
            <AccordionContent className="space-y-3 pt-1">
              {route && (
                <div className="flex gap-2">
                  <Input data-testid="project-name-input" placeholder="Project name" value={projectName} onChange={(e) => setProjectName(e.target.value)} />
                  <Button variant="outline" size="icon" data-testid="project-save-btn" disabled={!projectName || savingProject}
                    onClick={async () => { await onSaveProject(projectName); setProjectName(""); }}>
                    {savingProject ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
                  </Button>
                </div>
              )}
              {projects.length === 0 && <p className="text-xs text-slate-500">No saved projects yet.</p>}
              {onLoadDemoPack && (
                <Button variant="outline" size="sm" className="w-full text-xs border-amber-300 text-amber-700 hover:bg-amber-50"
                  data-testid="load-demo-pack-btn" disabled={seedingDemo}
                  onClick={async () => { setSeedingDemo(true); await onLoadDemoPack(); setSeedingDemo(false); }}>
                  {seedingDemo ? <Loader2 size={13} className="mr-1 animate-spin" /> : <Sparkles size={13} className="mr-1" />}
                  Load demo sample pack
                </Button>
              )}
              {projects.map((p) => (
                <div key={p.id} className="flex items-center justify-between rounded-md border border-slate-200 px-2.5 py-1.5 text-sm" data-testid={`project-row-${p.id}`}>
                  <Checkbox
                    data-testid={`project-select-${p.id}`}
                    className="mr-2"
                    checked={selected.includes(p.id)}
                    onCheckedChange={(v) => setSelected(v ? [...selected, p.id] : selected.filter((x) => x !== p.id))}
                  />
                  <button className="text-left flex-1 hover:text-blue-700 flex items-center gap-1.5" data-testid={`project-load-${p.id}`} onClick={() => onLoadProject(p)}>
                    <FolderOpen size={14} className="text-slate-400" />
                    <span className="font-medium text-slate-800">{p.name}</span>
                    {p.type === "area" && <span className="rounded-full bg-emerald-100 px-1.5 text-[10px] text-emerald-700">area</span>}
                    <span className="text-xs text-slate-500">{p.markers.length} markers</span>
                  </button>
                  <button className="text-slate-400 hover:text-blue-600 mr-1.5" title="Duplicate project" data-testid={`project-duplicate-${p.id}`} onClick={() => onDuplicateProject(p)}>
                    <CopyPlus size={14} />
                  </button>
                  <button className="text-slate-400 hover:text-blue-600 mr-1.5" title="Copy share link" data-testid={`project-share-${p.id}`} onClick={() => onShareProject(p)}>
                    <Link2 size={14} />
                  </button>
                  {p.shared && (
                    <button className="text-blue-500 hover:text-red-600 mr-1.5" title="Revoke share link" data-testid={`project-revoke-${p.id}`} onClick={() => onRevokeShare(p)}>
                      <Link2Off size={14} />
                    </button>
                  )}
                  <button className="text-slate-400 hover:text-red-600" data-testid={`project-delete-${p.id}`} onClick={() => onDeleteProject(p.id)}>
                    <Trash2 size={14} />
                  </button>
                </div>
              ))}
              <div className="flex gap-2">
                {projects.length > 0 && (
                  <Button variant="outline" size="sm" className="flex-1 text-xs" data-testid="export-projects-btn" onClick={onExportProjects}>
                    <Download size={13} className="mr-1" /> Backup all
                  </Button>
                )}
                <Button
                  variant="outline" size="sm" className="flex-1 text-xs" data-testid="import-projects-btn"
                  onClick={() => document.getElementById("import-projects-file").click()}
                >
                  <Upload size={13} className="mr-1" /> Restore from file
                </Button>
                <input
                  id="import-projects-file"
                  data-testid="import-projects-file"
                  type="file"
                  accept=".json,application/json"
                  className="hidden"
                  onChange={(e) => {
                    if (e.target.files?.[0]) onImportProjects(e.target.files[0]);
                    e.target.value = "";
                  }}
                />
              </div>
              {projects.length > 1 && (
                <div className="space-y-2 rounded-md border border-dashed border-slate-300 p-2.5">
                  <p className="text-xs font-semibold text-slate-600 flex items-center gap-1.5"><BookOpen size={13} /> Combined guide book</p>
                  <Input data-testid="book-title-input" placeholder="Book title (optional)" value={bookTitle} onChange={(e) => setBookTitle(e.target.value)} />
                  <Button
                    variant="outline"
                    className="w-full border-blue-300 text-blue-700 hover:bg-blue-50"
                    data-testid="batch-export-btn"
                    disabled={selected.length < 1 || batchExporting}
                    onClick={() => onBatchExport(selected, bookTitle || "Guide Book")}
                  >
                    {batchExporting ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <BookOpen className="mr-2 h-4 w-4" />}
                    Export {selected.length || ""} selected as book PDF
                  </Button>
                </div>
              )}
            </AccordionContent>
          </AccordionItem>
        </Accordion>
      </div>
      <MapPickerDialog
        open={pickerOpen}
        onClose={() => setPickerOpen(false)}
        title="Drop your Start & End pins"
        hint={`Scroll and zoom around ${form.region || "the region"}, then click the road to place pins. Mile 0 goes at the Start pin; leave End unset to map the whole road.`}
        center={pickerCenter}
        mode="startend"
        initial={{ start: form.start_point || undefined, end: form.end_point || undefined }}
        onSave={(pins) => setForm({ ...form, start_point: pins.start || null, end_point: pins.end || null })}
      />
    </div>
  );
};
