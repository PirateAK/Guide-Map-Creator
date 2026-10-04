import React, { useEffect, useRef } from "react";
import { useNavigate } from "react-router-dom";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";
import * as api from "../lib/api";
import { useAuth } from "../context/AuthContext";

// REMINDER: DO NOT HARDCODE THE URL, OR ADD ANY FALLBACKS OR REDIRECT URLS, THIS BREAKS THE AUTH
export const AuthCallback = () => {
  const hasProcessed = useRef(false);
  const navigate = useNavigate();
  const { setUser } = useAuth();

  useEffect(() => {
    if (hasProcessed.current) return;
    hasProcessed.current = true;
    const sid = new URLSearchParams(window.location.hash.slice(1)).get("session_id");
    const done = () => {
      window.history.replaceState(null, "", "/");
      navigate("/", { replace: true });
    };
    if (!sid) { done(); return; }
    api.authSession(sid)
      .then((u) => { setUser(u); toast.success(`Signed in as ${u.name || u.email}`); done(); })
      .catch(() => { toast.error("Google sign-in failed — please try again"); done(); });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div className="flex h-screen items-center justify-center bg-slate-50" data-testid="auth-callback">
      <div className="text-center space-y-2">
        <Loader2 className="h-8 w-8 animate-spin text-blue-600 mx-auto" />
        <p className="text-sm text-slate-500">Finishing sign-in…</p>
      </div>
    </div>
  );
};
