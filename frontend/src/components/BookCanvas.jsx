import React, { useEffect, useRef, useState } from "react";
import { Button } from "./ui/button";
import { Input } from "./ui/input";
import { Textarea } from "./ui/textarea";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "./ui/select";
import { Slider } from "./ui/slider";
import { ChevronLeft, ChevronRight, Type, ImagePlus, Trash2, BookOpen, FileText, Map as MapIcon, BookCopy } from "lucide-react";
import { FONT_STACKS } from "../lib/mapTheme";

const PAGE_IN = { letter: [8.5, 11], book: [6, 9] };
const TEXT_PT = { title: 26, heading: 15, body: 9.5 };
const newId = () => Math.random().toString(36).slice(2, 10);

function SheetEditor({ blocks, setBlocks, pageSize, font }) {
  const sheetRef = useRef(null);
  const [sel, setSel] = useState(null);
  const [W, setW] = useState(600);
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

  const addText = () => {
    const b = { id: newId(), kind: "text", x: 0.1, y: 0.1, w: 0.8, text: "New text — type in the box above", size: "body", align: "left", color: "#0F172A" };
    setBlocks((cur) => [...cur, b]);
    setSel(b.id);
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

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2 rounded-md border border-slate-200 bg-white p-2 shadow-sm" data-testid="sheet-toolbar">
        <Button variant="outline" size="sm" className="text-xs" data-testid="add-text-btn" onClick={addText}>
          <Type size={13} className="mr-1" /> Add text
        </Button>
        <Button variant="outline" size="sm" className="text-xs" data-testid="add-image-btn"
          onClick={() => document.getElementById("book-image-file").click()}>
          <ImagePlus size={13} className="mr-1" /> Add image
        </Button>
        <input id="book-image-file" data-testid="book-image-file" type="file" accept="image/*" className="hidden"
          onChange={(e) => { if (e.target.files?.[0]) addImage(e.target.files[0]); e.target.value = ""; }} />
        {selBlock && (
          <>
            <span className="mx-1 h-5 w-px bg-slate-200" />
            {selBlock.kind === "text" && (
              <>
                <Select value={selBlock.size} onValueChange={(v) => patch(sel, { size: v })}>
                  <SelectTrigger className="h-8 w-28 text-xs" data-testid="block-size-select"><SelectValue /></SelectTrigger>
                  <SelectContent className="bg-white">
                    <SelectItem value="title">Title</SelectItem>
                    <SelectItem value="heading">Heading</SelectItem>
                    <SelectItem value="body">Body</SelectItem>
                  </SelectContent>
                </Select>
                <Select value={selBlock.align || "left"} onValueChange={(v) => patch(sel, { align: v })}>
                  <SelectTrigger className="h-8 w-24 text-xs" data-testid="block-align-select"><SelectValue /></SelectTrigger>
                  <SelectContent className="bg-white">
                    <SelectItem value="left">Left</SelectItem>
                    <SelectItem value="center">Center</SelectItem>
                  </SelectContent>
                </Select>
                <input type="color" data-testid="block-color-input" className="h-7 w-9 cursor-pointer rounded border border-slate-200 p-0.5"
                  value={selBlock.color || "#0F172A"} onChange={(e) => patch(sel, { color: e.target.value })} />
              </>
            )}
            <div className="flex items-center gap-1.5 w-32">
              <span className="text-[10px] text-slate-500">W</span>
              <Slider data-testid="block-width-slider" value={[Math.round((selBlock.w || 0.5) * 100)]} min={10} max={95} step={1}
                onValueChange={([v]) => {
                  const w = v / 100;
                  patch(sel, selBlock.kind === "image" ? { w, h: w * (selBlock.ar || 0.7) * (sw / sh) } : { w });
                }} />
            </div>
            <button className="text-slate-400 hover:text-red-600" data-testid="block-delete-btn"
              onClick={() => { setBlocks((cur) => cur.filter((b) => b.id !== sel)); setSel(null); }}>
              <Trash2 size={15} />
            </button>
          </>
        )}
      </div>
      {selBlock?.kind === "text" && (
        <Textarea data-testid="block-text-input" rows={2} className="bg-white text-sm" placeholder="Type your text — it appears on the sheet live"
          value={selBlock.text} onChange={(e) => patch(sel, { text: e.target.value })} />
      )}
      <div
        ref={sheetRef}
        data-testid="book-sheet"
        className="relative mx-auto bg-white shadow-md border border-slate-300 select-none"
        style={{ width: "100%", maxWidth: 620, aspectRatio: `${sw} / ${sh}`, fontFamily: FONT_STACKS[font] || FONT_STACKS.serif }}
        onPointerDown={() => setSel(null)}
      >
        {blocks.length === 0 && (
          <p className="absolute inset-0 flex items-center justify-center text-xs text-slate-300 pointer-events-none">
            Blank page — add text or an image from the toolbar
          </p>
        )}
        {blocks.map((b) => {
          const common = {
            left: `${b.x * 100}%`,
            top: `${b.y * 100}%`,
            width: `${b.w * 100}%`,
          };
          const ring = sel === b.id ? "ring-2 ring-blue-500 ring-offset-1" : "hover:ring-1 hover:ring-blue-300";
          if (b.kind === "image") {
            return (
              <img key={b.id} src={b.data} alt="" draggable={false} data-testid={`block-${b.id}`}
                className={`absolute cursor-grab object-fill ${ring}`}
                style={{ ...common, height: `${b.h * 100}%` }}
                onPointerDown={(e) => startDrag(e, b)} />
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
              onPointerDown={(e) => startDrag(e, b)}>
              {b.text}
            </div>
          );
        })}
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
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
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
            <button data-testid="choose-back-cover" onClick={() => addPage("back")}
              className="rounded-lg border border-slate-300 p-5 text-center hover:border-amber-400 hover:bg-amber-50 transition-colors">
              <BookCopy size={26} className="mx-auto text-amber-600 mb-2" />
              <p className="text-sm font-semibold text-slate-800">Back Cover</p>
              <p className="text-[11px] text-slate-500">Finish the book</p>
            </button>
          </div>
        </div>
      )}

      {!choosing && curPage && curPage.type !== "map" && (
        <SheetEditor blocks={curPage.blocks || []} setBlocks={setBlocks} pageSize={book.page_size} font={book.font} />
      )}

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
          {projects.length === 0 && (
            <p className="text-xs text-amber-600">No saved projects yet — build and save a strip or area map first (or load the demo pack).</p>
          )}
        </div>
      )}
    </div>
  );
};
