import React, { useState } from "react";
import { Input } from "./ui/input";
import { Label } from "./ui/label";
import { Button } from "./ui/button";
import { Slider } from "./ui/slider";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "./ui/select";
import { Separator } from "./ui/separator";
import { Loader2, Search, MapPin, Trash2, Save } from "lucide-react";
import { ICON_LABELS } from "../lib/mapTheme";

const PRESETS = [
  ["2 blocks", 600],
  ["4 blocks", 1200],
  ["½ mile", 2640],
  ["1 mile", 5280],
];

export const AreaPanel = ({
  areaForm, setAreaForm, area, building, onBuild,
  markers, onEditMarker, onDeleteMarker, onAddByAddress,
  projectName, setProjectName, onSaveProject, savingProject,
}) => {
  const [address, setAddress] = useState("");
  const [addrBusy, setAddrBusy] = useState(false);
  const isPark = areaForm.mode === "park";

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
        <Button className="w-full bg-blue-600 hover:bg-blue-700 text-white" data-testid="area-build-btn"
          disabled={building || !areaForm.region || !areaForm.query} onClick={onBuild}>
          {building ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Search className="mr-2 h-4 w-4" />}
          {building ? "Building… (can take a minute)" : "Build Area Map"}
        </Button>
      </div>

      {area && (
        <>
          <Separator />
          <div className="space-y-3">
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
    </div>
  );
};
