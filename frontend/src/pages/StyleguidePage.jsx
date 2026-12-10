import { Link } from "react-router-dom";
import LogoMark from "../components/LogoMark";
import Script from "../components/Script";

const SWATCHES = [
  { name: "--bg", hex: "#050B1F" },
  { name: "--surface", hex: "#0B1740" },
  { name: "--surface-2", hex: "#12235E" },
  { name: "--primary", hex: "#2563EB" },
  { name: "--primary-bright", hex: "#22C5FF" },
  { name: "--gold", hex: "#F5B93A" },
  { name: "--text", hex: "#EAF1FF" },
  { name: "--muted", hex: "#9FB3DA" },
  { name: "--success", hex: "#22C55E" },
  { name: "--warn", hex: "#F59E0B" },
  { name: "--danger", hex: "#EF4444" },
];

export default function StyleguidePage() {
  return (
    <div className="mx-auto max-w-5xl space-y-10 px-4 py-12">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <LogoMark size={44} />
          <div>
            <h1 className="text-3xl tracking-wide text-text">CareerGPT Styleguide</h1>
            <p className="text-sm text-muted">Dev reference for tokens, typography, and surfaces</p>
          </div>
        </div>
        <Link to="/" className="btn-secondary rounded-xl px-4 py-2 text-sm">
          Back Home
        </Link>
      </div>

      <section className="glass-card space-y-4 rounded-2xl p-6">
        <h2 className="text-xl text-primary-bright">Typography</h2>
        <p className="text-2xl tracking-wide">Anta — Headings, navigation, buttons, and body (16px+, regular weight)</p>
        <p className="text-lg">
          Ballet — <Script className="text-5xl text-gold">Dream. Plan. Achieve.</Script>
        </p>
        <p className="font-hand text-xl text-primary-bright">
          Patrick Hand — Mentor Agent speech bubbles, tips, and friendly hints!
        </p>
        <p className="font-mono text-sm text-gold">
          JetBrains Mono — CRS: 78/100 · SOC: 15-1252.00 · match_pct: 88%
        </p>
      </section>

      <section className="glass-card space-y-4 rounded-2xl p-6">
        <h2 className="text-xl text-primary-bright">Color Tokens</h2>
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          {SWATCHES.map((s) => (
            <div key={s.name} className="rounded-xl border border-[var(--border)] bg-bg/70 p-3">
              <div
                className="mb-2 h-10 w-full rounded-lg border border-white/10"
                style={{ backgroundColor: s.hex }}
              />
              <p className="font-mono text-xs text-text">{s.name}</p>
              <p className="font-mono text-xs text-muted">{s.hex}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="glass-card space-y-4 rounded-2xl p-6">
        <h2 className="text-xl text-primary-bright">Buttons & Cards</h2>
        <div className="flex flex-wrap gap-4">
          <button type="button" className="btn-primary rounded-xl px-6 py-2.5 text-sm">
            Primary Gradient
          </button>
          <button type="button" className="btn-secondary rounded-xl px-6 py-2.5 text-sm">
            Secondary Outlined
          </button>
        </div>
      </section>
    </div>
  );
}
