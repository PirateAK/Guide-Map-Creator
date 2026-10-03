import React, { useState } from "react";
import { Input } from "./ui/input";
import { Label } from "./ui/label";
import { Button } from "./ui/button";
import { Slider } from "./ui/slider";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "./ui/select";
import { Separator } from "./ui/separator";
import { Loader2, Search, MapPin, Trash2, Save, MapPinned } from "lucide-react";
import { toast } from "sonner";
import { Switch } from "./ui/switch";
import { Checkbox } from "./ui/checkbox";
import { areaPlaces, geocodePlace } from "../lib/api";
import { ICON_LABELS, ICON_GLYPH } from "../lib/mapTheme";
import { MapPickerDialog } from "./MapPickerDialog";

const PLACE_GROUPS = [
  ["essentials", "Essentials"],
  ["attractions", "Attractions"],
  ["services", "Services"],
  ["shopping", "Shopping"],
];

const PRESETS = [
  ["2 blocks", 600],
  ["4 blocks", 1200],
  ["½ mile", 2640],
  ["1 mile", 5280],
];

export const AreaPanel = ({
  areaForm, setAreaForm, area, building, onBuild,
  markers, onEditMarker, onDeleteMarker, onAddByAddress, onToggleAreaPlace,
  settings, setSettings,
  projectName, setProjectName, onSaveProject, savingProject,
}) => {
  const [address, setAddress] = useState("");
  const [addrBusy, setAddrBusy] = useState(false);
  const [placeGroups, setPlaceGroups] = useState({});
  const [placesLoading, setPlacesLoading] = useState(null);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [pickerCenter, setPickerCenter] = useState(null);
  const [pickerBusy, setPickerBusy] = useState(false);
  const isPark = areaForm.mode === "park";

  const openPicker = async () => {
    setPickerBusy(true);
    try {
      const g = await geocodePlace(areaForm.region, "USA");
      setPickerCenter({ lat: g.lat, lon: g.lon });
    } catch {
      setPickerCenter(null);
      toast.warning("Couldn't zoom to that region", { description: "Showing the whole US — scroll/zoom to your area, or check the region spelling." });
    } finally {
      setPickerBusy(false);
    }
    setPickerOpen(true);
  };

  const loadPlaces = async (group) => {
    if (placeGroups[group]) {
      setPlaceGroups((g) => { const n = { ...g }; delete n[group]; return n; });
      return;
    }
    setPlacesLoading(group);
    try {
      const data = await areaPlaces(area.area_id, group);
      setPlaceGroups((g) => ({ ...g, [group]: data.places }));
    } catch (e) {
      toast.error("Place search failed", { description: e.response?.data?.detail || e.message, duration: 7000 });
    } finally {
      setPlacesLoading(null);
    }
  };
  const allPlaces = Object.values(placeGroups).flat();
  const markerIds = new Set(markers.map((m) => m.id));

  return (
    <div className="flex h-full flex-col overflow-y-auto bg-white p-5 space-y-4" data-testid="area-panel">
      <div>
        <h2 className="font-heading text-lg font-bold text-slate-900">Area Map</h2>
        <p className="text-xs text-slate-500">Top-down detail map — downtown streets or park trails & facilities.</p>
      </div>
      <div className="space-y-3">
        <div className="space-y-1.5">
          <Label>Map type</Label>
          <Select value={areaForm.mode} onValueChange={(v) => setAreaForm({ ...areaForm, mode: v })}>
            <SelectTrigger data-testid="area-mode-select"><SelectValue /></SelectTrigger>
            <SelectContent className="bg-white">
              <SelectItem value="downtown">Downtown / streets detail</SelectItem>
              <SelectItem value="park">Park / trails & facilities</SelectItem>
            </SelectContent>
          </Select>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="area-region">Region (city, state)</Label>
          <Input id="area-region" data-testid="area-region-input" placeholder="Ketchikan, Alaska"
            value={areaForm.region} onChange={(e) => setAreaForm({ ...areaForm, region: e.target.value })} />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="area-query">{isPark ? "Park name" : "Center point (address / landmark)"}</Label>
          <Input id="area-query" data-testid="area-query-input"
            placeholder={isPark ? "e.g. City Park" : "e.g. Creek Street"}
            value={areaForm.query} onChange={(e) => setAreaForm({ ...areaForm, query: e.target.value })} />
        </div>
        {!isPark && (areaForm.center ? (
          <div className="flex items-center justify-between rounded-md border border-emerald-200 bg-emerald-50 px-2.5 py-1.5" data-testid="area-pin-badge">
            <span className="text-xs text-emerald-700 font-medium"><MapPinned size={12} className="inline mr-1" /> Center pin set — name above is just the map title</span>
            <div className="flex gap-2 shrink-0">
              <button type="button" className="text-xs text-emerald-700 underline" data-testid="area-edit-pin-btn" onClick={openPicker}>edit</button>
              <button type="button" className="text-xs text-slate-500 underline" data-testid="area-clear-pin-btn"
                onClick={() => setAreaForm({ ...areaForm, center: null })}>clear</button>
            </div>
          </div>
        ) : (
          <Button variant="outline" size="sm" className="w-full text-xs" data-testid="area-pick-on-map-btn"
            disabled={!areaForm.region || pickerBusy} onClick={openPicker}>
            {pickerBusy ? <Loader2 size={13} className="mr-1 animate-spin" /> : <MapPinned size={13} className="mr-1" />}
            Don't know the area? Drop a center pin on a map
          </Button>
        ))}
        {!isPark && (
          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <Label>Radius</Label>
              <span className="text-xs text-slate-500" data-testid="area-radius-label">
                {areaForm.radius_ft >= 2640 ? `${(areaForm.radius_ft / 5280).toFixed(2)} mi` : `${areaForm.radius_ft} ft`}
              </span>
            </div>
            <Slider data-testid="area-radius-slider" value={[areaForm.radius_ft]} min={300} max={5280} step={60}
              onValueChange={([v]) => setAreaForm({ ...areaForm, radius_ft: v })} />
            <div className="flex gap-1.5">
              {PRESETS.map(([label, ft]) => (
                <button key={ft} type="button" data-testid={`area-preset-${ft}`}
                  onClick={() => setAreaForm({ ...areaForm, radius_ft: ft })}
                  className={`rounded-full px-2.5 py-0.5 text-[11px] border transition-colors ${
                    areaForm.radius_ft === ft ? "bg-slate-900 text-white border-slate-900" : "border-slate-300 text-slate-600 hover:border-slate-400"
                  }`}>
                  {label}
                </button>
              ))}
            </div>
          </div>
        )}
        {!isPark && (
          <div className="flex items-center justify-between">
            <span className="text-sm text-slate-700">Building footprints</span>
            <Switch data-testid="area-buildings-toggle" checked={!!areaForm.include_buildings}
              onCheckedChange={(v) => setAreaForm({ ...areaForm, include_buildings: v })} />
          </div>
        )}
        <Button className="w-full bg-blue-600 hover:bg-blue-700 text-white" data-testid="area-build-btn"
          disabled={building || !areaForm.region || (!areaForm.query && !(areaForm.center && !isPark))} onClick={onBuild}>
          {building ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Search className="mr-2 h-4 w-4" />}
          {building ? "Building… (can take a minute)" : "Build Area Map"}
        </Button>
      </div>

      {area && (
        <>
          <Separator />
          <div className="space-y-3">
            <div className="space-y-1.5">
              <Label htmlFor="area-title-input">Map title (override)</Label>
              <Input id="area-title-input" data-testid="area-title-input" placeholder={area.title} maxLength={60}
                value={settings.area_title || ""} onChange={(e) => setSettings({ ...settings, area_title: e.target.value })} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="area-subtitle-input">Subtitle</Label>
              <Input id="area-subtitle-input" data-testid="area-subtitle-input" placeholder="e.g. Historic District Walking Map" maxLength={90}
                value={settings.area_subtitle || ""} onChange={(e) => setSettings({ ...settings, area_subtitle: e.target.value })} />
            </div>
            <div className="space-y-1.5">
              <Label>Find places in this area</Label>
              <div className="flex flex-wrap gap-1.5">
                {PLACE_GROUPS.map(([key, label]) => (
                  <button key={key} type="button" data-testid={`area-places-chip-${key}`} disabled={placesLoading !== null}
                    onClick={() => loadPlaces(key)}
                    className={`rounded-full px-3 py-1 text-xs border flex items-center gap-1.5 transition-colors ${
                      placeGroups[key] ? "bg-blue-600 text-white border-blue-600" : "border-slate-300 text-slate-600 hover:border-slate-400"
                    }`}>
                    {label}{placeGroups[key] ? ` (${placeGroups[key].length})` : " +"}
                    {placesLoading === key && <Loader2 size={11} className="animate-spin" />}
                  </button>
                ))}
              </div>
              {allPlaces.length > 0 && (
                <div className="max-h-56 overflow-y-auto space-y-1 pr-1" data-testid="area-places-list">
                  {allPlaces.map((p) => {
                    const checked = markerIds.has(`poi-${p.id}`);
                    return (
                      <label key={p.id} data-testid={`area-place-row-${p.id}`} title={p.note || undefined}
                        className={`flex items-center gap-2 rounded-md border px-2 py-1.5 text-sm cursor-pointer transition-colors ${
                          checked ? "border-amber-300 bg-amber-50" : "border-slate-200 hover:border-slate-300"
                        }`}>
                        <Checkbox data-testid={`area-place-check-${p.id}`} checked={checked}
                          onCheckedChange={(v) => onToggleAreaPlace(p, Boolean(v))} />
                        <span className="min-h-[18px] min-w-[18px] rounded-full bg-slate-700 text-white text-[9px] font-bold flex items-center justify-center">
                          {ICON_GLYPH[p.icon] || "★"}
                        </span>
                        <span className="flex-1 truncate text-slate-800">{p.name}</span>
                      </label>
                    );
                  })}
                </div>
              )}
            </div>
            <p className="text-xs text-slate-500 flex items-center gap-1"><MapPin size={12} /> Click anywhere on the map to place a marker.</p>
            <div className="space-y-1.5">
              <Label>Add marker by address / place</Label>
              <div className="flex gap-2">
                <Input data-testid="area-marker-address-input" placeholder="e.g. Totem Heritage Center"
                  value={address} onChange={(e) => setAddress(e.target.value)} />
                <Button variant="outline" size="icon" data-testid="area-marker-address-btn" disabled={!address || addrBusy}
                  onClick={async () => { setAddrBusy(true); await onAddByAddress(address); setAddrBusy(false); setAddress(""); }}>
                  {addrBusy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
                </Button>
              </div>
            </div>
            {markers.length > 0 && (
              <div className="space-y-1.5">
                {markers.map((m) => (
                  <div key={m.id} className="flex items-center justify-between rounded-md border border-slate-200 px-2.5 py-1.5 text-sm" data-testid={`area-marker-row-${m.id}`}>
                    <button className="text-left flex-1 hover:text-blue-700 flex items-center gap-2" data-testid={`area-marker-edit-${m.id}`} onClick={() => onEditMarker(m.id)}>
                      <span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ backgroundColor: m.color || "#D97706" }} />
                      <span className="font-medium text-slate-800">{m.label || ICON_LABELS[m.icon]}</span>
                    </button>
                    <button className="text-slate-400 hover:text-red-600" data-testid={`area-marker-delete-${m.id}`} onClick={() => onDeleteMarker(m.id)}>
                      <Trash2 size={14} />
                    </button>
                  </div>
                ))}
              </div>
            )}
            <div className="flex gap-2">
              <Input data-testid="area-project-name-input" placeholder="Save as project…" value={projectName}
                onChange={(e) => setProjectName(e.target.value)} />
              <Button variant="outline" size="icon" data-testid="area-project-save-btn" disabled={!projectName || savingProject}
                onClick={onSaveProject}>
                {savingProject ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
              </Button>
            </div>
            <p className="text-[11px] text-slate-400">Saved area maps appear in Saved Projects (Strip Map tab) and can be attached to a road map's PDF there.</p>
          </div>
        </>
      )}
      <MapPickerDialog
        open={pickerOpen}
        onClose={() => setPickerOpen(false)}
        title="Drop the map's center pin"
        hint={`Scroll and zoom around ${areaForm.region || "the region"}, then click to place the center of your area map. The radius slider sets how far it extends.`}
        center={pickerCenter}
        mode="single"
        initial={{ center: areaForm.center || undefined }}
        onSave={(pins) => setAreaForm({ ...areaForm, center: pins.center || null })}
      />
    </div>
  );
};
