import React, { useState } from "react";
import { Input } from "./ui/input";
import { Label } from "./ui/label";
import { Button } from "./ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "./ui/select";
import { Separator } from "./ui/separator";
import { BookOpen, Loader2, Plus, Trash2, Download, Printer, ArrowLeft, FileText, Map as MapIcon, BookCopy, QrCode, Handshake, BarChart3, Link2 } from "lucide-react";
import { toast } from "sonner";
import { qrPngUrl, publishStatus } from "../lib/api";
import { TrackStatsDialog } from "./TrackStats";
import { PublishButton } from "./PublishDialog";

const SIZE_LABELS = { book: "Guide book 6 × 9", letter: "Letter 8.5 × 11" };

export const BookPanel = ({ bookState }) => {
  const { books, book, setBook, cursor, choosing, create, open, close, remove, goto, deletePage, exportBook, exporting, setChoosing } = bookState;
  const [name, setName] = useState("");
  const [size, setSize] = useState("book");
  const [font, setFont] = useState("serif");
  const [statsOpen, setStatsOpen] = useState(false);

  if (!book) {
    return (
      <div className="flex h-full flex-col overflow-y-auto bg-white p-5 space-y-4" data-testid="book-panel">
        <div>
          <h2 className="font-heading text-lg font-bold text-slate-900 flex items-center gap-2"><BookOpen size={18} className="text-blue-600" /> Guide Books</h2>
          <p className="text-xs text-slate-500">Author complete books — covers, text pages and your saved maps — and export them print-ready.</p>
        </div>
        <div className="space-y-3 rounded-md border border-dashed border-slate-300 p-3">
          <Label className="text-xs font-semibold text-slate-600">New guide book</Label>
          <Input data-testid="book-name-input" placeholder="Book title (e.g. Ketchikan Road Guide)" value={name} onChange={(e) => setName(e.target.value)} />
          <div className="grid grid-cols-2 gap-2">
            <Select value={size} onValueChange={setSize}>
              <SelectTrigger data-testid="book-size-select"><SelectValue /></SelectTrigger>
              <SelectContent className="bg-white">
                <SelectItem value="book">Guide book 6 × 9</SelectItem>
                <SelectItem value="letter">Letter 8.5 × 11</SelectItem>
              </SelectContent>
            </Select>
            <Select value={font} onValueChange={setFont}>
              <SelectTrigger data-testid="book-font-select"><SelectValue /></SelectTrigger>
              <SelectContent className="bg-white">
                <SelectItem value="serif">Book serif</SelectItem>
                <SelectItem value="sans">Clean sans-serif</SelectItem>
                <SelectItem value="mono">Typewriter</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <Button className="w-full bg-blue-600 hover:bg-blue-700 text-white" data-testid="book-create-btn"
            disabled={!name.trim()} onClick={() => { create(name.trim(), size, font); setName(""); }}>
            <Plus className="mr-2 h-4 w-4" /> Create Book
          </Button>
        </div>
        <div className="space-y-2">
          <Label className="text-xs font-semibold text-slate-600">Your books ({books.length})</Label>
          {books.length === 0 && <p className="text-xs text-slate-400" data-testid="books-empty">No books yet — create your first above.</p>}
          {books.map((b) => (
            <div key={b.id} className="flex items-center justify-between rounded-md border border-slate-200 px-2.5 py-1.5 text-sm" data-testid={`book-row-${b.id}`}>
              <button className="text-left flex-1 hover:text-blue-700 flex items-center gap-1.5" data-testid={`book-open-${b.id}`} onClick={() => open(b.id)}>
                <BookCopy size={14} className="text-slate-400" />
                <span className="font-medium text-slate-800">{b.name}</span>
                <span className="text-xs text-slate-500">{b.n_pages} pages · {SIZE_LABELS[b.page_size] || b.page_size}</span>
              </button>
              <button className="text-slate-400 hover:text-red-600" data-testid={`book-delete-${b.id}`} onClick={() => remove(b.id)}>
                <Trash2 size={14} />
              </button>
            </div>
          ))}
        </div>
        <Button variant="outline" className="w-full border-slate-300 text-slate-700" data-testid="scan-stats-btn"
          onClick={() => setStatsOpen(true)}>
          <BarChart3 className="mr-2 h-4 w-4 text-blue-600" /> QR scan stats
        </Button>
        <TrackStatsDialog open={statsOpen} onClose={() => setStatsOpen(false)} />
      </div>
    );
  }

  const posTest = (c) => (choosing ? false : cursor === c);
  const qr = book.qr || {};
  const setQr = (fields) => setBook({ ...book, qr: { ...qr, ...fields } });
  const qrCheck = (key, label, testid) => (
    <label className="flex items-center gap-1.5 text-xs text-slate-600 cursor-pointer select-none" data-testid={testid}>
      <input type="checkbox" className="accent-blue-600" checked={!!qr[key]} onChange={(e) => setQr({ [key]: e.target.checked })} />
      {label}
    </label>
  );
  return (
    <div className="flex h-full flex-col overflow-y-auto bg-white p-5 space-y-4" data-testid="book-panel-open">
      <button className="text-xs text-slate-500 hover:text-blue-700 flex items-center gap-1 self-start" data-testid="book-close-btn" onClick={close}>
        <ArrowLeft size={13} /> All books
      </button>
      <div className="space-y-1.5">
        <Label>Book title</Label>
        <Input data-testid="book-title-edit" value={book.name} onChange={(e) => setBook({ ...book, name: e.target.value })} />
        <p className="text-[11px] text-slate-400">{SIZE_LABELS[book.page_size] || book.page_size} · autosaves as you work</p>
      </div>
      <Separator />
      <div className="space-y-1.5">
        <Label className="text-xs font-semibold text-slate-600">Page sequence</Label>
        <button data-testid="book-goto-front" onClick={() => goto("front")}
          className={`w-full rounded-md border px-2.5 py-1.5 text-left text-sm ${posTest("front") ? "border-blue-400 bg-blue-50 text-blue-800" : "border-slate-200 text-slate-700 hover:border-slate-300"}`}>
          Front Cover
        </button>
        {book.pages.map((p, i) => (
          <div key={p.id} className={`flex items-center rounded-md border px-2.5 py-1.5 text-sm ${posTest(i) ? "border-blue-400 bg-blue-50" : "border-slate-200 hover:border-slate-300"}`} data-testid={`book-page-row-${i}`}>
            <button className="flex-1 text-left flex items-center gap-1.5 text-slate-700" data-testid={`book-goto-page-${i}`} onClick={() => goto(i)}>
              {p.type === "map" ? <MapIcon size={13} className="text-emerald-600" /> : p.type === "sponsors" ? <Handshake size={13} className="text-blue-600" /> : <FileText size={13} className="text-slate-400" />}
              Page {i + 1}
              <span className="text-[10px] rounded-full bg-slate-100 px-1.5 text-slate-500">{p.type === "map" ? "map" : p.type === "sponsors" ? "sponsors" : "text"}</span>
            </button>
            <button className="text-slate-400 hover:text-red-600" data-testid={`book-page-delete-${i}`} onClick={() => deletePage(i)}>
              <Trash2 size={13} />
            </button>
          </div>
        ))}
        <button data-testid="book-add-page" onClick={() => setChoosing(true)}
          className={`w-full rounded-md border border-dashed px-2.5 py-1.5 text-left text-sm ${choosing ? "border-blue-400 bg-blue-50 text-blue-800" : "border-slate-300 text-slate-500 hover:border-slate-400"}`}>
          <Plus size={13} className="inline mr-1" /> Add page…
        </button>
        <button data-testid="book-goto-back" onClick={() => goto("back")}
          className={`w-full rounded-md border px-2.5 py-1.5 text-left text-sm ${posTest("back") ? "border-blue-400 bg-blue-50 text-blue-800" : "border-slate-200 text-slate-700 hover:border-slate-300"}`}>
          Back Cover
        </button>
      </div>
      <Separator />
      <div className="space-y-2" data-testid="qr-section">
        <Label className="text-xs font-semibold text-slate-600 flex items-center gap-1.5">
          <QrCode size={14} className="text-blue-600" /> QR code stamp
        </Label>
        <Input data-testid="qr-url-input" placeholder="https://link-to-your-digital-guide.com"
          value={qr.url || ""} onChange={(e) => setQr({ url: e.target.value })} />
        <button type="button" data-testid="use-published-link-btn"
          className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:underline"
          onClick={async () => {
            try {
              const s = await publishStatus(book.id);
              if (s.published) {
                setQr({ url: `${window.location.origin}/guide/${s.token}` });
                toast.success("QR stamp wired to your published guide", { description: "Scans now open this book's public page." });
              } else {
                toast.info("Publish this book first", { description: 'Hit "Publish online" below, then tap this again.' });
              }
            } catch {
              toast.error("Sign in required", { description: "Sign in (top right), publish the book, then try again." });
            }
          }}>
          <Link2 size={12} /> Use my published guide link
        </button>
        {(qr.url || "").trim() && (
          <>
            <div className="flex flex-wrap gap-x-4 gap-y-1.5">
              {qrCheck("on_front", "Front cover", "qr-on-front")}
              {qrCheck("on_back", "Back cover", "qr-on-back")}
              {qrCheck("on_maps", "Every map page", "qr-on-maps")}
            </div>
            <div className="flex items-center gap-2">
              <Select value={qr.corner || "br"} onValueChange={(v) => setQr({ corner: v })}>
                <SelectTrigger className="h-8 text-xs flex-1" data-testid="qr-corner-select"><SelectValue /></SelectTrigger>
                <SelectContent className="bg-white">
                  <SelectItem value="br">Bottom-right corner</SelectItem>
                  <SelectItem value="bl">Bottom-left corner</SelectItem>
                  <SelectItem value="tr">Top-right corner</SelectItem>
                  <SelectItem value="tl">Top-left corner</SelectItem>
                </SelectContent>
              </Select>
              <img src={qrPngUrl(qr.url.trim())} alt="QR preview" data-testid="qr-preview-img"
                className="h-12 w-12 rounded border border-slate-200" />
            </div>
          </>
        )}
        <p className="text-[11px] text-slate-400">Buyers scan it to reach your digital guide — stamped onto the chosen pages at export.</p>
      </div>
      <Separator />
      <div className="space-y-2">
        <Button className="w-full bg-red-600 hover:bg-red-700 text-white" data-testid="book-export-digital"
          disabled={!!exporting} onClick={() => exportBook("digital")}>
          {exporting === "digital" ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Download className="mr-2 h-4 w-4" />}
          Export PDF (digital)
        </Button>
        <Button variant="outline" className="w-full border-slate-300" data-testid="book-export-print"
          disabled={!!exporting} onClick={() => exportBook("print")}>
          {exporting === "print" ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Printer className="mr-2 h-4 w-4" />}
          Export print-ready PDF
        </Button>
        <p className="text-[11px] text-slate-400">Print-ready pads interior pages so the back cover lands on the back — hand it straight to your local printer.</p>
        <PublishButton bookId={book.id} />
        <Button variant="outline" className="w-full border-slate-300 text-slate-700" data-testid="scan-stats-btn-open"
          onClick={() => setStatsOpen(true)}>
          <BarChart3 className="mr-2 h-4 w-4 text-blue-600" /> QR scan stats
        </Button>
      </div>
      <TrackStatsDialog open={statsOpen} onClose={() => setStatsOpen(false)} />
    </div>
  );
};
