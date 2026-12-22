import { useCountdown } from "../../lib/campaign";

const pad = (n) => String(n).padStart(2, "0");

/** Compact countdown: 2d 03h 51m 08s. Each digit has its own cell, because
    Visia Pro has no tabular figures and the line would jitter every second. */
export default function TimeLeft({ className = "" }) {
  const { days, hours, minutes, seconds } = useCountdown();
  const units = [
    [String(days), "d"],
    [pad(hours), "h"],
    [pad(minutes), "m"],
    [pad(seconds), "s"],
  ];
  return (
    <span className={`inline-flex gap-2 whitespace-nowrap ${className}`}>
      {units.map(([value, unit]) => (
        <span key={unit}>
          {[...value].map((digit, i) => (
            <span key={i} className="inline-block w-[0.64em] text-center font-semibold">
              {digit}
            </span>
          ))}
          {unit}
        </span>
      ))}
    </span>
  );
}
