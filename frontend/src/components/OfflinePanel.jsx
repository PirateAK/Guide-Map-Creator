import React, { useEffect, useRef, useState } from "react";
import { Input } from "./ui/input";
import { Label } from "./ui/label";
import { Button } from "./ui/button";
import { Progress } from "./ui/progress";
import { Loader2, DatabaseZap, Trash2, HardDriveDownload, CheckCircle2, TriangleAlert } from "lucide-react";
import { toast } from "sonner";
import { preloadRegion, listRegions, deleteRegion } from "../lib/api";

const PRESETS = [1, 5, 10];

export const OfflinePanel = () => {
  const [place, setPlace] = useState("");
  const [radius, setRadius] = useState(5);
  const [custom, setCustom] = useState("");
  const [regions, setRegions] = useState([]);
  const [starting, setStarting] = useState(false);
  const timerRef = useRef(null);

  const refresh = async () => {
    try {
      const list = await listRegions();
      setRegions(list);
      return list;
    } catch {
      return [];
    }
  };

  useEffect(() => {
    refresh();
    timerRef.current = setInterval(async () => {
      const list = await refresh();
      if (!list.some((r) => r.status === "loading")) clearInterval(timerRef.current);
    }, 3000);
    return () => clearInterval(timerRef.current);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const startPolling = () => {
    clearInterval(timerRef.current);
    timerRef.current = setInterval(async () => {
      const list = await refresh();
      const stillLoading = list.some((r) => r.status === "loading");
      if (!stillLoading) {
        clearInterval(timerRef.current);
        const latest = list[0];
        if (latest?.status === "ready") toast.success(`"${latest.name}" is ready for offline use`);
        if (latest?.status === "error") toast.error("Pre-load failed", { description: latest.error, duration: 9000 });
      }
    }, 3000);
  };

  const effRadius = custom ? parseFloat(custom) : radius;

  const onStart = async () => {
    setStarting(true);
    try {
      await preloadRegion(place.trim(), effRadius);
      toast.info("Pre-load started", { description: "Downloading roads, places, buildings and elevation in the background — keep working, this can take a few minutes." });
      setPlace("");
      await refresh();
      startPolling();
    } catch (e) {
      toast.error("Could not start pre-load", { description: e.response?.data?.detail || e.message });
    } finally {
      setStarting(false);
    }
  };

  const onDelete = async (r) => {
    try {
      await deleteRegion(r.id);
      toast.success(`Removed "${r.name}"`);
      refresh();
    } catch (e) {
      toast.error("Delete failed", { description: e.response?.data?.detail || e.message });
    }
  };

  const onRetry = async (r) => {
    try {
      await deleteRegion(r.id);
      await preloadRegion(r.place || r.name.replace(/\s*\(.*\)$/, ""), r.radius_miles);
      toast.info("Retrying pre-load", { description: "Map servers free up over time — fingers crossed." });
      await refresh();
      startPolling();
    } catch (e) {
      toast.error("Retry failed", { description: e.response?.data?.detail || e.message });
    }
  };

  return (
    <div className="flex h-full flex-col overflow-y-auto bg-white p-5 space-y-4" data-testid="offline-panel">
      <div>
        <h2 className="font-heading text-lg font-bold text-slate-900 flex items-center gap-2"><DatabaseZap size={18} className="text-blue-600" /> Offline Data</h2>
        <p className="text-xs text-slate-500">Pre-load a whole region once — then every map of that area builds instantly from your local database, even offline.</p>
      </div>
      <div className="space-y-3">
        <div className="space-y-1.5">
          <Label htmlFor="preload-place">Place (city, town, area)</Label>
          <Input id="preload-place" data-testid="preload-place-input" placeholder="Ketchikan, Alaska"
            value={place} onChange={(e) => setPlace(e.target.value)} />
        </div>
        <div className="space-y-1.5">
          <Label>Radius around it</Label>
          <div className="flex items-center gap-1.5">
            {PRESETS.map((mi) => (
              <button key={mi} type="button" data-testid={`preload-radius-${mi}`}
                onClick={() => { setRadius(mi); setCustom(""); }}
                className={`rounded-full px-3 py-1 text-xs border transition-colors ${
                  !custom && radius === mi ? "bg-slate-900 text-white border-slate-900" : "border-slate-300 text-slate-600 hover:border-slate-400"
                }`}>
                {mi} mi
              </button>
            ))}
            <Input data-testid="preload-radius-custom" type="number" min="0.5" max="50" step="0.5"
              placeholder="Custom" className="h-8 w-24 text-sm"
              value={custom} onChange={(e) => setCustom(e.target.value)} />
            <span className="text-xs text-slate-400">mi</span>
          </div>
          {effRadius > 15 && <p className="text-[11px] text-amber-600">Large radius — pre-load may take 10+ minutes and use more disk.</p>}
        </div>
        <Button className="w-full bg-blue-600 hover:bg-blue-700 text-white" data-testid="preload-start-btn"
          disabled={starting || !place.trim() || !effRadius || effRadius <= 0} onClick={onStart}>
          {starting ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <HardDriveDownload className="mr-2 h-4 w-4" />}
          Pre-load Region
        </Button>
      </div>

      <div className="space-y-2">
        <Label className="text-xs font-semibold text-slate-600">Stored regions ({regions.length})</Label>
        {regions.length === 0 && (
          <p className="text-xs text-slate-400" data-testid="regions-empty">Nothing stored yet. Pre-load the areas you map most.</p>
        )}
        {regions.map((r) => (
          <div key={r.id} className="rounded-md border border-slate-200 p-2.5 space-y-1.5" data-testid={`region-card-${r.id}`}>
            <div className="flex items-center justify-between gap-2">
              <span className="text-sm font-medium text-slate-800 truncate">{r.name}</span>
              <div className="flex items-center gap-2 shrink-0">
                {r.status === "ready" && <CheckCircle2 size={15} className="text-emerald-600" data-testid={`region-ready-${r.id}`} />}
                {r.status === "error" && <TriangleAlert size={15} className="text-red-500" />}
                {r.status === "loading" && <Loader2 size={14} className="animate-spin text-blue-600" />}
                <button className="text-slate-400 hover:text-red-600" data-testid={`region-delete-${r.id}`} onClick={() => onDelete(r)}>
                  <Trash2 size={14} />
                </button>
              </div>
            </div>
            {r.status === "loading" && (
              <div className="space-y-1">
                <Progress value={r.progress} className="h-1.5" />
                <p className="text-[11px] text-slate-500">{r.step}… {r.progress}%</p>
              </div>
            )}
            {r.status === "ready" && (
              <p className="text-[11px] text-slate-500">
                {r.size_mb} MB · {r.counts.roads || 0} roads · {r.counts.places || 0} places · {r.counts.buildings || 0} buildings · {r.counts.elevation_samples || 0} elev pts
              </p>
            )}
            {r.status === "error" && (
              <div className="flex items-center justify-between gap-2">
                <p className="text-[11px] text-red-600 flex-1">{r.error}</p>
                <button type="button" data-testid={`region-retry-${r.id}`} onClick={() => onRetry(r)}
                  className="rounded-md border border-slate-300 px-2 py-0.5 text-[11px] text-slate-700 hover:border-blue-400 hover:text-blue-700 shrink-0">
                  Retry
                </button>
              </div>
            )}
          </div>
        ))}
      </div>
      <p className="text-[11px] text-slate-400">
        Once a region shows ✓, strip maps, area maps, places and elevation inside it are served locally — no map servers needed. On the desktop .exe, stored regions live in the database next to the app, so they travel on a thumb drive.
      </p>
    </div>
  );
};
