import React, { useCallback, useEffect, useState } from "react";
import "@/App.css";
import { BrowserRouter, Routes, Route, useLocation } from "react-router-dom";
import { Toaster } from "./components/ui/sonner";
import { toast } from "sonner";
import { Button } from "./components/ui/button";
import { DatabaseZap, Download, Loader2, Map as MapIcon, Printer, Route as RouteIcon, TriangleAlert, WifiOff, BookOpen, LifeBuoy } from "lucide-react";
import { ControlPanel } from "./components/ControlPanel";
import { StripCanvas } from "./components/StripCanvas";
import { MarkerEditor } from "./components/MarkerEditor";
import { CandidatePicker } from "./components/CandidatePicker";
import { AreaPanel } from "./components/AreaPanel";
import { AreaCanvas } from "./components/AreaCanvas";
import { AreaMarkerEditor } from "./components/AreaMarkerEditor";
import { OfflinePanel } from "./components/OfflinePanel";
import { BookPanel } from "./components/BookPanel";
import { BookCanvas } from "./components/BookCanvas";
import { ExplorerMap } from "./components/ExplorerMap";
import { AboutDialog } from "./components/AboutDialog";
import { useBook } from "./hooks/useBook";
import SharePage from "./pages/SharePage";
import GuidePage from "./pages/GuidePage";
import HelpPanel from "./components/HelpPanel";
import { AuthProvider } from "./context/AuthContext";
import { AuthCallback } from "./components/AuthCallback";
import { AccountMenu } from "./components/AccountMenu";
import * as api from "./lib/api";

const DEMO = { region: "Ketchikan, Alaska", road_name: "Tongass Highway", start_landmark: "Ketchikan Creek", end_landmark: "" };
const DEFAULT_SETTINGS = {
  orientation: "landscape",
  page_size: "letter",
  max_pages: 2,
  include_cover: true,
  theme: "classic",
  legend_note: "",
  page_notes: {},
  view_mode: "schematic",
  smoothing: 40,
  grade_threshold: 5,
  mile_step: "auto",
  custom_theme: {},
  font: "sans",
  zoom_boxes: [],
  toggles: { mile_markers: true, speed_limits: true, intersections: true, major_only: true, streams: true, assets: true, elevation: true, compass: true },
};
const newId = () => Math.random().toString(36).slice(2, 10);

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <AppRouter />
      </BrowserRouter>
    </AuthProvider>
  );
}

function AppRouter() {
  const location = useLocation(); // read hash from here, not window.location.hash (not reactive)
  if (location.hash?.includes("session_id=")) return <AuthCallback />;
  return (
    <Routes>
      <Route path="/share/:token" element={<SharePage />} />
      <Route path="/guide/:token" element={<GuidePage />} />
      <Route path="/*" element={<MapCreator />} />
    </Routes>
  );
}

function MapCreator() {
  const [form, setForm] = useState({ region: "", road_name: "", start_landmark: "", end_landmark: "", start_point: null, end_point: null });
  const [settings, setSettings] = useState(DEFAULT_SETTINGS);
  const [route, setRoute] = useState(null);
  const [markers, setMarkers] = useState([]);
  const [pagesData, setPagesData] = useState(null);
  const [building, setBuilding] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [printing, setPrinting] = useState(false);
  const [editor, setEditor] = useState({ open: false, initial: null });
  const [projects, setProjects] = useState([]);
  const [savingProject, setSavingProject] = useState(false);
  const [batchExporting, setBatchExporting] = useState(false);
  const [candidates, setCandidates] = useState(null);
  const [online, setOnline] = useState(navigator.onLine);
  const [mapType, setMapType] = useState("area");
  const [areaForm, setAreaForm] = useState({ region: "", mode: "downtown", query: "", radius_ft: 1320, include_buildings: false, center: null });
  const [areaData, setAreaData] = useState(null);
  const [areaMarkers, setAreaMarkers] = useState([]);
  const [areaBuilding, setAreaBuilding] = useState(false);
  const [areaEditor, setAreaEditor] = useState({ open: false, initial: null });
  const [areaProjectName, setAreaProjectName] = useState("");
  const [savingAreaProject, setSavingAreaProject] = useState(false);
  const bookState = useBook();

  useEffect(() => {
    const up = () => setOnline(true);
    const down = () => setOnline(false);
    window.addEventListener("online", up);
    window.addEventListener("offline", down);
    return () => {
      window.removeEventListener("online", up);
      window.removeEventListener("offline", down);
    };
  }, []);

  useEffect(() => {
    document.title = "Guide Map Creator";
    api.listProjects().then(setProjects).catch(() => {});
  }, []);

  const loadDemoPack = async () => {
    try {
      const r = await api.seedDemo();
      const list = await api.listProjects();
      setProjects(list);
      toast.success("Demo pack loaded", { description: `${r.projects} sample projects added — open one from the Saved Projects list.` });
    } catch (e) {
      toast.error("Could not load demo pack", { description: e.response?.data?.detail || e.message });
    }
  };

  const refreshPages = useCallback(async (routeId, s, mks) => {
    try {
      const data = await api.fetchPages({ route_id: routeId, settings: s, markers: mks });
      setPagesData(data);
      return data;
    } catch (e) {
      if (e.response?.status === 404) return null;
      toast.error("Preview failed", { description: e.response?.data?.detail || e.message });
      return null;
    }
  }, []);

  useEffect(() => {
    if (!route) return;
    const h = setTimeout(() => refreshPages(route.route_id, settings, markers), 250);
    return () => clearTimeout(h);
  }, [route, settings, markers, refreshPages]);

  const doBuild = async (f) => {
    setBuilding(true);
    try {
      const r = await api.buildRoute(f);
      if (r.candidates) {
        setCandidates({ list: r.candidates, form: f });
        return;
      }
      setRoute(r);
      setMarkers([]);
      (r.warnings || []).forEach((w) => toast.warning("Data note", { description: w, duration: 7000 }));
      toast.success(`${r.road_name} built`, { description: `${r.total_miles} miles · mile 0 at ${r.zero_label}` });
    } catch (e) {
      if (!e.response) {
        toast.error("Network problem", { description: "Couldn't reach the map engine — check your internet connection and try again.", duration: 8000 });
      } else {
        toast.error("Could not build route", { description: e.response?.data?.detail || e.message, duration: 9000 });
      }
    } finally {
      setBuilding(false);
    }
  };

  const onLoadDemo = () => {
    setForm(DEMO);
    doBuild(DEMO);
  };

  const onAddByAddress = async (query) => {
    try {
      const geo = await api.geocodePlace(query, form.region);
      const proj = await api.projectPoint(route.route_id, geo.lat, geo.lon);
      if (proj.warning) toast.warning("Far from route", { description: proj.warning, duration: 7000 });
      setEditor({
        open: true,
        initial: { mile: proj.mile, offset_miles: proj.offset_miles, mode: proj.offset_miles > 0.15 ? "offline" : "online", label: query },
      });
    } catch (e) {
      toast.error("Place not found", { description: e.response?.data?.detail || e.message });
    }
  };

  const clampMile = (m) => Math.max(route.min_mile, Math.min(route.max_mile, m));
  const onAddByMile = (mile) => setEditor({ open: true, initial: { mile: clampMile(mile) } });
  const onRouteClick = (mile) => setEditor({ open: true, initial: { mile } });
  const onEditMarker = (id) => {
    const m = markers.find((x) => x.id === id);
    if (m) setEditor({ open: true, initial: m });
  };

  const onSaveMarker = (m) => {
    if (m.id) setMarkers(markers.map((x) => (x.id === m.id ? m : x)));
    else setMarkers([...markers, { ...m, id: newId() }]);
    setEditor({ open: false, initial: null });
  };
  const onMarkerDrag = (id, mile) => {
    setMarkers((prev) => prev.map((x) => (x.id === id ? { ...x, mile } : x)));
  };
  const onDeleteMarker = (id) => {
    setMarkers(markers.filter((x) => x.id !== id));
    setEditor({ open: false, initial: null });
  };

  const placeToMarker = (p) => ({
    id: `poi-${p.id}`,
    mile: p.mile,
    label: p.name,
    icon: p.icon,
    mode: p.offset_miles > 0.08 ? "offline" : "online",
    side: p.side,
    offset_miles: p.offset_miles,
    note: p.note || "",
    color: "",
  });

  const onTogglePlace = (p, checked) => {
    const id = `poi-${p.id}`;
    if (checked) {
      setMarkers((prev) => (prev.some((m) => m.id === id) ? prev : [...prev, placeToMarker(p)]));
      toast.success(`${p.name} added`, { description: `Marker placed at mile ${Math.abs(p.mile).toFixed(1)} (${p.side} the line)` });
    } else {
      setMarkers((prev) => prev.filter((m) => m.id !== id));
    }
  };

  const onTogglePlaces = (list, checked) => {
    if (!list.length) return;
    if (checked) {
      setMarkers((prev) => {
        const have = new Set(prev.map((m) => m.id));
        return [...prev, ...list.filter((p) => !have.has(`poi-${p.id}`)).map(placeToMarker)];
      });
      toast.success(`${list.length} places added to the map`);
    } else {
      const ids = new Set(list.map((p) => `poi-${p.id}`));
      setMarkers((prev) => prev.filter((m) => !ids.has(m.id)));
      toast.info("Place markers removed");
    }
  };

  const getPdfBlob = async () => {
    if (mapType === "area") {
      return { blob: await api.exportAreaPdf({ area_id: areaData.area_id, settings, markers: areaMarkers }),
               fname: `${areaData.title.replace(/\s+/g, "_").toLowerCase()}_area_map.pdf` };
    }
    return { blob: await api.exportPdf({ route_id: route.route_id, settings, markers }),
             fname: `${route.road_name.replace(/\s+/g, "_").toLowerCase()}_guide_map.pdf` };
  };

  const onExport = async () => {
    setExporting(true);
    try {
      const { blob, fname } = await getPdfBlob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = fname;
      a.click();
      URL.revokeObjectURL(url);
      toast.success("PDF downloaded", { description: mapType === "area" ? "1 vector area page" : `${pagesData?.pages.length || ""} vector pages` });
    } catch (e) {
      toast.error("Export failed", { description: e.response?.data?.detail || e.message });
    } finally {
      setExporting(false);
    }
  };

  const onPrint = async () => {
    setPrinting(true);
    try {
      const { blob } = await getPdfBlob();
      const url = URL.createObjectURL(blob);
      const iframe = document.createElement("iframe");
      iframe.style.display = "none";
      iframe.src = url;
      document.body.appendChild(iframe);
      iframe.onload = () => {
        try {
          iframe.contentWindow.focus();
          iframe.contentWindow.print();
        } catch {
          window.open(url, "_blank");
        }
      };
      toast.info("Print dialog opening", { description: "Pick your printer (incl. large-format), paper size and scaling there. The PDF is vector — it scales losslessly." });
      setTimeout(() => URL.revokeObjectURL(url), 120000);
    } catch (e) {
      toast.error("Print failed", { description: e.response?.data?.detail || e.message });
    } finally {
      setPrinting(false);
    }
  };

  const onSaveProject = async (name) => {
    setSavingProject(true);
    try {
      const existing = projects.find((p) => p.name === name);
      const payload = { name, type: "strip", route_id: route.route_id, params: form, settings, markers };
      if (existing) await api.updateProject(existing.id, payload);
      else await api.saveProject(payload);
      setProjects(await api.listProjects());
      toast.success(existing ? "Project updated" : "Project saved");
    } catch (e) {
      toast.error("Save failed", { description: e.message });
    } finally {
      setSavingProject(false);
    }
  };

  const onLoadProject = async (p) => {
    if (p.type === "area") {
      await onLoadAreaProject(p);
      return;
    }
    setMapType("strip");
    setForm(p.params);
    setSettings({ ...DEFAULT_SETTINGS, ...p.settings, toggles: { ...DEFAULT_SETTINGS.toggles, ...(p.settings?.toggles || {}) } });
    setMarkers(p.markers || []);
    const data = await refreshPages(p.route_id, p.settings || settings, p.markers || []);
    if (data) {
      setRoute((r) => ({ ...(r || {}), route_id: p.route_id, road_name: data.road_name, zero_label: data.zero_label, min_mile: -9999, max_mile: 9999, total_miles: 0, pos_direction: "Forward", neg_direction: "Back" }));
      // rebuild silently to restore full route metadata (cached => fast)
      setBuilding(true);
      try {
        const r = await api.buildRoute(p.params);
        setRoute(r);
      } catch {
        /* keep pages view */
      } finally {
        setBuilding(false);
      }
      toast.success(`Loaded "${p.name}"`);
    } else {
      toast.info("Rebuilding route for this project…");
      await doBuild(p.params);
      setMarkers(p.markers || []);
    }
  };

  const onBatchExport = async (projectIds, title) => {
    setBatchExporting(true);
    try {
      const blob = await api.exportBatch({ project_ids: projectIds, title });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${title.replace(/\s+/g, "_").toLowerCase()}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
      toast.success("Guide book downloaded", { description: `${projectIds.length} project${projectIds.length > 1 ? "s" : ""} combined` });
    } catch (e) {
      let detail = e.message;
      if (e.response?.data instanceof Blob) {
        try { detail = JSON.parse(await e.response.data.text()).detail; } catch { /* keep */ }
      }
      toast.error("Book export failed", { description: detail, duration: 8000 });
    } finally {
      setBatchExporting(false);
    }
  };

  const onShareProject = async (p) => {
    try {
      const { token } = await api.shareProject(p.id);
      const link = `${window.location.origin}/share/${token}`;
      try {
        await navigator.clipboard.writeText(link);
        toast.success("Share link copied", { description: link, duration: 8000 });
      } catch {
        toast.info("Share link ready", { description: link, duration: 15000 });
      }
      setProjects(await api.listProjects());
    } catch (e) {
      toast.error("Could not create share link", { description: e.response?.data?.detail || e.message });
    }
  };

  const onRevokeShare = async (p) => {
    try {
      await api.revokeShare(p.id);
      setProjects(await api.listProjects());
      toast.success("Share link revoked", { description: `Old links to "${p.name}" no longer work.` });
    } catch (e) {
      toast.error("Could not revoke link", { description: e.response?.data?.detail || e.message });
    }
  };

  const onExportProjects = async () => {
    try {
      const blob = await api.exportProjects();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "guide_map_projects.json";
      a.click();
      URL.revokeObjectURL(url);
      toast.success("Backup downloaded", { description: "guide_map_projects.json — restore it on any PC" });
    } catch (e) {
      toast.error("Backup failed", { description: e.message });
    }
  };

  const onImportProjects = async (file) => {
    try {
      const payload = JSON.parse(await file.text());
      const res = await api.importProjects(payload);
      setProjects(await api.listProjects());
      toast.success("Projects restored", { description: `${res.imported} project${res.imported > 1 ? "s" : ""} imported` });
    } catch (e) {
      toast.error("Restore failed", { description: e.response?.data?.detail || "That file doesn't look like a Guide Map backup.", duration: 8000 });
    }
  };

  const onDuplicateProject = async (p) => {
    try {
      const res = await api.duplicateProject(p.id);
      setProjects(await api.listProjects());
      toast.success(`Duplicated as "${res.name}"`);
    } catch (e) {
      toast.error("Duplicate failed", { description: e.response?.data?.detail || e.message });
    }
  };

  const revRegion = async (lat, lon) => {
    try {
      const r = await api.revGeocode(lat, lon);
      return r.region || "";
    } catch {
      return "";
    }
  };

  const useAreaCenter = async (center) => {
    const region = await revRegion(center.lat, center.lon);
    setAreaForm((f) => ({ ...f, center, region: region || f.region || "Pinned location" }));
    toast.success(region ? `Center pin set — ${region}` : "Center pin set", { description: "Adjust the radius on the left, then hit Build Area Map." });
  };

  const sendPinsToStrip = async (pins) => {
    let road = "", region = "";
    try {
      const r = await api.roadAt(pins.start.lat, pins.start.lon);
      road = r.road || "";
      region = r.region || "";
    } catch { /* fall through to manual */ }
    if (!region) region = await revRegion(pins.start.lat, pins.start.lon);
    setForm((f) => ({ ...f, start_point: pins.start, end_point: pins.end || null, region: region || f.region, road_name: road || f.road_name }));
    setMapType("strip");
    if (road && region) {
      toast.success(`Found "${road}" under your pin`, {
        description: pins.end ? "Building the strip clipped between your pins…" : "Building the strip from your start pin…",
        duration: 6000,
      });
      doBuild({ region, road_name: road, start_landmark: "", end_landmark: "", start_point: pins.start, end_point: pins.end || null });
    } else {
      toast.info("Pins sent to Strip Map", { description: "Couldn't detect the road under the pin — type the road name on the left, then Build Map." });
    }
  };

  const onClearStrip = () => {
    setForm({ region: "", road_name: "", start_landmark: "", end_landmark: "", start_point: null, end_point: null });
    setRoute(null);
    setMarkers([]);
    setPagesData(null);
    setSettings(DEFAULT_SETTINGS);
    toast.info("Strip map cleared", { description: "Fresh form — build a new road or send pins from the Explorer Map." });
  };

  const doBuildArea = async () => {
    setAreaBuilding(true);    try {
      const a = await api.buildArea(areaForm);
      setAreaData(a);
      setAreaMarkers([]);
      (a.warnings || []).forEach((w) => toast.warning("Data note", { description: w, duration: 8000 }));
      toast.success(`${a.title} built`, { description: `${a.roads.length} road segments · ${a.pois.length} facilities found` });
    } catch (e) {
      if (!e.response) {
        toast.error("Network problem", { description: "Area build can take over a minute for new places — the gateway may have timed out. Try again (results get cached).", duration: 9000 });
      } else {
        toast.error("Could not build area map", { description: e.response?.data?.detail || e.message, duration: 9000 });
      }
    } finally {
      setAreaBuilding(false);
    }
  };

  const onAreaCanvasClick = (x, y) => setAreaEditor({ open: true, initial: { x, y } });
  const onEditAreaMarker = (id) => {
    const m = areaMarkers.find((mm) => mm.id === id);
    if (m) setAreaEditor({ open: true, initial: m });
  };
  const onSaveAreaMarker = (m) => {
    if (m.id) setAreaMarkers(areaMarkers.map((x) => (x.id === m.id ? m : x)));
    else setAreaMarkers([...areaMarkers, { ...m, id: newId() }]);
    setAreaEditor({ open: false, initial: null });
  };
  const onDeleteAreaMarker = (id) => {
    setAreaMarkers(areaMarkers.filter((x) => x.id !== id));
    setAreaEditor({ open: false, initial: null });
  };
  const onAreaMarkerDrag = (id, x, y) => {
    setAreaMarkers((prev) => prev.map((m) => (m.id === id ? { ...m, x, y } : m)));
  };
  const onAreaAddByAddress = async (query) => {
    try {
      const loc = await api.locateArea(areaData.area_id, query);
      if (!loc.inside) toast.warning("Outside the map", { description: "That place is outside this area — the marker was clamped to the nearest edge.", duration: 7000 });
      setAreaEditor({ open: true, initial: { x: loc.x, y: loc.y, label: query } });
    } catch (e) {
      toast.error("Place not found", { description: e.response?.data?.detail || e.message });
    }
  };

  const onToggleAreaPlace = (p, checked) => {
    const id = `poi-${p.id}`;
    if (checked) {
      setAreaMarkers((prev) => (prev.some((m) => m.id === id) ? prev : [...prev, {
        id, x: p.x, y: p.y, label: p.name, icon: p.icon, color: "", note: p.note || "",
      }]));
      toast.success(`${p.name} added to the map`);
    } else {
      setAreaMarkers((prev) => prev.filter((m) => m.id !== id));
    }
  };

  const onSaveAreaProject = async () => {
    setSavingAreaProject(true);
    try {
      const existing = projects.find((p) => p.name === areaProjectName && p.type === "area");
      const payload = { name: areaProjectName, type: "area", area_id: areaData.area_id, params: areaForm, settings, markers: areaMarkers };
      if (existing) await api.updateProject(existing.id, payload);
      else await api.saveProject(payload);
      setProjects(await api.listProjects());
      setAreaProjectName("");
      toast.success(existing ? "Area project updated" : "Area project saved");
    } catch (e) {
      toast.error("Save failed", { description: e.message });
    } finally {
      setSavingAreaProject(false);
    }
  };

  const onLoadAreaProject = async (p) => {
    try {
      const a = await api.getArea(p.area_id);
      setAreaData(a);
      setAreaMarkers(p.markers || []);
      setAreaForm({ region: p.params?.region || "", mode: p.params?.mode || "downtown", query: p.params?.query || "", radius_ft: p.params?.radius_ft || 1320, include_buildings: !!p.params?.include_buildings, center: p.params?.center || null });
      setMapType("area");
      toast.success(`Loaded "${p.name}"`);
    } catch (e) {
      toast.error("Could not load area map", { description: e.response?.data?.detail || e.message });
    }
  };

  const onDeleteProject = async (id) => {
    await api.deleteProject(id);
    setProjects(projects.filter((p) => p.id !== id));
  };

  return (
    <div className="h-screen flex flex-col bg-slate-100 text-slate-900">
      <header className="h-16 shrink-0 bg-white/90 backdrop-blur-md border-b border-slate-200 flex items-center justify-between px-5 z-30">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-md bg-blue-600 text-white">
            <RouteIcon size={19} />
          </div>
          <div>
            <h1 className="font-heading text-base font-extrabold tracking-tight leading-none">Guide Map Creator</h1>
            <div className="flex items-center gap-2">
          <AccountMenu />
              <p className="text-[11px] text-slate-500 leading-tight">Strip maps · area & trail maps · offline regions · vector PDF guide books</p>
              <AboutDialog />
            </div>
          </div>
        </div>
        <div className="flex items-center gap-3">
          {pagesData?.crowded && (
            <span className="hidden md:flex items-center gap-1.5 rounded-full bg-amber-50 border border-amber-200 px-3 py-1 text-xs text-amber-700" data-testid="crowded-nudge">
              <TriangleAlert size={13} /> Dense map — consider more pages
            </span>
          )}
          <Button
            variant="outline"
            className="border-slate-300"
            data-testid="print-button"
            disabled={(mapType === "strip" ? !route : mapType === "area" ? !areaData : true) || printing}
            onClick={onPrint}
          >
            {printing ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Printer className="mr-2 h-4 w-4" />}
            Print
          </Button>
          <Button
            className="bg-red-600 hover:bg-red-700 text-white"
            data-testid="pdf-export-button"
            disabled={(mapType === "strip" ? !route : mapType === "area" ? !areaData : true) || exporting}
            onClick={onExport}
          >
            {exporting ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Download className="mr-2 h-4 w-4" />}
            Export PDF
          </Button>
        </div>
      </header>

      <div className="flex flex-1 min-h-0 flex-col">
        {!online && (
          <div className="flex items-center justify-center gap-2 bg-amber-50 border-b border-amber-200 px-4 py-2 text-sm text-amber-800" data-testid="offline-banner">
            <WifiOff size={15} />
            You're offline — building new maps, geocoding and elevation need internet. Already-built previews and saved projects still display fine.
          </div>
        )}
      <div className="flex flex-1 min-h-0">
        <aside className="w-full lg:w-[420px] xl:w-[440px] shrink-0 border-r border-slate-200 overflow-hidden flex flex-col">
          <div className="flex shrink-0 border-b border-slate-200">
            <button
              type="button"
              data-testid="tab-area"
              onClick={() => setMapType("area")}
              className={`flex-1 flex items-center justify-center gap-1.5 py-2.5 text-sm font-semibold transition-colors ${
                mapType === "area" ? "bg-white text-blue-700 border-b-2 border-blue-600" : "bg-slate-50 text-slate-500 hover:text-slate-700"
              }`}
            >
              <MapIcon size={15} /> Area Map
            </button>
            <button
              type="button"
              data-testid="tab-strip"
              onClick={() => setMapType("strip")}
              className={`flex-1 flex items-center justify-center gap-1.5 py-2.5 text-sm font-semibold transition-colors ${
                mapType === "strip" ? "bg-white text-blue-700 border-b-2 border-blue-600" : "bg-slate-50 text-slate-500 hover:text-slate-700"
              }`}
            >
              <RouteIcon size={15} /> Strip Map
            </button>
            <button
              type="button"
              data-testid="tab-book"
              onClick={() => setMapType("book")}
              className={`flex-1 flex items-center justify-center gap-1.5 py-2.5 text-sm font-semibold transition-colors ${
                mapType === "book" ? "bg-white text-blue-700 border-b-2 border-blue-600" : "bg-slate-50 text-slate-500 hover:text-slate-700"
              }`}
            >
              <BookOpen size={15} /> Guide Book
            </button>
            <button
              type="button"
              data-testid="tab-offline"
              onClick={() => setMapType("offline")}
              className={`flex-1 flex items-center justify-center gap-1.5 py-2.5 text-sm font-semibold transition-colors ${
                mapType === "offline" ? "bg-white text-blue-700 border-b-2 border-blue-600" : "bg-slate-50 text-slate-500 hover:text-slate-700"
              }`}
            >
              <DatabaseZap size={15} /> Offline Data
            </button>
            <button
              type="button"
              data-testid="tab-help"
              title="Help & workflow guide"
              onClick={() => setMapType("help")}
              className={`flex-1 flex items-center justify-center gap-1.5 py-2.5 text-sm font-semibold transition-colors ${
                mapType === "help" ? "bg-white text-blue-700 border-b-2 border-blue-600" : "bg-slate-50 text-slate-500 hover:text-slate-700"
              }`}
            >
              <LifeBuoy size={15} /> Help
            </button>
          </div>
          <div className="flex-1 min-h-0 overflow-hidden">
          {mapType === "strip" && (
          <ControlPanel
            form={form} setForm={setForm}
            settings={settings} setSettings={setSettings}
            route={route} building={building}
            onBuild={() => doBuild(form)} onLoadDemo={onLoadDemo}
            onAddByAddress={onAddByAddress} onAddByMile={onAddByMile}
            markers={markers} onEditMarker={onEditMarker} onDeleteMarker={onDeleteMarker}
            projects={projects} onSaveProject={onSaveProject} onLoadProject={onLoadProject}
            onDeleteProject={onDeleteProject} savingProject={savingProject}
            onBatchExport={onBatchExport} batchExporting={batchExporting}
            onShareProject={onShareProject} onExportProjects={onExportProjects} onImportProjects={onImportProjects}
            onRevokeShare={onRevokeShare} onTogglePlace={onTogglePlace} onTogglePlaces={onTogglePlaces}
            onDuplicateProject={onDuplicateProject}
            onLoadDemoPack={loadDemoPack}
            onClearStrip={onClearStrip}
          />
          )}
          {mapType === "area" && (
          <AreaPanel
            areaForm={areaForm} setAreaForm={setAreaForm}
            area={areaData} building={areaBuilding} onBuild={doBuildArea}
            markers={areaMarkers} onEditMarker={onEditAreaMarker} onDeleteMarker={onDeleteAreaMarker}
            onAddByAddress={onAreaAddByAddress} onToggleAreaPlace={onToggleAreaPlace}
            settings={settings} setSettings={setSettings}
            projectName={areaProjectName} setProjectName={setAreaProjectName}
            onSaveProject={onSaveAreaProject} savingProject={savingAreaProject}
          />
          )}
          {mapType === "offline" && <OfflinePanel />}
          {mapType === "help" && (
            <div className="p-4 space-y-2">
              <div className="rounded-lg border border-slate-200 bg-white p-4 space-y-1.5">
                <p className="text-sm font-bold text-slate-800 flex items-center gap-1.5"><LifeBuoy size={15} className="text-blue-600" /> Help & workflow guide</p>
                <p className="text-xs text-slate-500">Step-by-step instructions for every part of the app are on the right — from dropping pins to selling sponsor QR placements and publishing guides online.</p>
              </div>
            </div>
          )}
          {mapType === "book" && <BookPanel bookState={bookState} />}
          </div>
        </aside>

        <main className="flex-1 overflow-auto p-4 lg:p-8">
          <div className={mapType === "area" && !areaData && !areaBuilding ? "h-full" : "hidden"} data-testid="area-empty-state">
            <ExplorerMap onUseArea={useAreaCenter} onSendToStrip={sendPinsToStrip} />
          </div>
          {mapType === "book" && <BookCanvas bookState={bookState} projects={projects} />}
          {mapType === "help" && <HelpPanel />}
          {mapType === "offline" && (
            <div className="h-full flex flex-col items-center justify-center text-center gap-4" data-testid="offline-info-state">
              <div className="h-16 w-16 rounded-full bg-white border border-slate-200 flex items-center justify-center text-blue-600 shadow-sm">
                <DatabaseZap size={28} />
              </div>
              <div className="max-w-md space-y-2">
                <h2 className="font-heading text-lg font-bold text-slate-800">Your personal map vault</h2>
                <p className="text-sm text-slate-500">
                  Pre-load a town or corridor once and this app stops depending on busy public map servers for that area.
                  Strip maps, area maps, places and elevation inside a stored region all build instantly — even with no internet.
                </p>
                <p className="text-xs text-slate-400">
                  Tip for demos: pre-load your customer's region the night before. On the desktop app the data rides along on your thumb drive.
                </p>
              </div>
            </div>
          )}
          {mapType === "area" && (
            <>
              {areaBuilding && !areaData && (
                <div className="h-full flex flex-col items-center justify-center gap-3 text-slate-500" data-testid="area-building-state">
                  <Loader2 className="h-7 w-7 animate-spin text-blue-600" />
                  <p className="text-sm">Fetching every street, trail and facility from OpenStreetMap… (can take a minute for new areas)</p>
                </div>
              )}
              {areaData && (
                <AreaCanvas
                  area={areaData}
                  settings={settings}
                  markers={areaMarkers}
                  onCanvasClick={onAreaCanvasClick}
                  onMarkerClick={onEditAreaMarker}
                  onMarkerDrag={onAreaMarkerDrag}
                />
              )}
            </>
          )}
          {mapType === "strip" && (
          <>
          {!pagesData && !building && (
            <div className="h-full flex flex-col items-center justify-center text-center gap-4" data-testid="empty-state">
              <div className="h-16 w-16 rounded-full bg-white border border-slate-200 flex items-center justify-center text-blue-600 shadow-sm">
                <RouteIcon size={28} />
              </div>
              <div>
                <h2 className="font-heading text-lg font-bold text-slate-800">No map yet</h2>
                <p className="text-sm text-slate-500 max-w-sm mt-1">
                  Enter a region, road, and start landmark on the left — or load the Tongass Highway (AK-7) demo for an instant two-page map.
                </p>
              </div>
            </div>
          )}
          {building && !pagesData && (
            <div className="h-full flex flex-col items-center justify-center gap-3 text-slate-500" data-testid="building-state">
              <Loader2 className="h-7 w-7 animate-spin text-blue-600" />
              <p className="text-sm">Geocoding, querying OpenStreetMap & stitching the road… (can take up to a minute for new areas)</p>
            </div>
          )}
          <StripCanvas
            pagesData={pagesData}
            settings={settings}
            onRouteClick={onRouteClick}
            onMarkerClick={onEditMarker}
            onMarkerDrag={onMarkerDrag}
            onPageNoteChange={(pageNum, text) =>
              setSettings((s) => ({ ...s, page_notes: { ...(s.page_notes || {}), [String(pageNum)]: text } }))
            }
          />
          </>
          )}
        </main>
      </div>
      </div>

      <CandidatePicker
        candidates={candidates?.list}
        onPick={(index) => {
          const f = { ...candidates.form, chain_index: index };
          setCandidates(null);
          doBuild(f);
        }}
        onClose={() => setCandidates(null)}
      />
      <MarkerEditor
        open={editor.open}
        initial={editor.initial}
        onSave={onSaveMarker}
        onDelete={onDeleteMarker}
        onClose={() => setEditor({ open: false, initial: null })}
      />
      <AreaMarkerEditor
        open={areaEditor.open}
        initial={areaEditor.initial}
        onSave={onSaveAreaMarker}
        onDelete={onDeleteAreaMarker}
        onClose={() => setAreaEditor({ open: false, initial: null })}
      />
      <Toaster position="bottom-right" richColors />
    </div>
  );
}
