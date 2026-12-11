import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { extractApiError } from "../api/client";
import { fetchCrs } from "../api/crs";
import { getSavedJobs } from "../api/jobs";
import { fetchMentorNext } from "../api/mentor";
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
    { key: "crs", title: "Readiness (CRS)", to: "/app/crs", status: "Done (Mock)" },
  ];
  const score = crs?.crs ?? 0;
  const radius = 54;
  const circumference = 2 * Math.PI * radius;
  const strokeDashoffset = circumference - (score / 100) * circumference;

  return (
    <div className="space-y-6">
      <div className="grid gap-6 lg:grid-cols-12">
        {/* CRS Ring Gauge */}
        <div className="glass-card flex flex-col items-center justify-center rounded-2xl p-6 lg:col-span-4">
          <p className="font-mono text-xs uppercase tracking-widest text-primary-bright">
            <Term name="CRS">Career Readiness Score</Term>
          </p>
          <div className="relative my-4 flex items-center justify-center">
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
              <span className="font-mono text-3xl text-gold">{score}</span>
              <span className="block font-mono text-xs text-muted">/ 100</span>
            </div>
          </div>
          <p className="text-sm text-text">{crs?.label}</p>
          <p className="mt-1 text-xs text-muted">
            Target: {profile?.target_role_title || "Software Developers"}
          </p>
        </div>

        {/* Five Feature Scores */}
        <div className="glass-card rounded-2xl p-6 lg:col-span-8">
          <h2 className="mb-4 text-lg text-text">Readiness Feature Breakdown</h2>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[
              { label: "ATS Score", val: `${crs?.features?.ats ?? 0}%` },
              { label: "Answer Quality", val: `${crs?.features?.answer_quality ?? 0}%` },
              { label: "Composure", val: `${crs?.features?.composure ?? 0}%` },
              {
                label: "Skill Gap Ratio",
                val: `${Math.round((crs?.features?.skill_gap_ratio ?? 0) * 100)}%`,
              },
              { label: "CGPA", val: `${crs?.features?.cgpa ?? 0} / 10` },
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
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
            <div className="space-y-2">
              <span className="font-mono text-xs uppercase tracking-wider text-gold">
                <Term name="Mentor agent">Mentor Agent</Term> · Weakest area: {mentor.weakest_dimension}
              </span>
              <div className="relative rounded-2xl border border-primary-bright/40 bg-surface-2/70 p-4 font-hand text-xl text-text">
                “{mentor.message}”
              </div>
              <p className="text-xs text-muted">{mentor.reason}</p>
            </div>
            <Link to="/app/skillgap" className="btn-primary shrink-0 rounded-xl px-5 py-2.5 text-sm">
              Open Roadmap
            </Link>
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
