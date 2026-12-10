import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import HeroWebGLBg from "../components/HeroWebGLBg";
import LogoMark from "../components/LogoMark";
import Script from "../components/Script";
import videoCaptions from "../config/videoCaptions.json";

const MODULES = [
  {
    title: "Resume ATS",
    badge: "Module 1",
    desc: "Parse PDF/DOCX resumes, score keyword alignment, and surface missing role skills.",
  },
  {
    title: "Mock Interview",
    badge: "Module 2",
    desc: "Adaptive Gemini questions, rubric scoring, and in-memory facial composure tracking.",
  },
  {
    title: "Skill Gap",
    badge: "Module 3",
    desc: "Benchmark against O*NET 31.0 occupations and generate a focused weekly roadmap.",
  },
  {
    title: "Job Match",
    badge: "Module 4",
    desc: "Semantic ranking of IT & software openings matched to your extracted skill profile.",
  },
  {
    title: "Readiness Score",
    badge: "Module 5",
    desc: "Unified Career Readiness Score (0–100) combining ATS, interview, gap, and CGPA.",
  },
];

const STEPS = [
  "Create your student profile & pick a target O*NET role.",
  "Upload your resume for instant ATS & keyword diagnostics.",
  "Run a live mock interview with adaptive rubric & composure feedback.",
  "Follow your O*NET skill-gap roadmap & explore matched jobs.",
  "Track your Career Readiness Score and Mentor Agent next steps.",
];

function LazyVideoCard({ video, index }) {
  const videoRef = useRef(null);
  const containerRef = useRef(null);
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    const el = containerRef.current;
    if (!el || typeof IntersectionObserver === "undefined") {
      setVisible(true);
      return undefined;
    }
    const obs = new IntersectionObserver(
      ([entry]) => {
        setVisible(entry.isIntersecting);
        if (videoRef.current) {
          if (entry.isIntersecting) {
            videoRef.current.play().catch(() => {});
          } else {
            videoRef.current.pause();
          }
        }
      },
      { threshold: 0.25 }
    );
    obs.observe(el);
    return () => obs.disconnect();
  }, []);

  const caption = videoCaptions[video.id] || {
    title: `CareerGPT Demo ${index + 1}`,
    text: "Interactive walkthrough of CareerGPT modules.",
  };
  const reverse = index % 2 === 1;

  return (
    <div
      ref={containerRef}
      className={`grid items-center gap-8 lg:grid-cols-2 ${reverse ? "lg:[&>*:first-child]:order-2" : ""}`}
    >
      <div className="glass-card overflow-hidden rounded-2xl p-2 shadow-[0_0_28px_rgba(34,197,255,0.16)]">
        <video
          ref={videoRef}
          src={visible ? video.src : undefined}
          muted
          autoPlay
          loop
          playsInline
          preload="metadata"
          className="aspect-video w-full rounded-xl bg-bg object-cover"
        />
      </div>
      <div className="space-y-3">
        <span className="font-mono text-xs uppercase tracking-widest text-primary-bright">
          0{index + 1} · Walkthrough
        </span>
        <h3 className="text-2xl tracking-wide text-text">{caption.title}</h3>
        <p className="text-muted">{caption.text}</p>
      </div>
    </div>
  );
}

export default function LandingPage({ rippleEnabled, onToggleRipple }) {
  const [videos, setVideos] = useState([]);

  useEffect(() => {
    fetch("/videos/manifest.json")
      .then((res) => (res.ok ? res.json() : []))
      .then((data) => {
        if (Array.isArray(data)) setVideos(data);
      })
      .catch(() => setVideos([]));
  }, []);

  return (
    <div className="min-h-screen bg-bg text-text">
      {/* Sticky Navbar */}
      <header className="sticky top-0 z-40 border-b border-[var(--border)] bg-bg/85 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <Link to="/" className="flex items-center gap-3">
            <LogoMark size={40} />
            <span className="text-xl tracking-wider text-text">CareerGPT</span>
          </Link>

          <nav aria-label="Landing Navigation" className="hidden items-center gap-6 text-sm text-muted md:flex">
            <a href="#features" className="hover:text-primary-bright">
              Features
            </a>
            <a href="#how-it-works" className="hover:text-primary-bright">
              How it works
            </a>
            <a href="#videos" className="hover:text-primary-bright">
              Videos
            </a>
          </nav>

          <div className="flex items-center gap-2 sm:gap-3">
            <button
              type="button"
              onClick={onToggleRipple}
              className="hidden rounded-xl border border-[var(--border)] px-3 py-1.5 text-xs text-muted hover:border-primary-bright hover:text-text sm:inline-block"
            >
              Ripple: {rippleEnabled ? "ON" : "OFF"}
            </button>
            <Link to="/login" className="btn-secondary rounded-xl px-4 py-2 text-sm">
              Login
            </Link>
            <Link to="/register" className="btn-primary rounded-xl px-4 py-2 text-sm">
              Register
            </Link>
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="relative overflow-hidden border-b border-[var(--border)] py-16 sm:py-24">
        <HeroWebGLBg enabled={rippleEnabled} />
        <div className="relative z-10 mx-auto grid max-w-6xl items-center gap-10 px-4 sm:px-6 lg:grid-cols-12">
          <div className="space-y-6 lg:col-span-7">
            <p className="font-mono text-xs uppercase tracking-[0.25em] text-primary-bright">
              Explore · Learn · Grow
            </p>
            <h1 className="text-4xl leading-tight tracking-wide text-text sm:text-5xl lg:text-6xl">
              Your{" "}
              <Script className="text-6xl text-primary-bright sm:text-7xl">
                Intelligent
              </Script>{" "}
              Placement Mentor
            </h1>
            <p className="max-w-xl text-base text-muted sm:text-lg">
              CareerGPT unifies ATS resume diagnostics, live AI mock interviews, O*NET skill-gap
              roadmaps, and job matching into one clear Career Readiness Score.
            </p>
            <div className="flex flex-wrap items-center gap-4">
              <Link to="/register" className="btn-primary rounded-xl px-6 py-3 text-base">
                Get Started
              </Link>
              <Link to="/login" className="btn-secondary rounded-xl px-6 py-3 text-base">
                Login
              </Link>
            </div>
          </div>

          <div className="flex justify-center lg:col-span-5">
            <div className="glass-card rounded-3xl p-4 shadow-[0_0_48px_rgba(34,197,255,0.2)]">
              <img
                src="/logo.png"
                alt="CareerGPT Mascot"
                className="h-56 w-56 rounded-2xl object-cover sm:h-72 sm:w-72"
              />
            </div>
          </div>
        </div>
      </section>

      {/* Videos Section */}
      <section id="videos" className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
        <div className="mb-10 space-y-2 text-center">
          <p className="font-mono text-xs uppercase tracking-[0.2em] text-primary-bright">
            Walkthroughs
          </p>
          <h2 className="text-3xl tracking-wide text-text">See CareerGPT in action</h2>
        </div>

        {videos.length > 0 ? (
          <div className="space-y-12">
            {videos.map((video, idx) => (
              <LazyVideoCard key={video.id} video={video} index={idx} />
            ))}
          </div>
        ) : (
          <div className="glass-card mx-auto max-w-3xl rounded-2xl p-8 text-center">
            <p className="font-mono text-xs uppercase tracking-widest text-gold">
              Demo Videos Coming Soon
            </p>
            <h3 className="mt-2 text-2xl text-text">Interactive Walkthroughs</h3>
            <p className="mt-2 text-muted">
              Add <code className="font-mono text-primary-bright">video1.mp4</code>,{" "}
              <code className="font-mono text-primary-bright">video2.mp4</code> into{" "}
              <code className="font-mono text-primary-bright">resources/data/</code> to showcase
              live module demos here automatically.
            </p>
          </div>
        )}
      </section>

      {/* Five Modules */}
      <section id="features" className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
        <div className="mb-10 space-y-2 text-center">
          <p className="font-mono text-xs uppercase tracking-[0.2em] text-primary-bright">
            Platform Architecture
          </p>
          <h2 className="text-3xl tracking-wide text-text">Five modules, one score</h2>
        </div>

        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {MODULES.map((m) => (
            <div key={m.title} className="glass-card rounded-2xl p-6">
              <span className="font-mono text-xs uppercase tracking-wider text-gold">
                {m.badge}
              </span>
              <h3 className="mt-2 text-xl tracking-wide text-text">{m.title}</h3>
              <p className="mt-2 text-sm text-muted">{m.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* How it works */}
      <section id="how-it-works" className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
        <div className="mb-10 space-y-2 text-center">
          <p className="font-mono text-xs uppercase tracking-[0.2em] text-primary-bright">
            Workflow
          </p>
          <h2 className="text-3xl tracking-wide text-text">How it works</h2>
        </div>

        <div className="grid gap-4 md:grid-cols-5">
          {STEPS.map((step, idx) => (
            <div key={step} className="glass-card rounded-2xl p-5">
              <span className="font-mono text-2xl text-gold">0{idx + 1}</span>
              <p className="mt-3 text-sm text-muted">{step}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Quote Strip */}
      <section className="border-y border-[var(--border)] bg-surface/50 py-14 text-center">
        <Script className="text-5xl text-gold sm:text-7xl">
          Dream. Plan. Achieve.
        </Script>
      </section>

      {/* Footer */}
      <footer className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
        <div className="flex flex-col items-start justify-between gap-6 sm:flex-row sm:items-center">
          <div className="flex items-center gap-3">
            <LogoMark size={38} />
            <div>
              <p className="text-base tracking-wide text-text">CareerGPT</p>
              <p className="text-xs text-muted">Dept. of CSE, RGMCET, Nandyal</p>
            </div>
          </div>

          <div className="text-xs text-muted sm:text-right">
            <p>
              Team: Vasantha Venkata Siva Reddy · Shaik Tasleem · Shaik Tayyibah
            </p>
            <p className="mt-1 text-primary-bright">Guide: Dr. B. Rama Subbaiah</p>
          </div>
        </div>
      </footer>
    </div>
  );
}
