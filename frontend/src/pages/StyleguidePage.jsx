import { Eye, EyeOff } from "lucide-react";
import { useState } from "react";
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
  const [showPw, setShowPw] = useState(false);

  return (
    <div className="mx-auto max-w-5xl space-y-10 px-4 py-12">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <LogoMark size={44} />
          <div>
            <h1 className="text-3xl tracking-wide text-text">CareerGPT Styleguide</h1>
            <p className="text-sm text-muted">Dev reference for tokens, typography, and form controls</p>
          </div>
        </div>
        <Link to="/" className="btn-secondary px-4 py-2 text-sm">
          Back Home
        </Link>
      </div>

      <section className="surface-card space-y-4 p-6">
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

      <section className="surface-card space-y-4 p-6">
        <h2 className="text-xl text-primary-bright">Color Tokens</h2>
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          {SWATCHES.map((s) => (
            <div key={s.name} className="rounded-[10px] border border-[var(--border)] bg-bg/70 p-3">
              <div
                className="mb-2 h-10 w-full rounded-[8px] border border-white/10"
                style={{ backgroundColor: s.hex }}
              />
              <p className="font-mono text-xs text-text">{s.name}</p>
              <p className="font-mono text-xs text-muted">{s.hex}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="surface-card space-y-4 p-6">
        <h2 className="text-xl text-primary-bright">Form Controls (Contrast &gt; 7:1)</h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <div>
            <label htmlFor="sg-normal" className="mb-1 block text-xs text-muted">Normal</label>
            <input id="sg-normal" placeholder="Type here..." className="w-full px-3 py-2 text-sm" />
          </div>
          <div>
            <label htmlFor="sg-filled" className="mb-1 block text-xs text-muted">Filled</label>
            <input id="sg-filled" defaultValue="siva.reddy@rgmcet.ac.in" className="w-full px-3 py-2 text-sm" />
          </div>
          <div>
            <label htmlFor="sg-disabled" className="mb-1 block text-xs text-muted">Disabled</label>
            <input id="sg-disabled" disabled defaultValue="Read-only / disabled" className="w-full px-3 py-2 text-sm" />
          </div>
          <div>
            <label htmlFor="sg-error" className="mb-1 block text-xs text-muted">Error State</label>
            <input id="sg-error" aria-invalid="true" defaultValue="12.5" className="w-full px-3 py-2 text-sm" />
            <p className="mt-1 text-xs text-danger">CGPA must be between 0 and 10</p>
          </div>
          <div>
            <label htmlFor="sg-select" className="mb-1 block text-xs text-muted">Select Dropdown</label>
            <select id="sg-select" className="w-full px-3 py-2 text-sm">
              <option>Software Developers</option>
              <option>Web Developers</option>
              <option>Data Scientists</option>
            </select>
          </div>
          <div>
            <label htmlFor="sg-pw" className="mb-1 block text-xs text-muted">Password Toggle</label>
            <div className="relative">
              <input
                id="sg-pw"
                type={showPw ? "text" : "password"}
                defaultValue="secret123"
                className="w-full px-3 py-2 pr-10 text-sm"
              />
              <button
                type="button"
                aria-label={showPw ? "Hide password" : "Show password"}
                onClick={() => setShowPw((v) => !v)}
                className="absolute right-2.5 top-2.5 text-muted hover:text-primary-bright"
              >
                {showPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          </div>
        </div>
      </section>

      <section className="surface-card space-y-4 p-6">
        <h2 className="text-xl text-primary-bright">Buttons</h2>
        <div className="flex flex-wrap gap-4">
          <button type="button" className="btn-primary px-6 py-2.5 text-sm">
            Primary Gradient
          </button>
          <button type="button" className="btn-secondary px-6 py-2.5 text-sm">
            Secondary Outlined
          </button>
        </div>
      </section>
    </div>
  );
}
