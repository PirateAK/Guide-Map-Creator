import React, { useState } from "react";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "./ui/dialog";
import { Input } from "./ui/input";
import { Button } from "./ui/button";
import { Loader2, LogIn, UserPlus } from "lucide-react";
import * as api from "../lib/api";
import { useAuth } from "../context/AuthContext";

export const formatApiErrorDetail = (detail) => {
  if (detail == null) return "Something went wrong. Please try again.";
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((e) => (e && typeof e.msg === "string" ? e.msg : JSON.stringify(e))).filter(Boolean).join(" ");
  if (detail && typeof detail.msg === "string") return detail.msg;
  return String(detail);
};

export const AuthDialog = ({ open, onClose }) => {
  const { setUser } = useAuth();
  const [mode, setMode] = useState("login");
  const [form, setForm] = useState({ email: "", password: "", name: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async () => {
    setBusy(true);
    setError("");
    try {
      const u = mode === "login" ? await api.authLogin({ email: form.email, password: form.password })
        : await api.authRegister(form);
      setUser(u);
      onClose();
    } catch (e) {
      setError(formatApiErrorDetail(e.response?.data?.detail) || e.message);
    } finally {
      setBusy(false);
    }
  };

  const googleSignIn = () => {
    // REMINDER: DO NOT HARDCODE THE URL, OR ADD ANY FALLBACKS OR REDIRECT URLS, THIS BREAKS THE AUTH
    const redirectUrl = window.location.origin + "/";
    window.location.href = `https://auth.emergentagent.com/?redirect=${encodeURIComponent(redirectUrl)}`;
  };

  return (
    <Dialog open={open} onOpenChange={(v) => { if (!v) onClose(); }}>
      <DialogContent className="bg-white max-w-sm" data-testid="auth-dialog">
        <DialogHeader>
          <DialogTitle className="font-heading">{mode === "login" ? "Sign in" : "Create your creator account"}</DialogTitle>
        </DialogHeader>
        <div className="space-y-3">
          <button type="button" data-testid="google-signin-btn" onClick={googleSignIn}
            className="w-full flex items-center justify-center gap-2 rounded-md border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 transition-colors">
            <svg width="16" height="16" viewBox="0 0 48 48"><path fill="#FFC107" d="M43.6 20.1H42V20H24v8h11.3C33.7 32.7 29.3 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.9 1.2 8 3l5.7-5.7C34.3 6.1 29.4 4 24 4 13 4 4 13 4 24s9 20 20 20 20-9 20-20c0-1.3-.1-2.6-.4-3.9z"/><path fill="#FF3D00" d="M6.3 14.7l6.6 4.8C14.6 15.1 18.9 12 24 12c3.1 0 5.9 1.2 8 3l5.7-5.7C34.3 6.1 29.4 4 24 4 16.3 4 9.7 8.3 6.3 14.7z"/><path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.3 0-9.7-3.4-11.3-8l-6.5 5C9.5 39.6 16.2 44 24 44z"/><path fill="#1976D2" d="M43.6 20.1H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C40.9 35.4 44 30.2 44 24c0-1.3-.1-2.6-.4-3.9z"/></svg>
            Continue with Google
          </button>
          <div className="flex items-center gap-2 text-[11px] text-slate-400">
            <span className="h-px flex-1 bg-slate-200" /> or with email <span className="h-px flex-1 bg-slate-200" />
          </div>
          {mode === "register" && (
            <Input data-testid="auth-name-input" placeholder="Your name"
              value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          )}
          <Input data-testid="auth-email-input" type="email" placeholder="you@example.com"
            value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          <Input data-testid="auth-password-input" type="password" placeholder="Password"
            value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })}
            onKeyDown={(e) => { if (e.key === "Enter") submit(); }} />
          {error && <p className="text-xs text-red-600" data-testid="auth-error">{error}</p>}
          <Button className="w-full bg-blue-600 hover:bg-blue-700 text-white" data-testid="auth-submit-btn"
            disabled={busy || !form.email.trim() || !form.password} onClick={submit}>
            {busy ? <Loader2 size={14} className="mr-1 animate-spin" /> : mode === "login" ? <LogIn size={14} className="mr-1" /> : <UserPlus size={14} className="mr-1" />}
            {mode === "login" ? "Sign in" : "Create account"}
          </Button>
          <button type="button" data-testid="auth-mode-toggle" className="w-full text-center text-xs text-blue-600 hover:underline"
            onClick={() => { setMode(mode === "login" ? "register" : "login"); setError(""); }}>
            {mode === "login" ? "New here? Create a creator account" : "Already have an account? Sign in"}
          </button>
          <p className="text-[11px] text-slate-400">A creator account lets you publish guides online so QR codes and scan tracking work from any phone.</p>
        </div>
      </DialogContent>
    </Dialog>
  );
};
