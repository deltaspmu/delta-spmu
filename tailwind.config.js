/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        /* ── Surfaces ── */
        alabaster: "#F4F1E8",      // warm cream background
        cream: "#F4F1E8",          // alias

        /* ── Deep forest-olive — headings, dark sections, dark text ── */
        charcoal: "#2F3D2A",
        "charcoal-light": "#445239",

        /* ── Olive / sage — primary brand green: top bar, primary buttons, bands ── */
        olive: "#8B8D5A",
        "olive-dark": "#73754A",
        "olive-light": "#A6A877",

        /* ── Terracotta / copper — accent pop: highlighted words, key CTAs, links ── */
        /*    Driven by CSS variables (src/index.css) so a seasonal campaign can
              re-tint the accent; the defaults are #C0703C / #A5592C. */
        terracotta: "rgb(var(--accent) / <alpha-value>)",
        "terracotta-dark": "rgb(var(--accent-dark) / <alpha-value>)",

        /* ── Champagne tan — soft icon circles & dividers ── */
        tan: "#D8C7A1",

        /* ── Legacy aliases (back-compat for existing components):
              the old gold "nude" tokens now resolve to the terracotta accent ── */
        nude: "rgb(var(--accent) / <alpha-value>)",
        "nude-dark": "rgb(var(--accent-dark) / <alpha-value>)",

        /* ── Christmas campaign ── */
        berry: "#8A1F2D",
        "berry-dark": "#5E101C",
        "berry-light": "#B23A48",
        gilt: "#DDB970",
      },
      fontFamily: {
        heading: ["Wensley", "serif"],
        body: ["Visia Pro", "sans-serif"],
      },
      letterSpacing: {
        editorial: "0.08em",
        wide: "0.2em",
      },
    },
  },
  plugins: [],
};
