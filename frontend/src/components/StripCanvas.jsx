import React, { useRef, useState } from "react";
import { ICON_GLYPH, ASSET_GLYPH, getTheme, legendEntries, FONT_STACKS } from "../lib/mapTheme";

const PAGE_IN = { letter: [8.5, 11], book: [6, 9], tabloid: [11, 17], archd: [24, 36] };

function dims(settings) {
  const [sw, sh] = PAGE_IN[settings.page_size] || PAGE_IN.letter;
  const landscape = settings.orientation === "landscape";
  const w = (landscape ? sh : sw) * 100;
  const h = (landscape ? sw : sh) * 100;
  return { W: w, H: h, landscape };
}

const FS = (pt) => pt * 1.39;

function PageSvg({ page, settings, roadName, region, nPages, onRouteClick, onMarkerClick, onMarkerDrag, readOnly }) {
  const svgRef = useRef(null);
  const dragRef = useRef(null);
  const [drag, setDrag] = useState(null);
  const { W, H, landscape } = dims(settings);
  const aspect = W / H;
  const sc = Math.max(1, Math.min(W, H) / 850);
  const C = getTheme(settings.theme, settings.custom_theme);
  const FSc = (pt) => FS(pt) * sc;

  const xyLin = (t, u) => {
    if (landscape) return [W * (0.07 + t * 0.86), H * (0.5 - u)];
    return [W * (0.5 + (u / aspect) * 0.75), H * (0.12 + t * 0.76)];
  };
  const path = page.path && page.path.length > 1 ? page.path : null;
  const pathPx = path ? path.map((p) => xyLin(p.x, p.y)) : null;
  const uScale = landscape ? H : (W * 0.75) / aspect;
  const xy = (t, u) => {
    if (!pathPx) return xyLin(t, u);
    const ft = Math.max(0, Math.min(1, t)) * (path.length - 1);
    const i0 = Math.min(path.length - 2, Math.floor(ft));
    const f = ft - i0;
    const a = pathPx[i0], b = pathPx[i0 + 1];
    const px = a[0] + f * (b[0] - a[0]), py = a[1] + f * (b[1] - a[1]);
    const dx = b[0] - a[0], dy = b[1] - a[1];
    const ln = Math.hypot(dx, dy) || 1;
    const nx = dy / ln, ny = -dx / ln;
    return [px + u * uScale * nx, py + u * uScale * ny];
  };

  const laneStep = landscape ? 0.052 : 0.045;
  const base = 0.055;

  const tFromEvent = (e) => {
    const rect = svgRef.current.getBoundingClientRect();
    const px = ((e.clientX - rect.left) / rect.width) * W;
    const py = ((e.clientY - rect.top) / rect.height) * H;
    if (pathPx) {
      let bi = 0, bd = Infinity;
      pathPx.forEach(([x, y], i) => {
        const d = (x - px) * (x - px) + (y - py) * (y - py);
        if (d < bd) { bd = d; bi = i; }
      });
      return path[bi].t;
    }
    const t = landscape ? (px / W - 0.07) / 0.86 : (py / H - 0.12) / 0.76;
    return Math.max(0, Math.min(1, t));
  };

  const mileFromT = (t) => Math.round((page.start_mile + t * (page.end_mile - page.start_mile)) * 100) / 100;

  const startMarkerDrag = (e, markerId) => {
    e.stopPropagation();
    e.preventDefault();
    const t0 = tFromEvent(e);
    dragRef.current = { id: markerId, t: t0, t0, moved: false };
    setDrag({ id: markerId, t: t0 });
    const onMove = (ev) => {
      const t = tFromEvent(ev);
      const moved = dragRef.current.moved || Math.abs(t - dragRef.current.t0) > 0.004;
      dragRef.current = { ...dragRef.current, t, moved };
      setDrag({ id: markerId, t });
    };
    const onUp = () => {
      window.removeEventListener("pointermove", onMove);
      const d = dragRef.current;
      dragRef.current = null;
      setDrag(null);
      if (d.moved) onMarkerDrag(d.id, mileFromT(d.t));
      else onMarkerClick(d.id);
    };
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp, { once: true });
  };

  const handleClick = (e) => {
    const t = tFromEvent(e);
    onRouteClick(mileFromT(t));
  };

  const renderZoomBox = (z, zi) => {
    const gray = "#64748B";
    let bx, by, bwz, bhz;
    if (landscape) {
      bx = (zi === 0 ? 0.055 : 0.52) * W; by = 0.1 * H; bwz = 0.4 * W; bhz = 0.165 * H;
    } else {
      bx = 0.535 * W; by = (0.09 + zi * 0.155) * H; bwz = 0.42 * W; bhz = 0.135 * H;
    }
    const lxA = bx + 0.02 * W, lxB = bx + bwz - 0.02 * W;
    const ly = by + bhz * 0.58;
    const zx = (t) => lxA + Math.max(0, Math.min(1, t)) * (lxB - lxA);
    const [a0x, a0y] = xy(z.t0, -0.02), [b0x, b0y] = xy(z.t0, 0.02);
    const [a1x, a1y] = xy(z.t1, -0.02), [b1x, b1y] = xy(z.t1, 0.02);
    const [mpx, mpy] = xy((z.t0 + z.t1) / 2, 0.028);
    const tp = landscape ? [bx + bwz / 2, by + bhz] : [bx, by + bhz / 2];
    const title = z.label || `DETAIL • MILE ${Math.abs(z.start_mile).toFixed(1)} – ${Math.abs(z.end_mile).toFixed(1)}`;
    return (
      <g key={`zoom-${zi}`} data-testid={`zoom-box-${page.page_num}-${zi}`}>
        <line x1={a0x} y1={a0y} x2={b0x} y2={b0y} stroke={gray} strokeWidth={1.8 * sc} />
        <line x1={a1x} y1={a1y} x2={b1x} y2={b1y} stroke={gray} strokeWidth={1.8 * sc} />
        <line x1={mpx} y1={mpy} x2={tp[0]} y2={tp[1]} stroke={gray} strokeWidth={0.9 * sc} strokeDasharray="4,4" />
        <rect x={bx} y={by} width={bwz} height={bhz} fill="white" stroke={gray} strokeWidth={1.4 * sc} />
        <text x={bx + 0.012 * W} y={by + 17 * sc} fontSize={FSc(6)} fontWeight="700" fill="#334155">
          {title.toUpperCase().slice(0, 48)}
        </text>
        <line x1={lxA} y1={ly} x2={lxB} y2={ly} stroke={C.line} strokeWidth={4.2 * sc} strokeLinecap="round" />
        {(z.items || []).map((it, ii) => {
          const x = zx(it.t);
          const sgn = it.side === "above" ? 1 : -1;
          const lane = Math.min(it.lane || 0, 2);
          const yl = ly - sgn * (0.026 + lane * 0.018) * H;
          const dy = sgn > 0 ? "0" : "0.8em";
          if (it.kind === "mile_marker") {
            return (
              <g key={ii}>
                <line x1={x} y1={ly - 5 * sc} x2={x} y2={ly + 5 * sc} stroke={C.mile_marker} strokeWidth={1.2 * sc} />
                <text x={x} y={yl} fontSize={FSc(4.8)} fill={C.mile_marker} textAnchor="middle" dy={dy}>{it.label}</text>
              </g>
            );
          }
          const color = it.kind === "intersection" ? C.intersection
            : it.kind === "stream" ? C.stream
            : it.kind === "speed" ? C.speed
            : it.kind === "asset" ? C.asset
            : it.kind === "zero" ? "#0F172A"
            : it.kind === "pin" ? (it.pin === "end" ? "#DC2626" : "#059669")
            : (it.color || C.marker);
          return (
            <g key={ii}>
              <line x1={x} y1={ly - sgn * 7 * sc} x2={x} y2={yl + sgn * 3 * sc} stroke={color} strokeWidth={0.7 * sc} />
              {it.kind === "marker" ? (
                <>
                  <circle cx={x} cy={ly} r={5 * sc} fill={color} stroke="white" strokeWidth={1 * sc} />
                  <text x={x} y={ly} fontSize={FSc(4)} fontWeight="700" fill="white" textAnchor="middle" dy="0.35em">{ICON_GLYPH[it.icon] || "★"}</text>
                </>
              ) : it.kind === "zero" ? (
                <circle cx={x} cy={ly} r={5.5 * sc} fill="white" stroke={C.line} strokeWidth={2 * sc} />
              ) : it.kind === "pin" ? (
                <circle cx={x} cy={ly} r={5 * sc} fill={color} stroke="white" strokeWidth={1.2 * sc} />
              ) : it.kind === "speed" ? (
                <rect x={x - 3 * sc} y={ly - 3 * sc} width={6 * sc} height={6 * sc} fill={color} stroke="white" strokeWidth={0.8} />
              ) : it.kind === "stream" ? (
                <rect x={x - 3 * sc} y={ly - 3 * sc} width={6 * sc} height={6 * sc} transform={`rotate(45 ${x} ${ly})`} fill={color} stroke="white" strokeWidth={0.8} />
              ) : (
                <circle cx={x} cy={ly} r={3.5 * sc} fill="white" stroke={color} strokeWidth={1.5 * sc} />
              )}
              <text x={x} y={yl} fontSize={FSc(4.8)} fill={color} fontWeight={it.kind === "marker" || it.kind === "zero" || it.kind === "pin" ? "700" : "400"} textAnchor="middle" dy={dy}>
                {String(it.label || "").slice(0, 26)}
              </text>
            </g>
          );
        })}
      </g>
    );
  };

  const [x0, y0] = xyLin(0, 0);
  const [x1, y1] = xyLin(1, 0);
  const bandLo = pathPx
    ? Math.min(...pathPx.map((p) => (landscape ? p[1] : p[0]))) - 20
    : (landscape ? y0 - 17 : x0 - 17);
  const bandHi = pathPx
    ? Math.max(...pathPx.map((p) => (landscape ? p[1] : p[0]))) + 20
    : (landscape ? y0 + 17 : x0 + 17);
  const els = [];
  const markerEls = [];

  const textAnchor = (sgn) => (landscape ? "middle" : sgn > 0 ? "start" : "end");
  const dyFor = (sgn) => (landscape ? (sgn > 0 ? "0" : "0.8em") : "0.35em");

  (page.items || []).forEach((it, idx) => {
    const dragging = drag && it.kind === "marker" && drag.id === it.marker_id;
    const t = dragging ? drag.t : Math.max(0, Math.min(1, it.t));
    const sgn = it.side === "above" ? 1 : -1;
    const lane = it.lane || 0;
    const uLab = sgn * (base + lane * laneStep);
    const [lx, ly] = xy(t, uLab);
    const key = `${it.kind}-${idx}`;
    const perp = (u1, u2, color, dash, lw = 1) => {
      const [ax, ay] = xy(t, u1);
      const [bx, by] = xy(t, u2);
      return <line key={`${key}-ln-${u1}`} x1={ax} y1={ay} x2={bx} y2={by} stroke={color} strokeWidth={lw * sc} strokeDasharray={dash} />;
    };

    if (it.kind === "mile_marker") {
      els.push(perp(-0.012, 0.012, C.mile_marker, null, 1.6));
      els.push(
        <text key={key} x={lx} y={ly} fontSize={FSc(6)} fill={C.mile_marker} textAnchor={textAnchor(sgn)} dy={dyFor(sgn)}>
          {it.label}
        </text>
      );
      return;
    }
    if (it.kind === "zero") {
      const [px, py] = xy(t, 0);
      els.push(perp(0, uLab * 0.82, C.line, null, 1.2));
      els.push(<circle key={`${key}-c`} cx={px} cy={py} r={9 * sc} fill="white" stroke={C.line} strokeWidth={3 * sc} />);
      els.push(
        <text key={key} x={lx} y={ly} fontSize={FSc(8.5)} fontWeight="700" fill="#0F172A" textAnchor={textAnchor(sgn)} dy={dyFor(sgn)}>
          {it.label}
        </text>
      );
      return;
    }
    if (it.kind === "pin") {
      const c = it.pin === "end" ? "#DC2626" : "#059669";
      const [px, py] = xy(t, 0);
      els.push(perp(0, uLab * 0.82, c, null, 1.2));
      els.push(<polygon key={`${key}-tip`} points={`${px - 5 * sc},${py - 10 * sc} ${px + 5 * sc},${py - 10 * sc} ${px},${py}`} fill={c} />);
      els.push(<circle key={`${key}-head`} data-testid={`strip-pin-${it.pin}`} cx={px} cy={py - 13 * sc} r={7.5 * sc} fill={c} stroke="white" strokeWidth={1.6 * sc} />);
      els.push(<circle key={`${key}-dot`} cx={px} cy={py - 13 * sc} r={2.8 * sc} fill="white" />);
      els.push(
        <text key={key} x={lx} y={ly} fontSize={FSc(8.5)} fontWeight="700" fill={c} textAnchor={textAnchor(sgn)} dy={dyFor(sgn)}>
          {it.label}
        </text>
      );
      return;
    }
    if (it.kind === "intersection") {
      const c = C.intersection;
      const [px, py] = xy(t, 0);
      els.push(perp(0.012, uLab * 0.88, c, null, 0.8));
      els.push(<circle key={`${key}-c`} cx={px} cy={py} r={(it.major ? 6 : 4.2) * sc} fill="white" stroke={c} strokeWidth={2.2 * sc} />);
      els.push(
        <text key={key} x={lx} y={ly} fontSize={FSc(it.major ? 7 : 6.2)} fontWeight={it.major ? "700" : "400"} fill={c} textAnchor={textAnchor(sgn)} dy={dyFor(sgn)}>
          {it.label}
        </text>
      );
      return;
    }
    if (it.kind === "stream") {
      const c = C.stream;
      const [px, py] = xy(t, 0);
      els.push(perp(0.012, uLab * 0.88, c, "3,3", 0.8));
      els.push(<rect key={`${key}-c`} x={px - 4 * sc} y={py - 4 * sc} width={8 * sc} height={8 * sc} transform={`rotate(45 ${px} ${py})`} fill={c} stroke="white" strokeWidth={1} />);
      els.push(
        <text key={key} x={lx} y={ly} fontSize={FSc(6.2)} fontStyle="italic" fill={c} textAnchor={textAnchor(sgn)} dy={dyFor(sgn)}>
          {it.label}
        </text>
      );
      return;
    }
    if (it.kind === "speed") {
      const c = C.speed;
      const [px, py] = xy(t, 0);
      els.push(perp(-0.012, uLab * 0.88, c, null, 0.8));
      els.push(<rect key={`${key}-c`} x={px - 4.5 * sc} y={py - 4.5 * sc} width={9 * sc} height={9 * sc} fill={c} stroke="white" strokeWidth={1} />);
      els.push(
        <text key={key} x={lx} y={ly} fontSize={FSc(6.4)} fontWeight="700" fill={c} textAnchor={textAnchor(sgn)} dy={dyFor(sgn)}>
          {it.label}
        </text>
      );
      return;
    }
    if (it.kind === "asset") {
      const c = C.asset;
      const off = Math.min(it.offset_miles || 0, 1.0);
      const uPt = off > 0.05 ? sgn * (0.02 + off * 0.035) : 0;
      const [px, py] = xy(t, uPt);
      els.push(perp(0, uPt, c, "3,3", 1));
      els.push(perp(uPt + sgn * 0.012, uLab * 0.9, c, null, 0.7));
      els.push(<circle key={`${key}-c`} cx={px} cy={py} r={6.5 * sc} fill={c} stroke="white" strokeWidth={1.4 * sc} />);
      els.push(
        <text key={`${key}-g`} x={px} y={py} fontSize={FSc(5.5)} fontWeight="700" fill="white" textAnchor="middle" dy="0.35em">
          {ASSET_GLYPH[it.subtype] || "A"}
        </text>
      );
      els.push(
        <text key={key} x={lx} y={ly} fontSize={FSc(6.2)} fill={c} textAnchor={textAnchor(sgn)} dy={dyFor(sgn)}>
          {it.label}
        </text>
      );
      return;
    }
    if (it.kind === "inset") {
      const c = "#64748B";
      const [px, py] = xy(t, 0);
      els.push(perp(-0.014, uLab * 0.88, c, "3,3", 0.8));
      els.push(<rect key={`${key}-c`} x={px - 5 * sc} y={py - 5 * sc} width={10 * sc} height={10 * sc} fill="white" stroke={c} strokeWidth={1.6 * sc} />);
      els.push(
        <text key={key} x={lx} y={ly} fontSize={FSc(6.2)} fontStyle="italic" fill={c} textAnchor={textAnchor(sgn)} dy={dyFor(sgn)}>
          {it.label}
        </text>
      );
      return;
    }
    if (it.kind === "marker") {
      const c = it.color || C.marker;
      const offline = it.mode === "offline";
      const off = Math.min(it.offset_miles || 0.3, 1.5);
      const uPt = offline ? sgn * (0.025 + off * 0.03) : 0;
      if (offline) els.push(perp(0, uPt, c, null, 1.6));
      const [px, py] = xy(t, uPt);
      els.push(perp(uPt + sgn * 0.014, uLab * 0.9, c, null, 0.7));
      markerEls.push(
        <g
          key={`${key}-g`}
          data-testid={`svg-marker-${it.marker_id}`}
          className={readOnly ? "" : dragging ? "cursor-grabbing" : "cursor-grab"}
          onPointerDown={readOnly ? undefined : (e) => startMarkerDrag(e, it.marker_id)}
        >
          <circle cx={px} cy={py} r={(dragging ? 9 : 7.5) * sc} fill={c} stroke="white" strokeWidth={1.6 * sc} />
          <text x={px} y={py} fontSize={FSc(5.8)} fontWeight="700" fill="white" textAnchor="middle" dy="0.35em" style={{ pointerEvents: "none" }}>
            {ICON_GLYPH[it.icon] || "★"}
          </text>
          {dragging && (
            <text x={px} y={py - 14 * sc} fontSize={FSc(7)} fontWeight="700" fill={C.marker_label} textAnchor="middle">
              mi {Math.abs(mileFromT(t)).toFixed(2)}
            </text>
          )}
        </g>
      );
      els.push(
        <text key={key} x={lx} y={ly} fontSize={FSc(6.6)} fontWeight="700" fill={it.color || C.marker_label} textAnchor={textAnchor(sgn)} dy={dyFor(sgn)}>
          {it.label}
        </text>
      );
    }
  });

  const note = (settings.legend_note || "").trim().slice(0, 90);
  const legLines = [...(page.glyph_lines || []).map((l) => [l, false]), ...(note ? [[note, true]] : [])];
  const legX = W * 0.045;
  const legBase = landscape ? H * 0.145 : H * 0.115;
  const legRowH = (landscape ? 0.024 : 0.02) * H;
  const legH = legBase + legRowH * legLines.length;
  const legY = H - H * 0.045 - legH;
  const legW = landscape ? W * 0.26 : W * 0.42;

  return (
    <div className="bg-white shadow-md border border-slate-200 rounded-sm mx-auto" style={{ maxWidth: landscape ? 1000 : 640 }}>
      <svg
        ref={svgRef}
        viewBox={`0 0 ${W} ${H}`}
        className="w-full h-auto block"
        style={{ fontFamily: FONT_STACKS[settings.font] || FONT_STACKS.sans }}
        data-testid={`page-svg-${page.page_num}`}
      >
        <text x={W * 0.05} y={H * 0.05} fontSize={FSc(15)} fontWeight="800" fill="#0F172A">
          {roadName}
        </text>
        <text x={W * 0.05} y={H * 0.082} fontSize={FSc(9)} fill="#475569">
          {`Page ${page.page_num} of ${nPages}  •  ${page.direction}  •  Mile ${Math.abs(page.start_mile).toFixed(1)} → ${Math.abs(page.end_mile).toFixed(1)}`}
        </text>
        <text x={W * 0.95} y={H * 0.05} fontSize={FSc(9)} fill="#64748B" textAnchor="end">
          {region}
        </text>

        {pathPx ? (
          <polyline
            points={pathPx.map((p) => p.join(",")).join(" ")}
            fill="none" stroke={C.line} strokeWidth={7 * sc}
            strokeLinecap="round" strokeLinejoin="round"
            data-testid={`route-trueline-${page.page_num}`}
          />
        ) : (
          <line x1={x0} y1={y0} x2={x1} y2={y1} stroke={C.line} strokeWidth={7 * sc} strokeLinecap="round" />
        )}
        <rect
          x={landscape ? x0 : bandLo}
          y={landscape ? bandLo : y0}
          width={landscape ? x1 - x0 : bandHi - bandLo}
          height={landscape ? bandHi - bandLo : y1 - y0}
          fill="#ffffff"
          fillOpacity={0.01}
          className={readOnly ? "" : "cursor-crosshair"}
          data-testid={`route-clickline-${page.page_num}`}
          onClick={readOnly ? undefined : handleClick}
        />
        <g style={{ pointerEvents: "none" }}>{els}</g>
        {markerEls}

        {page.elevation && (() => {
          const { points, min_ft, max_ft } = page.elevation;
          const top = -0.175;
          const bot = -0.255;
          const rng = Math.max(1, max_ft - min_ft);
          const uOf = (ft) => bot + ((ft - min_ft) / rng) * (top - bot);
          const linePts = points.map((p) => xyLin(p.t, uOf(p.ft)));
          const poly = [...linePts, xyLin(points[points.length - 1].t, bot), xyLin(points[0].t, bot)];
          const [tx, ty] = xyLin(0.998, top + 0.012);
          return (
            <g data-testid={`elevation-band-${page.page_num}`}>
              <polygon points={poly.map((p) => p.join(",")).join(" ")} fill="#94A3B8" opacity={0.3} />
              <polyline points={linePts.map((p) => p.join(",")).join(" ")} fill="none" stroke="#64748B" strokeWidth={1 * sc} />
              <text x={tx} y={ty} fontSize={FSc(5.6)} fill="#64748B" textAnchor="end">
                {`ELEVATION • ${min_ft.toLocaleString()} – ${max_ft.toLocaleString()} ft`}
              </text>
              {(page.elevation.steep || []).map((st, i) => {
                const [sx, sy] = xyLin(st.t, top + 0.022);
                const [qx, qy] = xyLin(st.t, top + 0.006);
                const [rx, ry] = xyLin(st.t, bot);
                return (
                  <g key={i} data-testid={`steep-callout-${page.page_num}-${i}`}>
                    <line x1={qx} y1={qy} x2={rx} y2={ry} stroke="#B45309" strokeWidth={0.8 * sc} strokeDasharray="3,3" />
                    <text x={sx} y={sy} fontSize={FSc(5.8)} fontWeight="700" fill="#B45309" textAnchor="middle">
                      {`${st.up ? "▲" : "▼"} ${Math.round(st.grade)}% grade`}
                    </text>
                  </g>
                );
              })}
            </g>
          );
        })()}

        {page.footnotes && page.footnotes.length > 0 && (() => {
          const notes = page.footnotes.slice(0, 6);
          const rowH = (landscape ? 0.026 : 0.021) * H;
          const bh = 0.034 * H + notes.length * rowH;
          const x0f = (landscape ? 0.6 : 0.53) * W;
          const bwf = (landscape ? 0.355 : 0.425) * W;
          const y0f = H - (landscape ? 0.045 : 0.035) * H - bh;
          return (
            <g data-testid={`footnotes-${page.page_num}`}>
              <rect x={x0f} y={y0f} width={bwf} height={bh} fill="white" stroke="#CBD5E1" strokeWidth={1 * sc} />
              <text x={x0f + 10 * sc} y={y0f + 18 * sc} fontSize={FSc(6.5)} fontWeight="700" fill="#0F172A">NOTES</text>
              {notes.map((fn, i) => {
                let txt = `${fn.num}. ${fn.label} — ${fn.note}`;
                if (txt.length > 95) txt = txt.slice(0, 92) + "…";
                return (
                  <text key={fn.num} x={x0f + 10 * sc} y={y0f + 18 * sc + (i + 1) * rowH} fontSize={FSc(5.4)} fill="#334155">
                    {txt}
                  </text>
                );
              })}
            </g>
          );
        })()}

        <g>
          <rect x={legX} y={legY} width={legW} height={legH} fill="white" stroke="#CBD5E1" strokeWidth={1} />
          <text x={legX + 10} y={legY + 18} fontSize={FSc(6.5)} fontWeight="700" fill="#0F172A">
            LEGEND
          </text>
          {legendEntries(C).map(([c, label], i) => {
            const col = Math.floor(i / 3);
            const row = i % 3;
            const ex = legX + 12 + col * (legW / 2);
            const ey = legY + 34 + row * (legBase * 0.21);
            return (
              <g key={label}>
                <rect x={ex} y={ey - 6} width={11} height={9} fill={c} />
                <text x={ex + 17} y={ey + 1} fontSize={FSc(5.4)} fill="#334155">
                  {label}
                </text>
              </g>
            );
          })}
          {legLines.map(([txt, italic], i) => (
            <text
              key={`legline-${i}`}
              data-testid={italic ? "legend-note" : `legend-glyph-line-${i}`}
              x={legX + 12}
              y={legY + legH - 10 - (legLines.length - 1 - i) * legRowH}
              fontSize={FSc(5.2)}
              fill="#64748B"
              fontStyle={italic ? "italic" : "normal"}
            >
              {txt}
            </text>
          ))}
        </g>
        {page.bearing != null && (() => {
          const bp = landscape ? page.bearing : page.bearing - 90;
          const rad = (bp * Math.PI) / 180;
          const cx = W * 0.955;
          const cy = H * 0.115;
          const half = 17 * sc;
          const dx = half * Math.cos(rad);
          const dy = -half * Math.sin(rad);
          const tipX = cx + dx;
          const tipY = cy + dy;
          const headA = rad + Math.PI * 0.86;
          const headB = rad - Math.PI * 0.86;
          const hl = 6 * sc;
          return (
            <g data-testid={`compass-${page.page_num}`}>
              <circle cx={cx} cy={cy} r={26 * sc} fill="white" stroke="#CBD5E1" strokeWidth={1 * sc} />
              <line x1={cx - dx} y1={cy - dy} x2={tipX} y2={tipY} stroke="#334155" strokeWidth={1.4 * sc} />
              <polygon
                points={`${tipX},${tipY} ${tipX + hl * Math.cos(headA)},${tipY - hl * Math.sin(headA)} ${tipX + hl * Math.cos(headB)},${tipY - hl * Math.sin(headB)}`}
                fill="#334155"
              />
              <text x={cx + (half + 10 * sc) * Math.cos(rad)} y={cy - (half + 10 * sc) * Math.sin(rad)} fontSize={FSc(6.5)} fontWeight="700" fill="#334155" textAnchor="middle" dy="0.35em">
                N
              </text>
            </g>
          );
        })()}

        {(page.zooms || []).map(renderZoomBox)}

        {page.caption && (
          <text data-testid={`page-caption-${page.page_num}`} x={W / 2} y={H - H * 0.028} fontSize={FSc(7.2)} fill="#334155" fontStyle="italic" textAnchor="middle">
            {page.caption}
          </text>
        )}
        {page.crowded && (
          <text x={W / 2} y={H - 8} fontSize={FSc(6.5)} fill="#B45309" fontStyle="italic" textAnchor="middle">
            Dense page — consider increasing the page count for readability.
          </text>
        )}
      </svg>
    </div>
  );
}

export const StripCanvas = ({ pagesData, settings, onRouteClick, onMarkerClick, onMarkerDrag, onPageNoteChange, readOnly = false }) => {
  if (!pagesData) return null;
  const noop = () => {};
  return (
    <div className="space-y-6" data-testid="strip-canvas">
      {pagesData.pages.map((page) => (
        <div key={page.page_num} className="space-y-1.5">
          <PageSvg
            page={page}
            settings={settings}
            roadName={pagesData.road_name}
            region={pagesData.region}
            nPages={pagesData.pages.length}
            onRouteClick={onRouteClick || noop}
            onMarkerClick={onMarkerClick || noop}
            onMarkerDrag={onMarkerDrag || noop}
            readOnly={readOnly}
          />
          {!readOnly && onPageNoteChange && (
            <input
              data-testid={`page-note-input-${page.page_num}`}
              className="mx-auto block w-full max-w-xl rounded-md border border-dashed border-slate-300 bg-transparent px-3 py-1.5 text-center text-xs italic text-slate-600 placeholder:text-slate-400 focus:border-blue-400 focus:outline-none"
              placeholder={`Add a caption for page ${page.page_num} — driving tip, warning…`}
              maxLength={160}
              value={(settings.page_notes || {})[String(page.page_num)] || ""}
              onChange={(e) => onPageNoteChange(page.page_num, e.target.value)}
            />
          )}
        </div>
      ))}
    </div>
  );
};
