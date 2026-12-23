import { ArrowRight } from "lucide-react";
import { GIFT_PRICE } from "../../lib/campaign";
import TimeLeft from "./TimeLeft";

/** Stays put while the page scrolls: the offer and the clock are never lost. */
export default function OfferStrip() {
  return (
    <a
      href="#programs"
      data-cta="gift-strip"
      className="group flex h-10 items-center justify-center gap-3 bg-berry px-4 font-body text-[13px] text-alabaster transition-colors duration-300 hover:bg-berry-dark sm:gap-6"
    >
      <span className="whitespace-nowrap">
        <span className="hidden sm:inline">Our Christmas gift: every course </span>
        <span className="sm:hidden">Any course </span>
        <strong className="font-bold">{GIFT_PRICE}</strong>
      </span>
      <TimeLeft className="text-gilt" />
      <span className="hidden items-center gap-1.5 font-semibold md:inline-flex">
        Choose yours
        <ArrowRight className="h-3.5 w-3.5 transition-transform duration-300 group-hover:translate-x-1" />
      </span>
    </a>
  );
}
