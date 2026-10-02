export const COLORS = {
  line: "#36454F",
  mile_marker: "#64748B",
  speed: "#DC2626",
  intersection: "#2563EB",
  stream: "#0284C7",
  asset: "#059669",
  marker: "#D97706",
  marker_label: "#92400E",
};

export const THEMES = {
  classic: COLORS,
  high_contrast: {
    line: "#000000",
    mile_marker: "#1F2937",
    speed: "#C1121F",
    intersection: "#1D3FBF",
    stream: "#055A8C",
    asset: "#03612C",
    marker: "#9A3412",
    marker_label: "#7C2D12",
  },
  muted: {
    line: "#57534E",
    mile_marker: "#A8A29E",
    speed: "#C97B63",
    intersection: "#7C96AB",
    stream: "#8FB8C8",
    asset: "#8FAE8B",
    marker: "#C9A227",
    marker_label: "#8A6D1A",
  },
};

export const getTheme = (name, custom) => {
  if (name === "custom") {
    const safe = {};
    Object.entries(custom || {}).forEach(([k, v]) => {
      if (k in COLORS && typeof v === "string" && v.startsWith("#")) safe[k] = v;
    });
    return { ...COLORS, ...safe };
  }
  return THEMES[name] || COLORS;
};

export const FONT_STACKS = {
  sans: "'Helvetica Neue', Arial, sans-serif",
  serif: "Georgia, 'Times New Roman', serif",
  mono: "'Courier New', Courier, monospace",
};

export const THEME_COLOR_KEYS = [
  ["line", "Route line"],
  ["intersection", "Intersections"],
  ["speed", "Speed changes"],
  ["stream", "Water"],
  ["asset", "Assets"],
  ["marker", "Markers"],
  ["mile_marker", "Mile markers"],
];

export const ICON_GLYPH = {
  lodging: "L",
  parking: "P",
  food: "F",
  viewpoint: "V",
  star: "★",
  info: "i",
  trailhead: "T",
  fuel: "G",
  camp: "C",
  museum: "M",
  medical: "+",
  shop: "S",
};

export const ICON_LABELS = {
  lodging: "Lodging",
  parking: "Parking",
  food: "Food",
  viewpoint: "Viewpoint",
  star: "Point of Interest",
  info: "Info",
  trailhead: "Trailhead",
  fuel: "Fuel",
  camp: "Campground",
  museum: "Museum",
  medical: "Medical",
  shop: "Shop",
};

export const ASSET_GLYPH = { hospital: "H", airport: "A", park: "P" };

export const legendEntries = (C) => [
  [C.mile_marker, "Mile Markers"],
  [C.speed, "MPH Changes"],
  [C.intersection, "Named Roads / Intersections"],
  [C.stream, "Water Crossings"],
  [C.asset, "Airports / Hospitals / Parks"],
  [C.marker, "Custom Markers"],
];

export const LEGEND_ENTRIES = legendEntries(COLORS);
