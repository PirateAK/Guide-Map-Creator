import React, { useEffect, useState } from "react";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "./ui/dialog";
import { toast } from "sonner";
import { Camera, Loader2, Trash2 } from "lucide-react";
import * as api from "../lib/api";

export const CaptureLibrary = ({ open, onClose, onPick }) => {
  const [caps, setCaps] = useState(null);

  useEffect(() => {
    if (!open) return;
    setCaps(null);
    api.listCaptures().then(setCaps).catch((e) => {
      toast.error("Could not load captures", { description: e.response?.data?.detail || e.message });
      setCaps([]);
    });
  }, [open]);

  const remove = async (e, id) => {
    e.stopPropagation();
    try {
      await api.deleteCapture(id);
      setCaps((cur) => cur.filter((c) => c.id !== id));
    } catch (err) {
      toast.error("Delete failed", { description: err.message });
    }
  };

  return (
    <Dialog open={open} onOpenChange={(v) => { if (!v) onClose(); }}>
      <DialogContent className="bg-white max-w-2xl" data-testid="capture-library-dialog">
        <DialogHeader>
          <DialogTitle className="font-heading">Map capture library</DialogTitle>
        </DialogHeader>
        {caps === null && (
          <div className="flex items-center justify-center py-10 text-slate-400">
            <Loader2 className="h-6 w-6 animate-spin" />
          </div>
        )}
        {caps?.length === 0 && (
          <div className="py-8 text-center space-y-2" data-testid="capture-library-empty">
            <Camera size={26} className="mx-auto text-slate-300" />
            <p className="text-sm text-slate-500">No captures yet.</p>
            <p className="text-xs text-slate-400 max-w-sm mx-auto">
              Go to the Area Map tab, pan/zoom the explorer map to the view you want, then hit "Capture View for Guide Book".
            </p>
          </div>
        )}
        {caps?.length > 0 && (
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 max-h-[55vh] overflow-y-auto pr-1">
            {caps.map((c) => (
              <button key={c.id} type="button" data-testid={`capture-item-${c.id}`}
                className="group relative rounded-md border border-slate-200 overflow-hidden text-left hover:border-blue-400 hover:shadow transition-all"
                onClick={() => onPick(c)}>
                <img src={c.data} alt={c.name} className="w-full aspect-[4/3] object-cover" />
                <div className="px-2 py-1.5">
                  <p className="text-xs font-semibold text-slate-700 truncate">{c.name}</p>
                  <p className="text-[10px] text-slate-400">{c.created_at ? new Date(c.created_at).toLocaleString() : ""}</p>
                </div>
                <span role="button" tabIndex={-1} data-testid={`capture-delete-${c.id}`}
                  className="absolute top-1.5 right-1.5 hidden group-hover:flex h-6 w-6 items-center justify-center rounded bg-white/90 text-slate-500 hover:text-red-600 shadow"
                  onClick={(e) => remove(e, c.id)}>
                  <Trash2 size={13} />
                </span>
              </button>
            ))}
          </div>
        )}
        <p className="text-[11px] text-slate-400">Click a capture to place it on the current page — then drag and resize it like any image.</p>
      </DialogContent>
    </Dialog>
  );
};
