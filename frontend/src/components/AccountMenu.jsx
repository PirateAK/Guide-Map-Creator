import React, { useEffect, useState } from "react";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "./ui/dialog";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger, DropdownMenuSeparator } from "./ui/dropdown-menu";
import { Button } from "./ui/button";
import { toast } from "sonner";
import { BookOpen, Copy, Download, Eye, Globe, Loader2, LogIn, LogOut, UserCircle2 } from "lucide-react";
import * as api from "../lib/api";
import { useAuth } from "../context/AuthContext";
import { AuthDialog } from "./AuthDialog";

const MyGuidesDialog = ({ open, onClose }) => {
  const [guides, setGuides] = useState(null);
  useEffect(() => {
    if (!open) return;
    setGuides(null);
    api.myGuides().then(setGuides).catch(() => setGuides([]));
  }, [open]);
  const copy = (token) => {
    navigator.clipboard?.writeText(`${window.location.origin}/guide/${token}`).then(
      () => toast.success("Guide link copied"),
      () => toast.info("Guide link", { description: `${window.location.origin}/guide/${token}`, duration: 10000 }));
  };
  return (
    <Dialog open={open} onOpenChange={(v) => { if (!v) onClose(); }}>
      <DialogContent className="bg-white max-w-lg" data-testid="my-guides-dialog">
        <DialogHeader><DialogTitle className="font-heading">My published guides</DialogTitle></DialogHeader>
        {guides === null && <div className="flex justify-center py-8"><Loader2 className="h-6 w-6 animate-spin text-slate-400" /></div>}
        {guides?.length === 0 && (
          <p className="py-6 text-center text-sm text-slate-400" data-testid="my-guides-empty">
            Nothing published yet — open a guide book and hit "Publish online".
          </p>
        )}
        {guides?.length > 0 && (
          <div className="space-y-2 max-h-[55vh] overflow-y-auto pr-1">
            {guides.map((g) => (
              <div key={g.token} className="flex items-center gap-3 rounded-md border border-slate-200 px-3 py-2" data-testid={`my-guide-${g.token}`}>
                {g.cover ? <img src={g.cover} alt="" className="h-12 w-9 rounded border border-slate-100 object-cover" /> : <BookOpen size={20} className="text-slate-300" />}
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-semibold text-slate-800">{g.title}</p>
                  <p className="text-[11px] text-slate-400 flex items-center gap-3">
                    <span className="inline-flex items-center gap-1"><Eye size={11} /> {g.views}</span>
                    <span className="inline-flex items-center gap-1"><Download size={11} /> {g.downloads}</span>
                  </p>
                </div>
                <a className="text-xs font-semibold text-blue-600 hover:underline" href={`/guide/${g.token}`} target="_blank" rel="noreferrer" data-testid={`my-guide-open-${g.token}`}>Open</a>
                <button type="button" className="text-slate-400 hover:text-blue-600" onClick={() => copy(g.token)} data-testid={`my-guide-copy-${g.token}`}><Copy size={13} /></button>
              </div>
            ))}
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
};

export const AccountMenu = () => {
  const { user, logout } = useAuth();
  const [authOpen, setAuthOpen] = useState(false);
  const [guidesOpen, setGuidesOpen] = useState(false);

  if (user === null) return null;
  if (user === false) {
    return (
      <>
        <Button variant="outline" size="sm" className="text-xs border-slate-300" data-testid="signin-btn" onClick={() => setAuthOpen(true)}>
          <LogIn size={13} className="mr-1" /> Sign in
        </Button>
        <AuthDialog open={authOpen} onClose={() => setAuthOpen(false)} />
      </>
    );
  }
  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <button type="button" data-testid="account-menu-btn"
            className="flex items-center gap-1.5 rounded-full border border-slate-300 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50 transition-colors">
            {user.picture ? <img src={user.picture} alt="" className="h-5 w-5 rounded-full" /> : <UserCircle2 size={16} className="text-blue-600" />}
            <span className="max-w-[110px] truncate">{user.name || user.email}</span>
          </button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="bg-white">
          <DropdownMenuItem data-testid="my-guides-menu-item" onClick={() => setGuidesOpen(true)}>
            <Globe size={14} className="mr-2 text-blue-600" /> My published guides
          </DropdownMenuItem>
          <DropdownMenuSeparator />
          <DropdownMenuItem data-testid="signout-menu-item" onClick={logout}>
            <LogOut size={14} className="mr-2 text-slate-500" /> Sign out
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
      <MyGuidesDialog open={guidesOpen} onClose={() => setGuidesOpen(false)} />
    </>
  );
};
