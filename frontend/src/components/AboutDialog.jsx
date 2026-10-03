import React, { useEffect, useState } from "react";
import axios from "axios";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "./ui/dialog";
import { Info, Route as RouteIcon } from "lucide-react";
import { APP_VERSION } from "../lib/version";

const API = `${process.env.REACT_APP_BACKEND_URL || ""}/api`;

export const AboutDialog = () => {
  const [open, setOpen] = useState(false);
  const [backend, setBackend] = useState(null);

  useEffect(() => {
    if (!open) return;
    axios.get(`${API}/version`).then((r) => setBackend(r.data)).catch(() => setBackend({ version: "unreachable" }));
  }, [open]);

  const mismatch = backend && backend.version !== APP_VERSION && backend.version !== "unreachable";

  return (
    <>
      <button type="button" data-testid="about-btn" title="About"
        className="flex items-center gap-1 text-[11px] text-slate-400 hover:text-blue-600 transition-colors"
        onClick={() => setOpen(true)}>
        <Info size={13} /> v{APP_VERSION}
      </button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="bg-white max-w-md" data-testid="about-dialog">
          <DialogHeader>
            <DialogTitle className="font-heading flex items-center gap-2">
              <span className="flex h-8 w-8 items-center justify-center rounded-md bg-blue-600 text-white"><RouteIcon size={16} /></span>
              Guide Map Creator
            </DialogTitle>
          </DialogHeader>
          <div className="space-y-3 text-sm">
            <div className="rounded-md border border-slate-200 divide-y divide-slate-100">
              <div className="flex justify-between px-3 py-2">
                <span className="text-slate-500">App version</span>
                <span className="font-semibold text-slate-800" data-testid="about-frontend-version">v{APP_VERSION}</span>
              </div>
              <div className="flex justify-between px-3 py-2">
                <span className="text-slate-500">Engine version</span>
                <span className="font-semibold text-slate-800" data-testid="about-backend-version">
                  {backend ? `v${backend.version}` : "…"}{backend?.mode ? ` (${backend.mode})` : ""}
                </span>
              </div>
            </div>
            {mismatch && (
              <p className="rounded-md bg-amber-50 border border-amber-200 px-3 py-2 text-xs text-amber-700" data-testid="about-mismatch-warning">
                App and engine versions differ — you're likely running a stale build. Pull the latest code and re-run build_desktop.bat.
              </p>
            )}
            <p className="text-xs text-slate-500">
              Strip maps, area & trail maps, offline regions, guide books with QR sponsorship — exported as print-ready vector PDFs.
            </p>
            <p className="text-[11px] text-slate-400">Map data © OpenStreetMap contributors · Elevation: Open-Meteo · Geocoding: Nominatim</p>
          </div>
        </DialogContent>
      </Dialog>
    </>
  );
};
