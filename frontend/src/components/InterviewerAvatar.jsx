export default function InterviewerAvatar({ speaking = false, thinking = false, label = "AI Interviewer" }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-[18px] border border-[var(--border)] bg-surface-2/50 p-6">
      <div
        className={`relative flex h-36 w-36 items-center justify-center rounded-full border-2 transition-all duration-300 ${
          speaking
            ? "border-primary-bright bg-primary/20 shadow-[0_0_28px_rgba(34,197,255,0.35)]"
            : thinking
              ? "border-gold/70 bg-gold/10 animate-pulse"
              : "border-[var(--border)] bg-bg/80"
        }`}
      >
        <svg viewBox="0 0 120 120" className="h-24 w-24" aria-hidden="true">
          {/* Stylized robot head (distinct from CareerGPT logo) */}
          <rect x="24" y="28" width="72" height="58" rx="16" fill="#0B1740" stroke="#22C5FF" strokeWidth="2.5" />
          <line x1="60" y1="14" x2="60" y2="28" stroke="#22C5FF" strokeWidth="2.5" />
          <circle cx="60" cy="12" r="4" fill={speaking ? "#22C5FF" : "#F5B93A"} />
          {/* Visor */}
          <rect x="34" y="44" width="52" height="22" rx="8" fill="#050B1F" stroke="#2563EB" strokeWidth="1.5" />
          {/* Eyes / visor pulse */}
          <circle cx="47" cy="55" r={speaking ? "4.5" : "3.5"} fill="#22C5FF" />
          <circle cx="73" cy="55" r={speaking ? "4.5" : "3.5"} fill="#22C5FF" />
          {/* Voice sound bars */}
          <rect x="44" y="73" width="5" height={speaking ? "8" : "3"} rx="2" fill="#22C5FF" />
          <rect x="53" y="71" width="5" height={speaking ? "11" : "3"} rx="2" fill="#22C5FF" />
          <rect x="62" y="71" width="5" height={speaking ? "11" : "3"} rx="2" fill="#22C5FF" />
          <rect x="71" y="73" width="5" height={speaking ? "8" : "3"} rx="2" fill="#22C5FF" />
        </svg>
      </div>
      <p className="mt-3 font-mono text-xs uppercase tracking-widest text-primary-bright">{label}</p>
      <p className="mt-1 font-mono text-[11px] text-muted">
        {speaking ? "Speaking..." : thinking ? "Reviewing your answer..." : "Listening to you"}
      </p>
    </div>
  );
}

