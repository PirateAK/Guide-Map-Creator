import React, { useEffect, useRef, useState } from "react";
import { Checkbox } from "./ui/checkbox";
import { Slider } from "./ui/slider";
import { Label } from "./ui/label";
import { Loader2, Clock } from "lucide-react";
import { toast } from "sonner";
import { fetchPlaces } from "../lib/api";
import { ICON_GLYPH } from "../lib/mapTheme";

const OPTIONAL_GROUPS = [
  ["attractions", "Attractions"],
  ["services", "Services"],
  ["shopping", "Shopping"],
];

const fmtDist = (ft) => (ft >= 1320 ? `${(ft / 5280).toFixed(2)} mi` : `${ft} ft`);

export const PlacesPanel = ({ route, markers, onTogglePlace, onTogglePlaces }) => {
  const [radius, setRadius] = useState(500);
  const [groups, setGroups] = useState({});
  const [loading, setLoading] = useState(null);
  const routeRef = useRef(null);

  const load = async (group, rad) => {
    setLoading(group);
    try {
      const data = await fetchPlaces(route.route_id, group, rad);
      setGroups((g) => ({ ...g, [group]: data.places }));
    } catch (e) {
      toast.error("Place search failed", { description: e.response?.data?.detail || e.message, duration: 7000 });
    } finally {
      setLoading(null);
    }
  };

  useEffect(() => {
    if (route?.route_id && route.route_id !== routeRef.current) {
      routeRef.current = route.route_id;
      setGroups({});
      load("essentials", radius);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [route?.route_id]);

  const toggleGroup = (g) => {
    if (groups[g]) {
      setGroups((prev) => {
        const next = { ...prev };
        delete next[g];
        return next;
      });
    } else {
      load(g, radius);
    }
  };

  const onRadiusCommit = ([v]) => {
    Object.keys(groups).forEach((g) => load(g, v));
  };

  const markerIds = new Set(markers.map((m) => m.id));
  const all = Object.values(groups).flat().sort((a, b) => a.mile - b.mile);

  return (
    <div className="space-y-3" data-testid="places-panel">
      <div className="space-y-1.5">
        <div className="flex items-center justify-between">
          <Label>Search corridor</Label>
          <span className="text-xs text-slate-500" data-testid="places-radius-label">{fmtDist(radius)} from road</span>
        </div>
        <Slider
          data-testid="places-radius-slider"
          value={[radius]}
          min={250}
          max={2640}
          step={50}
          onValueChange={([v]) => setRadius(v)}
          onValueCommit={onRadiusCommit}
        />
      </div>
      <div className="flex flex-wrap gap-1.5">
        <span className="rounded-full bg-slate-900 text-white px-3 py-1 text-xs flex items-center gap-1.5" data-testid="places-chip-essentials">
          Essentials{groups.essentials ? ` (${groups.essentials.length})` : ""}
          {loading === "essentials" && <Loader2 size={11} className="animate-spin" />}
        </span>
        {OPTIONAL_GROUPS.map(([key, label]) => (
          <button
            key={key}
            type="button"
            data-testid={`places-chip-${key}`}
            disabled={loading !== null}
            onClick={() => toggleGroup(key)}
            className={`rounded-full px-3 py-1 text-xs border flex items-center gap-1.5 transition-colors ${
              groups[key] ? "bg-blue-600 text-white border-blue-600" : "border-slate-300 text-slate-600 hover:border-slate-400"
            }`}
          >
            {label}{groups[key] ? ` (${groups[key].length})` : " +"}
            {loading === key && <Loader2 size={11} className="animate-spin" />}
          </button>
        ))}
      </div>
      {loading && all.length === 0 && (
        <p className="text-xs text-slate-500 flex items-center gap-1.5" data-testid="places-loading">
          <Loader2 size={12} className="animate-spin" /> Searching OpenStreetMap along the route…
        </p>
      )}
      {!loading && all.length === 0 && groups.essentials && (
        <p className="text-xs text-slate-500" data-testid="places-empty">No places found in this corridor — try widening the slider.</p>
      )}
      {all.length > 0 && (
        <div className="flex items-center gap-2">
          <button
            type="button"
            data-testid="places-check-all-btn"
            onClick={() => onTogglePlaces(all.filter((p) => !markerIds.has(`poi-${p.id}`)), true)}
            className="rounded-md border border-slate-300 px-2.5 py-1 text-xs text-slate-700 hover:border-blue-400 hover:text-blue-700 transition-colors"
          >
            Check all ({all.length})
          </button>
          {all.some((p) => markerIds.has(`poi-${p.id}`)) && (
            <button
              type="button"
              data-testid="places-uncheck-all-btn"
              onClick={() => onTogglePlaces(all.filter((p) => markerIds.has(`poi-${p.id}`)), false)}
              className="rounded-md border border-slate-300 px-2.5 py-1 text-xs text-slate-500 hover:border-red-300 hover:text-red-600 transition-colors"
            >
              Uncheck all
            </button>
          )}
        </div>
      )}
      {all.length > 0 && (
        <div className="max-h-72 overflow-y-auto space-y-1 pr-1" data-testid="places-list">
          {all.map((p) => {
            const checked = markerIds.has(`poi-${p.id}`);
            return (
              <label
                key={p.id}
                data-testid={`place-row-${p.id}`}
                title={p.note || undefined}
                className={`flex items-center gap-2 rounded-md border px-2 py-1.5 text-sm cursor-pointer transition-colors ${
                  checked ? "border-amber-300 bg-amber-50" : "border-slate-200 hover:border-slate-300"
                }`}
              >
                <Checkbox
                  data-testid={`place-check-${p.id}`}
                  checked={checked}
                  onCheckedChange={(v) => onTogglePlace(p, Boolean(v))}
                />
                <span className="h-4.5 w-4.5 min-h-[18px] min-w-[18px] rounded-full bg-slate-700 text-white text-[9px] font-bold flex items-center justify-center">
                  {ICON_GLYPH[p.icon] || "★"}
                </span>
                <span className="flex-1 truncate text-slate-800">{p.name}</span>
                {p.note && <Clock size={11} className="shrink-0 text-slate-400" data-testid={`place-note-icon-${p.id}`} />}
                <span className="text-[11px] text-slate-500 whitespace-nowrap">
                  mi {Math.abs(p.mile).toFixed(1)}{p.mile < 0 ? " ←" : ""}
                </span>
              </label>
            );
          })}
        </div>
      )}
      <p className="text-[11px] text-slate-400">Check a place to drop it on the map — hours & phone from OSM become a printed footnote (clock icon = info available).</p>
    </div>
  );
};
