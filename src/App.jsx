/* ── UI chrome ── */
import NoiseOverlay from "./components/ui/NoiseOverlay";
import SmoothScroll from "./components/ui/SmoothScroll";
import CustomCursor from "./components/ui/CustomCursor";

/* ── Christmas campaign (removes itself when the offer ends) ── */
import GiftCountdown from "./components/christmas/GiftCountdown";
import { useCampaignActive } from "./lib/campaign";

/* ── Sections ── */
import Hero from "./components/Hero";
import About from "./components/About";
import Founder from "./components/Founder";
import BusinessEdge from "./components/BusinessEdge";
import HowItWorks from "./components/HowItWorks";
import Programs from "./components/Programs";
import Certification from "./components/Certification";
import Safety from "./components/Safety";
import Admissions from "./components/Admissions";
import FAQ from "./components/FAQ";
import Contact from "./components/Contact";
import FooterCTA from "./components/FooterCTA";

function App() {
  const christmas = useCampaignActive();

  return (
    <div data-season={christmas ? "christmas" : undefined}>
      {/* ── Persistent overlays ── */}
      <NoiseOverlay />
      <CustomCursor />

      {/* ── Main content ── */}
      <SmoothScroll>
        <main>
          <Hero />
          {christmas && <GiftCountdown />}
          <About />
          <Founder />
          <BusinessEdge />
          <HowItWorks />
          <Programs />
          <Certification />
          <Safety />
          <Admissions />
          <FAQ />
          <Contact />
          <FooterCTA />
        </main>
      </SmoothScroll>
    </div>
  );
}

export default App;
