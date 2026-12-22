import { useId, useRef } from "react";
import { animate, motion, useInView, useMotionValue, useReducedMotion } from "framer-motion";
import { ArrowRight } from "lucide-react";
import config from "../../config";
import { GENNA_DATE, GIFT_PRICE, LAST_DAY, useCountdown } from "../../lib/campaign";
import { Garland } from "./Fir";
import Snow from "./Snow";

const GLASS = {
  pearl: { stops: ["#fffdf6", "#efe6d0", "#c7b488", "#8d7747"], ink: "#5e101c" },
  forest: { stops: ["#7f9670", "#47603d", "#2a3a26", "#141d12"], ink: "#f4f1e8" },
  gilt: { stops: ["#fbe9bd", "#e2be75", "#b48a40", "#6f4f1c"], ink: "#3d0811" },
};

/** One glass bauble on a thread. It swings when brushed or tapped. */
function Bauble({ value, unit, glass, drop, sway }) {
  const id = useId().replace(/[^a-zA-Z0-9]/g, "");
  const reduced = useReducedMotion();
  const ref = useRef(null);
  const inView = useInView(ref);
  const rotate = useMotionValue(0);
  const { stops, ink } = GLASS[glass];

  // Degrees per second given to the pendulum, which then settles by itself.
  const push = (speed) => {
    if (reduced) return;
    const velocity = Math.max(-60, Math.min(60, speed));
    animate(rotate, 0, { type: "spring", stiffness: 38, damping: 1.8, velocity });
  };

  return (
    <motion.div
      ref={ref}
      style={{ rotate, transformOrigin: "50% 0%" }}
      onPointerEnter={(e) => push(-(e.movementX || 4) * 8)}
      onPointerDown={(e) => {
        const r = e.currentTarget.getBoundingClientRect();
        push(e.clientX < r.left + r.width / 2 ? -60 : 60);
      }}
      className="relative w-1/4 max-w-[190px] select-none"
    >
      <motion.div
        animate={reduced || !inView ? { rotate: 0 } : { rotate: [-sway, sway, -sway] }}
        transition={{ duration: 5 + sway, repeat: Infinity, ease: "easeInOut" }}
        style={{ transformOrigin: "50% 0%" }}
      >
        {/* thread */}
        <div
          className="mx-auto w-px bg-gradient-to-b from-gilt/30 to-gilt"
          style={{ height: `clamp(${drop * 0.55}px, ${drop / 11}vw, ${drop}px)` }}
        />
        <svg viewBox="0 0 160 186" className="block w-full px-[3%]" aria-hidden="true" overflow="visible">
          <defs>
            <radialGradient id={`${id}-g`} cx=".36" cy=".3" r=".78">
              <stop offset="0" stopColor={stops[0]} />
              <stop offset=".38" stopColor={stops[1]} />
              <stop offset=".78" stopColor={stops[2]} />
              <stop offset="1" stopColor={stops[3]} />
            </radialGradient>
            <linearGradient id={`${id}-c`} x1="0" x2="1">
              <stop offset="0" stopColor="#8a682c" />
              <stop offset=".35" stopColor="#f3dca4" />
              <stop offset="1" stopColor="#8a682c" />
            </linearGradient>
            <filter id={`${id}-b`} x="-50%" y="-50%" width="200%" height="200%">
              <feGaussianBlur stdDeviation="5" />
            </filter>
          </defs>
          <circle cx="80" cy="8" r="6.5" fill="none" stroke="#ddb970" strokeWidth="2.4" />
          <path d="M66 15h28l2 15H64Z" fill={`url(#${id}-c)`} />
          <circle cx="80" cy="106" r="78" fill={`url(#${id}-g)`} />
          {/* window light, and warmth bouncing back off the berry wall */}
          <ellipse cx="50" cy="62" rx="20" ry="11" transform="rotate(-38 50 62)" fill="#fff" opacity=".6" filter={`url(#${id}-b)`} />
          <path d="M34 160A70 70 0 0 0 140 142" fill="none" stroke="#e58b95" strokeOpacity=".45" strokeWidth="5" strokeLinecap="round" filter={`url(#${id}-b)`} />
        </svg>
        <div
          className="absolute inset-x-0 bottom-0 flex aspect-square flex-col items-center justify-center"
          style={{ color: ink }}
        >
          <span className="font-heading text-[clamp(1.7rem,8.4vw,4.1rem)] leading-none lg:text-[4.1rem]">
            <span key={value} className="digit-settle">
              {String(value).padStart(2, "0")}
            </span>
          </span>
          <span className="mt-0.5 font-body text-[clamp(0.69rem,2.6vw,0.94rem)] font-semibold sm:mt-1">
            {unit}
          </span>
        </div>
      </motion.div>
    </motion.div>
  );
}

function Baubles() {
  const { days, hours, minutes, seconds } = useCountdown();
  const s = (n, word) => (n === 1 ? word : `${word}s`);
  return (
    <div className="flex items-start justify-center gap-1 sm:gap-4 lg:gap-8">
      <Bauble value={days} unit={s(days, "day")} glass="pearl" drop={150} sway={1.1} />
      <Bauble value={hours} unit={s(hours, "hour")} glass="forest" drop={225} sway={0.8} />
      <Bauble value={minutes} unit={s(minutes, "minute")} glass="gilt" drop={170} sway={1.3} />
      <Bauble value={seconds} unit={s(seconds, "second")} glass="pearl" drop={245} sway={0.9} />
    </div>
  );
}

export default function GiftCountdown() {
  return (
    <section
      id="gift"
      aria-labelledby="gift-heading"
      className="relative overflow-hidden bg-berry-dark pb-20 md:pb-28"
      style={{ backgroundImage: "radial-gradient(90% 70% at 50% 38%, #8f2331 0%, #741926 45%, #560d18 100%)" }}
    >
      <Snow />
      <Garland className="absolute inset-x-0 top-0 z-10 h-[84px] md:h-[110px]" />

      {/* Screen readers get the deadline, not a tick every second */}
      <div aria-hidden="true" className="relative mx-auto max-w-5xl px-3 pt-2 sm:px-6">
        <Baubles />
      </div>

      <div className="relative z-10 mx-auto mt-14 max-w-3xl px-6 text-center md:mt-16">
        <h2
          id="gift-heading"
          className="text-balance font-heading text-[clamp(2.2rem,5.2vw,4rem)] leading-[1.06] tracking-tight text-alabaster"
        >
          Every course is <span className="gift-price text-[0.94em] text-gilt">{GIFT_PRICE}</span> until Genna
        </h2>
        <p className="mx-auto mt-5 max-w-xl text-pretty font-body text-[16px] leading-relaxed text-alabaster/85">
          One gift price, whichever craft you choose. The offer runs until the end of {LAST_DAY}, Addis
          Ababa time, and regular prices return on Christmas Day, {GENNA_DATE}.
        </p>
        <a
          href={config.studentPortalLive ? config.coursesUrl : "#programs"}
          data-cta="gift-countdown-claim"
          className="group mt-9 inline-flex items-center gap-3 bg-alabaster px-9 py-4 font-body text-[15px] font-semibold text-berry-dark transition-colors duration-300 hover:bg-gilt"
        >
          Claim your gift
          <ArrowRight className="h-4 w-4 transition-transform duration-300 group-hover:translate-x-1" />
        </a>
      </div>
    </section>
  );
}
