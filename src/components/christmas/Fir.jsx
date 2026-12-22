import { firPaths } from "./needles";

const SHADES = ["#33472d", "#4b6340", "#71875a"];

function Needles({ art }) {
  return (
    <g fill="none" strokeLinecap="round">
      <path d={art.twigs} stroke="#5b4a33" strokeWidth="2.6" />
      {art.layers.map((d, i) => (
        <path key={SHADES[i]} d={d} stroke={SHADES[i]} strokeWidth={1.9 - i * 0.2} />
      ))}
    </g>
  );
}

function Berry({ x, y, r }) {
  return (
    <g>
      <circle cx={x} cy={y} r={r} fill="#8a1f2d" />
      <circle cx={x + r * 0.18} cy={y + r * 0.2} r={r * 0.8} fill="#a63342" />
      <circle cx={x - r * 0.3} cy={y - r * 0.34} r={r * 0.24} fill="#f3c9cd" />
    </g>
  );
}

/* ── A spray of fir that leans in from the top-left corner ── */
const SPRAY = firPaths([
  [-10, 40, 130, 30, 300, 118, 30],
  [70, 34, 150, 90, 178, 190, 26],
  [-10, 60, 60, 130, 84, 236, 28],
  [140, 44, 220, 20, 330, 34, 24],
  [190, 66, 250, 110, 272, 178, 20],
  [30, 84, 100, 150, 140, 250, 20],
]);

export function FirSpray({ className = "" }) {
  return (
    <svg viewBox="0 0 360 280" className={`pointer-events-none ${className}`} aria-hidden="true">
      <Needles art={SPRAY} />
      <Berry x={92} y={62} r={9} />
      <Berry x={112} y={74} r={8} />
      <Berry x={94} y={82} r={7} />
      <Berry x={204} y={76} r={7} />
      <Berry x={218} y={86} r={6} />
    </svg>
  );
}

/* ── A garland in even swags, tiled from the centre outward ── */
const SWAG = 360;
const DROP = 118;
const GARLAND_W = SWAG * 6;
const swags = Array.from({ length: 6 }, (_, i) => i * SWAG);
const GARLAND = firPaths(
  swags.flatMap((x) => [
    [x, 6, x + SWAG / 2, DROP, x + SWAG, 6, 25],
    [x + 6, 14, x + SWAG / 2, DROP + 18, x + SWAG - 6, 14, 20],
  ]),
  { taper: false, spacing: 3.2 },
);
const lightY = (t) => 2 * (1 - t) * t * (DROP + 8) + 10 * (1 - 2 * t * (1 - t));
const LIGHTS = swags.flatMap((x) =>
  [0.12, 0.27, 0.42, 0.58, 0.73, 0.88].map((t, i) => ({
    x: x + SWAG * t,
    y: lightY(t) + (i % 2 ? 9 : -5),
    delay: ((x / SWAG) * 0.7 + i * 0.6) % 3.6,
  })),
);

export function Garland({ className = "" }) {
  return (
    <svg
      viewBox={`0 0 ${GARLAND_W} 110`}
      preserveAspectRatio="xMidYMin slice"
      className={`pointer-events-none block w-full ${className}`}
      aria-hidden="true"
    >
      <Needles art={GARLAND} />
      {swags.slice(1).map((x) => (
        <g key={x}>
          <Berry x={x - 9} y={16} r={8} />
          <Berry x={x + 9} y={18} r={7.5} />
          <Berry x={x} y={30} r={7} />
        </g>
      ))}
      {LIGHTS.map((l) => (
        <g key={`${l.x}`} className="garland-light" style={{ animationDelay: `-${l.delay}s` }}>
          <circle cx={l.x} cy={l.y} r="10" fill="#ffd98a" opacity=".22" />
          <circle cx={l.x} cy={l.y} r="3.4" fill="#ffe9b8" />
        </g>
      ))}
    </svg>
  );
}
