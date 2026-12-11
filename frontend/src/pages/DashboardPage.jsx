import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { extractApiError } from "../api/client";
import { fetchCrs } from "../api/crs";
import { getSavedJobs } from "../api/jobs";
import { fetchMentorNext, sendMentorFeedback } from "../api/mentor";
import { getResumeHistory } from "../api/resume";
import Term from "../components/Term";
import { useAuth } from "../context/AuthContext";

const MODULE_LINKS = [
  { key: "resume", title: "Resume ATS", to: "/app/resume", status: "Done (Mock)" },
  { key: "interview", title: "Mock Interview", to: "/app/interview", status: "Not started" },
  { key: "skillgap", title: "Skill Gap", to: "/app/skillgap", status: "Done (Mock)" },
  { key: "jobs", title: "Job Match", to: "/app/jobs", status: "Not started" },
  { key: "crs", title: "Readiness (CRS)", to: "/app/crs", status: "Done (Mock)" },
];

export default function DashboardPage() {
  const { user, profile } = useAuth();
  const [crs, setCrs] = useState(null);
  const [mentor, setMentor] = useState(null);
  const [latestResume, setLatestResume] = useState(null);
  const [savedCount, setSavedCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [whyOpen, setWhyOpen] = useState(false);
  const [mentorBusy, setMentorBusy] = useState(false);

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchCrs(),
      fetchMentorNext(),
      getResumeHistory().catch(() => []),
      getSavedJobs().catch(() => []),
    ])
      .then(([crsData, mentorData, resHist, savedList]) => {
        if (!active) return;
        setCrs(crsData);
        setMentor(mentorData);
        setLatestResume(resHist?.[0] || null);
        setSavedCount(Array.isArray(savedList) ? savedList.length : 0);
      })
      .catch((err) => {
        if (active) setError(extractApiError(err));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  if (loading) return <div className="text-muted">Loading dashboard...</div>;
  if (error) return <div className="text-danger">{error.message}</div>;

  const moduleLinks = [
    {
      key: "resume",
      title: "Resume ATS",
      to: "/app/resume",
      status: latestResume
        ? `${latestResume.ats_score}/100 · ${latestResume.created_at?.slice(0, 10)}`
        : "Not started",
    },
    {
      key: "interview",
      title: "Mock Interview",
      to: "/app/interview",
      status: user?.latest_scores?.interview?.answer_quality != null
        ? `${user.latest_scores.interview.answer_quality}/100 · ${
            user.latest_scores.interview.composure != null
              ? `composure ${user.latest_scores.interview.composure}`
              : "text/audio"
          } · ${user.latest_scores.interview.at?.slice(0, 10)}`
        : "Not started",
    },
    {
      key: "skillgap",
      title: "Skill Gap",
      to: "/app/skillgap",
      status: user?.latest_scores?.skillgap?.coverage_pct != null
        ? `${user.latest_scores.skillgap.coverage_pct}% covered · ${user?.latest_scores?.roadmap_progress?.pct ?? 0}% plan`
        : "Not started",
    },
    {
      key: "jobs",
      title: "Job Match",
      to: "/app/jobs",
      status: user?.latest_scores?.jobs?.top1_match != null
        ? `Top ${user.latest_scores.jobs.top1_match}% · ${savedCount} saved`
        : savedCount > 0
          ? `${savedCount} saved`
          : "Not started",
    },
    {
      key: "crs",
      title: "Readiness (CRS)",
      to: "/app/crs",
      status: crs?.crs != null ? `${crs.crs}/100 · ${crs.mode === "trained" ? "Trained" : "Provisional"}` : "Unlock (2+ modules)",
    },
  ];
  const rawScore = crs?.crs;
  const hasScore = rawScore !== null && rawScore !== undefined;
  const score = hasScore ? rawScore : 0;
  const radius = 52;
  const circumference = 2 * Math.PI * radius;
  const strokeDashoffset = circumference - (score / 100) * circumference;

  const formatDim = (feat, suffix = "%") => {
    if (!feat?.available || feat.value === null || feat.value === undefined) return "—";
    if (suffix === "/10" && feat.raw_value && typeof feat.raw_value === "object") {
      return `${feat.raw_value.cgpa} / 10`;
    }
    return `${Math.round(feat.value * 100)}%`;
  };

  const topAction = crs?.next_actions?.[0];

  return (
    <div className="space-y-6">
      <div className="grid gap-6 lg:grid-cols-12">
        {/* CRS Ring Gauge */}
        <div className="glass-card flex flex-col items-center justify-center rounded-2xl p-6 lg:col-span-4">
          <p className="font-mono text-xs uppercase tracking-widest text-primary-bright">
            <Term name="CRS">Career Readiness Score</Term>
          </p>
          <div
            className="relative my-4 flex items-center justify-center rounded-full"
            style={{ boxShadow: "0 0 24px rgba(34, 197, 255, 0.25)" }}
          >
            <svg className="h-36 w-36 -rotate-90" viewBox="0 0 128 128">
              <circle
                cx="64"
                cy="64"
                r={radius}
                fill="none"
                stroke="rgba(159, 179, 218, 0.18)"
                strokeWidth="10"
              />
              <circle
                cx="64"
                cy="64"
                r={radius}
                fill="none"
                stroke="#22C5FF"
                strokeWidth="10"
                strokeLinecap="round"
                strokeDasharray={circumference}
                strokeDashoffset={strokeDashoffset}
              />
            </svg>
            <div className="absolute text-center">
              <span className="font-mono text-3xl text-gold">{hasScore ? score : "--"}</span>
              <span className="block font-mono text-xs text-muted">/ 100</span>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <p className="text-sm text-text">{crs?.band || "Complete 2+ modules"}</p>
            <span className="rounded-full border border-[var(--border)] bg-bg/70 px-2 py-0.5 font-mono text-[10px] text-muted">
              {crs?.mode === "trained" ? "Trained" : "Provisional"}
            </span>
          </div>
          <p className="mt-1 text-xs text-muted">
            Target: {profile?.target_role_title || "Software Developers"}
          </p>
          <Link to="/app/crs" className="mt-3 text-xs text-primary-bright hover:underline">
            View CRS details →
          </Link>
        </div>

        {/* Five Feature Scores */}
        <div className="glass-card rounded-2xl p-6 lg:col-span-8">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-lg text-text">Readiness Feature Breakdown</h2>
            {topAction && (
              <Link
                to={topAction.action?.route || "/app/crs"}
                className="rounded-lg border border-primary-bright/40 bg-bg/70 px-3 py-1 text-xs text-primary-bright hover:bg-surface-2/60"
              >
                Next: {topAction.action?.label}
                {topAction.potential_gain ? ` (+${topAction.potential_gain} pts)` : ""}
              </Link>
            )}
          </div>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[
              { label: "ATS Score", val: formatDim(crs?.features?.ats_score) },
              { label: "Answer Quality", val: formatDim(crs?.features?.answer_quality) },
              { label: "Composure", val: formatDim(crs?.features?.composure) },
              { label: "Skill Readiness", val: formatDim(crs?.features?.skill_readiness) },
              { label: "Academics (CGPA)", val: formatDim(crs?.features?.academics, "/10") },
            ].map((item) => (
              <div
                key={item.label}
                className="rounded-xl border border-[var(--border)] bg-bg/70 p-4"
              >
                <p className="text-xs text-muted">{item.label}</p>
                <p className="mt-1 font-mono text-2xl text-primary-bright">{item.val}</p>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Mentor Agent Speech Bubble */}
      {mentor && (
        <div className="glass-card rounded-2xl p-6">
          <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
            <div className="flex-1 space-y-2">
              <div className="flex flex-wrap items-center gap-2">
                <img
                  src="/logo.png"
                  alt="CareerGPT Mentor"
                  className="h-7 w-7 rounded-lg border border-[var(--border)] bg-bg object-cover"
                />
                <span className="font-mono text-xs uppercase tracking-wider text-gold">
                  <Term name="Mentor agent">Mentor Agent</Term> · Focus: {mentor.weakest_dimension}
                </span>
                <span className="rounded-full border border-[var(--border)] bg-bg/70 px-2 py-0.5 font-mono text-[10px] text-muted">
                  {mentor.mode === "llm" ? "AI-written" : "Rule-based fallback"}
                </span>
                <button
                  type="button"
                  onClick={() => setWhyOpen((v) => !v)}
                  className="rounded-md border border-[var(--border)] px-2 py-0.5 font-mono text-[11px] text-primary-bright hover:bg-surface-2/60"
                >
                  Why this?
                </button>
              </div>

              <div className="relative rounded-2xl border border-primary-bright/40 bg-surface-2/70 p-4 font-hand text-xl text-text">
                “{mentor.message}”
              </div>

              {mentor.last_outcome?.crs_delta != null && (
                <p className="text-xs text-success">
                  Last action ({mentor.last_outcome.type}): readiness{" "}
                  {mentor.last_outcome.crs_delta >= 0 ? `+${mentor.last_outcome.crs_delta}` : mentor.last_outcome.crs_delta} pts.
                </p>
              )}

              {whyOpen && (
                <div className="rounded-xl border border-[var(--border)] bg-bg/80 p-3 text-xs text-muted">
                  <p>{mentor.reason}</p>
                  {mentor.expected_gain != null && (
                    <p className="mt-1 font-mono text-primary-bright">
                      Estimated gain: +{mentor.expected_gain} readiness pts
                    </p>
                  )}
                </div>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2 lg:flex-col lg:items-end">
              <Link
                to={mentor.action?.route || "/app/mentor"}
                className="btn-primary shrink-0 rounded-xl px-5 py-2.5 text-sm"
              >
                {mentor.action?.label || "Take Action"}
              </Link>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={mentorBusy}
                  onClick={async () => {
                    setMentorBusy(true);
                    try {
                      await sendMentorFeedback(mentor.action_id, "snoozed");
                      setMentor(await fetchMentorNext(true));
                    } finally {
                      setMentorBusy(false);
                    }
                  }}
                  className="rounded-lg border border-[var(--border)] px-3 py-1 text-xs text-muted hover:text-text disabled:opacity-50"
                >
                  Not now
                </button>
                <button
                  type="button"
                  disabled={mentorBusy}
                  onClick={async () => {
                    setMentorBusy(true);
                    try {
                      await sendMentorFeedback(mentor.action_id, "dismissed");
                      setMentor(await fetchMentorNext(true));
                    } finally {
                      setMentorBusy(false);
                    }
                  }}
                  className="rounded-lg border border-[var(--border)] px-3 py-1 text-xs text-muted hover:text-text disabled:opacity-50"
                >
                  Dismiss
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Module Status Cards & Recent Activity */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="glass-card rounded-2xl p-6 lg:col-span-8">
          <h2 className="mb-4 text-lg text-text">Module Status</h2>
          <div className="grid gap-3 sm:grid-cols-2">
            {moduleLinks.map((mod) => (
              <Link
                key={mod.key}
                to={mod.to}
                className="flex items-center justify-between rounded-xl border border-[var(--border)] bg-bg/60 p-4 hover:border-primary-bright"
              >
                <span className="text-sm text-text">{mod.title}</span>
                <span className="font-mono text-xs text-primary-bright">{mod.status}</span>
              </Link>
            ))}
          </div>
        </div>

        <div className="glass-card rounded-2xl p-6 lg:col-span-4">
          <h2 className="mb-4 text-lg text-text">Recent Activity</h2>
          <ul className="space-y-3 text-sm text-muted">
            {(crs?.history || []).map((h) => (
              <li
                key={h.date}
                className="flex items-center justify-between border-b border-[var(--border)] pb-2 last:border-none"
              >
                <span className="font-mono text-xs">{h.date}</span>
                <span className="font-mono text-gold">CRS {h.crs}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
