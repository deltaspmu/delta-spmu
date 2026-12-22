import { useState } from "react";
import { motion, useReducedMotion } from "framer-motion";
import { ArrowRight } from "lucide-react";
import config from "../../config";
import { GIFT_PRICE } from "../../lib/campaign";
import Bow from "./Bow";
import FoilBurst from "./FoilBurst";

const PULL_DISTANCE = 48;
// Dragging would trap vertical scrolling on touch, so there the bow is a tap.
const canDrag = () => window.matchMedia("(pointer: fine)").matches;

/**
 * The hero portrait, gift-wrapped. Pulling (or pressing) the bow unties the
 * ribbon and folds the paper open. The price is always readable in the hero
 * copy beside it, so opening the gift is a pleasure and never a requirement.
 */
export default function GiftWrap({ onOpen }) {
  const [open, setOpen] = useState(false);
  const [draggable] = useState(canDrag);
  const reduced = useReducedMotion();

  const unwrap = () => {
    if (open) return;
    setOpen(true);
    onOpen?.();
  };

  return (
    <div className="gift relative" data-open={open}>
      {/* What's inside */}
      <div className="relative overflow-hidden rounded-t-[180px] rounded-b-2xl shadow-[0_30px_80px_rgba(47,61,42,0.24)]">
        <img
          src="/images/Hero_Image.jpg"
          alt="Permanent makeup artist at work"
          className="gift-photo aspect-[4/5] h-full w-full object-cover"
        />
        {open && (
          <motion.a
            href={config.studentPortalLive ? config.coursesUrl : "#programs"}
            data-cta="gift-opened-claim"
            initial={{ opacity: 0, y: reduced ? 0 : 40 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.7, ease: [0.16, 1, 0.3, 1], delay: reduced ? 0 : 1.35 }}
            className="group absolute inset-x-4 bottom-4 flex items-center justify-between gap-4 rounded-lg bg-alabaster px-5 py-4 shadow-[0_12px_32px_rgba(47,61,42,0.28)] sm:inset-x-5 sm:bottom-5"
          >
            <span>
              <span className="block font-body text-[13px] text-charcoal/80">Your gift: any course for</span>
              <span className="gift-price block text-[1.6rem] leading-tight text-berry">{GIFT_PRICE}</span>
            </span>
            <span className="inline-flex shrink-0 items-center gap-2 font-body text-[13px] font-semibold text-charcoal">
              Claim it
              <ArrowRight className="h-4 w-4 transition-transform duration-300 group-hover:translate-x-1" />
            </span>
          </motion.a>
        )}
      </div>

      {/* Wrapping paper: two halves that fold back from the middle */}
      <div className="pointer-events-none absolute inset-0" aria-hidden="true">
        <div className="gift-half gift-half-l gift-paper absolute inset-y-0 left-0 w-1/2 origin-left overflow-hidden rounded-bl-2xl rounded-tl-[180px] bg-right-top">
          <div className="absolute inset-0 bg-gradient-to-r from-black/25 via-transparent to-white/[0.07]" />
        </div>
        <div className="gift-half gift-half-r gift-paper absolute inset-y-0 right-0 w-1/2 origin-right overflow-hidden rounded-br-2xl rounded-tr-[180px] bg-left-top">
          <div className="absolute inset-0 bg-gradient-to-l from-black/30 via-black/5 to-white/[0.04]" />
        </div>

        {/* Ribbon, crossing where the bow sits */}
        <div className="gift-band-h gift-band-hl satin-x absolute left-0 top-[46%] h-[9%] w-1/2 shadow-[0_6px_14px_rgba(0,0,0,0.28)]" />
        <div className="gift-band-h gift-band-hr satin-x absolute right-0 top-[46%] h-[9%] w-1/2 shadow-[0_6px_14px_rgba(0,0,0,0.28)]" />
        <div className="gift-band-v satin-y absolute inset-y-0 left-[44.5%] w-[11%] shadow-[0_0_16px_rgba(0,0,0,0.3)]" />
      </div>

      {open && !reduced && <FoilBurst className="-inset-x-[20%] -top-[12%] h-[124%] w-[140%]" />}

      {/* The bow is the control */}
      <motion.button
        type="button"
        onClick={unwrap}
        disabled={open}
        aria-label="Pull the bow to unwrap your gift"
        data-cta="gift-unwrap"
        drag={draggable && !open && !reduced ? "y" : false}
        dragConstraints={{ top: 0, bottom: 0 }}
        dragElastic={{ top: 0.1, bottom: 0.7 }}
        onDrag={(_, info) => info.offset.y > PULL_DISTANCE && unwrap()}
        whileHover={open ? undefined : { scale: 1.04 }}
        className="absolute left-[21%] top-[36.5%] block w-[58%] rounded-2xl disabled:pointer-events-none"
      >
        <span className={`block drop-shadow-[0_14px_16px_rgba(0,0,0,0.38)] ${open ? "" : "bow-tug"}`}>
          <Bow className="block w-full" />
        </span>
      </motion.button>

      <p
        aria-hidden="true"
        className={`pointer-events-none absolute inset-x-0 bottom-[7%] text-center transition-opacity duration-200 ${
          open ? "opacity-0" : "opacity-100"
        }`}
      >
        <span className="inline-block rounded-full bg-alabaster px-4 py-2 font-body text-[13px] font-semibold text-charcoal shadow-[0_8px_20px_rgba(0,0,0,0.25)]">
          {draggable ? "Pull the bow" : "Tap the bow"}
        </span>
      </p>
    </div>
  );
}
