import {
  ArrowRight,
  Check,
  GitBranch,
  Play,
  Terminal,
  Video,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import HeroWebGLBg from "../components/HeroWebGLBg";
import LogoMark from "../components/LogoMark";
import Script from "../components/Script";
import Term, { GLOSSARY } from "../components/Term";
import videoCaptions from "../config/videoCaptions.json";
import { useAuth } from "../context/AuthContext";

const TERMINAL_LINES = [
  { text: '$ careergpt analyze --resume siva_reddy.pdf --role "Full Stack Developer"', color: "text-text" },
  { text: "> parsing resume.............. done", color: "text-muted" },
  { text: "> ATS score ........... 74/100", color: "text-gold" },
  { text: "> missing keywords .... Docker, System Design, CI/CD", color: "text-warn" },
  { text: "> interview.start()  -> 5 questions queued", color: "text-primary-bright" },
  { text: "> crs.compute() ....... 76/100  (+12 interview, +10 ATS, -6 skills)", color: "text-success" },
];

const VIDEO_KEYS = ["video1", "video2", "video3", "video4", "video5", "video6"];

const PIPELINE_STEPS = [
  "upload",
  "analyze",
  "practice",
  "close gaps",
  "get matched",
  "track score",
];

const BUILT_WITH = [
  "Resume ATS",
  "Mock Interview",
  "Live Captions",
  "Skill Gap",
  "Live Jobs",
  "Readiness Score",
  "AI Mentor",
  "Portfolio",
];

function parseVtt(vttText) {
  const cues = [];
  const blocks = vttText.replace(/\r/g, "").split(/\n\n+/);
  const toSec = (ts) => {
    const parts = ts.trim().split(":").map(Number);
    if (parts.length === 3) return parts[0] * 3600 + parts[1] * 60 + parts[2];
    if (parts.length === 2) return parts[0] * 60 + parts[1];
    return 0;
  };
  for (const block of blocks) {
    const lines = block.split("\n").filter(Boolean);
    const timingIdx = lines.findIndex((l) => l.includes("-->"));
    if (timingIdx === -1) continue;
    const [startRaw, endRaw] = lines[timingIdx].split("-->");
    const text = lines.slice(timingIdx + 1).join(" ").trim();
    if (text) {
      cues.push({ start: toSec(startRaw), end: toSec(endRaw.split(" ")[0]), text });
    }
  }
  return cues;
}

function AnimatedTerminal() {
  const [lineCount, setLineCount] = useState(1);

  useEffect(() => {
    const timer = setInterval(() => {
      setLineCount((prev) => (prev >= TERMINAL_LINES.length ? 1 : prev + 1));
    }, 1100);
    return () => clearInterval(timer);
  }, []);

  return (
    <div className="surface-card overflow-hidden border border-[var(--border)] shadow-[0_16px_40px_rgba(3,8,25,0.65)]">
      <div className="flex items-center justify-between border-b border-[var(--border)] bg-surface-2/80 px-4 py-2.5">
        <div className="flex items-center gap-2">
          <span className="h-2.5 w-2.5 rounded-full bg-danger/80" />
          <span className="h-2.5 w-2.5 rounded-full bg-warn/80" />
          <span className="h-2.5 w-2.5 rounded-full bg-success/80" />
        </div>
        <span className="font-mono text-xs text-muted">careergpt-cli — bash</span>
        <Terminal className="h-3.5 w-3.5 text-primary-bright" />
      </div>
      <div className="min-h-[210px] space-y-2 bg-bg/95 p-5 font-mono text-xs leading-relaxed sm:text-sm">
        {TERMINAL_LINES.slice(0, lineCount).map((line) => (
          <div key={line.text} className={line.color}>
            {line.text}
          </div>
        ))}
        <span className="inline-block h-4 w-2 animate-pulse bg-primary-bright align-middle" />
      </div>
    </div>
  );
}

function VideoBlock({ id, videoItem, index, isLoggedIn }) {
  const containerRef = useRef(null);
  const videoRef = useRef(null);
  const [loaded, setLoaded] = useState(false);
  const [cues, setCues] = useState([]);
  const [subtitle, setSubtitle] = useState("");
  const [ccOn, setCcOn] = useState(true);

  const meta = videoCaptions[id] || {
    tag: `// 0${index + 1}`,
    title: `module_${index + 1}()`,
    text: "Walkthrough video.",
    bullets: [],
    route: "/app/dashboard",
  };

  useEffect(() => {
    if (!videoItem?.vtt) return undefined;
    let active = true;
    fetch(videoItem.vtt)
      .then((r) => (r.ok ? r.text() : ""))
      .then((txt) => {
        if (active && txt) setCues(parseVtt(txt));
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [videoItem?.vtt]);

  useEffect(() => {
    const el = containerRef.current;
    if (!el || typeof IntersectionObserver === "undefined") {
      videoRef.current?.play().catch(() => {});
      return undefined;
    }
    const obs = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          videoRef.current?.play().catch(() => {});
        } else {
          videoRef.current?.pause();
        }
      },
      { rootMargin: "800px 0px", threshold: 0.05 }
    );
    obs.observe(el);
    return () => obs.disconnect();
  }, []);

  const handleTimeUpdate = () => {
    if (!videoRef.current || !cues.length) return;
    const t = videoRef.current.currentTime;
    const activeCue = cues.find((c) => t >= c.start && t <= c.end);
    setSubtitle(activeCue ? activeCue.text : "");
  };

  const reverseDesktop = index % 2 === 1;

  return (
    <div
      ref={containerRef}
      className="grid items-center gap-8 lg:grid-cols-12"
    >
      {/* Video Frame + Subtitle Bar BELOW frame */}
      <div className={`lg:col-span-5 ${reverseDesktop ? "lg:order-2" : ""}`}>
        <div className="surface-card mx-auto w-full max-w-md overflow-hidden p-2">
          {videoItem ? (
            <div className="relative aspect-video w-full overflow-hidden rounded-[10px] bg-bg">
              {!loaded && (
                <div className="absolute inset-0 z-10 flex flex-col items-center justify-center bg-gradient-to-br from-surface via-bg to-surface-2 animate-pulse">
                  <Video className="h-7 w-7 text-primary-bright/70" />
                  <span className="mt-2 font-mono text-[11px] text-muted">Loading {meta.title}...</span>
                </div>
              )}
              <video
                ref={videoRef}
                src={videoItem.src}
                muted
                autoPlay
                loop
                playsInline
                preload="auto"
                onLoadedData={() => setLoaded(true)}
                onCanPlay={() => setLoaded(true)}
                onTimeUpdate={handleTimeUpdate}
                className={`h-full w-full object-cover transition-opacity duration-300 ${loaded ? "opacity-100" : "opacity-0"}`}
              />
            </div>
          ) : (
            <div className="flex aspect-video w-full flex-col items-center justify-center rounded-[10px] border border-dashed border-[var(--border)] bg-bg/80 p-6 text-center">
              <Video className="h-8 w-8 text-primary-bright/70" />
              <p className="mt-2 font-mono text-xs text-muted">
                Place <span className="text-primary-bright">{id}.mp4</span> (and optional{" "}
                <span className="text-primary-bright">{id}.vtt</span>) in resources/data/
              </p>
            </div>
          )}

          {/* Dedicated Subtitle Bar below the video frame */}
          <div className="mt-2 flex min-h-[3.25rem] items-center justify-between gap-3 rounded-[10px] border border-[var(--border)] bg-surface-2/80 px-4 py-2">
            <p className="line-clamp-2 flex-1 text-center font-hand text-base leading-snug text-text">
              {ccOn ? subtitle || (videoItem ? "" : "Subtitles appear here when a .vtt file is synced.") : "Subtitles off"}
            </p>
            <button
              type="button"
              onClick={() => setCcOn((v) => !v)}
              className={`shrink-0 rounded px-2 py-0.5 font-mono text-[11px] border ${
                ccOn
                  ? "border-primary-bright text-primary-bright"
                  : "border-[var(--border)] text-muted"
              }`}
            >
              CC {ccOn ? "ON" : "OFF"}
            </button>
          </div>
        </div>
      </div>

      {/* Explanation Panel beside the video */}
      <div className={`space-y-4 lg:col-span-7 ${reverseDesktop ? "lg:order-1" : ""}`}>
        <span className="font-mono text-xs uppercase tracking-widest text-primary-bright">
          {meta.tag}
        </span>
        <h3 className="font-mono text-2xl text-text">{meta.title}</h3>
        <p className="text-sm text-muted leading-relaxed">{meta.text}</p>
        <ul className="space-y-2 text-xs text-text">
          {(meta.bullets || []).map((b) => (
            <li key={b} className="flex items-start gap-2">
              <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-primary-bright" />
              <span>{b}</span>
            </li>
          ))}
        </ul>
        <Link
          to={isLoggedIn ? meta.route : "/register"}
          className="btn-secondary inline-flex items-center gap-2 px-4 py-2 text-xs"
        >
          <Play className="h-3.5 w-3.5 text-primary-bright" />
          Try it
        </Link>
      </div>
    </div>
  );
}

export default function LandingPage({ rippleEnabled, onToggleRipple }) {
  const { user } = useAuth();
  const [videosMap, setVideosMap] = useState({});
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    fetch("/videos/manifest.json")
      .then((res) => (res.ok ? res.json() : []))
      .then((list) => {
        if (!Array.isArray(list)) return;
        const map = {};
        for (const item of list) map[item.id] = item;
        setVideosMap(map);
      })
      .catch(() => setVideosMap({}));
  }, []);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 12);
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <div className="min-h-screen bg-bg text-text">
      {/* Sticky Navbar */}
      <header
        className={`sticky top-0 z-40 transition-colors ${
          scrolled
            ? "border-b border-[var(--border)] bg-bg/92 backdrop-blur-md"
            : "border-b border-transparent bg-bg/75"
        }`}
      >
        <div className="mx-auto flex h-16 max-w-[1380px] items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link to="/" className="flex items-center gap-3">
            <LogoMark size={40} />
            <span className="text-xl tracking-wider text-text">CareerGPT</span>
          </Link>

          <nav aria-label="Landing Navigation" className="hidden items-center gap-6 text-sm text-muted md:flex">
            <a href="#modules" className="hover:text-primary-bright">Modules</a>
            <a href="#videos" className="hover:text-primary-bright">Demos</a>
            <a href="#pipeline" className="hover:text-primary-bright">Pipeline</a>
            <a href="#glossary" className="hover:text-primary-bright">Glossary</a>
          </nav>

          <div className="flex items-center gap-2 sm:gap-3">
            <button
              type="button"
              onClick={onToggleRipple}
              className="hidden rounded-[10px] border border-[var(--border)] px-3 py-1.5 font-mono text-xs text-muted hover:border-primary-bright hover:text-text sm:inline-block"
            >
              Ripple: {rippleEnabled ? "on" : "off"}
            </button>
            <Link to="/login" className="btn-secondary px-4 py-2 text-sm">
              Login
            </Link>
            <Link to="/register" className="btn-primary px-4 py-2 text-sm">
              Start free
            </Link>
          </div>
        </div>
      </header>

      {/* 1. Hero (split layout) */}
      <section className="relative overflow-hidden border-b border-[var(--border)] py-16 sm:py-24">
        <HeroWebGLBg enabled={rippleEnabled} />
        <div className="relative z-10 mx-auto grid max-w-[1380px] items-center gap-12 px-4 sm:px-6 lg:grid-cols-12 lg:px-8">
          <div className="space-y-6 lg:col-span-6">
            <span className="inline-block rounded-[10px] border border-[var(--border)] bg-surface px-3 py-1 font-mono text-xs uppercase tracking-widest text-primary-bright">
              RGMCET · Placement Prep
            </span>
            <h1 className="text-4xl leading-tight tracking-tight text-text sm:text-5xl lg:text-6xl">
              Stop guessing if you&apos;re{" "}
              <Script className="text-6xl text-primary-bright sm:text-7xl">
                ready.
              </Script>
            </h1>
            <p className="max-w-lg text-base text-muted sm:text-lg">
              Resume check, mock interviews, skill gaps and job matches, boiled down to one score.
            </p>
            <div className="flex flex-wrap items-center gap-4">
              <Link to="/register" className="btn-primary inline-flex items-center gap-2 px-6 py-3 text-base">
                Start free
                <ArrowRight className="h-4 w-4" />
              </Link>
              <a href="#pipeline" className="btn-secondary px-6 py-3 text-base">
                See how it works
              </a>
            </div>
          </div>

          <div className="lg:col-span-6">
            <AnimatedTerminal />
          </div>
        </div>
      </section>

      {/* 2. Five modules as code (distinct visual layouts) */}
      <section id="modules" className="mx-auto max-w-[1380px] space-y-12 px-4 py-20 sm:px-6 lg:px-8">
        <div className="space-y-2">
          <p className="font-mono text-xs uppercase tracking-widest text-primary-bright">
            // modules
          </p>
          <h2 className="text-3xl tracking-tight text-text">Five modules, zero fluff</h2>
        </div>

        <div className="grid gap-6 lg:grid-cols-12">
          {/* 01 Resume ATS Scorecard */}
          <div className="surface-card flex flex-col justify-between p-6 lg:col-span-5">
            <div>
              <span className="font-mono text-xs text-primary-bright">// 01</span>
              <h3 className="mt-1 font-mono text-xl text-text">resume.analyze()</h3>
              <p className="mt-2 text-sm text-muted">
                Checks your PDF or DOCX against target role keywords and flags missing skills.
              </p>
            </div>
            <div className="mt-5 rounded-[10px] border border-[var(--border)] bg-bg/80 p-4 font-mono text-xs space-y-2">
              <div className="flex justify-between">
                <span className="text-muted">ATS_SCORE</span>
                <span className="text-gold">74 / 100</span>
              </div>
              <div className="h-2 rounded-full bg-surface-2">
                <div className="h-full w-[74%] rounded-full bg-primary-bright" />
              </div>
              <p className="text-success">+ matched: Python, React, SQL, Git</p>
              <p className="text-danger">- missing: Docker, CI/CD</p>
            </div>
          </div>

          {/* 02 Interview Webcam + Emotion Bars */}
          <div className="surface-card flex flex-col justify-between p-6 lg:col-span-7">
            <div>
              <span className="font-mono text-xs text-primary-bright">// 02</span>
              <h3 className="mt-1 font-mono text-xl text-text">interview.start()</h3>
              <p className="mt-2 text-sm text-muted">
                Live adaptive questions with 4-part rubric scoring and in-memory facial composure.
              </p>
            </div>
            <div className="mt-5 grid gap-4 sm:grid-cols-2">
              <div className="flex aspect-video flex-col items-center justify-center gap-2 rounded-[10px] border border-[var(--border)] bg-bg p-3 text-center font-mono text-xs text-muted">
                <div className="flex items-center gap-1.5 text-[11px] text-primary-bright">
                  <span className="h-2 w-2 rounded-full bg-success animate-pulse" />
                  <span>LIVE · IN-MEMORY ONLY</span>
                </div>
                <Video className="h-6 w-6 text-primary-bright/70" />
                <span>Camera stream never saved</span>
              </div>
              <div className="space-y-2.5 rounded-[10px] border border-[var(--border)] bg-bg/80 p-3 font-mono text-xs">
                <div>
                  <div className="flex justify-between"><span>neutral</span><span className="text-primary-bright">72%</span></div>
                  <div className="mt-1 h-1.5 bg-surface-2 rounded"><div className="h-full w-[72%] bg-primary-bright rounded" /></div>
                </div>
                <div>
                  <div className="flex justify-between"><span>happy</span><span className="text-success">18%</span></div>
                  <div className="mt-1 h-1.5 bg-surface-2 rounded"><div className="h-full w-[18%] bg-success rounded" /></div>
                </div>
                <div>
                  <div className="flex justify-between"><span>nervous</span><span className="text-warn">10%</span></div>
                  <div className="mt-1 h-1.5 bg-surface-2 rounded"><div className="h-full w-[10%] bg-warn rounded" /></div>
                </div>
              </div>
            </div>
          </div>

          {/* 03 Skill Gap Git Diff */}
          <div className="surface-card p-6 lg:col-span-6">
            <span className="font-mono text-xs text-primary-bright">// 03</span>
            <h3 className="mt-1 font-mono text-xl text-text">skills.gap()</h3>
            <p className="mt-2 text-sm text-muted">
              Diffs your resume against <Term name="O*NET">O*NET 31.0</Term> role benchmarks and builds a weekly plan.
            </p>
            <div className="mt-4 rounded-[10px] border border-[var(--border)] bg-bg p-4 font-mono text-xs space-y-1">
              <p className="text-muted">@@ target: 15-1252.00 Software Developers @@</p>
              <p className="text-success">+ covered: Python, React, MongoDB, REST APIs</p>
              <p className="text-danger">- missing: System Design (imp 4.5)</p>
              <p className="text-danger">- missing: Docker &amp; Containers (imp 4.1)</p>
            </div>
          </div>

          {/* 04 Jobs Match Bars */}
          <div className="surface-card p-6 lg:col-span-6">
            <span className="font-mono text-xs text-primary-bright">// 04</span>
            <h3 className="mt-1 font-mono text-xl text-text">jobs.match()</h3>
            <p className="mt-2 text-sm text-muted">
              Ranks real IT openings by <Term name="Semantic job match">semantic similarity</Term> to your skills.
            </p>
            <div className="mt-4 space-y-2.5 font-mono text-xs">
              {[
                { role: "Junior Full-Stack Dev · Hyderabad", pct: 88 },
                { role: "Backend Python Engineer · Bengaluru", pct: 82 },
              ].map((j) => (
                <div key={j.role} className="rounded-[10px] border border-[var(--border)] bg-bg/80 p-3">
                  <div className="flex justify-between">
                    <span className="text-text">{j.role}</span>
                    <span className="text-primary-bright">{j.pct}%</span>
                  </div>
                  <div className="mt-1.5 h-1.5 rounded bg-surface-2">
                    <div className="h-full rounded bg-primary-bright" style={{ width: `${j.pct}%` }} />
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* 05 CRS Ring + JSON Breakdown */}
          <div className="surface-card grid items-center gap-6 p-6 lg:col-span-12 lg:grid-cols-12">
            <div className="space-y-2 lg:col-span-5">
              <span className="font-mono text-xs text-primary-bright">// 05</span>
              <h3 className="font-mono text-xl text-text">crs.compute()</h3>
              <p className="text-sm text-muted">
                Turns five signals into one transparent <Term name="CRS">Candidate Readiness Score</Term> and picks your next fix.
              </p>
            </div>
            <div className="flex items-center justify-center lg:col-span-3">
              <div className="flex h-28 w-28 flex-col items-center justify-center rounded-full border-4 border-primary-bright shadow-[0_0_24px_rgba(34,197,255,0.28)]">
                <span className="font-mono text-3xl text-gold">76</span>
                <span className="font-mono text-[10px] text-muted">CRS / 100</span>
              </div>
            </div>
            <pre className="overflow-x-auto rounded-[10px] border border-[var(--border)] bg-bg p-4 font-mono text-xs text-primary-bright lg:col-span-4">
{`{
  "ats": 74,
  "interview": 80,
  "composure": 84,
  "gap_ratio": 0.32,
  "cgpa": 8.4
}`}
            </pre>
          </div>
        </div>
      </section>

      {/* 3. See it in action (6 videos) */}
      <section id="videos" className="mx-auto max-w-[1380px] space-y-14 px-4 py-16 sm:px-6 lg:px-8">
        <div className="space-y-2">
          <p className="font-mono text-xs uppercase tracking-widest text-primary-bright">
            // walkthroughs
          </p>
          <h2 className="text-3xl tracking-tight text-text">See it in action</h2>
        </div>

        <div className="space-y-16">
          {VIDEO_KEYS.map((key, idx) => (
            <VideoBlock
              key={key}
              id={key}
              videoItem={videosMap[key]}
              index={idx}
              isLoggedIn={Boolean(user)}
            />
          ))}
        </div>
      </section>

      {/* 4. Pipeline (git-graph / CI style) */}
      <section id="pipeline" className="mx-auto max-w-[1380px] px-4 py-20 sm:px-6 lg:px-8">
        <div className="mb-10 space-y-2">
          <p className="font-mono text-xs uppercase tracking-widest text-primary-bright">
            // workflow
          </p>
          <h2 className="text-3xl tracking-tight text-text">How it works</h2>
        </div>

        <div className="surface-card p-6 space-y-6">
          <div className="flex flex-wrap items-center gap-3 font-mono text-xs sm:text-sm">
            {PIPELINE_STEPS.map((step, i) => (
              <div key={step} className="flex items-center gap-3">
                <span className="rounded-[10px] border border-primary-bright/40 bg-bg px-3.5 py-2 text-text">
                  <span className="text-gold mr-1.5">0{i + 1}</span>
                  {step}
                </span>
                {i < PIPELINE_STEPS.length - 1 && (
                  <ArrowRight className="h-4 w-4 text-primary-bright" />
                )}
              </div>
            ))}
          </div>
          <div className="flex items-center gap-2 border-t border-[var(--border)] pt-4 font-mono text-xs text-muted">
            <GitBranch className="h-4 w-4 text-gold" />
            <span>
              branch <span className="text-primary-bright">mentor/next-step</span> merges weakest signal back into <span className="text-text">practice</span>
            </span>
          </div>
        </div>
      </section>

      {/* 5. No-Jargon Glossary */}
      <section id="glossary" className="mx-auto max-w-[1380px] px-4 py-16 sm:px-6 lg:px-8">
        <div className="mb-8 space-y-2">
          <p className="font-mono text-xs uppercase tracking-widest text-primary-bright">
            // no jargon
          </p>
          <h2 className="text-3xl tracking-tight text-text">Plain-English Glossary</h2>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Object.values(GLOSSARY).map((item) => (
            <div key={item.term} className="surface-card p-5 space-y-2">
              <p className="font-mono text-sm text-primary-bright">{item.term}</p>
              <p className="text-sm text-muted">{item.meaning}</p>
              <p className="font-mono text-[11px] text-gold">Used in: {item.where}</p>
            </div>
          ))}
        </div>
      </section>

      {/* 6. Built with */}
      <section className="mx-auto max-w-[1380px] px-4 py-10 sm:px-6 lg:px-8">
        <div className="flex flex-wrap items-center gap-3">
          <span className="font-mono text-xs uppercase tracking-widest text-muted">Built with</span>
          {BUILT_WITH.map((tech) => (
            <span
              key={tech}
              className="rounded-[10px] border border-[var(--border)] bg-surface px-3 py-1 font-mono text-xs text-text"
            >
              {tech}
            </span>
          ))}
        </div>
      </section>

      {/* 7. Quote strip */}
      <section className="border-y border-[var(--border)] bg-surface/60 py-14 text-center">
        <Script className="text-5xl text-gold sm:text-7xl">
          Dream. Plan. Achieve.
        </Script>
      </section>

      {/* 8. Final code-style CTA */}
      <section className="mx-auto max-w-5xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="surface-card flex flex-col items-start justify-between gap-6 p-8 sm:flex-row sm:items-center">
          <div className="space-y-1.5">
            <p className="font-mono text-xs uppercase tracking-widest text-primary-bright">Get started</p>
            <h2 className="text-2xl text-text">Ready to benchmark your placement prep?</h2>
            <p className="text-sm text-muted">
              Run your first resume scan, mock interview, and O*NET skill check in minutes.
            </p>
          </div>
          <Link to="/register" className="btn-primary shrink-0 px-6 py-3 text-sm">
            Start free
          </Link>
        </div>
      </section>

      {/* 9. Footer */}
      <footer className="border-t border-[var(--border)] bg-surface/30">
        <div className="mx-auto grid max-w-[1380px] gap-8 px-4 py-12 sm:px-6 md:grid-cols-12 lg:px-8">
          <div className="space-y-3 md:col-span-5">
            <Link to="/" className="inline-flex items-center gap-3">
              <LogoMark size={38} />
              <span className="text-lg tracking-wider text-text">CareerGPT</span>
            </Link>
            <p className="max-w-sm text-xs leading-relaxed text-muted">
              AI-assisted placement readiness platform combining resume ATS diagnostics, adaptive
              mock interviews, O*NET skill-gap roadmaps, and semantic job matching.
            </p>
          </div>

          <div className="space-y-2 text-xs md:col-span-3">
            <p className="font-mono uppercase tracking-widest text-primary-bright">Platform</p>
            <ul className="space-y-1.5 text-muted">
              <li><a href="#modules" className="hover:text-text">Modules</a></li>
              <li><a href="#videos" className="hover:text-text">Walkthroughs</a></li>
              <li><a href="#pipeline" className="hover:text-text">Workflow</a></li>
              <li><a href="#glossary" className="hover:text-text">Glossary</a></li>
            </ul>
          </div>

          <div className="space-y-2 text-xs md:col-span-4">
            <p className="font-mono uppercase tracking-widest text-primary-bright">Get Started</p>
            <ul className="space-y-1.5 text-muted">
              <li><Link to="/register" className="hover:text-text">Create account</Link></li>
              <li><Link to="/login" className="hover:text-text">Sign in</Link></li>
              <li>
                <button
                  type="button"
                  onClick={onToggleRipple}
                  className="mt-1 rounded-[10px] border border-[var(--border)] px-3 py-1 font-mono text-[11px] text-muted hover:border-primary-bright hover:text-text"
                >
                  Ripple: {rippleEnabled ? "on" : "off"}
                </button>
              </li>
            </ul>
          </div>
        </div>
        <div className="border-t border-[var(--border)] py-4 text-center font-mono text-[11px] text-muted">
          © {new Date().getFullYear()} CareerGPT · Built for student placement readiness
        </div>
      </footer>
    </div>
  );
}
