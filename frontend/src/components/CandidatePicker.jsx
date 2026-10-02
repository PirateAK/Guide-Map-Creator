import React from "react";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "./ui/dialog";
import { Route as RouteIcon } from "lucide-react";

export const CandidatePicker = ({ candidates, onPick, onClose }) => (
  <Dialog open={Boolean(candidates)} onOpenChange={(v) => !v && onClose()}>
    <DialogContent className="sm:max-w-lg bg-white" data-testid="candidate-picker-dialog">
      <DialogHeader>
        <DialogTitle className="font-heading">Multiple roads match</DialogTitle>
        <DialogDescription className="text-xs">
          Several separate roads in this area match that name. Pick the one you mean.
        </DialogDescription>
      </DialogHeader>
      <div className="space-y-2">
        {(candidates || []).map((c) => (
          <button
            key={c.index}
            data-testid={`candidate-option-${c.index}`}
            onClick={() => onPick(c.index)}
            className="w-full flex items-center gap-3 rounded-md border border-slate-200 p-3 text-left hover:border-blue-500 hover:bg-blue-50 transition-colors"
          >
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md bg-slate-100 text-slate-600">
              <RouteIcon size={17} />
            </div>
            <div className="min-w-0">
              <p className="text-sm font-semibold text-slate-800 truncate">{c.names.join(" / ") || "Unnamed segment"}</p>
              <p className="text-xs text-slate-500">
                {c.length_miles} miles · near {c.center.lat.toFixed(3)}, {c.center.lon.toFixed(3)}
              </p>
            </div>
          </button>
        ))}
      </div>
    </DialogContent>
  </Dialog>
);
