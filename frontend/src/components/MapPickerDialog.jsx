import React, { useEffect, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "./ui/dialog";
import { Button } from "./ui/button";
import { Eraser } from "lucide-react";

export const PIN_COLORS = { start: "#059669", end: "#DC2626", center: "#2563EB" };
const PIN_LABELS = { start: "START", end: "END", center: "CENTER" };

export const pinIcon = (key) => L.divIcon({
  className: "",
  iconSize: [0, 0],
  html: `<div style="transform:translate(-50%,-100%);display:flex;flex-direction:column;align-items:center;pointer-events:none;">
    <span style="background:${PIN_COLORS[key]};color:#fff;font:700 10px sans-serif;padding:1px 6px;border-radius:7px;white-space:nowrap;margin-bottom:1px;">${PIN_LABELS[key]}</span>
    <svg width="22" height="30" viewBox="0 0 24 34"><path d="M12 0C5.4 0 0 5.4 0 12c0 9 12 22 12 22s12-13 12-22C24 5.4 18.6 0 12 0z" fill="${PIN_COLORS[key]}"/><circle cx="12" cy="12" r="5" fill="#fff"/></svg>
  </div>`,
});

export const MapPickerDialog = ({ open, onClose, title, hint, center, mode, initial, onSave }) => {
  const divRef = useRef(null);
  const mapRef = useRef(null);
  const markersRef = useRef({});
  const pinsRef = useRef({});
  const targetRef = useRef("start");
  const [pins, setPins] = useState({});
  const [target, setTarget] = useState("start");

  const setTargetBoth = (t) => { targetRef.current = t; setTarget(t); };

  const update = (key, pos) => {
    pinsRef.current = { ...pinsRef.current, [key]: pos };
    setPins(pinsRef.current);
  };

  const addMarker = (key, pos) => {
    const existing = markersRef.current[key];
    if (existing) {
      existing.setLatLng([pos.lat, pos.lon]);
      return;
    }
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
    if (mode === "startend" && key === "start" && !pinsRef.current.end) setTargetBoth("end");
  };

  useEffect(() => {
    if (!open) return undefined;
    pinsRef.current = { ...(initial || {}) };
    setPins(pinsRef.current);
    setTargetBoth(mode === "single" ? "center" : "start");
    const t = setTimeout(() => {
      if (!divRef.current) return;
      const map = L.map(divRef.current).setView(
        [center?.lat ?? 39.8, center?.lon ?? -98.5], center ? 13 : 4);
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: "© OpenStreetMap contributors", maxZoom: 19,
      }).addTo(map);
      map.on("click", (e) => place(targetRef.current, e.latlng));
      mapRef.current = map;
      Object.entries(pinsRef.current).forEach(([k, v]) => v && addMarker(k, v));
    }, 60);
    return () => {
      clearTimeout(t);
      if (mapRef.current) { mapRef.current.remove(); mapRef.current = null; }
      markersRef.current = {};
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  const clearPins = () => {
    Object.values(markersRef.current).forEach((m) => m.remove());
    markersRef.current = {};
    pinsRef.current = {};
    setPins({});
    setTargetBoth(mode === "single" ? "center" : "start");
  };

  const canSave = mode === "single" ? !!pins.center : !!pins.start;

  return (
    <Dialog open={open} onOpenChange={(v) => { if (!v) onClose(); }}>
      <DialogContent className="max-w-3xl bg-white" data-testid="map-picker-dialog">
        <DialogHeader>
          <DialogTitle className="font-heading">{title}</DialogTitle>
          <DialogDescription className="text-xs">{hint}</DialogDescription>
        </DialogHeader>
        {mode === "startend" && (
          <div className="flex items-center gap-2">
            <span className="text-xs text-slate-500">Placing:</span>
            {["start", "end"].map((k) => (
              <button key={k} type="button" data-testid={`pin-target-${k}`}
                onClick={() => setTargetBoth(k)}
                className={`rounded-full px-3 py-1 text-xs font-semibold border transition-colors ${
                  target === k ? "text-white border-transparent" : "text-slate-600 border-slate-300 hover:border-slate-400"
                }`}
                style={target === k ? { background: PIN_COLORS[k] } : {}}>
                {k === "start" ? "Start pin" : "End pin"} {pins[k] ? "✓" : ""}
              </button>
            ))}
            <span className="text-[11px] text-slate-400">Click the map to drop · drag pins to adjust</span>
          </div>
        )}
        {mode === "single" && (
          <p className="text-[11px] text-slate-400">Click the map to drop the center pin · drag it to adjust</p>
        )}
        <div ref={divRef} className="h-[420px] w-full rounded-md border border-slate-200 z-0" data-testid="picker-map" />
        <div className="flex items-center justify-between gap-2">
          <Button variant="ghost" size="sm" className="text-xs text-slate-500" data-testid="picker-clear-btn" onClick={clearPins}>
            <Eraser size={13} className="mr-1" /> Clear pins
          </Button>
          <div className="flex gap-2">
            <Button variant="outline" size="sm" data-testid="picker-cancel-btn" onClick={onClose}>Cancel</Button>
            <Button size="sm" className="bg-blue-600 hover:bg-blue-700 text-white" data-testid="picker-save-btn"
              disabled={!canSave} onClick={() => { onSave(pinsRef.current); onClose(); }}>
              Use these pins
            </Button>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
};
