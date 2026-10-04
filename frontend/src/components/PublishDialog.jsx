import React, { useEffect, useState } from "react";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "./ui/dialog";
import { Button } from "./ui/button";
import { Textarea } from "./ui/textarea";
import { toast } from "sonner";
import { Copy, Download, Eye, Globe, Loader2, Trash2 } from "lucide-react";
import * as api from "../lib/api";
import { useAuth } from "../context/AuthContext";
import { AuthDialog } from "./AuthDialog";

export const PublishButton = ({ bookId }) => {
  const { user } = useAuth();
  const [authOpen, setAuthOpen] = useState(false);
  const [open, setOpen] = useState(false);
  const [status, setStatus] = useState(null);
  const [desc, setDesc] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!open || !user) return;
    setStatus(null);
    api.publishStatus(bookId).then((s) => { setStatus(s); if (s.published) setDesc(s.description || ""); }).catch(() => setStatus({ published: false }));
  }, [open, bookId, user]);

  const click = () => {
    if (!user) { setAuthOpen(true); return; }
    setOpen(true);
  };

  const publish = async () => {
    setBusy(true);
    try {
      const r = await api.publishBook(bookId, { description: desc });
      toast.success(status?.published ? "Guide page updated" : "Published online!", { description: "Share the public link with anyone." });
      setStatus({ ...(status || {}), published: true, token: r.token, views: status?.views || 0, downloads: status?.downloads || 0, description: desc });
    } catch (e) {
      toast.error("Publish failed", { description: e.response?.data?.detail || e.message });
    } finally {
      setBusy(false);
    }
  };

  const unpublish = async () => {
    setBusy(true);
    try {
      await api.unpublishBook(bookId);
      toast.info("Guide unpublished", { description: "The public link no longer works." });
      setStatus({ published: false });
    } catch (e) {
      toast.error("Unpublish failed", { description: e.message });
    } finally {
      setBusy(false);
    }
  };

  const link = status?.token ? `${window.location.origin}/guide/${status.token}` : "";
  const copy = () => navigator.clipboard?.writeText(link).then(
    () => toast.success("Public link copied"),
    () => toast.info("Public link", { description: link, duration: 10000 }));

  return (
    <>
      <Button variant="outline" className="w-full border-blue-300 text-blue-700 hover:bg-blue-50" data-testid="publish-online-btn" onClick={click}>
        <Globe className="mr-2 h-4 w-4" /> Publish online
      </Button>
      <AuthDialog open={authOpen} onClose={() => setAuthOpen(false)} />
      <Dialog open={open} onOpenChange={(v) => { if (!v) setOpen(false); }}>
        <DialogContent className="bg-white max-w-md" data-testid="publish-dialog">
          <DialogHeader><DialogTitle className="font-heading">Publish this guide online</DialogTitle></DialogHeader>
          {status === null && <div className="flex justify-center py-6"><Loader2 className="h-6 w-6 animate-spin text-slate-400" /></div>}
          {status !== null && (
            <div className="space-y-3">
              {status.published && (
                <div className="rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2 space-y-1.5" data-testid="publish-live-box">
                  <p className="text-xs font-semibold text-emerald-700">Live now</p>
                  <div className="flex items-center gap-2">
                    <a className="flex-1 truncate text-xs text-blue-700 underline" href={link} target="_blank" rel="noreferrer" data-testid="publish-link">{link}</a>
                    <button type="button" className="text-slate-400 hover:text-blue-600" onClick={copy} data-testid="publish-copy-btn"><Copy size={13} /></button>
                  </div>
                  <p className="text-[11px] text-emerald-700 flex items-center gap-3">
                    <span className="inline-flex items-center gap-1"><Eye size={11} /> {status.views} views</span>
                    <span className="inline-flex items-center gap-1"><Download size={11} /> {status.downloads} downloads</span>
                  </p>
                </div>
              )}
              <div className="space-y-1">
                <p className="text-xs font-semibold text-slate-600">Description shown to readers (optional)</p>
                <Textarea data-testid="publish-desc-input" rows={3} placeholder="A pocket road guide to..." value={desc} onChange={(e) => setDesc(e.target.value)} />
              </div>
              <Button className="w-full bg-blue-600 hover:bg-blue-700 text-white" data-testid="publish-submit-btn" disabled={busy} onClick={publish}>
                {busy ? <Loader2 size={14} className="mr-1 animate-spin" /> : <Globe size={14} className="mr-1" />}
                {status.published ? "Update guide page" : "Publish now"}
              </Button>
              {status.published && (
                <button type="button" className="w-full text-center text-xs text-red-600 hover:underline inline-flex items-center justify-center gap-1" data-testid="unpublish-btn" disabled={busy} onClick={unpublish}>
                  <Trash2 size={12} /> Unpublish
                </button>
              )}
              <p className="text-[11px] text-slate-400">Readers get a public page with your cover, description and the full PDF. Point your book's QR stamp at this link so scans always work.</p>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </>
  );
};
