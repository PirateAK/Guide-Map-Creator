import React, { useEffect, useState } from "react";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "./ui/dialog";
import { Button } from "./ui/button";
import { Input } from "./ui/input";
import { Label } from "./ui/label";
import { Textarea } from "./ui/textarea";
import { Trash2 } from "lucide-react";
import { ICONS } from "./MarkerEditor";
import { ICON_LABELS } from "../lib/mapTheme";

const MARKER_COLORS = ["#D97706", "#DC2626", "#2563EB", "#059669", "#7C3AED", "#DB2777", "#0D9488", "#475569"];

export const AreaMarkerEditor = ({ open, initial, onSave, onDelete, onClose }) => {
  const [form, setForm] = useState(null);
  useEffect(() => {
    if (open && initial) {
      setForm({
        id: initial.id,
        x: initial.x ?? 0.5,
        y: initial.y ?? 0.5,
        label: initial.label || "",
        icon: initial.icon || "star",
        color: initial.color || "",
        note: initial.note || "",
      });
    }
  }, [open, initial]);

  if (!form) return null;
  const isEdit = Boolean(form.id);

  return (
    <Dialog open={open} onOpenChange={(v) => !v && onClose()}>
      <DialogContent className="sm:max-w-md bg-white" data-testid="area-marker-editor-dialog">
        <DialogHeader>
          <DialogTitle className="font-heading">{isEdit ? "Edit Marker" : "New Marker"}</DialogTitle>
          <DialogDescription className="text-xs">Pick an icon, label and color for this point on the area map.</DialogDescription>
        </DialogHeader>
        <div className="space-y-4">
          <div className="grid grid-cols-4 gap-2">
            {ICONS.map(([key, Icon]) => (
              <button
                key={key}
                type="button"
                data-testid={`area-marker-icon-${key}`}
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
            <Label htmlFor="area-marker-label">Label</Label>
            <Input
              id="area-marker-label"
              data-testid="area-marker-label-input"
              value={form.label}
              placeholder={ICON_LABELS[form.icon]}
              onChange={(e) => setForm({ ...form, label: e.target.value })}
            />
          </div>
          <div className="space-y-1.5">
            <Label>Marker color</Label>
            <div className="flex items-center gap-2">
              {MARKER_COLORS.map((c) => (
                <button
                  key={c}
                  type="button"
                  data-testid={`area-marker-color-${c.replace("#", "")}`}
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
            <Label htmlFor="area-marker-note">Note (printed in NOTES box)</Label>
            <Textarea
              id="area-marker-note"
              data-testid="area-marker-note-input"
              rows={2}
              placeholder="Optional — e.g. 'Trailhead parking fills by 9am'"
              value={form.note}
              onChange={(e) => setForm({ ...form, note: e.target.value })}
            />
          </div>
          <div className="flex items-center justify-between pt-1">
            {isEdit ? (
              <Button variant="ghost" className="text-red-600 hover:text-red-700 hover:bg-red-50" data-testid="area-marker-delete-btn" onClick={() => onDelete(form.id)}>
                <Trash2 size={15} className="mr-1" /> Delete
              </Button>
            ) : (
              <span />
            )}
            <div className="flex gap-2">
              <Button variant="outline" onClick={onClose} data-testid="area-marker-cancel-btn">Cancel</Button>
              <Button className="bg-blue-600 hover:bg-blue-700 text-white" data-testid="area-marker-save-btn"
                onClick={() => onSave({ ...form, label: form.label || ICON_LABELS[form.icon] })}>
                {isEdit ? "Update Marker" : "Add Marker"}
              </Button>
            </div>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
};
