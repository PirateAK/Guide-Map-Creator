import React, { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Loader2, Route as RouteIcon, Eye } from "lucide-react";
import { StripCanvas } from "../components/StripCanvas";
import { getShared } from "../lib/api";

export default function SharePage() {
  const { token } = useParams();
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    getShared(token)
      .then((d) => {
        setData(d);
        document.title = `${d.road_name} — Guide Map`;
      })
      .catch((e) => setError(e.response?.data?.detail || "Could not load this shared map."));
  }, [token]);

  return (
    <div className="min-h-screen bg-slate-100 text-slate-900">
      <header className="h-16 bg-white/90 backdrop-blur-md border-b border-slate-200 flex items-center justify-between px-5">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-md bg-blue-600 text-white">
            <RouteIcon size={19} />
          </div>
          <div>
            <h1 className="font-heading text-base font-extrabold tracking-tight leading-none">
              {data ? data.name : "Linear Guide Map"}
            </h1>
            <p className="text-[11px] text-slate-500 leading-tight">
              {data ? `${data.road_name} · ${data.region} · ${data.total_miles} miles` : "Shared map"}
            </p>
          </div>
        </div>
        <span className="flex items-center gap-1.5 rounded-full bg-blue-50 border border-blue-200 px-3 py-1 text-xs text-blue-700" data-testid="readonly-badge">
          <Eye size={13} /> Read-only shared map
        </span>
      </header>
      <main className="p-4 lg:p-8">
        {!data && !error && (
          <div className="flex flex-col items-center justify-center gap-3 py-24 text-slate-500" data-testid="share-loading">
            <Loader2 className="h-7 w-7 animate-spin text-blue-600" />
            <p className="text-sm">Loading shared map…</p>
          </div>
        )}
        {error && (
          <div className="flex flex-col items-center justify-center gap-2 py-24 text-center" data-testid="share-error">
            <p className="text-lg font-semibold text-slate-800">Map unavailable</p>
            <p className="text-sm text-slate-500">{error}</p>
          </div>
        )}
        {data && <StripCanvas pagesData={data} settings={data.settings} readOnly />}
      </main>
    </div>
  );
}
