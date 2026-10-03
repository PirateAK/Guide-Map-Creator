import React, { useEffect, useState } from "react";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "./ui/dialog";
import { Input } from "./ui/input";
import { Button } from "./ui/button";
import { toast } from "sonner";
import { Camera, Check, Loader2, Pencil, Search, Trash2 } from "lucide-react";
import * as api from "../lib/api";

export const CaptureLibrary = ({ open, onClose, onPick }) => {
  const [caps, setCaps] = useState(null);
  const [query, setQuery] = useState("");
  const [edit, setEdit] = useState(null);

  useEffect(() => {
    if (!open) return;
    setCaps(null);
    setQuery("");
    setEdit(null);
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

  const saveEdit = async (e) => {
    e.stopPropagation();
    try {
      await api.updateCapture(edit.id, { name: edit.name, caption: edit.caption });
      setCaps((cur) => cur.map((c) => (c.id === edit.id ? { ...c, name: edit.name.trim() || "Map view", caption: edit.caption.trim() } : c)));
      setEdit(null);
    } catch (err) {
      toast.error("Save failed", { description: err.response?.data?.detail || err.message });
    }
  };

  const q = query.trim().toLowerCase();
  const filtered = (caps || []).filter((c) => !q || `${c.name} ${c.caption || ""}`.toLowerCase().includes(q));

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
          <>
            <div className="relative">
              <Search size={14} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-400" />
              <Input data-testid="capture-search-input" className="pl-8 h-9 text-sm"
                placeholder="Search captures by name or caption…" value={query} onChange={(e) => setQuery(e.target.value)} />
            </div>
            {filtered.length === 0 && (
              <p className="py-6 text-center text-sm text-slate-400" data-testid="capture-search-empty">No captures match "{query}".</p>
            )}
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 max-h-[52vh] overflow-y-auto pr-1">
              {filtered.map((c) => (
                <div key={c.id} data-testid={`capture-item-${c.id}`} role="button" tabIndex={0}
                  className="group relative rounded-md border border-slate-200 overflow-hidden text-left hover:border-blue-400 hover:shadow transition-all cursor-pointer"
                  onClick={() => { if (edit?.id !== c.id) onPick(c); }}>
                  <img src={c.data} alt={c.name} className="w-full aspect-[4/3] object-cover" />
                  {edit?.id === c.id ? (
                    <div className="p-2 space-y-1.5" onClick={(e) => e.stopPropagation()}>
                      <Input data-testid="capture-edit-name" className="h-7 text-xs" placeholder="Name"
                        value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} />
                      <Input data-testid="capture-edit-caption" className="h-7 text-xs" placeholder="Caption / notes"
                        value={edit.caption} onChange={(e) => setEdit({ ...edit, caption: e.target.value })} />
                      <Button size="sm" className="h-6 w-full text-[11px] bg-blue-600 hover:bg-blue-700 text-white"
                        data-testid="capture-edit-save" onClick={saveEdit}>
                        <Check size={11} className="mr-1" /> Save
                      </Button>
                    </div>
                  ) : (
                    <div className="px-2 py-1.5">
                      <p className="text-xs font-semibold text-slate-700 truncate">{c.name}</p>
                      {(c.caption || "").trim() && <p className="text-[10px] text-slate-500 truncate">{c.caption}</p>}
                      <p className="text-[10px] text-slate-400">{c.created_at ? new Date(c.created_at).toLocaleString() : ""}</p>
                    </div>
                  )}
                  <span className="absolute top-1.5 right-1.5 hidden group-hover:flex gap-1">
                    <span role="button" tabIndex={-1} data-testid={`capture-edit-${c.id}`}
                      className="flex h-6 w-6 items-center justify-center rounded bg-white/90 text-slate-500 hover:text-blue-600 shadow"
                      onClick={(e) => { e.stopPropagation(); setEdit({ id: c.id, name: c.name, caption: c.caption || "" }); }}>
                      <Pencil size={12} />
                    </span>
                    <span role="button" tabIndex={-1} data-testid={`capture-delete-${c.id}`}
                      className="flex h-6 w-6 items-center justify-center rounded bg-white/90 text-slate-500 hover:text-red-600 shadow"
                      onClick={(e) => remove(e, c.id)}>
                      <Trash2 size={12} />
                    </span>
                  </span>
                </div>
              ))}
            </div>
          </>
        )}
        <p className="text-[11px] text-slate-400">Click a capture to place it on the current page — rename or caption it with the pencil for easier searching later.</p>
      </DialogContent>
    </Dialog>
  );
};
