import React, { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Button } from "../components/ui/button";
import { BookOpen, Download, Eye, Loader2, Route as RouteIcon } from "lucide-react";
import * as api from "../lib/api";

export default function GuidePage() {
  const { token } = useParams();
  const [guide, setGuide] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api.getGuide(token).then(setGuide).catch((e) => setError(e.response?.data?.detail || "Guide not found"));
  }, [token]);

  return (
    <div className="min-h-screen bg-slate-100 py-10 px-4" data-testid="guide-page">
      <div className="mx-auto max-w-lg">
        <div className="mb-5 flex items-center gap-2 text-slate-500">
          <span className="flex h-7 w-7 items-center justify-center rounded-md bg-blue-600 text-white"><RouteIcon size={14} /></span>
          <span className="text-sm font-semibold">Guide Map Creator</span>
        </div>
        {!guide && !error && <div className="flex justify-center py-16"><Loader2 className="h-8 w-8 animate-spin text-blue-600" /></div>}
        {error && (
          <div className="rounded-lg border border-slate-200 bg-white p-8 text-center" data-testid="guide-error">
            <BookOpen size={28} className="mx-auto text-slate-300 mb-2" />
            <p className="text-sm text-slate-600">{error}</p>
          </div>
        )}
        {guide && (
          <div className="overflow-hidden rounded-lg border border-slate-200 bg-white shadow-sm">
            {guide.cover && <img src={guide.cover} alt="Cover" className="w-full border-b border-slate-100" data-testid="guide-cover" />}
            <div className="p-6 space-y-3">
              <h1 className="font-heading text-2xl font-extrabold text-slate-900" data-testid="guide-title">{guide.title}</h1>
              <p className="text-xs text-slate-500">by {guide.creator_name}{guide.published_at ? ` · published ${new Date(guide.published_at).toLocaleDateString()}` : ""}</p>
              {guide.description && <p className="text-sm text-slate-700 whitespace-pre-wrap" data-testid="guide-description">{guide.description}</p>}
              <div className="flex items-center gap-4 text-xs text-slate-400">
                <span className="inline-flex items-center gap-1"><Eye size={12} /> {guide.views} views</span>
                <span className="inline-flex items-center gap-1"><Download size={12} /> {guide.downloads} downloads</span>
              </div>
              <Button asChild className="w-full bg-red-600 hover:bg-red-700 text-white" data-testid="guide-download-btn">
                <a href={api.guidePdfUrl(token)} target="_blank" rel="noreferrer">
                  <BookOpen size={15} className="mr-2" /> Read / Download the guide (PDF)
                </a>
              </Button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
