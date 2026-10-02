import React, { useEffect, useState } from "react";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "./ui/dialog";
import { Button } from "./ui/button";
import { Input } from "./ui/input";
import { Label } from "./ui/label";
import { Switch } from "./ui/switch";
import { Textarea } from "./ui/textarea";
import { BedDouble, SquareParking, UtensilsCrossed, Mountain, Star, Info, Signpost, Fuel, Tent, Landmark, Cross, ShoppingBag, Trash2 } from "lucide-react";
import { ICON_LABELS } from "../lib/mapTheme";

const ICONS = [
  ["lodging", BedDouble],
  ["parking", SquareParking],
  ["food", UtensilsCrossed],
  ["viewpoint", Mountain],
  ["star", Star],
  ["info", Info],
  ["trailhead", Signpost],
  ["fuel", Fuel],
  ["camp", Tent],
  ["museum", Landmark],
  ["medical", Cross],
  ["shop", ShoppingBag],
];

export { ICONS };

const MARKER_COLORS = ["#D97706", "#DC2626", "#2563EB", "#059669", "#7C3AED", "#DB2777", "#0D9488", "#475569"];

export const MarkerEditor = ({ open, initial, onSave, onDelete, onClose }) => {
  const [form, setForm] = useState(null);
  useEffect(() => {
    if (open && initial) {
      setForm({
        id: initial.id,
        mile: initial.mile ?? 0,
        label: initial.label || "",
        icon: initial.icon || "star",
        mode: initial.mode || "online",
        side: initial.side || "above",
        offset_miles: initial.offset_miles ?? 0.3,
        note: initial.note || "",
        color: initial.color || "",
      });
    }
  }, [open, initial]);

  if (!form) return null;
  const isEdit = Boolean(form.id);

  return (
    <Dialog open={open} onOpenChange={(v) => !v && onClose()}>
      <DialogContent className="sm:max-w-md bg-white" data-testid="marker-editor-dialog">
        <DialogHeader>
          <DialogTitle className="font-heading">{isEdit ? "Edit Marker" : "New Marker"} · mile {Number(form.mile).toFixed(2)}</DialogTitle>
          <DialogDescription className="text-xs">Pick an icon, label and display mode for this point of interest.</DialogDescription>
        </DialogHeader>
        <div className="space-y-4">
          <div className="grid grid-cols-4 gap-2">
            {ICONS.map(([key, Icon]) => (
              <button
                key={key}
                type="button"
                data-testid={`marker-icon-${key}`}
                onClick={() => setForm({ ...form, icon: key })}
                className={`flex flex-col items-center gap-1 rounded-md border p-2 text-[10px] transition-colors ${
                  form.icon === key ? "border-blue-600 bg-blue-50 text-blue-700" : "border-slate-200 text-slate-500 hover:border-slate-300"
                }`}
              >
                <Icon size={18} />
                {ICON_LABELS[key]}
              </button>
            ))}
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="marker-label">Label</Label>
            <Input
              id="marker-label"
              data-testid="marker-label-input"
              value={form.label}
              placeholder={ICON_LABELS[form.icon]}
              onChange={(e) => setForm({ ...form, label: e.target.value })}
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1.5">
              <Label htmlFor="marker-mile">Mile position</Label>
              <Input
                id="marker-mile"
                data-testid="marker-mile-input"
                type="number"
                step="0.1"
                value={form.mile}
                onChange={(e) => setForm({ ...form, mile: parseFloat(e.target.value) || 0 })}
              />
            </div>
            <div className="space-y-1.5">
              <Label>Label side</Label>
              <div className="flex items-center gap-2 pt-1.5">
                <button
                  type="button"
                  data-testid="marker-side-above"
                  onClick={() => setForm({ ...form, side: "above" })}
                  className={`rounded-full px-3 py-1 text-xs border ${form.side === "above" ? "bg-slate-900 text-white border-slate-900" : "border-slate-300 text-slate-600"}`}
                >
                  Above
                </button>
                <button
                  type="button"
                  data-testid="marker-side-below"
                  onClick={() => setForm({ ...form, side: "below" })}
                  className={`rounded-full px-3 py-1 text-xs border ${form.side === "below" ? "bg-slate-900 text-white border-slate-900" : "border-slate-300 text-slate-600"}`}
                >
                  Below
                </button>
              </div>
            </div>
          </div>
          <div className="space-y-1.5">
            <Label>Marker color</Label>
            <div className="flex items-center gap-2">
              {MARKER_COLORS.map((c) => (
                <button
                  key={c}
                  type="button"
                  data-testid={`marker-color-${c.replace("#", "")}`}
                  onClick={() => setForm({ ...form, color: c })}
                  className={`h-6 w-6 rounded-full border-2 transition-transform ${
                    (form.color || MARKER_COLORS[0]) === c ? "border-slate-900 scale-110" : "border-transparent hover:scale-105"
                  }`}
                  style={{ backgroundColor: c }}
                  aria-label={`color ${c}`}
                />
              ))}
            </div>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="marker-note">Note (printed as numbered footnote)</Label>
            <Textarea
              id="marker-note"
              data-testid="marker-note-input"
              rows={2}
              placeholder="Optional — e.g. 'Cash only, open May–Sept'"
              value={form.note}
              onChange={(e) => setForm({ ...form, note: e.target.value })}
            />
          </div>
          <div className="flex items-center justify-between rounded-md border border-slate-200 p-3">
            <div>
              <p className="text-sm font-medium text-slate-800">Off-line (true location)</p>
              <p className="text-xs text-slate-500">Branch connector for places down a side road</p>
            </div>
            <Switch
              data-testid="marker-mode-switch"
              checked={form.mode === "offline"}
              onCheckedChange={(v) => setForm({ ...form, mode: v ? "offline" : "online" })}
            />
          </div>
          {form.mode === "offline" && (
            <div className="space-y-1.5">
              <Label htmlFor="marker-offset">Offset from route (miles)</Label>
              <Input
                id="marker-offset"
                data-testid="marker-offset-input"
                type="number"
                step="0.1"
                min="0"
                value={form.offset_miles}
                onChange={(e) => setForm({ ...form, offset_miles: parseFloat(e.target.value) || 0 })}
              />
            </div>
          )}
          <div className="flex items-center justify-between pt-1">
            {isEdit ? (
              <Button variant="ghost" className="text-red-600 hover:text-red-700 hover:bg-red-50" data-testid="marker-delete-btn" onClick={() => onDelete(form.id)}>
                <Trash2 size={15} className="mr-1" /> Delete
              </Button>
            ) : (
              <span />
            )}
            <div className="flex gap-2">
              <Button variant="outline" onClick={onClose} data-testid="marker-cancel-btn">
                Cancel
              </Button>
              <Button className="bg-blue-600 hover:bg-blue-700 text-white" data-testid="marker-save-btn" onClick={() => onSave({ ...form, label: form.label || ICON_LABELS[form.icon] })}>
                {isEdit ? "Update Marker" : "Add Marker"}
              </Button>
            </div>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
};
