/**
 * Fir needles as SVG path data. Each branch is a quadratic curve
 * [x0,y0, cx,cy, x1,y1, needleLength]; needles are laid along it in three
 * depths so one garland is three paths rather than thousands of elements.
 * Deterministic, so the drawing never shifts between renders.
 */
const noise = (n) => {
  const x = Math.sin(n * 127.1) * 43758.5453;
  return x - Math.floor(x);
};

const at = ([x0, y0, cx, cy, x1, y1], t) => {
  const u = 1 - t;
  return {
    x: u * u * x0 + 2 * u * t * cx + t * t * x1,
    y: u * u * y0 + 2 * u * t * cy + t * t * y1,
    a: Math.atan2(2 * u * (cy - y0) + 2 * t * (y1 - cy), 2 * u * (cx - x0) + 2 * t * (x1 - cx)),
  };
};

export function firPaths(branches, { taper = true, spacing = 3.4 } = {}) {
  const layers = ["", "", ""];
  let twigs = "";
  let seed = 1;

  for (const branch of branches) {
    const [x0, y0, cx, cy, x1, y1, needle] = branch;
    twigs += `M${x0} ${y0}Q${cx} ${cy} ${x1} ${y1}`;
    const length = Math.hypot(cx - x0, cy - y0) + Math.hypot(x1 - cx, y1 - cy);
    const count = Math.round(length / spacing);

    for (let i = 0; i <= count; i++) {
      const t = i / count;
      const p = at(branch, t);
      const size = needle * (taper ? 1 - 0.55 * t * t : 1);
      for (const side of [-1, 1]) {
        seed += 1;
        const layer = seed % 3;
        const spread = 0.5 + noise(seed) * 0.5 + (2 - layer) * 0.12;
        const len = size * (0.72 + noise(seed + 0.5) * 0.4);
        const a = p.a + side * spread;
        const ex = p.x + Math.cos(a) * len;
        const ey = p.y + Math.sin(a) * len;
        const bend = p.a + side * spread * 1.35;
        const mx = p.x + Math.cos(bend) * len * 0.5;
        const my = p.y + Math.sin(bend) * len * 0.5;
        layers[layer] +=
          `M${p.x.toFixed(1)} ${p.y.toFixed(1)}Q${mx.toFixed(1)} ${my.toFixed(1)} ${ex.toFixed(1)} ${ey.toFixed(1)}`;
      }
    }
  }
  return { layers, twigs };
}
