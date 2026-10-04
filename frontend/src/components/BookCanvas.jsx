import React, { useEffect, useRef, useState } from "react";
import { Button } from "./ui/button";
import { Textarea } from "./ui/textarea";
import { Input } from "./ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "./ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "./ui/select";
import { Slider } from "./ui/slider";
import { toast } from "sonner";
import {
  ChevronLeft, ChevronRight, ImagePlus, Trash2, BookOpen, FileText, Map as MapIcon, BookCopy,
  Check, CornerRightDown, AlignCenterHorizontal, AlignCenterVertical, Crosshair, StretchHorizontal, Camera, QrCode, Handshake,
  List, Minus, MoveRight, Circle as CircleIcon, Square as SquareIcon, RotateCw, CopyPlus,
} from "lucide-react";
import { FONT_STACKS } from "../lib/mapTheme";
import { CaptureLibrary } from "./CaptureLibrary";
import { qrPngUrl, createTrackLink, updateTrackLink, scanUrl } from "../lib/api";

const PAGE_IN = { letter: [8.5, 11], book: [6, 9] };
const TEXT_PT = { title: 26, heading: 15, body: 9.5 };
const newId = () => Math.random().toString(36).slice(2, 10);
const DRAFT0 = { text: "", size: "body", align: "left", color: "#0F172A", bullets: false };

const bulletize = (text) => String(text || "").split("\n").map((l) => (l.trim() ? `• ${l}` : l)).join("\n");

const SHAPE_DEFAULTS = (shape, sw, sh) => {
  if (shape === "line" || shape === "arrow") return { shape, x: 0.3, y: 0.45, w: 0.35, rot: 0, color: "#0F172A", stroke_w: 2 };
  return { shape, x: 0.38, y: 0.35, w: 0.22, h: 0.22 * (sw / sh), color: "#2563EB", stroke_w: 2, fill: false };
};

function SheetEditor({ blocks, setBlocks, pageSize, font, qrOverlay }) {
  const sheetRef = useRef(null);
  const [sel, setSel] = useState(null);
  const [W, setW] = useState(600);
  const [draft, setDraft] = useState(DRAFT0);
  const [capOpen, setCapOpen] = useState(false);
  const [qrForm, setQrForm] = useState(null);
  const [qrSaving, setQrSaving] = useState(false);
  const [sw, sh] = PAGE_IN[pageSize] || PAGE_IN.book;

  useEffect(() => {
    const el = sheetRef.current;
    if (!el) return undefined;
    const ro = new ResizeObserver(() => setW(el.clientWidth));
    ro.observe(el);
    setW(el.clientWidth);
    return () => ro.disconnect();
  }, []);

  const selBlock = blocks.find((b) => b.id === sel);
  const pxPerPt = W / (sw * 72);
  const patch = (id, fields) => setBlocks((cur) => cur.map((b) => (b.id === id ? { ...b, ...fields } : b)));

  const editing = selBlock?.kind === "text" ? selBlock : null;
  const comp = editing || draft;
  const setComp = (fields) => (editing ? patch(sel, fields) : setDraft((d) => ({ ...d, ...fields })));

  const addToPage = () => {
    if (!draft.text.trim()) return;
    const b = { id: newId(), kind: "text", x: 0.1, y: 0.1, w: 0.8, ...draft };
    setBlocks((cur) => [...cur, b]);
    setDraft(DRAFT0);
    setSel(b.id);
  };

  const addShape = (shape) => {
    const b = { id: newId(), kind: "shape", ...SHAPE_DEFAULTS(shape, sw, sh) };
    setBlocks((cur) => [...cur, b]);
    setSel(b.id);
  };

  const dupe = (e, b) => {
    e.preventDefault();
    e.stopPropagation();
    const nb = { ...b, id: newId(), x: Math.min(0.9, b.x + 0.04), y: Math.min(0.92, b.y + 0.04) };
    setBlocks((cur) => [...cur, nb]);
    setSel(nb.id);
  };

  const startDrag = (e, b) => {
    e.preventDefault();
    e.stopPropagation();
    setSel(b.id);
    const rect = sheetRef.current.getBoundingClientRect();
    const start = { mx: e.clientX, my: e.clientY, x: b.x, y: b.y };
    const onMove = (ev) => {
      const nx = Math.max(0, Math.min(0.95, start.x + (ev.clientX - start.mx) / rect.width));
      const ny = Math.max(0, Math.min(0.96, start.y + (ev.clientY - start.my) / rect.height));
      patch(b.id, { x: Math.round(nx * 1000) / 1000, y: Math.round(ny * 1000) / 1000 });
    };
    const onUp = () => window.removeEventListener("pointermove", onMove);
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp, { once: true });
  };

  const addImage = (file) => {
    const img = new Image();
    img.onload = () => {
      const scale = Math.min(1, 1400 / img.width);
      const cw = Math.round(img.width * scale);
      const ch = Math.round(img.height * scale);
      const cv = document.createElement("canvas");
      cv.width = cw;
      cv.height = ch;
      cv.getContext("2d").drawImage(img, 0, 0, cw, ch);
      const data = cv.toDataURL("image/jpeg", 0.85);
      const w = 0.5;
      const ar = ch / cw;
      const b = { id: newId(), kind: "image", x: 0.25, y: 0.2, w, h: w * ar * (sw / sh), ar, data };
      setBlocks((cur) => [...cur, b]);
      setSel(b.id);
      URL.revokeObjectURL(img.src);
    };
    img.src = URL.createObjectURL(file);
  };

  const measuredH = () => {
    if (selBlock?.h != null) return selBlock.h;
    const el = sheetRef.current?.querySelector(`[data-testid="block-${sel}"]`);
    if (el && sheetRef.current?.clientHeight) return el.offsetHeight / sheetRef.current.clientHeight;
    return 0.1;
  };
  const centerH = () => ({ x: Math.max(0, Math.round(((1 - (selBlock.w || 0.5)) / 2) * 1000) / 1000) });
  const centerV = () => ({ y: Math.max(0, Math.round(((1 - measuredH()) / 2) * 1000) / 1000) });
  const fullWidth = () =>
    selBlock.kind === "image"
      ? { x: 0.05, w: 0.9, h: 0.9 * (selBlock.ar || 0.7) * (sw / sh) }
      : { x: 0.05, w: 0.9 };

  const presetBtn = "h-8 w-8 inline-flex items-center justify-center rounded-md border border-slate-300 text-slate-600 hover:border-blue-400 hover:text-blue-700 transition-colors";

  return (
    <div className="space-y-3">
      <div className="rounded-md border border-slate-200 bg-white p-2.5 shadow-sm space-y-2" data-testid="text-composer">
        <Textarea
          data-testid="composer-text-input"
          rows={3}
          className="bg-white text-sm"
          placeholder={editing ? "Editing the selected text — changes appear live on the page" : "Write your text here, pick a style, then Add to Page…"}
          value={comp.text}
          onChange={(e) => setComp({ text: e.target.value })}
        />
        <div className="flex flex-wrap items-center gap-2">
          <Select value={comp.size} onValueChange={(v) => setComp({ size: v })}>
            <SelectTrigger className="h-8 w-28 text-xs" data-testid="block-size-select"><SelectValue /></SelectTrigger>
            <SelectContent className="bg-white">
              <SelectItem value="title">Title</SelectItem>
              <SelectItem value="heading">Heading</SelectItem>
              <SelectItem value="body">Body</SelectItem>
            </SelectContent>
          </Select>
          <Select value={comp.align || "left"} onValueChange={(v) => setComp({ align: v })}>
            <SelectTrigger className="h-8 w-24 text-xs" data-testid="block-align-select"><SelectValue /></SelectTrigger>
            <SelectContent className="bg-white">
              <SelectItem value="left">Left</SelectItem>
              <SelectItem value="center">Center</SelectItem>
            </SelectContent>
          </Select>
          <input type="color" data-testid="block-color-input" className="h-7 w-9 cursor-pointer rounded border border-slate-200 p-0.5"
            value={comp.color || "#0F172A"} onChange={(e) => setComp({ color: e.target.value })} />
          <button type="button" data-testid="bullets-toggle" title="Bullet list"
            className={`h-8 w-8 inline-flex items-center justify-center rounded-md border transition-colors ${
              comp.bullets ? "border-blue-500 bg-blue-50 text-blue-700" : "border-slate-300 text-slate-500 hover:border-slate-400"
            }`}
            onClick={() => setComp({ bullets: !comp.bullets })}>
            <List size={14} />
          </button>
          <div className="flex-1" />
          <Button variant="outline" size="sm" className="text-xs" data-testid="add-image-btn"
            onClick={() => document.getElementById("book-image-file").click()}>
            <ImagePlus size={13} className="mr-1" /> Add image
          </Button>
          <Button variant="outline" size="sm" className="text-xs border-violet-300 text-violet-700 hover:bg-violet-50"
            data-testid="insert-capture-btn" onClick={() => setCapOpen(true)}>
            <Camera size={13} className="mr-1" /> Map capture
          </Button>
          <Button variant="outline" size="sm" className="text-xs border-blue-300 text-blue-700 hover:bg-blue-50"
            data-testid="add-qr-btn" onClick={() => setQrForm({ url: "", caption: "" })}>
            <QrCode size={13} className="mr-1" /> Add QR
          </Button>
          {editing ? (
            <Button size="sm" variant="outline" className="text-xs border-emerald-300 text-emerald-700 hover:bg-emerald-50"
              data-testid="composer-save-btn" onClick={() => setSel(null)}>
              <Check size={13} className="mr-1" /> Done
            </Button>
          ) : (
            <Button size="sm" className="text-xs bg-blue-600 hover:bg-blue-700 text-white"
              data-testid="composer-save-btn" disabled={!draft.text.trim()} onClick={addToPage}>
              <CornerRightDown size={13} className="mr-1" /> Add to Page
            </Button>
          )}
        </div>
        <input id="book-image-file" data-testid="book-image-file" type="file" accept="image/*" className="hidden"
          onChange={(e) => { if (e.target.files?.[0]) addImage(e.target.files[0]); e.target.value = ""; }} />
        <div className="flex flex-wrap items-center gap-1.5 border-t border-slate-100 pt-2">
          <span className="text-[11px] font-semibold text-slate-500">Insert:</span>
          {[["line", "Line", Minus], ["arrow", "Arrow", MoveRight], ["circle", "Circle", CircleIcon], ["rect", "Square", SquareIcon]].map(([s, label, Icon]) => (
            <button key={s} type="button" data-testid={`insert-${s}-btn`}
              className="inline-flex items-center gap-1 rounded-md border border-slate-300 px-2 py-1 text-xs text-slate-600 hover:border-blue-400 hover:text-blue-700 transition-colors"
              onClick={() => addShape(s)}>
              <Icon size={13} /> {label}
            </button>
          ))}
          <span className="text-[10px] text-slate-400 ml-auto hidden sm:inline">Tip: right-click any element to duplicate it</span>
        </div>
      </div>

      <CaptureLibrary open={capOpen} onClose={() => setCapOpen(false)}
        onPick={(cap) => {
          const w = 0.7;
          const ar = cap.ar || 0.67;
          const b = { id: newId(), kind: "image", x: 0.15, y: 0.12, w, h: w * ar * (sw / sh), ar, data: cap.data };
          setBlocks((cur) => [...cur, b]);
          setSel(b.id);
          setCapOpen(false);
        }} />

      <Dialog open={!!qrForm} onOpenChange={(v) => { if (!v) setQrForm(null); }}>
        <DialogContent className="bg-white max-w-md" data-testid="qr-block-dialog">
          <DialogHeader>
            <DialogTitle className="font-heading">{qrForm?.id ? "Edit QR code" : "Add a QR code"}</DialogTitle>
          </DialogHeader>
          <div className="space-y-3">
            <div className="space-y-1">
              <p className="text-xs font-semibold text-slate-600">Link (where scanning takes people)</p>
              <Input data-testid="qr-block-url-input" placeholder="https://joes-diner.com"
                value={qrForm?.url || ""} onChange={(e) => setQrForm((f) => ({ ...f, url: e.target.value }))} />
            </div>
            <div className="space-y-1">
              <p className="text-xs font-semibold text-slate-600">Caption under the code (optional)</p>
              <Input data-testid="qr-block-caption-input" placeholder="Scan for Joe's Diner — 2 blocks ahead"
                value={qrForm?.caption || ""} onChange={(e) => setQrForm((f) => ({ ...f, caption: e.target.value }))} />
            </div>
            <div className="flex items-center gap-2">
              <div className="space-y-1 flex-1">
                <p className="text-xs font-semibold text-slate-600">Brand color</p>
                <div className="flex items-center gap-2">
                  <input type="color" data-testid="qr-color-input" className="h-8 w-10 cursor-pointer rounded border border-slate-200 p-0.5"
                    value={qrForm?.qr_color || "#000000"} onChange={(e) => setQrForm((f) => ({ ...f, qr_color: e.target.value }))} />
                  <span className="text-[10px] text-slate-400">Too-light colors are auto-darkened so the code stays scannable</span>
                </div>
              </div>
            </div>
            {(qrForm?.url || "").trim() && (
              <div className="flex justify-center">
                <div className="rounded-lg border border-slate-300 bg-white p-2 w-28">
                  <img src={qrPngUrl(qrForm.url.trim(), qrForm?.qr_color)} alt="QR preview" className="w-full" />
                  {(qrForm?.caption || "").trim() && <p className="text-center text-[9px] text-slate-500 leading-tight mt-0.5">{qrForm.caption}</p>}
                </div>
              </div>
            )}
            <label className="flex items-start gap-2 text-xs text-slate-600 cursor-pointer select-none rounded-md border border-slate-200 bg-slate-50 px-2.5 py-2" data-testid="qr-track-toggle">
              <input type="checkbox" className="accent-blue-600 mt-0.5" checked={!!qrForm?.tracked}
                onChange={(e) => setQrForm((f) => ({ ...f, tracked: e.target.checked }))} />
              <span>
                <span className="font-semibold">Track scans</span> — routes scans through a counter first, so you can
                show the sponsor exactly how many people scanned their code (see "QR scan stats" in the Guide Book panel).
              </span>
            </label>
            <Button className="w-full bg-blue-600 hover:bg-blue-700 text-white" data-testid="qr-block-save-btn"
              disabled={!(qrForm?.url || "").trim() || qrSaving}
              onClick={async () => {
                const url = qrForm.url.trim();
                const caption = (qrForm.caption || "").trim();
                let fields = { url, caption, target_url: null, track_id: null, qr_color: qrForm.qr_color || "#000000" };
                if (qrForm.tracked) {
                  setQrSaving(true);
                  try {
                    const label = caption || url.replace(/^https?:\/\//, "").split("/")[0];
                    let tid = qrForm.track_id;
                    if (tid) await updateTrackLink(tid, { url, label });
                    else tid = (await createTrackLink({ url, label })).id;
                    fields = { url: scanUrl(tid), caption, target_url: url, track_id: tid, qr_color: qrForm.qr_color || "#000000" };
                  } catch (e) {
                    toast.error("Could not create the tracking link", { description: e.response?.data?.detail || e.message });
                    setQrSaving(false);
                    return;
                  }
                  setQrSaving(false);
                }
                if (qrForm.id) {
                  patch(qrForm.id, fields);
                } else {
                  const b = { id: newId(), kind: "qr", x: 0.37, y: 0.3, w: 0.22, ...fields };
                  setBlocks((cur) => [...cur, b]);
                  setSel(b.id);
                }
                setQrForm(null);
              }}>
              {qrForm?.id ? "Save changes" : "Place on page"}
            </Button>
            <p className="text-[11px] text-slate-400">Perfect for sponsors — a quiet ad that only speaks when someone scans it. Place as many as you like, each with its own link.</p>
          </div>
        </DialogContent>
      </Dialog>

      {selBlock && (
        <div className="flex flex-wrap items-center gap-2 rounded-md border border-blue-200 bg-blue-50/50 p-2 shadow-sm" data-testid="selection-toolbar">
          <span className="text-[11px] font-semibold text-slate-600">{selBlock.kind === "image" ? "Image" : selBlock.kind === "qr" ? "QR code" : selBlock.kind === "shape" ? ({ line: "Line", arrow: "Arrow", circle: "Circle", rect: "Square" }[selBlock.shape] || "Shape") : "Text"} selected — drag it, or:</span>
          <button type="button" className={presetBtn} title="Center horizontally" data-testid="center-h-btn"
            onClick={() => patch(sel, centerH())}><AlignCenterHorizontal size={15} /></button>
          <button type="button" className={presetBtn} title="Center vertically" data-testid="center-v-btn"
            onClick={() => patch(sel, centerV())}><AlignCenterVertical size={15} /></button>
          <button type="button" className={presetBtn} title="Center on page" data-testid="center-page-btn"
            onClick={() => patch(sel, { ...centerH(), ...centerV() })}><Crosshair size={15} /></button>
          <button type="button" className={presetBtn} title="Full width" data-testid="full-width-btn"
            onClick={() => patch(sel, fullWidth())}><StretchHorizontal size={15} /></button>
          <div className="flex items-center gap-1.5 w-36">
            <span className="text-[10px] text-slate-500">W</span>
            <Slider data-testid="block-width-slider" value={[Math.round((selBlock.w || 0.5) * 100)]} min={10} max={95} step={1}
              onValueChange={([v]) => {
                const w = v / 100;
                patch(sel, selBlock.kind === "image" ? { w, h: w * (selBlock.ar || 0.7) * (sw / sh) } : { w });
              }} />
          </div>
          {selBlock.kind === "qr" && (
            <button type="button" className="text-xs font-semibold text-blue-700 hover:underline" data-testid="edit-qr-btn"
              onClick={() => setQrForm({ id: sel, url: selBlock.target_url || selBlock.url || "", caption: selBlock.caption || "", tracked: !!selBlock.track_id, track_id: selBlock.track_id || null, qr_color: selBlock.qr_color || "#000000" })}>
              Edit URL / caption
            </button>
          )}
          {selBlock.kind === "shape" && (
            <>
              <input type="color" data-testid="shape-color-input" className="h-7 w-9 cursor-pointer rounded border border-slate-200 p-0.5"
                value={selBlock.color || "#0F172A"} onChange={(e) => patch(sel, { color: e.target.value })} />
              <div className="flex items-center gap-1.5 w-24" title="Line thickness">
                <span className="text-[10px] text-slate-500">T</span>
                <Slider data-testid="shape-stroke-slider" value={[selBlock.stroke_w || 2]} min={1} max={10} step={0.5}
                  onValueChange={([v]) => patch(sel, { stroke_w: v })} />
              </div>
              {(selBlock.shape === "circle" || selBlock.shape === "rect") && (
                <>
                  <div className="flex items-center gap-1.5 w-24" title="Height">
                    <span className="text-[10px] text-slate-500">H</span>
                    <Slider data-testid="shape-height-slider" value={[Math.round((selBlock.h || 0.2) * 100)]} min={3} max={90} step={1}
                      onValueChange={([v]) => patch(sel, { h: v / 100 })} />
                  </div>
                  <label className="flex items-center gap-1 text-[11px] text-slate-600 cursor-pointer select-none" data-testid="shape-fill-toggle">
                    <input type="checkbox" className="accent-blue-600" checked={!!selBlock.fill}
                      onChange={(e) => patch(sel, { fill: e.target.checked })} /> Fill
                  </label>
                </>
              )}
              {(selBlock.shape === "line" || selBlock.shape === "arrow") && (
                <button type="button" className={presetBtn} title="Rotate 90°" data-testid="shape-rotate-btn"
                  onClick={() => patch(sel, { rot: ((selBlock.rot || 0) + 90) % 360 })}>
                  <RotateCw size={15} />
                </button>
              )}
            </>
          )}
          <button type="button" className={presetBtn} title="Duplicate" data-testid="block-duplicate-btn"
            onClick={(e) => dupe(e, selBlock)}>
            <CopyPlus size={15} />
          </button>
          <div className="flex-1" />
          <button type="button" className="text-slate-400 hover:text-red-600" title="Delete element" data-testid="block-delete-btn"
            onClick={() => { setBlocks((cur) => cur.filter((b) => b.id !== sel)); setSel(null); }}>
            <Trash2 size={15} />
          </button>
        </div>
      )}

      <div
        ref={sheetRef}
        data-testid="book-sheet"
        className="relative mx-auto bg-white shadow-md border border-slate-300 select-none"
        style={{ width: "100%", maxWidth: 620, aspectRatio: `${sw} / ${sh}`, fontFamily: FONT_STACKS[font] || FONT_STACKS.serif }}
        onPointerDown={() => setSel(null)}
      >
        {blocks.length === 0 && (
          <p className="absolute inset-0 flex items-center justify-center text-xs text-slate-300 pointer-events-none px-8 text-center">
            Blank page — write text above and "Add to Page", or add an image
          </p>
        )}
        {blocks.map((b) => {
          const common = { left: `${b.x * 100}%`, top: `${b.y * 100}%`, width: `${b.w * 100}%` };
          const ring = sel === b.id ? "ring-2 ring-blue-500 ring-offset-1" : "hover:ring-1 hover:ring-blue-300";
          if (b.kind === "shape") {
            const stroke = Math.max(1, (b.stroke_w || 2) * pxPerPt);
            const isLin = b.shape === "line" || b.shape === "arrow";
            const sheetH = W * (sh / sw);
            const hFrac = isLin ? Math.max(0.028, ((b.stroke_w || 2) * 2.5) / (sh * 72)) : (b.h || 0.2);
            const pw = Math.max(4, b.w * W);
            const ph = Math.max(4, hFrac * sheetH);
            const col = b.color || "#0F172A";
            const ah = Math.max(6, stroke * 3.5);
            return (
              <div key={b.id} data-testid={`block-${b.id}`}
                className={`absolute cursor-grab ${ring}`}
                style={{ ...common, height: `${hFrac * 100}%`, transform: b.rot ? `rotate(${b.rot}deg)` : undefined }}
                onPointerDown={(e) => startDrag(e, b)} onContextMenu={(e) => dupe(e, b)}>
                <svg width={pw} height={ph} style={{ display: "block", overflow: "visible" }}>
                  {b.shape === "line" && <line x1={stroke / 2} y1={ph / 2} x2={pw - stroke / 2} y2={ph / 2} stroke={col} strokeWidth={stroke} strokeLinecap="round" />}
                  {b.shape === "arrow" && (
                    <>
                      <line x1={stroke / 2} y1={ph / 2} x2={pw - ah} y2={ph / 2} stroke={col} strokeWidth={stroke} strokeLinecap="round" />
                      <polygon points={`${pw},${ph / 2} ${pw - ah},${ph / 2 - ah * 0.6} ${pw - ah},${ph / 2 + ah * 0.6}`} fill={col} />
                    </>
                  )}
                  {b.shape === "circle" && <ellipse cx={pw / 2} cy={ph / 2} rx={Math.max(2, pw / 2 - stroke / 2)} ry={Math.max(2, ph / 2 - stroke / 2)} fill={b.fill ? col : "none"} stroke={col} strokeWidth={stroke} />}
                  {b.shape === "rect" && <rect x={stroke / 2} y={stroke / 2} width={Math.max(2, pw - stroke)} height={Math.max(2, ph - stroke)} fill={b.fill ? col : "none"} stroke={col} strokeWidth={stroke} />}
                </svg>
              </div>
            );
          }
          if (b.kind === "qr") {
            return (
              <div key={b.id} data-testid={`block-${b.id}`}
                className={`absolute cursor-grab rounded-lg border border-slate-300 bg-white ${ring}`}
                style={{ ...common, padding: Math.max(3, b.w * W * 0.06) }}
                onPointerDown={(e) => startDrag(e, b)} onContextMenu={(e) => dupe(e, b)}>
                <img src={qrPngUrl(b.url || " ", b.qr_color)} alt="QR" draggable={false} className="w-full pointer-events-none" />
                {(b.caption || "").trim() && (
                  <p className="text-center pointer-events-none" style={{ fontSize: Math.max(6, 7.5 * pxPerPt), lineHeight: 1.25, color: "#475569" }}>
                    {b.caption}
                  </p>
                )}
              </div>
            );
          }
          if (b.kind === "image") {
            return (
              <img key={b.id} src={b.data} alt="" draggable={false} data-testid={`block-${b.id}`}
                className={`absolute cursor-grab object-fill ${ring}`}
                style={{ ...common, height: `${b.h * 100}%` }}
                onPointerDown={(e) => startDrag(e, b)} onContextMenu={(e) => dupe(e, b)} />
            );
          }
          return (
            <div key={b.id} data-testid={`block-${b.id}`}
              className={`absolute cursor-grab whitespace-pre-wrap ${ring}`}
              style={{
                ...common,
                fontSize: TEXT_PT[b.size || "body"] * pxPerPt,
                lineHeight: 1.35,
                color: b.color || "#0F172A",
                textAlign: b.align || "left",
                fontWeight: b.size === "title" ? 700 : 400,
              }}
              onPointerDown={(e) => startDrag(e, b)} onContextMenu={(e) => dupe(e, b)}>
              {b.bullets ? bulletize(b.text) : b.text}
            </div>
          );
        })}
        {qrOverlay && (() => {
          const wPct = (64.8 / (sw * 72)) * 100;
          const mx = (18 / (sw * 72)) * 100;
          const my = (18 / (sh * 72)) * 100;
          const c = qrOverlay.corner || "br";
          const pos = {
            [c.includes("l") ? "left" : "right"]: `${mx}%`,
            [c.startsWith("t") ? "top" : "bottom"]: `${my}%`,
          };
          return (
            <img src={qrPngUrl(qrOverlay.url)} alt="QR" data-testid="qr-overlay"
              className="absolute pointer-events-none" style={{ width: `${wPct}%`, ...pos }} />
          );
        })()}
      </div>
    </div>
  );
}

export const BookCanvas = ({ bookState, projects }) => {
  const { book, cursor, choosing, curPage, setBlocks, setMapProject, prev, next, addPage } = bookState;

  if (!book) {
    return (
      <div className="h-full flex flex-col items-center justify-center text-center gap-4" data-testid="book-empty-state">
        <div className="h-16 w-16 rounded-full bg-white border border-slate-200 flex items-center justify-center text-blue-600 shadow-sm">
          <BookOpen size={28} />
        </div>
        <div className="max-w-md space-y-2">
          <h2 className="font-heading text-lg font-bold text-slate-800">Author a complete guide book</h2>
          <p className="text-sm text-slate-500">
            Create a book on the left, then build it page by page: front cover, text & photo pages, your saved maps, and a back cover — exported as one print-ready PDF.
          </p>
        </div>
      </div>
    );
  }

  const posLabel = choosing ? "New page"
    : cursor === "front" ? "Front Cover"
    : cursor === "back" ? "Back Cover"
    : `Page ${cursor + 1} of ${book.pages.length}`;

  return (
    <div className="mx-auto max-w-3xl space-y-3" data-testid="book-canvas">
      <div className="flex items-center justify-between rounded-md border border-slate-200 bg-white px-3 py-2 shadow-sm">
        <Button variant="outline" size="sm" data-testid="book-prev-btn" disabled={cursor === "front" && !choosing} onClick={prev}>
          <ChevronLeft size={15} />
        </Button>
        <span className="text-sm font-semibold text-slate-800" data-testid="book-position-label">{posLabel}</span>
        {cursor === "back" && !choosing ? (
          <span className="text-xs text-emerald-600 font-medium" data-testid="book-finished-hint">End of book — export on the left</span>
        ) : (
          <Button size="sm" className="bg-blue-600 hover:bg-blue-700 text-white" data-testid="book-next-btn" disabled={choosing} onClick={next}>
            Save & Next <ChevronRight size={15} className="ml-1" />
          </Button>
        )}
      </div>

      {choosing && (
        <div className="rounded-md border border-slate-200 bg-white p-8 shadow-sm space-y-4" data-testid="page-type-chooser">
          <h3 className="text-center font-heading font-bold text-slate-800">What goes on page {book.pages.length + 1}?</h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <button data-testid="choose-text-page" onClick={() => addPage("text")}
              className="rounded-lg border border-slate-300 p-5 text-center hover:border-blue-400 hover:bg-blue-50 transition-colors">
              <FileText size={26} className="mx-auto text-slate-500 mb-2" />
              <p className="text-sm font-semibold text-slate-800">Text & Images</p>
              <p className="text-[11px] text-slate-500">Stories, tips, photos — free layout</p>
            </button>
            <button data-testid="choose-map-page" onClick={() => addPage("map")}
              className="rounded-lg border border-slate-300 p-5 text-center hover:border-emerald-400 hover:bg-emerald-50 transition-colors">
              <MapIcon size={26} className="mx-auto text-emerald-600 mb-2" />
              <p className="text-sm font-semibold text-slate-800">Map</p>
              <p className="text-[11px] text-slate-500">Insert one of your saved map projects</p>
            </button>
            <button data-testid="choose-sponsors-page" onClick={() => addPage("sponsors")}
              className="rounded-lg border border-slate-300 p-5 text-center hover:border-blue-400 hover:bg-blue-50 transition-colors">
              <Handshake size={26} className="mx-auto text-blue-600 mb-2" />
              <p className="text-sm font-semibold text-slate-800">Sponsor Index</p>
              <p className="text-[11px] text-slate-500">Auto-collects every sponsor QR in the book</p>
            </button>
            <button data-testid="choose-back-cover" onClick={() => addPage("back")}
              className="rounded-lg border border-slate-300 p-5 text-center hover:border-amber-400 hover:bg-amber-50 transition-colors">
              <BookCopy size={26} className="mx-auto text-amber-600 mb-2" />
              <p className="text-sm font-semibold text-slate-800">Back Cover</p>
              <p className="text-[11px] text-slate-500">Finish the book</p>
            </button>
          </div>
        </div>
      )}

      {!choosing && curPage && curPage.type !== "map" && curPage.type !== "sponsors" && (() => {
        const qr = book.qr || {};
        const showQr = (qr.url || "").trim() &&
          ((cursor === "front" && qr.on_front) || (cursor === "back" && qr.on_back));
        return (
          <SheetEditor blocks={curPage.blocks || []} setBlocks={setBlocks} pageSize={book.page_size} font={book.font}
            qrOverlay={showQr ? { url: qr.url.trim(), corner: qr.corner || "br" } : null} />
        );
      })()}

      {!choosing && curPage && curPage.type === "sponsors" && (() => {
        const entries = [];
        const scan = (blocks, label) => (blocks || []).forEach((b) => {
          if (b.kind === "qr" && (b.url || "").trim()) {
            entries.push({ url: b.url, caption: (b.caption || "").trim(), target: b.target_url || b.url, page: label, color: b.qr_color });
          }
        });
        scan(book.front_cover?.blocks, "Cover");
        book.pages.forEach((p, i) => scan(p.blocks, `Page ${i + 1}`));
        scan(book.back_cover?.blocks, "Back cover");
        const hostOf = (u) => { try { return new URL(u).hostname; } catch { return u; } };
        const [sw, sh] = PAGE_IN[book.page_size] || PAGE_IN.book;
        return (
          <div className="relative mx-auto bg-white shadow-md border border-slate-300 p-8"
            style={{ width: "100%", maxWidth: 620, aspectRatio: `${sw} / ${sh}`, fontFamily: FONT_STACKS[book.font] || FONT_STACKS.serif }}
            data-testid="sponsors-page-preview">
            <h3 className="text-center text-xl font-bold text-slate-900">Our Sponsors</h3>
            <p className="text-center text-[11px] text-slate-500 mt-1 mb-4">Scan a code to visit — they help keep this guide going.</p>
            {entries.length === 0 && (
              <p className="text-center text-xs text-slate-400 mt-10" data-testid="sponsors-empty-note">
                No sponsor QR codes in this book yet — add some with "Add QR" on any text page or cover, and they'll list here automatically.
              </p>
            )}
            <div className="space-y-2 overflow-hidden">
              {entries.slice(0, 10).map((e, i) => (
                <div key={i} className="flex items-center gap-3 border-b border-slate-100 pb-2" data-testid={`sponsor-entry-${i}`}>
                  <img src={qrPngUrl(e.url, e.color)} alt="QR" className="h-12 w-12 shrink-0" />
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-slate-800">{e.caption || hostOf(e.target)}</p>
                    <p className="truncate text-[10px] text-slate-500">{hostOf(e.target)} · {e.page}</p>
                  </div>
                </div>
              ))}
            </div>
            {entries.length > 10 && <p className="text-center text-[10px] text-slate-400 mt-2">+ {entries.length - 10} more in the printed index</p>}
            <p className="absolute bottom-2 left-0 right-0 text-center text-[10px] text-blue-500">Auto-generated — updates itself as you add or remove sponsor QRs</p>
          </div>
        );
      })()}

      {!choosing && curPage && curPage.type === "map" && (
        <div className="rounded-md border border-slate-200 bg-white p-8 shadow-sm space-y-4 text-center" data-testid="map-page-editor">
          <MapIcon size={30} className="mx-auto text-emerald-600" />
          <h3 className="font-heading font-bold text-slate-800">Map page</h3>
          <p className="text-xs text-slate-500 max-w-sm mx-auto">
            Choose a saved map project. On export, its fully rendered map page(s) are inserted here — strip maps with multiple pages insert them all.
          </p>
          <div className="max-w-xs mx-auto">
            <Select value={curPage.project_id || ""} onValueChange={setMapProject}>
              <SelectTrigger data-testid="map-project-select"><SelectValue placeholder="Pick a saved project…" /></SelectTrigger>
              <SelectContent className="bg-white">
                {projects.map((p) => (
                  <SelectItem key={p.id} value={p.id}>{p.name} ({p.type === "area" ? "area map" : "strip map"})</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          {curPage.project_id && (
            <p className="text-xs text-emerald-700 font-medium" data-testid="map-page-chosen">
              ✓ {projects.find((p) => p.id === curPage.project_id)?.name || "Selected project"} will print here
            </p>
          )}
          {(book.qr?.url || "").trim() && book.qr?.on_maps && (
            <p className="text-xs text-blue-600" data-testid="map-page-qr-note">
              <QrCode size={12} className="inline mr-1" />Your QR code stamps the corner of this map on export
            </p>
          )}
          {projects.length === 0 && (
            <p className="text-xs text-amber-600">No saved projects yet — build and save a strip or area map first (or load the demo pack).</p>
          )}
        </div>
      )}
    </div>
  );
};
