import React, { useRef } from "react";
import { COLORS, ICON_GLYPH, ASSET_GLYPH, LEGEND_ENTRIES } from "../lib/mapTheme";

const PAGE_IN = { letter: [8.5, 11], book: [6, 9] };

function dims(settings) {
  const [sw, sh] = PAGE_IN[settings.page_size] || PAGE_IN.letter;
  const landscape = settings.orientation === "landscape";
  const w = (landscape ? sh : sw) * 100;
  const h = (landscape ? sw : sh) * 100;
  return { W: w, H: h, landscape };
}

const FS = (pt) => pt * 1.39;

function PageSvg({ page, settings, roadName, region, nPages, onRouteClick, onMarkerClick }) {
  const svgRef = useRef(null);
  const { W, H, landscape } = dims(settings);
  const aspect = W / H;

  const xy = (t, u) => {
    if (landscape) return [W * (0.07 + t * 0.86), H * (0.5 - u)];
    return [W * (0.5 + (u / aspect) * 0.75), H * (0.12 + t * 0.76)];
  };

  const laneStep = landscape ? 0.052 : 0.045;
  const base = 0.055;

  const handleClick = (e) => {
    const rect = svgRef.current.getBoundingClientRect();
    const px = ((e.clientX - rect.left) / rect.width) * W;
    const py = ((e.clientY - rect.top) / rect.height) * H;
    let t;
    if (landscape) t = (px / W - 0.07) / 0.86;
    else t = (py / H - 0.12) / 0.76;
    t = Math.max(0, Math.min(1, t));
    const mile = page.start_mile + t * (page.end_mile - page.start_mile);
    onRouteClick(Math.round(mile * 100) / 100);
  };

  const [x0, y0] = xy(0, 0);
  const [x1, y1] = xy(1, 0);
  const els = [];

  const textAnchor = (sgn) => (landscape ? "middle" : sgn > 0 ? "start" : "end");
  const dyFor = (sgn) => (landscape ? (sgn > 0 ? "0" : "0.8em") : "0.35em");

  (page.items || []).forEach((it, idx) => {
    const t = Math.max(0, Math.min(1, it.t));
    const sgn = it.side === "above" ? 1 : -1;
    const lane = it.lane || 0;
    const uLab = sgn * (base + lane * laneStep);
    const [lx, ly] = xy(t, uLab);
    const key = `${it.kind}-${idx}`;
    const perp = (u1, u2, color, dash, lw = 1) => {
      const [ax, ay] = xy(t, u1);
      const [bx, by] = xy(t, u2);
      return <line key={`${key}-ln-${u1}`} x1={ax} y1={ay} x2={bx} y2={by} stroke={color} strokeWidth={lw} strokeDasharray={dash} />;
    };

    if (it.kind === "mile_marker") {
      els.push(perp(-0.012, 0.012, COLORS.mile_marker, null, 1.6));
      els.push(
        <text key={key} x={lx} y={ly} fontSize={FS(6)} fill={COLORS.mile_marker} textAnchor={textAnchor(sgn)} dy={dyFor(sgn)}>
          {it.label}
        </text>
      );
      return;
    }
    if (it.kind === "zero") {
      const [px, py] = xy(t, 0);
      els.push(perp(0, uLab * 0.82, COLORS.line, null, 1.2));
      els.push(<circle key={`${key}-c`} cx={px} cy={py} r={9} fill="white" stroke={COLORS.line} strokeWidth={3} />);
      els.push(
        <text key={key} x={lx} y={ly} fontSize={FS(8.5)} fontWeight="700" fill="#0F172A" textAnchor={textAnchor(sgn)} dy={dyFor(sgn)}>
          {it.label}
        </text>
      );
      return;
    }
    if (it.kind === "intersection") {
      const c = COLORS.intersection;
      const [px, py] = xy(t, 0);
      els.push(perp(0.012, uLab * 0.88, c, null, 0.8));
      els.push(<circle key={`${key}-c`} cx={px} cy={py} r={it.major ? 6 : 4.2} fill="white" stroke={c} strokeWidth={2.2} />);
      els.push(
        <text key={key} x={lx} y={ly} fontSize={FS(it.major ? 7 : 6.2)} fontWeight={it.major ? "700" : "400"} fill={c} textAnchor={textAnchor(sgn)} dy={dyFor(sgn)}>
          {it.label}
        </text>
      );
      return;
    }
    if (it.kind === "stream") {
      const c = COLORS.stream;
      const [px, py] = xy(t, 0);
      els.push(perp(0.012, uLab * 0.88, c, "3,3", 0.8));
      els.push(<rect key={`${key}-c`} x={px - 4} y={py - 4} width={8} height={8} transform={`rotate(45 ${px} ${py})`} fill={c} stroke="white" strokeWidth={1} />);
      els.push(
        <text key={key} x={lx} y={ly} fontSize={FS(6.2)} fontStyle="italic" fill={c} textAnchor={textAnchor(sgn)} dy={dyFor(sgn)}>
          {it.label}
        </text>
      );
      return;
    }
    if (it.kind === "speed") {
      const c = COLORS.speed;
      const [px, py] = xy(t, 0);
      els.push(perp(-0.012, uLab * 0.88, c, null, 0.8));
      els.push(<rect key={`${key}-c`} x={px - 4.5} y={py - 4.5} width={9} height={9} fill={c} stroke="white" strokeWidth={1} />);
      els.push(
        <text key={key} x={lx} y={ly} fontSize={FS(6.4)} fontWeight="700" fill={c} textAnchor={textAnchor(sgn)} dy={dyFor(sgn)}>
          {it.label}
        </text>
      );
      return;
    }
    if (it.kind === "asset") {
      const c = COLORS.asset;
      const off = Math.min(it.offset_miles || 0, 1.0);
      const uPt = off > 0.05 ? sgn * (0.02 + off * 0.035) : 0;
      const [px, py] = xy(t, uPt);
      els.push(perp(0, uPt, c, "3,3", 1));
      els.push(perp(uPt + sgn * 0.012, uLab * 0.9, c, null, 0.7));
      els.push(<circle key={`${key}-c`} cx={px} cy={py} r={6.5} fill={c} stroke="white" strokeWidth={1.4} />);
      els.push(
        <text key={`${key}-g`} x={px} y={py} fontSize={FS(5.5)} fontWeight="700" fill="white" textAnchor="middle" dy="0.35em">
          {ASSET_GLYPH[it.subtype] || "A"}
        </text>
      );
      els.push(
        <text key={key} x={lx} y={ly} fontSize={FS(6.2)} fill={c} textAnchor={textAnchor(sgn)} dy={dyFor(sgn)}>
          {it.label}
        </text>
      );
      return;
    }
    if (it.kind === "marker") {
      const c = COLORS.marker;
      const offline = it.mode === "offline";
      const off = Math.min(it.offset_miles || 0.3, 1.5);
      const uPt = offline ? sgn * (0.025 + off * 0.03) : 0;
      if (offline) els.push(perp(0, uPt, c, null, 1.6));
      const [px, py] = xy(t, uPt);
      els.push(perp(uPt + sgn * 0.014, uLab * 0.9, c, null, 0.7));
      els.push(
        <g
          key={`${key}-g`}
          data-testid={`svg-marker-${it.marker_id}`}
          className="cursor-pointer"
          onClick={(e) => {
            e.stopPropagation();
            onMarkerClick(it.marker_id);
          }}
        >
          <circle cx={px} cy={py} r={7.5} fill={c} stroke="white" strokeWidth={1.6} />
          <text x={px} y={py} fontSize={FS(5.8)} fontWeight="700" fill="white" textAnchor="middle" dy="0.35em">
            {ICON_GLYPH[it.icon] || "★"}
          </text>
        </g>
      );
      els.push(
        <text key={key} x={lx} y={ly} fontSize={FS(6.6)} fontWeight="700" fill="#92400E" textAnchor={textAnchor(sgn)} dy={dyFor(sgn)}>
          {it.label}
        </text>
      );
    }
  });

  const legX = W * 0.045;
  const legH = landscape ? H * 0.145 : H * 0.115;
  const legY = H - H * 0.045 - legH;
  const legW = landscape ? W * 0.26 : W * 0.42;

  return (
    <div className="bg-white shadow-md border border-slate-200 rounded-sm mx-auto" style={{ maxWidth: landscape ? 1000 : 640 }}>
      <svg
        ref={svgRef}
        viewBox={`0 0 ${W} ${H}`}
        className="w-full h-auto block"
        data-testid={`page-svg-${page.page_num}`}
      >
        <text x={W * 0.05} y={H * 0.05} fontSize={FS(15)} fontWeight="800" fill="#0F172A">
          {roadName}
        </text>
        <text x={W * 0.05} y={H * 0.082} fontSize={FS(9)} fill="#475569">
          {`Page ${page.page_num} of ${nPages}  •  ${page.direction}  •  Mile ${Math.abs(page.start_mile).toFixed(1)} → ${Math.abs(page.end_mile).toFixed(1)}`}
        </text>
        <text x={W * 0.95} y={H * 0.05} fontSize={FS(9)} fill="#64748B" textAnchor="end">
          {region}
        </text>

        <line x1={x0} y1={y0} x2={x1} y2={y1} stroke={COLORS.line} strokeWidth={7} strokeLinecap="round" />
        <rect
          x={landscape ? x0 : x0 - 17}
          y={landscape ? y0 - 17 : y0}
          width={landscape ? x1 - x0 : 34}
          height={landscape ? 34 : y1 - y0}
          fill="#ffffff"
          fillOpacity={0.01}
          className="cursor-crosshair"
          data-testid={`route-clickline-${page.page_num}`}
          onClick={handleClick}
        />
        {els}

        <g>
          <rect x={legX} y={legY} width={legW} height={legH} fill="white" stroke="#CBD5E1" strokeWidth={1} />
          <text x={legX + 10} y={legY + 18} fontSize={FS(6.5)} fontWeight="700" fill="#0F172A">
            LEGEND
          </text>
          {LEGEND_ENTRIES.map(([c, label], i) => {
            const col = Math.floor(i / 3);
            const row = i % 3;
            const ex = legX + 12 + col * (legW / 2);
            const ey = legY + 34 + row * (legH * 0.21);
            return (
              <g key={label}>
                <rect x={ex} y={ey - 6} width={11} height={9} fill={c} />
                <text x={ex + 17} y={ey + 1} fontSize={FS(5.4)} fill="#334155">
                  {label}
                </text>
              </g>
            );
          })}
        </g>
        {page.crowded && (
          <text x={W / 2} y={H - 8} fontSize={FS(6.5)} fill="#B45309" fontStyle="italic" textAnchor="middle">
            Dense page — consider increasing the page count for readability.
          </text>
        )}
      </svg>
    </div>
  );
}

export const StripCanvas = ({ pagesData, settings, onRouteClick, onMarkerClick }) => {
  if (!pagesData) return null;
  return (
    <div className="space-y-6" data-testid="strip-canvas">
      {pagesData.pages.map((page) => (
        <PageSvg
          key={page.page_num}
          page={page}
          settings={settings}
          roadName={pagesData.road_name}
          region={pagesData.region}
          nPages={pagesData.pages.length}
          onRouteClick={onRouteClick}
          onMarkerClick={onMarkerClick}
        />
      ))}
    </div>
  );
};
