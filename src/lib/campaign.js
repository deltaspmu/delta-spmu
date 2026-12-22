/**
 * Christmas gift campaign: every course for one price, until Genna
 * (Ethiopian Christmas, 7 January).
 *
 * This file is the single source for the offer. When `endsAt` passes, every
 * campaign element on the site disappears and the normal site returns, with no
 * deploy needed.
 *
 * IMPORTANT: this only changes what the marketing site says. The amount charged
 * at checkout is `LMS Course.course_price` in Frappe, so those prices must be
 * set to `giftPrice` when this goes live and restored when it ends.
 */
import { useSyncExternalStore } from "react";

export const CAMPAIGN = {
  giftPrice: 5000,

  // The first moment of Genna in Addis Ababa. All date copy follows from this.
  endsAt: "2027-01-07T00:00:00+03:00",

  // Regular prices by course name, from the live catalogue on 2026-12-22. Kept
  // here because once checkout is set to the gift price the API can no longer
  // say what a course normally costs.
  regularPrices: {
    "professional-certificate-in-ombre-brows-artistry": 35000,
    "professional-certificate-in-bridal-makeup-artistry": 21500,
    "professional-certificate-in-nano-brows-artistry": 12500,
    "professional-certificate-in-lip-blush-lip-neutralization": 12500,
  },
};

const END = Date.parse(CAMPAIGN.endsAt);
const regular = Object.values(CAMPAIGN.regularPrices);

export const formatEtb = (n) => `${n.toLocaleString("en-US")} ETB`;

export const GIFT_PRICE = formatEtb(CAMPAIGN.giftPrice);
export const REGULAR_FROM = Math.min(...regular);
export const REGULAR_TO = Math.max(...regular);
// Rounded down, so "up to" never overstates the saving.
export const MAX_PERCENT = Math.floor((1 - CAMPAIGN.giftPrice / REGULAR_TO) * 100);

const addisDate = (time, options) =>
  new Intl.DateTimeFormat("en-GB", {
    timeZone: "Africa/Addis_Ababa",
    day: "numeric",
    month: "long",
    ...options,
  })
    .format(new Date(time))
    .replace(",", "");

// The last day of the offer, "Wednesday 6 January", and Genna itself, "7 January".
export const LAST_DAY = addisDate(END - 1, { weekday: "long" });
export const GENNA_DATE = addisDate(END);

/** Regular price and saving for a course, or null when we don't know it. */
export function savingFor(courseName) {
  const price = CAMPAIGN.regularPrices[courseName];
  if (!price || price <= CAMPAIGN.giftPrice) return null;
  return { regular: price, saved: price - CAMPAIGN.giftPrice };
}

/* ── One shared clock, so every countdown on the page ticks together ── */

// Dev only: ?now=2027-01-06T23:59:50%2B03:00 rehearses any moment.
const rehearsal = import.meta.env.DEV
  ? Date.parse(new URLSearchParams(window.location.search).get("now") || "")
  : NaN;
const offset = Number.isNaN(rehearsal) ? 0 : rehearsal - Date.now();

const readSeconds = () => Math.max(0, Math.ceil((END - Date.now() - offset) / 1000));

let secondsLeft = readSeconds();
let timer = null;
const listeners = new Set();

function tick() {
  const next = readSeconds();
  if (next !== secondsLeft) {
    secondsLeft = next;
    listeners.forEach((notify) => notify());
  }
  if (next === 0) {
    clearInterval(timer);
    timer = null;
  }
}

function subscribe(notify) {
  listeners.add(notify);
  if (!timer && readSeconds() > 0) timer = setInterval(tick, 250);
  return () => {
    listeners.delete(notify);
    if (!listeners.size) {
      clearInterval(timer);
      timer = null;
    }
  };
}

/** True while the offer runs. Re-renders only when that changes. */
export const useCampaignActive = () =>
  useSyncExternalStore(subscribe, () => secondsLeft > 0);

/** Time left, updated every second. */
export function useCountdown() {
  const s = useSyncExternalStore(subscribe, () => secondsLeft);
  return {
    days: Math.floor(s / 86400),
    hours: Math.floor(s / 3600) % 24,
    minutes: Math.floor(s / 60) % 60,
    seconds: s % 60,
  };
}
