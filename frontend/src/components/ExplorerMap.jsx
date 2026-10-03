import React, { useEffect, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { toast } from "sonner";
import { Button } from "./ui/button";
import { Camera, Eraser, Loader2, Route as RouteIcon, Map as MapIcon } from "lucide-react";
import { pinIcon, PIN_COLORS } from "./MapPickerDialog";
import * as api from "../lib/api";

const CHIPS = [["center", "Center pin"], ["start", "Start pin"], ["end", "End pin"]];
// survives tab switches (component unmount) for the session
const mem = { center: null, zoom: null, pins: {} };

export const ExplorerMap = ({ onUseArea, onSendToStrip }) => {
  const divRef = useRef(null);
  const mapRef = useRef(null);
  const markersRef = useRef({});
  const pinsRef = useRef({});
  const targetRef = useRef("center");
  const [target, setTarget] = useState("center");
  const [pins, setPins] = useState({});
  const [busy, setBusy] = useState(null);
  const [deco, setDeco] = useState(true);

  const setTargetBoth = (t) => { targetRef.current = t; setTarget(t); };

  const update = (key, pos) => {
    pinsRef.current = { ...pinsRef.current, [key]: pos };
    mem.pins = pinsRef.current;
    setPins(pinsRef.current);
  };

  const addMarker = (key, pos) => {
    const existing = markersRef.current[key];
    if (existing) { existing.setLatLng([pos.lat, pos.lon]); return; }
    const mk = L.marker([pos.lat, pos.lon], { icon: pinIcon(key), draggable: true }).addTo(mapRef.current);
    mk.on("dragend", () => {
      const ll = mk.getLatLng();
      update(key, { lat: Math.round(ll.lat * 1e6) / 1e6, lon: Math.round(ll.lng * 1e6) / 1e6 });
    });
    markersRef.current[key] = mk;
  };

  const place = (key, latlng) => {
    const pos = { lat: Math.round(latlng.lat * 1e6) / 1e6, lon: Math.round(latlng.lng * 1e6) / 1e6 };
    update(key, pos);
    addMarker(key, pos);
    if (key === "start" && !pinsRef.current.end) setTargetBoth("end");
  };

  useEffect(() => {
    if (!divRef.current) return undefined;
    const map = L.map(divRef.current).setView(mem.center || [39.8283, -98.5795], mem.zoom || 4);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "© OpenStreetMap contributors", maxZoom: 19,
    }).addTo(map);
    map.on("click", (e) => place(targetRef.current, e.latlng));
    map.on("moveend", () => {
      const c = map.getCenter();
      mem.center = [c.lat, c.lng];
      mem.zoom = map.getZoom();
    });
    mapRef.current = map;
    if (Object.keys(mem.pins).length) {
      pinsRef.current = { ...mem.pins };
      setPins(pinsRef.current);
      Object.entries(mem.pins).forEach(([k, pos]) => addMarker(k, pos));
    }
    if (!mem.center && navigator.geolocation) {
      navigator.geolocation.getCurrentPosition(
        (p) => { if (mapRef.current) mapRef.current.setView([p.coords.latitude, p.coords.longitude], 12); },
        () => {}, { timeout: 6000 });
    }
    // the map stays mounted (hidden via CSS on other tabs) — refresh size when revealed
    const ro = new ResizeObserver(() => { if (mapRef.current) mapRef.current.invalidateSize(); });
    ro.observe(divRef.current);
    return () => {
      ro.disconnect();
      try { map.remove(); } catch { /* mid-animation teardown */ }
      mapRef.current = null;
      markersRef.current = {};
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const clearPins = () => {
    Object.values(markersRef.current).forEach((m) => m.remove());
    markersRef.current = {};
    pinsRef.current = {};
    mem.pins = {};
    setPins({});
    setTargetBoth("center");
  };

  const captureView = async () => {
    setBusy("capture");
    try {
      const c = mapRef.current.getCenter();
      const size = mapRef.current.getSize();
      const scale = Math.min(2, 1600 / Math.max(size.x, size.y));
      const cap = await api.captureView({
        center: { lat: c.lat, lon: c.lng },
        zoom: mapRef.current.getZoom(),
        width: Math.round(size.x * scale),
        height: Math.round(size.y * scale),
        pins: pinsRef.current,
        decorations: deco,
      });
      toast.success(`View captured — "${cap.name}"`, {
        description: "Saved to your capture library. Insert it from the Guide Book tab via \"Map capture\".",
        duration: 7000,
      });
    } catch (e) {
      toast.error("Capture failed", { description: e.response?.data?.detail || e.message, duration: 8000 });
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="h-full flex flex-col gap-2" data-testid="explorer-map-wrap">
      <div className="flex flex-wrap items-center gap-2 rounded-md border border-slate-200 bg-white px-3 py-2 shadow-sm">
        <span className="text-xs font-semibold text-slate-700">Explore & drop pins:</span>
        {CHIPS.map(([k, label]) => (
          <button key={k} type="button" data-testid={`explorer-target-${k}`}
            onClick={() => setTargetBoth(k)}
            className={`rounded-full px-3 py-1 text-xs font-semibold border transition-colors ${
              target === k ? "text-white border-transparent" : "text-slate-600 border-slate-300 hover:border-slate-400"
            }`}
            style={target === k ? { background: PIN_COLORS[k] } : {}}>
            {label} {pins[k] ? "✓" : ""}
          </button>
        ))}
        <button type="button" className="text-xs text-slate-400 hover:text-slate-600 inline-flex items-center gap-1"
          data-testid="explorer-clear-btn" onClick={clearPins}>
          <Eraser size={12} /> Clear
        </button>
        <span className="text-[11px] text-slate-400 ml-auto hidden md:inline">Scroll & zoom like any map · click to drop the active pin · drag pins to adjust</span>
      </div>
      <div ref={divRef} className="flex-1 min-h-0 w-full rounded-md border border-slate-300 shadow-sm z-0" data-testid="explorer-map" />
      <div className="flex flex-wrap items-center gap-2 rounded-md border border-slate-200 bg-white px-3 py-2 shadow-sm">
        <Button size="sm" className="bg-blue-600 hover:bg-blue-700 text-white text-xs" data-testid="explorer-use-area-btn"
          disabled={!pins.center || !!busy}
          onClick={async () => { setBusy("area"); await onUseArea(pinsRef.current.center); setBusy(null); }}>
          {busy === "area" ? <Loader2 size={13} className="mr-1 animate-spin" /> : <MapIcon size={13} className="mr-1" />}
          Use Center for this Area Map
        </Button>
        <Button size="sm" variant="outline" className="text-xs border-emerald-300 text-emerald-700 hover:bg-emerald-50" data-testid="explorer-send-strip-btn"
          disabled={!pins.start || !!busy}
          onClick={async () => { setBusy("strip"); await onSendToStrip({ start: pinsRef.current.start, end: pinsRef.current.end || null }); setBusy(null); }}>
          {busy === "strip" ? <Loader2 size={13} className="mr-1 animate-spin" /> : <RouteIcon size={13} className="mr-1" />}
          Send Start/End to Strip Map
        </Button>
        <Button size="sm" variant="outline" className="text-xs border-violet-300 text-violet-700 hover:bg-violet-50" data-testid="explorer-capture-btn"
          disabled={!!busy} onClick={captureView}>
          {busy === "capture" ? <Loader2 size={13} className="mr-1 animate-spin" /> : <Camera size={13} className="mr-1" />}
          Capture View for Guide Book
        </Button>
        <label className="flex items-center gap-1 text-[11px] text-slate-500 cursor-pointer select-none" data-testid="capture-deco-toggle">
          <input type="checkbox" className="accent-violet-600" checked={deco} onChange={(e) => setDeco(e.target.checked)} />
          N arrow + scale bar
        </label>
        <span className="text-[11px] text-slate-400">Drop a Center pin for an area map, or Start (+ optional End) pins for a road strip map — the region fills in automatically.</span>
      </div>
    </div>
  );
};
