import { useId } from "react";

/**
 * Satin bow, drawn around a knot at (120, 78). Loops, tails and knot are
 * separate groups so GiftWrap can untie them (see .bow-part in index.css).
 */
function Loop({ id }) {
  return (
    <>
      {/* outer satin */}
      <path
        d="M121 76C108 48 72 12 38 14 10 16 2 44 10 70c8 27 36 38 62 30 22-7 38-14 49-24Z"
        fill={`url(#${id}-loop)`}
      />
      {/* inside of the loop */}
      <path
        d="M104 74C88 56 62 38 42 42 27 45 25 60 33 71c9 12 28 14 45 10 10-2 19-4 26-7Z"
        fill={`url(#${id}-inner)`}
      />
      {/* the light along the top fold */}
      <path
        d="M108 60C92 38 64 21 41 22 24 23 15 36 15 52"
        fill="none"
        stroke="#e28a94"
        strokeOpacity=".55"
        strokeWidth="3"
        strokeLinecap="round"
      />
      {/* gathers at the knot */}
      <path
        d="M118 72C106 62 97 56 86 51M118 80c-14 5-25 9-40 12M116 76c-9-1-16-1-24-1"
        fill="none"
        stroke="#4a0b15"
        strokeOpacity=".5"
        strokeWidth="1.6"
        strokeLinecap="round"
      />
    </>
  );
}

export default function Bow({ className = "" }) {
  const id = useId().replace(/[^a-zA-Z0-9]/g, "");
  return (
    <svg viewBox="0 0 240 210" className={className} aria-hidden="true" overflow="visible">
      <defs>
        <linearGradient id={`${id}-loop`} x1="0" y1="0" x2=".75" y2="1">
          <stop offset="0" stopColor="#8a1f2d" />
          <stop offset=".3" stopColor="#c04a58" />
          <stop offset=".55" stopColor="#98283a" />
          <stop offset="1" stopColor="#641320" />
        </linearGradient>
        <linearGradient id={`${id}-inner`} x1="0" y1="0" x2="1" y2=".6">
          <stop offset="0" stopColor="#7a1a27" />
          <stop offset="1" stopColor="#3d0811" />
        </linearGradient>
        <linearGradient id={`${id}-tail`} x1="0" y1="0" x2="1" y2=".25">
          <stop offset="0" stopColor="#701624" />
          <stop offset=".45" stopColor="#b84351" />
          <stop offset="1" stopColor="#7a1a28" />
        </linearGradient>
        <linearGradient id={`${id}-knot`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#cf5e6b" />
          <stop offset=".5" stopColor="#98283a" />
          <stop offset="1" stopColor="#5e101c" />
        </linearGradient>
      </defs>

      <g className="bow-part bow-tails">
        <path d="M112 84c-6 34-24 66-50 98l25-3 11 23c22-38 30-74 31-114Z" fill={`url(#${id}-tail)`} />
        <path d="M128 84c4 36 20 70 44 104l-24-6-15 20c-16-38-22-76-21-114Z" fill={`url(#${id}-tail)`} />
        <path
          d="M116 100c-6 28-16 52-30 76M127 102c4 28 12 52 23 76"
          fill="none"
          stroke="#e28a94"
          strokeOpacity=".35"
          strokeWidth="2"
          strokeLinecap="round"
        />
      </g>
      <g className="bow-part bow-loop-l">
        <Loop id={id} />
      </g>
      <g className="bow-part bow-loop-r">
        <g transform="matrix(-1 0 0 1 240 0)">
          <Loop id={id} />
        </g>
      </g>
      <g className="bow-part bow-knot">
        <path
          d="M106 62c8-5 20-5 28 0 5 9 5 23 0 33-8 5-20 5-28 0-5-10-5-24 0-33Z"
          fill={`url(#${id}-knot)`}
        />
        <path
          d="M112 66c-2 8-2 16 0 25M121 65c1 9 1 17-1 27"
          fill="none"
          stroke="#4a0b15"
          strokeOpacity=".4"
          strokeWidth="1.4"
          strokeLinecap="round"
        />
      </g>
    </svg>
  );
}
