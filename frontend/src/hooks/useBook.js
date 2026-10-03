import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import * as api from "../lib/api";

const newId = () => Math.random().toString(36).slice(2, 10);
const persisted = (b) => JSON.stringify({
  name: b.name, page_size: b.page_size, font: b.font,
  front_cover: b.front_cover, back_cover: b.back_cover, pages: b.pages, qr: b.qr || {},
});

export function useBook() {
  const [books, setBooks] = useState([]);
  const [book, setBook] = useState(null);
  const [cursor, setCursor] = useState("front");
  const [choosing, setChoosing] = useState(false);
  const [exporting, setExporting] = useState(null);
  const savedRef = useRef("");
  const saveTimer = useRef(null);

  const refreshBooks = async () => {
    try { setBooks(await api.listBooks()); } catch { /* offline list */ }
  };
  useEffect(() => { refreshBooks(); }, []);

  useEffect(() => {
    if (!book) return undefined;
    const json = persisted(book);
    if (json === savedRef.current) return undefined;
    clearTimeout(saveTimer.current);
    saveTimer.current = setTimeout(async () => {
      try {
        await api.updateBook(book.id, JSON.parse(json));
        savedRef.current = json;
        refreshBooks();
      } catch (e) {
        toast.error("Could not save book", { description: e.response?.data?.detail || e.message });
      }
    }, 800);
    return () => clearTimeout(saveTimer.current);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [book]);

  const create = async (name, pageSize, font) => {
    try {
      const b = await api.createBook({ name, page_size: pageSize, font, front_cover: { blocks: [] }, back_cover: { blocks: [] }, pages: [] });
      savedRef.current = persisted(b);
      setBook(b);
      setCursor("front");
      setChoosing(false);
      refreshBooks();
      toast.success(`"${name}" created`, { description: "Start with your front cover, then Save & Next." });
    } catch (e) {
      toast.error("Could not create book", { description: e.response?.data?.detail || e.message });
    }
  };

  const open = async (id) => {
    try {
      const b = await api.getBook(id);
      savedRef.current = persisted(b);
      setBook(b);
      setCursor("front");
      setChoosing(false);
    } catch (e) {
      toast.error("Could not open book", { description: e.response?.data?.detail || e.message });
    }
  };

  const close = () => { setBook(null); setCursor("front"); setChoosing(false); };

  const remove = async (id) => {
    try {
      await api.deleteBook(id);
      if (book?.id === id) close();
      refreshBooks();
      toast.success("Book deleted");
    } catch (e) {
      toast.error("Delete failed", { description: e.response?.data?.detail || e.message });
    }
  };

  const curPage = !book ? null
    : cursor === "front" ? { type: "cover", blocks: book.front_cover?.blocks || [] }
    : cursor === "back" ? { type: "cover", blocks: book.back_cover?.blocks || [] }
    : book.pages[cursor];

  const setBlocks = (updater) => {
    setBook((bk) => {
      const cur = cursor === "front" ? bk.front_cover?.blocks || []
        : cursor === "back" ? bk.back_cover?.blocks || []
        : bk.pages[cursor]?.blocks || [];
      const blocks = typeof updater === "function" ? updater(cur) : updater;
      if (cursor === "front") return { ...bk, front_cover: { ...bk.front_cover, blocks } };
      if (cursor === "back") return { ...bk, back_cover: { ...bk.back_cover, blocks } };
      return { ...bk, pages: bk.pages.map((p, i) => (i === cursor ? { ...p, blocks } : p)) };
    });
  };

  const setMapProject = (pid) =>
    setBook((bk) => ({ ...bk, pages: bk.pages.map((p, i) => (i === cursor ? { ...p, project_id: pid } : p)) }));

  const goto = (c) => { setCursor(c); setChoosing(false); };

  const prev = () => {
    if (choosing) { setChoosing(false); setCursor(book.pages.length ? book.pages.length - 1 : "front"); return; }
    if (cursor === "back") setCursor(book.pages.length ? book.pages.length - 1 : "front");
    else if (typeof cursor === "number") setCursor(cursor === 0 ? "front" : cursor - 1);
  };

  const next = () => {
    if (cursor === "back" || choosing) return;
    if (cursor === "front") {
      if (book.pages.length) setCursor(0); else setChoosing(true);
      return;
    }
    if (cursor + 1 < book.pages.length) setCursor(cursor + 1);
    else setChoosing(true);
  };

  const addPage = (type) => {
    if (type === "back") { setChoosing(false); setCursor("back"); return; }
    const page = { id: newId(), type, blocks: [], project_id: null };
    const idx = book.pages.length;
    setBook((bk) => ({ ...bk, pages: [...bk.pages, page] }));
    setChoosing(false);
    setCursor(idx);
  };

  const deletePage = (i) => {
    setBook((bk) => ({ ...bk, pages: bk.pages.filter((_, j) => j !== i) }));
    if (cursor === i) setCursor(i === 0 ? "front" : i - 1);
    else if (typeof cursor === "number" && cursor > i) setCursor(cursor - 1);
  };

  const exportBook = async (mode) => {
    setExporting(mode);
    try {
      const blob = await api.exportBook(book.id, mode);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${book.name.replace(/\s+/g, "_").toLowerCase()}${mode === "print" ? "_print_ready" : ""}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
      toast.success(mode === "print" ? "Print-ready book PDF exported" : "Book PDF exported");
    } catch (e) {
      toast.error("Export failed", { description: e.response?.data?.detail || e.message });
    } finally {
      setExporting(null);
    }
  };

  return {
    books, book, setBook, cursor, choosing, curPage,
    create, open, close, remove, setBlocks, setMapProject,
    goto, prev, next, addPage, deletePage, exportBook, exporting, setChoosing,
  };
}
