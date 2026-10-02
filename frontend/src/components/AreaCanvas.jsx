import React, { useRef, useState } from "react";
import { ICON_GLYPH, getTheme } from "../lib/mapTheme";

const PAGE_IN = { letter: [8.5, 11], book: [6, 9], tabloid: [11, 17], archd: [24, 36] };
const POI_GLYPH = { restroom: "R", parking: "P", water: "W", picnic: "T", viewpoint: "V", info: "i", camp: "C", shelter: "S" };
const POI_LABELS = { restroom: "Restroom", parking: "Parking", water: "Drinking Water", picnic: "Picnic", viewpoint: "Viewpoint", info: "Info", camp: "Campground", shelter: "Shelter" };
const ROAD_STYLE = {
  major: { lw: 2.6, key: "line" },
  minor: { lw: 1.3, color: "#94A3B8" },
  service: { lw: 0.7, color: "#CBD5E1" },
  trail: { lw: 1.1, key: "asset", dash: "5,3" },
};
const FS = (pt) => pt * 1.39;

const niceScale = (widthFt) => {
  const c = [100, 200, 500, 1000, 2640, 5280, 10560].filter((L) => L / widthFt <= 0.28);
  return c.length ? c[c.length - 1] : 100;
};

export const AreaCanvas = ({ area, settings, markers, onCanvasClick, onMarkerClick, onMarkerDrag, readOnly = false }) => {
  const svgRef = useRef(null);
  const dragRef = useRef(null);
  const [drag, setDrag] = useState(null);
  if (!area) return null;

  const [sw, sh] = PAGE_IN[settings.page_size] || PAGE_IN.letter;
  const landscape = settings.orientation === "landscape";
  const W = (landscape ? sh : sw) * 100;
  const H = (landscape ? sw : sh) * 100;
  const sc = Math.max(1, Math.min(W, H) / 850);
  const C = getTheme(settings.theme, settings.custom_theme);
  const FSc = (pt) => FS(pt) * sc;
  const aspect = area.aspect || 1;

  const rx0 = 0.05 * W, rx1 = 0.95 * W, ry0 = 0.10 * H, ry1 = 0.91 * H;
  const s = Math.min((rx1 - rx0) / 1, (ry1 - ry0) / aspect);
  const ox = rx0 + (rx1 - rx0 - s) / 2;
  const oy = ry0 + (ry1 - ry0 - s * aspect) / 2;
  const XY = (x, y) => [ox + x * s, oy + (aspect - y) * s];
  const invXY = (px, py) => [(px - ox) / s, aspect - (py - oy) / s];

  const dataXYFromEvent = (e) => {
    const rect = svgRef.current.getBoundingClientRect();
    const px = ((e.clientX - rect.left) / rect.width) * W;
    const py = ((e.clientY - rect.top) / rect.height) * H;
    const [x, y] = invXY(px, py);
    return [Math.max(0, Math.min(1, x)), Math.max(0, Math.min(aspect, y))];
  };

  const startMarkerDrag = (e, markerId) => {
    e.stopPropagation();
    e.preventDefault();
    const [x0d, y0d] = dataXYFromEvent(e);
    dragRef.current = { id: markerId, x: x0d, y: y0d, x0: x0d, y0: y0d, moved: false };
    setDrag({ ...dragRef.current });
    const onMove = (ev) => {
      const [x, y] = dataXYFromEvent(ev);
      const moved = dragRef.current.moved || Math.hypot(x - dragRef.current.x0, y - dragRef.current.y0) > 0.004;
      dragRef.current = { ...dragRef.current, x, y, moved };
      setDrag({ ...dragRef.current });
    };
    const onUp = () => {
      window.removeEventListener("pointermove", onMove);
      const d = dragRef.current;
      dragRef.current = null;
      setDrag(null);
      if (d.moved) onMarkerDrag(d.id, d.x, d.y);
      else onMarkerClick(d.id);
    };
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp, { once: true });
  };

  const clipId = `area-clip-${area.area_id || "x"}`;
  const pts = (arr) => arr.map((p) => XY(p[0], p[1]).join(",")).join(" ");

  const roadsByKind = { service: [], trail: [], minor: [], major: [] };
  (area.roads || []).forEach((r) => roadsByKind[r.kind] && roadsByKind[r.kind].push(r));

  const kindsPresent = new Set((area.roads || []).map((r) => r.kind));
  const legend = [];
  if (kindsPresent.has("major")) legend.push([C.line, "Major roads"]);
  if (kindsPresent.has("minor") || kindsPresent.has("service")) legend.push(["#94A3B8", "Streets"]);
  if (kindsPresent.has("trail")) legend.push([C.asset, "Trails / paths"]);
  if ((area.water_lines || []).length || (area.water_polys || []).length) legend.push([C.stream, "Water"]);
  if ((markers || []).length) legend.push([C.marker, "Custom markers"]);
  const poiKinds = [...new Set((area.pois || []).map((p) => p.kind))].sort().slice(0, 5);
  const glyphLine = poiKinds.map((k) => `${POI_GLYPH[k]} = ${POI_LABELS[k]}`).join("  ·  ");
  const legH = 26 * sc + legend.length * 19 * sc + (glyphLine ? 17 * sc : 0) + 10 * sc;

  const scaleFt = niceScale(area.width_ft || 1000);
  const scaleW = (scaleFt / area.width_ft) * s;
  const sbX1 = ox + s - 10;
  const sbY = oy + s * aspect - 14 * sc;

  const naX = ox + s - 24 * sc;
  const naY = oy + 24 * sc;

  const notes = [];
  (markers || []).forEach((m) => {
    if (m.note) notes.push({ num: notes.length + 1, label: m.label || "Marker", note: m.note.slice(0, 140) });
  });

  return (
    <div className="bg-white shadow-md border border-slate-200 rounded-sm mx-auto" style={{ maxWidth: landscape ? 1000 : 640 }}>
      <svg ref={svgRef} viewBox={`0 0 ${W} ${H}`} className="w-full h-auto block" data-testid="area-svg">
        <defs>
          <clipPath id={clipId}>
            <rect x={ox} y={oy} width={s} height={s * aspect} />
          </clipPath>
        </defs>
        <text x={W * 0.05} y={H * 0.05} fontSize={FSc(15)} fontWeight="800" fill="#0F172A">{settings.area_title || area.title}</text>
        <text x={W * 0.05} y={H * 0.082} fontSize={FSc(9)} fill="#475569">
          {settings.area_subtitle || `Area map  •  ${area.mode === "park" ? "Park & trails" : "Streets & detail"}`}
        </text>
        <text x={W * 0.95} y={H * 0.05} fontSize={FSc(9)} fill="#64748B" textAnchor="end">{area.region}</text>

        <rect
          x={ox} y={oy} width={s} height={s * aspect}
          fill="#F8FAFC" stroke="#CBD5E1" strokeWidth={1 * sc}
          className={readOnly ? "" : "cursor-crosshair"}
          data-testid="area-click-rect"
          onClick={readOnly ? undefined : (e) => { const [x, y] = dataXYFromEvent(e); onCanvasClick(x, y); }}
        />
        <g clipPath={`url(#${clipId})`} style={{ pointerEvents: "none" }}>
          {(area.buildings || []).map((b, i) => (
            <polygon key={`bd${i}`} points={pts(b.pts)} fill="#E2E8F0" stroke="#CBD5E1" strokeWidth={0.4 * sc} />
          ))}
          {(area.boundary || []).map((ring, i) => (
            <polygon key={`b${i}`} points={pts(ring)} fill={C.asset} fillOpacity={0.08} stroke={C.asset} strokeWidth={1.2 * sc} strokeDasharray="6,3" />
          ))}
          {(area.water_polys || []).map((wp, i) => (
            <polygon key={`wp${i}`} points={pts(wp.pts)} fill={C.stream} fillOpacity={0.25} />
          ))}
          {(area.water_lines || []).map((wl, i) => (
            <polyline key={`wl${i}`} points={pts(wl.pts)} fill="none" stroke={C.stream} strokeWidth={1 * sc} opacity={0.8} />
          ))}
          {["service", "trail", "minor", "major"].map((kind) =>
            roadsByKind[kind].map((rd, i) => {
              const st = ROAD_STYLE[kind];
              return (
                <polyline
                  key={`${kind}${i}`}
                  points={pts(rd.pts)}
                  fill="none"
                  stroke={st.color || C[st.key]}
                  strokeWidth={st.lw * sc}
                  strokeDasharray={st.dash}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              );
            })
          )}
          {(area.labels || []).map((lb, i) => {
            const [x, y] = XY(lb.x, lb.y);
            return (
              <text
                key={`lb${i}`} x={x} y={y}
                fontSize={FSc(lb.kind === "major" ? 6.2 : 5.2)}
                fill={lb.kind === "trail" ? C.asset : "#334155"}
                fontStyle={lb.kind === "trail" ? "italic" : "normal"}
                textAnchor="middle" dy="0.35em"
                stroke="white" strokeWidth={2.4 * sc} paintOrder="stroke"
              >
                {lb.text}
              </text>
            );
          })}
          {(area.pois || []).map((p, i) => {
            const [x, y] = XY(p.x, p.y);
            return (
              <g key={`poi${i}`} data-testid={`area-poi-${p.kind}-${i}`}>
                <circle cx={x} cy={y} r={6 * sc} fill={C.asset} stroke="white" strokeWidth={1 * sc} />
                <text x={x} y={y} fontSize={FSc(4.8)} fontWeight="700" fill="white" textAnchor="middle" dy="0.35em">
                  {POI_GLYPH[p.kind] || "?"}
                </text>
              </g>
            );
          })}
        </g>
        {(markers || []).map((m) => {
          const dragging = drag && drag.id === m.id;
          const mx = dragging ? drag.x : m.x;
          const my = dragging ? drag.y : m.y;
          const [x, y] = XY(mx, my);
          const c = m.color || C.marker;
          const noteIdx = notes.find((n) => n.label === (m.label || "Marker") && m.note);
          return (
            <g
              key={m.id}
              data-testid={`area-marker-${m.id}`}
              className={readOnly ? "" : dragging ? "cursor-grabbing" : "cursor-grab"}
              onPointerDown={readOnly ? undefined : (e) => startMarkerDrag(e, m.id)}
            >
              <circle cx={x} cy={y} r={(dragging ? 9.5 : 8) * sc} fill={c} stroke="white" strokeWidth={1.6 * sc} />
              <text x={x} y={y} fontSize={FSc(5.8)} fontWeight="700" fill="white" textAnchor="middle" dy="0.35em" style={{ pointerEvents: "none" }}>
                {ICON_GLYPH[m.icon] || "★"}
              </text>
              {(m.label || noteIdx) && (
                <text x={x} y={y - 12 * sc} fontSize={FSc(6.4)} fontWeight="700" fill={m.color || C.marker_label} textAnchor="middle"
                  stroke="white" strokeWidth={2.4 * sc} paintOrder="stroke" style={{ pointerEvents: "none" }}>
                  {`${m.label || ""}${m.note ? "*" : ""}`}
                </text>
              )}
            </g>
          );
        })}

        <g data-testid="area-legend">
          <rect x={W * 0.045} y={H * 0.955 - legH} width={W * 0.24} height={legH} fill="white" stroke="#CBD5E1" strokeWidth={1} />
          <text x={W * 0.045 + 10} y={H * 0.955 - legH + 17 * sc} fontSize={FSc(6.2)} fontWeight="700" fill="#0F172A">LEGEND</text>
          {legend.map(([c, label], i) => (
            <g key={label}>
              <rect x={W * 0.045 + 11} y={H * 0.955 - legH + 26 * sc + i * 19 * sc} width={11} height={9} fill={c} />
              <text x={W * 0.045 + 28} y={H * 0.955 - legH + 33 * sc + i * 19 * sc} fontSize={FSc(5.4)} fill="#334155">{label}</text>
            </g>
          ))}
          {glyphLine && (
            <text x={W * 0.045 + 11} y={H * 0.955 - 9 * sc} fontSize={FSc(4.9)} fill="#64748B">{glyphLine}</text>
          )}
        </g>

        <g data-testid="area-scalebar">
          <line x1={sbX1 - scaleW} y1={sbY} x2={sbX1} y2={sbY} stroke="#334155" strokeWidth={1.8 * sc} />
          <line x1={sbX1 - scaleW} y1={sbY - 4 * sc} x2={sbX1 - scaleW} y2={sbY + 4 * sc} stroke="#334155" strokeWidth={1.4 * sc} />
          <line x1={sbX1} y1={sbY - 4 * sc} x2={sbX1} y2={sbY + 4 * sc} stroke="#334155" strokeWidth={1.4 * sc} />
          <text x={sbX1 - scaleW / 2} y={sbY - 7 * sc} fontSize={FSc(5.6)} fill="#334155" textAnchor="middle">
            {scaleFt >= 2640 ? `${scaleFt / 5280} mi` : `${scaleFt.toLocaleString()} ft`}
          </text>
        </g>

        <g data-testid="area-north">
          <circle cx={naX} cy={naY} r={20 * sc} fill="white" stroke="#CBD5E1" strokeWidth={1 * sc} />
          <line x1={naX} y1={naY + 11 * sc} x2={naX} y2={naY - 11 * sc} stroke="#334155" strokeWidth={1.4 * sc} />
          <polygon points={`${naX},${naY - 13 * sc} ${naX - 4 * sc},${naY - 5 * sc} ${naX + 4 * sc},${naY - 5 * sc}`} fill="#334155" />
          <text x={naX} y={naY - 24 * sc} fontSize={FSc(6)} fontWeight="700" fill="#334155" textAnchor="middle">N</text>
        </g>

        {notes.length > 0 && (
          <g data-testid="area-notes">
            <rect x={W * 0.60} y={H * 0.955 - (26 + notes.length * 17) * sc} width={W * 0.355} height={(26 + notes.length * 17) * sc} fill="white" stroke="#CBD5E1" strokeWidth={1 * sc} />
            <text x={W * 0.60 + 10} y={H * 0.955 - (26 + notes.length * 17) * sc + 16 * sc} fontSize={FSc(6.2)} fontWeight="700" fill="#0F172A">NOTES</text>
            {notes.slice(0, 6).map((fn, i) => {
              let txt = `${fn.num}. ${fn.label} — ${fn.note}`;
              if (txt.length > 92) txt = txt.slice(0, 89) + "…";
              return (
                <text key={fn.num} x={W * 0.60 + 10} y={H * 0.955 - (26 + notes.length * 17) * sc + (33 + i * 17) * sc} fontSize={FSc(5.2)} fill="#334155">{txt}</text>
              );
            })}
          </g>
        )}
      </svg>
    </div>
  );
};
