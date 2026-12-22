import { useEffect, useRef, useState } from "react";
import { motion, useScroll, useTransform } from "framer-motion";
import { ArrowRight } from "lucide-react";
import config from "../config";
import { getPublicCourses } from "../lib/api";
import { GIFT_PRICE, LAST_DAY, formatEtb, savingFor, useCampaignActive } from "../lib/campaign";
import Bow from "./christmas/Bow";

// Shown only until the live catalogue loads (or if it cannot be reached). They
// carry no discount / "coming soon" tags and link to the full course list,
// because those facts come from the backend.
const FALLBACK_PROGRAMS = [
  {
    number: "01",
    title: "Ombré Brows Artistry",
    description:
      "Our flagship certification. Master soft, gradient ombré brows — from skin science and color theory through brow mapping, machine work, and a full live procedure.",
  },
  {
    number: "02",
    title: "Bridal Makeup Artistry",
    description:
      "Long-lasting, camera-ready bridal artistry: skin prep, flawless base, sculpting, eyes and brows, client consultation, and the business of bridal beauty.",
  },
  {
    number: "03",
    title: "Nano Brows Artistry",
    description:
      "Ultra-fine, machine hairstrokes that mimic natural brow hair for precise, realistic definition across a wide range of skin types.",
  },
  {
    number: "04",
    title: "Lip Blush & Lip Neutralization",
    description:
      "Enhance natural lip color and shape with soft lip blush, and correct dark or cool lips with professional neutralization techniques.",
  },
];

const pad = (n) => String(n).padStart(2, "0");

function toProgram(course, i) {
  const upcoming = Number(course.upcoming) === 1;
  const pct = Math.round(Number(course.discount_percent) || 0);
  return {
    name: course.name,
    number: pad(i + 1),
    title: course.title,
    description: course.short_introduction || "",
    href: `${config.studentPortalUrl}/course/${encodeURIComponent(course.name)}`,
    comingSoon: upcoming,
    promo: !upcoming && pct > 0 ? `${pct}% Off` : null,
  };
}

/* What the card costs as a gift. The regular price is only shown when we know it. */
function GiftPriceTag({ program }) {
  const saving = savingFor(program.name);
  return (
    <div className="mt-10 border-t border-white/10 pt-6">
      {saving && (
        <p className="font-body text-[15px] text-white/70">
          <span className="sr-only">Regular price </span>
          <s className="price-struck">{formatEtb(saving.regular)}</s>
        </p>
      )}
      <p className="gift-price mt-1 text-[2.5rem] leading-none text-gilt">
        <span className="sr-only">Christmas price </span>
        {GIFT_PRICE}
      </p>
      <div className="mt-5 flex flex-wrap items-center justify-between gap-x-4 gap-y-2 font-body text-[14px]">
        <span className="text-white/75">
          {program.comingSoon
            ? "Registration not open yet"
            : saving
              ? `You save ${formatEtb(saving.saved)}`
              : "Christmas gift price"}
        </span>
        <span className="inline-flex items-center gap-2 font-semibold text-white">
          {/* Fallback cards have no name, so we can't say the course is open */}
          {program.comingSoon || !program.name ? "See the course" : "Claim this gift"}
          <ArrowRight className="h-4 w-4 transition-transform duration-300 group-hover:translate-x-1.5" />
        </span>
      </div>
    </div>
  );
}

function ProgramCard({ program, index, christmas }) {
  const href = program.href || config.coursesUrl;
  const badge = program.comingSoon ? "Coming Soon" : christmas ? null : program.promo;
  return (
    <motion.div
      initial={{ opacity: 0, y: 50 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: "0px 0px -60px 0px" }}
      transition={{
        duration: 0.7,
        ease: [0.25, 0.46, 0.45, 0.94],
        delay: index * 0.1,
      }}
      className="h-full"
    >
      <motion.a
        href={href}
        data-cta={christmas ? "program-claim-gift" : "program-learn-more"}
        aria-label={christmas ? undefined : `Learn more about ${program.title}`}
        whileHover={{ scale: 1.015 }}
        transition={{ type: "spring", stiffness: 300, damping: 25 }}
        className={`group relative flex h-full flex-col justify-between no-underline overflow-hidden p-8 transition-all duration-500 hover:shadow-[inset_0_0_60px_rgba(209,191,174,0.05),0_25px_80px_rgba(0,0,0,0.25)] md:p-10 lg:p-12 ${
          christmas ? "bg-[#38482f] pr-20 md:pr-20 lg:pr-24" : "bg-charcoal"
        }`}
      >
        {/* Each course is a wrapped gift: one ribbon, tied near the top */}
        {christmas && (
          <span aria-hidden="true" className="pointer-events-none absolute inset-y-0 right-7 w-5 lg:right-9">
            <span className="satin-y absolute inset-0 shadow-[0_0_10px_rgba(0,0,0,0.3)]" />
            <span className="absolute left-1/2 top-7 block w-[74px] -translate-x-1/2 drop-shadow-[0_6px_6px_rgba(0,0,0,0.35)]">
              <span className="block origin-[50%_38%] transition-transform duration-500 ease-out group-hover:rotate-[-7deg] group-hover:scale-110">
                <Bow className="block w-full" />
              </span>
            </span>
          </span>
        )}
        {/* Hover border reveal — all four sides */}
        <div className="pointer-events-none absolute inset-0 border border-transparent transition-colors duration-700 group-hover:border-nude/20" />
        {/* Top accent line */}
        <div className="absolute left-0 top-0 h-[1.5px] w-0 bg-gradient-to-r from-nude via-nude-dark to-transparent transition-all duration-700 ease-out group-hover:w-full" />

        {/* Status / promo badge */}
        {badge && (
          <span
            className={
              "absolute top-8 z-10 px-3 py-1 font-body text-[10px] font-semibold uppercase tracking-wide md:top-10 " +
              (christmas ? "right-24 lg:right-28 " : "right-8 md:right-10 ") +
              (program.comingSoon
                ? `border border-white/15 bg-charcoal/70 ${christmas ? "text-white/85" : "text-white/55"}`
                : "border border-nude/40 bg-nude/10 text-nude")
            }
          >
            {badge}
          </span>
        )}

        <div>
          {/* Number badge */}
          <div className="mb-10 flex items-center gap-4">
            <span className="flex h-8 w-8 items-center justify-center border border-white/[0.08] font-body text-[11px] font-semibold text-nude/70 transition-colors duration-500 group-hover:border-nude/30 group-hover:text-nude">
              {program.number}
            </span>
            <div className="h-[1px] w-0 bg-nude/30 transition-all duration-700 group-hover:w-12" />
          </div>

          {/* Title */}
          <h3 className="font-heading text-[clamp(1.5rem,2.5vw,2rem)] leading-[1.1] tracking-tight text-white">
            {program.title}
          </h3>

          {/* Description */}
          <p
            className={`mt-5 font-body text-[14px] font-light leading-[1.75] transition-colors duration-500 ${
              christmas ? "text-white/75" : "text-white/40 group-hover:text-white/60"
            }`}
          >
            {program.description}
          </p>
        </div>

        {/* Bottom CTA */}
        {christmas ? (
          <GiftPriceTag program={program} />
        ) : (
        <div className="mt-10 flex items-center gap-3 border-t border-white/[0.05] pt-6 transition-colors duration-500 group-hover:border-nude/15">
          <span className="font-body text-[11px] font-semibold uppercase tracking-wide text-white/30 transition-colors duration-300 group-hover:text-nude">
            Learn More
          </span>
          <ArrowRight className="h-3.5 w-3.5 text-white/30 transition-all duration-300 group-hover:translate-x-2 group-hover:text-nude" />
        </div>
        )}

        {/* Ghost number */}
        <span className="pointer-events-none absolute -bottom-6 -right-3 select-none font-heading text-[8rem] leading-none text-white/[0.015] transition-colors duration-700 group-hover:text-nude/[0.04] lg:text-[10rem]">
          {program.number}
        </span>
      </motion.a>
    </motion.div>
  );
}

function ImageTile({ spanClass }) {
  const ref = useRef(null);
  const { scrollYProgress } = useScroll({
    target: ref,
    offset: ["start end", "end start"],
  });
  const imageY = useTransform(scrollYProgress, [0, 1], ["0%", "-12%"]);
  const imageScale = useTransform(scrollYProgress, [0, 0.5, 1], [1.15, 1.05, 1]);

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, clipPath: "inset(8% 8% 8% 8%)" }}
      whileInView={{ opacity: 1, clipPath: "inset(0% 0% 0% 0%)" }}
      viewport={{ once: true, margin: "0px 0px -60px 0px" }}
      transition={{ duration: 1.4, ease: [0.65, 0, 0.35, 1] }}
      className={"relative h-full min-h-[400px] overflow-hidden md:min-h-0 " + spanClass}
    >
      <motion.img
        src="/images/Academic programs.jpg"
        alt="Delta SPMU Academy student practicing brow techniques"
        className="absolute inset-0 h-full w-full object-cover"
        style={{ y: imageY, scale: imageScale }}
      />

      {/* Cinematic overlays */}
      <div className="absolute inset-0 bg-gradient-to-t from-charcoal/60 via-charcoal/5 to-charcoal/20" />
      <div className="absolute inset-0 bg-nude/[0.04] mix-blend-multiply" />

      {/* Bottom caption */}
      <div className="absolute bottom-0 left-0 right-0 p-8 md:p-10">
        <div className="mb-3 h-[1px] w-10 bg-white/20" />
        <p className="font-body text-[10px] font-semibold uppercase tracking-widest text-white/50">
          Addis Ababa Campus
        </p>
        <p className="mt-1.5 font-heading text-xl leading-tight text-white/90">
          Where precision meets artistry
        </p>
      </div>
    </motion.div>
  );
}

export default function Programs() {
  const [programs, setPrograms] = useState(() => FALLBACK_PROGRAMS);
  const christmas = useCampaignActive();

  useEffect(() => {
    let cancelled = false;
    getPublicCourses()
      .then((courses) => {
        if (!cancelled && courses.length) setPrograms(courses.map(toProgram));
      })
      .catch(() => {
        // Keep the fallback cards; they still lead to the course list.
      });
    return () => {
      cancelled = true;
    };
  }, []);

  // The image tile fills whatever is left of the last 12-column row.
  const rest = programs.length % 3;
  const imageSpan = rest === 1 ? "md:col-span-8" : rest === 2 ? "md:col-span-4" : "md:col-span-12";

  return (
    <section id="programs" className="relative bg-charcoal py-20 sm:py-28 md:py-40">
      <div className="mx-auto max-w-7xl px-6 lg:px-12">
        {/* Section header */}
        <div className="mb-20 flex flex-col items-start justify-between gap-8 md:mb-28 md:flex-row md:items-end">
          <div>
            <motion.p
              initial={{ opacity: 0, y: 20 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true }}
              transition={{ duration: 0.7, ease: [0.25, 0.46, 0.45, 0.94] }}
              className="mb-4 font-body text-[11px] font-semibold uppercase tracking-wide text-nude/60"
            >
              Academic Programs
            </motion.p>

            <motion.h2
              initial={{ opacity: 0, y: 30 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true }}
              transition={{
                duration: 0.8,
                ease: [0.25, 0.46, 0.45, 0.94],
                delay: 0.1,
              }}
              className="max-w-xl font-heading text-[clamp(1.8rem,3.8vw,3rem)] leading-[1.12] tracking-tight text-white"
            >
              {christmas ? (
                <>
                  Choose the Course{" "}
                  <span className="italic text-nude">You Want to Unwrap</span>
                </>
              ) : (
                <>
                  Professional Training for{" "}
                  <span className="italic text-nude">Every Stage</span>{" "}
                  of Your Career
                </>
              )}
            </motion.h2>
          </div>

          <motion.p
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            transition={{ duration: 0.7, delay: 0.2, ease: [0.25, 0.46, 0.45, 0.94] }}
            className={`max-w-xs font-body leading-relaxed ${
              christmas ? "text-[15px] text-white/75" : "text-[13px] font-light text-white/35"
            }`}
          >
            {christmas
              ? `Every course is ${GIFT_PRICE} until the end of ${LAST_DAY}. Register for an open course today, with more coming soon.`
              : "Professional certifications spanning permanent makeup and bridal beauty — register for an open course today, with more coming soon."}
          </motion.p>
        </div>

        <div className="grid gap-2 md:grid-cols-12 md:auto-rows-[minmax(320px,1fr)]">
          {programs.map((program, i) => (
            <div key={program.href || program.title} className="md:col-span-4">
              <ProgramCard program={program} index={i} christmas={christmas} />
            </div>
          ))}
          <ImageTile spanClass={imageSpan} />
        </div>
      </div>
    </section>
  );
}
