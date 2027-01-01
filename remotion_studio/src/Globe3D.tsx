import React from "react";
import { AbsoluteFill, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { GeoPlace } from "./types";

// Stylized continent outlines (lon, lat) rendered synchronously in pure SVG (zero useEffect/WebGL race conditions!)
const CONTINENTS: Array<Array<[number, number]>> = [
  [[-168, 65], [-140, 70], [-95, 71], [-65, 60], [-55, 47], [-75, 35], [-81, 25], [-97, 26], [-105, 20], [-85, 10], [-78, 8], [-92, 15], [-115, 32], [-125, 48], [-148, 60]],
  [[-80, 10], [-62, 10], [-50, 0], [-35, -8], [-40, -22], [-58, -38], [-68, -54], [-74, -45], [-71, -18], [-81, -5]],
  [[-9, 37], [-9, 43], [-4, 48], [2, 51], [10, 55], [5, 61], [18, 69], [32, 70], [42, 66], [40, 48], [28, 41], [16, 40], [12, 44], [3, 43]],
  [[-17, 15], [-6, 36], [10, 37], [32, 31], [43, 12], [51, 11], [40, -10], [32, -26], [20, -35], [14, -22], [9, -2], [-8, 5]],
  [[28, 41], [42, 44], [52, 55], [68, 70], [105, 74], [140, 70], [170, 66], [162, 55], [140, 42], [128, 35], [121, 24], [108, 16], [100, 13], [103, 2], [92, 22], [80, 8], [72, 20], [60, 25], [48, 30], [36, 36]],
  [[114, -22], [130, -12], [142, -11], [153, -26], [148, -38], [136, -35], [115, -34]],
  [[-52, 60], [-42, 60], [-20, 72], [-22, 82], [-58, 81], [-68, 76]],
];

function orthoProject(
  latDeg: number,
  lonDeg: number,
  lat0Deg: number,
  lon0Deg: number,
  cx: number,
  cy: number,
  r: number
) {
  const rad = Math.PI / 180;
  const lat = latDeg * rad;
  const lon = lonDeg * rad;
  const lat0 = lat0Deg * rad;
  const lon0 = lon0Deg * rad;
  const dlon = lon - lon0;
  const cosC = Math.sin(lat0) * Math.sin(lat) + Math.cos(lat0) * Math.cos(lat) * Math.cos(dlon);
  const x = cx + r * Math.cos(lat) * Math.sin(dlon);
  const y = cy - r * (Math.cos(lat0) * Math.sin(lat) - Math.sin(lat0) * Math.cos(lat) * Math.cos(dlon));
  return { x, y, visible: cosC >= -0.05, z: cosC };
}

export const Globe3D: React.FC<{
  places: GeoPlace[];
  isShort?: boolean;
  shiftLeft?: boolean;
  globeImage?: string | null;
}> = ({ places, isShort = false, shiftLeft = false, globeImage = null }) => {
  const frame = useCurrentFrame();
  const { width, height, durationInFrames } = useVideoConfig();

  const prog = interpolate(frame, [0, Math.max(1, durationInFrames)], [0, 1], { extrapolateRight: "clamp" });

  // V157: Real Python Phong-shaded 3D Earth Globe (208 countries + NASA biome shading + accurate beacons)
  if (globeImage) {
    const imgSrc = globeImage.startsWith("http") || globeImage.startsWith("data:") ? globeImage : staticFile(globeImage);
    const camScale = interpolate(prog, [0, 1], [1.0, 1.09], { extrapolateRight: "clamp" });
    const camShiftX = !isShort && shiftLeft ? -Math.round(width * 0.11) : 0;
    const camShiftY = interpolate(prog, [0, 1], [0, isShort ? -14 : -8], { extrapolateRight: "clamp" });
    return (
      <AbsoluteFill style={{ backgroundColor: "#040812", overflow: "hidden" }}>
        <Img
          src={imgSrc}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            transform: `translate(${camShiftX}px, ${camShiftY}px) scale(${camScale})`,
          }}
        />
      </AbsoluteFill>
    );
  }

  const p1 = places[0] || { name: "", lat: 20.0, lon: 15.0 };
  const p2 = places[1] || null;
  const targetLat = p2 ? (p1.lat + p2.lat) * 0.5 : p1.lat;
  const targetLon = p2 ? (p1.lon + p2.lon) * 0.5 : p1.lon;

  const ease = 1 - Math.pow(1 - Math.min(1, prog * 1.45), 3);
  const curLon = targetLon - 26 * (1 - ease) + prog * 6;
  const curLat = targetLat - 8 * (1 - ease);
  const zoom = interpolate(prog, [0, 1], [1.0, 1.12]);

  const cx = isShort ? width * 0.5 : shiftLeft ? width * 0.37 : width * 0.5;
  const cy = isShort ? height * 0.56 : height * 0.53;
  const baseR = isShort ? width * 0.44 : height * 0.43;
  const r = baseR * zoom;

  const continentPaths = CONTINENTS.map((poly) => {
    let anyVis = false;
    const pts = poly.map(([lon, lat]) => {
      const pt = orthoProject(lat, lon, curLat, curLon, cx, cy, r);
      if (pt.z > -0.15) anyVis = true;
      return `${pt.x.toFixed(1)},${pt.y.toFixed(1)}`;
    });
    return anyVis ? `M ${pts.join(" L ")} Z` : null;
  }).filter(Boolean) as string[];

  const graticules: string[] = [];
  for (let lat = -60; lat <= 60; lat += 30) {
    let d = "";
    let started = false;
    for (let lon = -180; lon <= 180; lon += 10) {
      const pt = orthoProject(lat, lon, curLat, curLon, cx, cy, r);
      if (pt.visible) {
        d += `${started ? "L" : "M"} ${pt.x.toFixed(1)} ${pt.y.toFixed(1)} `;
        started = true;
      } else {
        started = false;
      }
    }
    if (d) graticules.push(d);
  }
  for (let lon = -180; lon < 180; lon += 30) {
    let d = "";
    let started = false;
    for (let lat = -80; lat <= 80; lat += 10) {
      const pt = orthoProject(lat, lon, curLat, curLon, cx, cy, r);
      if (pt.visible) {
        d += `${started ? "L" : "M"} ${pt.x.toFixed(1)} ${pt.y.toFixed(1)} `;
        started = true;
      } else {
        started = false;
      }
    }
    if (d) graticules.push(d);
  }

  const pt1 = orthoProject(p1.lat, p1.lon, curLat, curLon, cx, cy, r);
  const pt2 = p2 ? orthoProject(p2.lat, p2.lon, curLat, curLon, cx, cy, r) : null;

  let arcPath = "";
  let headPt: { x: number; y: number } | null = null;
  if (pt1.visible && pt2 && pt2.visible) {
    const arcProg = Math.min(1, Math.max(0, (prog - 0.06) / 0.68));
    const steps = 40;
    const maxStep = Math.max(2, Math.floor(steps * arcProg));
    const mx = (pt1.x + pt2.x) * 0.5;
    const my = (pt1.y + pt2.y) * 0.5;
    const dist = Math.hypot(pt2.x - pt1.x, pt2.y - pt1.y);
    const lift = Math.min(r * 0.42, dist * 0.36 + 38);
    const nx = mx - cx;
    const ny = my - cy;
    const nlen = Math.hypot(nx, ny) || 1;
    const ctrlX = mx + (nx / nlen) * lift;
    const ctrlY = my + (ny / nlen) * lift - lift * 0.35;

    const pts: string[] = [];
    for (let i = 0; i <= maxStep; i++) {
      const u = i / steps;
      const bx = (1 - u) * (1 - u) * pt1.x + 2 * (1 - u) * u * ctrlX + u * u * pt2.x;
      const by = (1 - u) * (1 - u) * pt1.y + 2 * (1 - u) * u * ctrlY + u * u * pt2.y;
      pts.push(`${bx.toFixed(1)},${by.toFixed(1)}`);
      if (i === maxStep) headPt = { x: bx, y: by };
    }
    arcPath = `M ${pts.join(" L ")}`;
  }

  const pulse = (frame % 36) / 36;
  const stars = Array.from({ length: 90 }, (_, i) => ({
    x: (((i * 7919) % 1000) / 1000) * width,
    y: (((i * 6271) % 1000) / 1000) * height,
    r: i % 3 === 0 ? 1.8 : 1.0,
  }));

  const renderBeacon = (pt: { x: number; y: number; visible: boolean }, name: string, color: string) => {
    if (!pt.visible) return null;
    return (
      <g key={name}>
        <circle cx={pt.x} cy={pt.y} r={12 + pulse * 38} fill="none" stroke={color} strokeWidth={3} opacity={1 - pulse} />
        <circle cx={pt.x} cy={pt.y} r={9} fill={color} filter="url(#wtbGlow)" />
        <circle cx={pt.x} cy={pt.y} r={4} fill="#ffffff" />
        <text
          x={pt.x}
          y={pt.y - 22}
          textAnchor="middle"
          fontFamily="Inter, system-ui, sans-serif"
          fontWeight={800}
          fontSize={isShort ? 34 : 28}
          fill="#ffffff"
          stroke="rgba(0,0,0,0.88)"
          strokeWidth={6}
          paintOrder="stroke"
        >
          {name.toUpperCase()}
        </text>
      </g>
    );
  };

  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} style={{ display: "block", width: "100%", height: "100%" }}>
      <defs>
        <radialGradient id="spaceBg" cx="50%" cy="50%" r="75%">
          <stop offset="0%" stopColor="#0b172e" />
          <stop offset="55%" stopColor="#050a14" />
          <stop offset="100%" stopColor="#02040a" />
        </radialGradient>
        <radialGradient id="atmoHalo" cx="50%" cy="50%" r="50%">
          <stop offset="72%" stopColor="rgba(56,152,255,0.42)" />
          <stop offset="86%" stopColor="rgba(37,99,235,0.16)" />
          <stop offset="100%" stopColor="rgba(0,0,0,0)" />
        </radialGradient>
        <radialGradient id="oceanSphere" cx="35%" cy="35%" r="68%">
          <stop offset="0%" stopColor="#1d4e89" />
          <stop offset="55%" stopColor="#0d2952" />
          <stop offset="100%" stopColor="#051024" />
        </radialGradient>
        <linearGradient id="landShade" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#2f5d46" />
          <stop offset="55%" stopColor="#466e4d" />
          <stop offset="100%" stopColor="#7c6b4b" />
        </linearGradient>
        <radialGradient id="rimShadow" cx="38%" cy="38%" r="62%">
          <stop offset="0%" stopColor="rgba(255,255,255,0.06)" />
          <stop offset="72%" stopColor="rgba(0,0,0,0)" />
          <stop offset="100%" stopColor="rgba(0,6,18,0.62)" />
        </radialGradient>
        <clipPath id="globeClip">
          <circle cx={cx} cy={cy} r={r} />
        </clipPath>
        <filter id="wtbGlow" x="-40%" y="-40%" width="180%" height="180%">
          <feGaussianBlur stdDeviation="5" result="blur" />
          <feMerge>
            <feMergeNode in="blur" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
      </defs>

      <rect width={width} height={height} fill="url(#spaceBg)" />
      {stars.map((s, i) => (
        <circle key={i} cx={s.x} cy={s.y} r={s.r} fill="rgba(220,234,255,0.55)" />
      ))}

      {/* Atmospheric blue halo */}
      <circle cx={cx} cy={cy} r={r * 1.24} fill="url(#atmoHalo)" />

      {/* 3D Clipped Earth Sphere */}
      <g clipPath="url(#globeClip)">
        <circle cx={cx} cy={cy} r={r} fill="url(#oceanSphere)" />
        {graticules.map((d, i) => (
          <path key={i} d={d} fill="none" stroke="rgba(120,175,245,0.14)" strokeWidth={1.2} />
        ))}
        {continentPaths.map((d, i) => (
          <path key={i} d={d} fill="url(#landShade)" stroke="rgba(180,220,255,0.28)" strokeWidth={1.6} />
        ))}
        <circle cx={cx} cy={cy} r={r} fill="url(#rimShadow)" />
      </g>

      <circle cx={cx} cy={cy} r={r} fill="none" stroke="rgba(96,165,250,0.48)" strokeWidth={2.5} />

      {/* Glowing 3D Trajectory Arc */}
      {arcPath && (
        <g>
          <path d={arcPath} fill="none" stroke="rgba(255,175,45,0.38)" strokeWidth={12} strokeLinecap="round" filter="url(#wtbGlow)" />
          <path d={arcPath} fill="none" stroke="#fbbf24" strokeWidth={4.5} strokeLinecap="round" />
          {headPt && <circle cx={headPt.x} cy={headPt.y} r={6.5} fill="#ffffff" filter="url(#wtbGlow)" />}
        </g>
      )}

      {/* Pulsing Country Hotspot Beacons */}
      {p1.name ? renderBeacon(pt1, p1.name, "#ef4444") : null}
      {pt2 && p2 && renderBeacon(pt2, p2.name, "#f59e0b")}
    </svg>
  );
};
