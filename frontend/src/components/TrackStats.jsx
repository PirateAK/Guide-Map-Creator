import React, { useEffect, useState } from "react";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "./ui/dialog";
import { toast } from "sonner";
import { BarChart3, Copy, FileDown, Loader2, Trash2 } from "lucide-react";
import * as api from "../lib/api";

const host = (u) => { try { return new URL(u).hostname; } catch { return u; } };

export const TrackStatsDialog = ({ open, onClose }) => {
  const [links, setLinks] = useState(null);

  useEffect(() => {
    if (!open) return;
    setLinks(null);
    api.listTrackLinks().then(setLinks).catch((e) => {
      toast.error("Could not load scan stats", { description: e.response?.data?.detail || e.message });
      setLinks([]);
    });
  }, [open]);

  const copy = async (id) => {
    try {
      await navigator.clipboard.writeText(api.scanUrl(id));
      toast.success("Tracking link copied");
    } catch {
      toast.info("Tracking link", { description: api.scanUrl(id), duration: 10000 });
    }
  };

  const remove = async (id) => {
    try {
      await api.deleteTrackLink(id);
      setLinks((cur) => cur.filter((l) => l.id !== id));
      toast.success("Tracking link deleted", { description: "QR codes printed with it will stop working." });
    } catch (e) {
      toast.error("Delete failed", { description: e.message });
    }
  };

  const report = async (l) => {
    try {
      const blob = await api.trackReport(l.id);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${(l.label || "sponsor").replace(/\s+/g, "_").toLowerCase()}_scan_report.pdf`;
      a.click();
      URL.revokeObjectURL(url);
      toast.success("Scan report downloaded");
    } catch (e) {
      toast.error("Report failed", { description: e.message });
    }
  };

  return (
    <Dialog open={open} onOpenChange={(v) => { if (!v) onClose(); }}>
      <DialogContent className="bg-white max-w-xl" data-testid="track-stats-dialog">
        <DialogHeader>
          <DialogTitle className="font-heading flex items-center gap-2">
            <BarChart3 size={17} className="text-blue-600" /> QR scan stats
          </DialogTitle>
        </DialogHeader>
        {links === null && (
          <div className="flex items-center justify-center py-8 text-slate-400"><Loader2 className="h-6 w-6 animate-spin" /></div>
        )}
        {links?.length === 0 && (
          <p className="py-6 text-center text-sm text-slate-400" data-testid="track-stats-empty">
            No tracked QR codes yet — turn on "Track scans" when adding a sponsor QR to a page.
          </p>
        )}
        {links?.length > 0 && (
          <div className="space-y-2 max-h-[55vh] overflow-y-auto pr-1">
            {links.map((l) => (
              <div key={l.id} className="flex items-center gap-3 rounded-md border border-slate-200 px-3 py-2" data-testid={`track-row-${l.id}`}>
                <div className="flex h-10 w-14 shrink-0 flex-col items-center justify-center rounded bg-blue-50 border border-blue-100">
                  <span className="text-base font-extrabold leading-none text-blue-700" data-testid={`track-scans-${l.id}`}>{l.scans}</span>
                  <span className="text-[9px] text-blue-500">scans</span>
                </div>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-semibold text-slate-800">{l.label || host(l.url)}</p>
                  <p className="truncate text-[11px] text-slate-500">{l.url}</p>
                  <p className="text-[10px] text-slate-400">
                    {l.last_scan ? `Last scan ${new Date(l.last_scan).toLocaleString()}` : "Not scanned yet"}
                  </p>
                </div>
                <button type="button" className="text-slate-400 hover:text-emerald-600" title="Download one-page scan report (PDF)"
                  data-testid={`track-report-${l.id}`} onClick={() => report(l)}>
                  <FileDown size={14} />
                </button>
                <button type="button" className="text-slate-400 hover:text-blue-600" title="Copy tracking link"
                  data-testid={`track-copy-${l.id}`} onClick={() => copy(l.id)}>
                  <Copy size={14} />
                </button>
                <button type="button" className="text-slate-400 hover:text-red-600" title="Delete tracking link"
                  data-testid={`track-delete-${l.id}`} onClick={() => remove(l.id)}>
                  <Trash2 size={14} />
                </button>
              </div>
            ))}
          </div>
        )}
        <p className="text-[11px] text-slate-400">Every scan of a tracked QR passes through your link counter before reaching the sponsor's site — hard numbers you can show them.</p>
      </DialogContent>
    </Dialog>
  );
};
