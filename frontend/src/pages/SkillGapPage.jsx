import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  Check,
  CheckCircle2,
  Clock,
  ExternalLink,
  GitBranch,
  Minus,
  Plus,
  Printer,
  RefreshCw,
  Sparkles,
} from "lucide-react";
import { searchRoles } from "../api/auth";
import { extractApiError } from "../api/client";
import {
  analyzeSkillGap,
  getLatestSkillGap,
  markSkillLearned,
  regenerateRoadmap,
  toggleRoadmapTask,
} from "../api/skillgap";
import { useAuth } from "../context/AuthContext";

const RATING_LABELS = ["None", "Basic", "Comfortable", "Strong"];

export default function SkillGapPage() {
  const { profile } = useAuth();
  const [searchParams] = useSearchParams();
  const urlTarget = searchParams.get("target") || "";
  const urlJobTitle = searchParams.get("job") || "";

  const [tracks, setTracks] = useState([]);
  const [target, setTarget] = useState(urlTarget || profile?.target_role_soc || "track:full-stack");
  const [weeks, setWeeks] = useState(4);
  const [hoursPerWeek, setHoursPerWeek] = useState(10);
  const [ecosystem, setEcosystem] = useState("auto");
  const [selfRatings, setSelfRatings] = useState({});

  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [updating, setUpdating] = useState(false);
  const [error, setError] = useState(null);
  const debounceRef = useRef(null);

  const runAnalyze = async (opts = {}) => {
    const isInitial = opts.initial;
    if (isInitial) setLoading(true);
    else setUpdating(true);
    setError(null);
    try {
      const res = await analyzeSkillGap({
        target: opts.target ?? target,
        weeks: opts.weeks ?? weeks,
        hours_per_week: opts.hoursPerWeek ?? hoursPerWeek,
        self_ratings: opts.selfRatings ?? selfRatings,
        ecosystem: (opts.ecosystem ?? ecosystem) !== "auto" ? (opts.ecosystem ?? ecosystem) : undefined,
      });
      setData(res);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
      setUpdating(false);
    }
  };

  useEffect(() => {
    searchRoles("")
      .then((list) => setTracks((list || []).filter((r) => r.kind === "track")))
      .catch(() => {});

    if (urlTarget) {
      runAnalyze({ initial: true, target: urlTarget });
    } else {
      getLatestSkillGap()
        .then((latest) => {
          if (latest && latest.roadmap_id) {
            setData(latest);
            setTarget(latest.target);
            setWeeks(latest.roadmap?.weeks_count || 4);
            setHoursPerWeek(latest.roadmap?.hours_per_week || 10);
            setLoading(false);
          } else {
            runAnalyze({ initial: true });
          }
        })
        .catch(() => runAnalyze({ initial: true }));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleRatingChange = (skillName, ratingVal) => {
    const nextRatings = { ...selfRatings, [skillName]: ratingVal };
    setSelfRatings(nextRatings);
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(() => {
      runAnalyze({ selfRatings: nextRatings });
    }, 350);
  };

  const handleMarkLearned = async (skillName) => {
    setUpdating(true);
    try {
      const res = await markSkillLearned(skillName);
      if (res.analysis) setData(res.analysis);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setUpdating(false);
    }
  };

  const handleToggleTask = async (taskId, nextDone) => {
    if (!data?.roadmap_id) return;
    try {
      const res = await toggleRoadmapTask(data.roadmap_id, taskId, nextDone);
      setData((prev) => {
        if (!prev) return prev;
        const nextWeeks = prev.roadmap.weeks.map((wk) => ({
          ...wk,
          tasks: wk.tasks.map((t) => (t.id === taskId ? { ...t, done: nextDone } : t)),
        }));
        return {
          ...prev,
          roadmap: {
            ...prev.roadmap,
            weeks: nextWeeks,
            progress_pct: res.progress_pct,
            done_count: res.done_count,
            total_tasks: res.total_tasks,
          },
        };
      });
    } catch (err) {
      setError(extractApiError(err));
    }
  };

  const handleRegenerate = async () => {
    if (!data?.roadmap_id) {
      runAnalyze({});
      return;
    }
    setUpdating(true);
    try {
      const res = await regenerateRoadmap(data.roadmap_id, { weeks, hours_per_week: hoursPerWeek });
      setData(res);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setUpdating(false);
    }
  };

  const groupedMissing = useMemo(() => {
    const groups = {};
    for (const sk of data?.missing_skills || []) {
      const cat = sk.category || "tool";
      if (!groups[cat]) groups[cat] = [];
      groups[cat].push(sk);
    }
    return groups;
  }, [data]);

  const covPct = data?.coverage_pct ?? 0;
  const gapPct = Math.round((data?.gap_ratio ?? 0) * 100);
  const radius = 52;
  const circ = 2 * Math.PI * radius;
  const offset = circ - (covPct / 100) * circ;

  return (
    <div className="space-y-6">
      {/* Header & Controls */}
      <div className="rounded-[18px] border border-[var(--border)] bg-surface p-6 print:border-0">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <p className="font-mono text-xs uppercase tracking-widest text-primary-bright">
              Module 3 · Skill Gap &amp; Roadmap
            </p>
            <h2 className="mt-1 text-2xl tracking-tight text-text">
              {data?.target_label || urlJobTitle || "Personalized Learning Plan"}
            </h2>
            {urlJobTitle && (
              <p className="mt-1 font-mono text-xs text-muted">
                Closing skill gaps for <span className="text-primary-bright">{urlJobTitle}</span>
              </p>
            )}
          </div>

          <div className="flex flex-wrap items-end gap-3 print:hidden">
            <div className="min-w-[190px]">
              <label className="mb-1 block font-mono text-[11px] text-muted">Target track</label>
              <select
                value={target}
                onChange={(e) => setTarget(e.target.value)}
                className="w-full rounded-[10px] px-3 py-2 text-sm"
              >
                {urlTarget && !tracks.some((t) => t.soc_code === urlTarget) && (
                  <option value={urlTarget}>{urlJobTitle || urlTarget}</option>
                )}
                {tracks.map((t) => (
                  <option key={t.soc_code} value={t.soc_code}>
                    {t.title}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1 block font-mono text-[11px] text-muted">My stack</label>
              <select
                value={ecosystem}
                onChange={(e) => {
                  const val = e.target.value;
                  setEcosystem(val);
                  runAnalyze({ ecosystem: val });
                }}
                className="rounded-[10px] px-3 py-2 text-sm"
              >
                <option value="auto">Auto ({data?.inferred_ecosystem || "any"})</option>
                <option value="js/ts">JavaScript / TypeScript</option>
                <option value="python">Python</option>
                <option value="java">Java</option>
                <option value="dotnet">.NET / C#</option>
                <option value="any">Any</option>
              </select>
            </div>

            <div>
              <label className="mb-1 block font-mono text-[11px] text-muted">Weeks ({weeks})</label>
              <select
                value={weeks}
                onChange={(e) => setWeeks(Number(e.target.value))}
                className="rounded-[10px] px-3 py-2 text-sm"
              >
                {[2, 3, 4, 5, 6, 7, 8].map((w) => (
                  <option key={w} value={w}>
                    {w} weeks
                  </option>
                ))}
              </select>
            </div>

            <div className="min-w-[150px]">
              <label className="mb-1 block font-mono text-[11px] text-muted">
                Hours/week: <span className="text-primary-bright">{hoursPerWeek}h</span>
              </label>
              <input
                type="range"
                min={3}
                max={30}
                value={hoursPerWeek}
                onChange={(e) => setHoursPerWeek(Number(e.target.value))}
                className="w-full accent-primary-bright"
              />
            </div>

            <button
              type="button"
              disabled={updating || loading}
              onClick={() => runAnalyze({})}
              className="rounded-[10px] bg-gradient-to-r from-primary to-primary-bright px-4 py-2 font-mono text-xs text-bg transition hover:opacity-90 disabled:opacity-60"
            >
              {updating ? "Updating..." : "Update plan"}
            </button>
          </div>
        </div>
      </div>

      {data && data.has_profile_skills === false && (
        <div className="flex flex-col gap-3 rounded-[18px] border border-warn/40 bg-warn/10 p-4 sm:flex-row sm:items-center sm:justify-between print:hidden">
          <p className="text-sm text-text">
            No uploaded resume or profile skills detected yet — rate your current skills below or upload a resume for an automatic check.
          </p>
          <Link
            to="/app/resume"
            className="shrink-0 rounded-[10px] border border-warn/50 bg-surface px-3.5 py-2 font-mono text-xs text-warn hover:bg-surface-2"
          >
            Upload Resume
          </Link>
        </div>
      )}

      {error && (
        <div className="rounded-[18px] border border-danger/40 bg-danger/10 p-4 text-sm text-danger">
          {error.message}
        </div>
      )}

      {loading ? (
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="h-64 animate-pulse rounded-[18px] border border-[var(--border)] bg-surface lg:col-span-4" />
          <div className="h-64 animate-pulse rounded-[18px] border border-[var(--border)] bg-surface lg:col-span-8" />
        </div>
      ) : data ? (
        <>
          {/* Overview + Diff View */}
          <div className="grid gap-6 lg:grid-cols-12">
            {/* Glowing Coverage Ring */}
            <div className="flex flex-col items-center justify-center rounded-[18px] border border-primary-bright/30 bg-surface p-6 shadow-[0_0_28px_rgba(34,197,255,0.12)] lg:col-span-4">
              <p className="font-mono text-xs uppercase tracking-widest text-primary-bright">
                Role Coverage
              </p>
              <div className="relative my-4 flex items-center justify-center">
                <svg className="h-36 w-36 -rotate-90" viewBox="0 0 128 128">
                  <circle cx="64" cy="64" r={radius} fill="none" stroke="rgba(159,179,218,0.16)" strokeWidth="10" />
                  <circle
                    cx="64"
                    cy="64"
                    r={radius}
                    fill="none"
                    stroke="#22C5FF"
                    strokeWidth="10"
                    strokeLinecap="round"
                    strokeDasharray={circ}
                    strokeDashoffset={offset}
                  />
                </svg>
                <div className="absolute text-center">
                  <span className="font-mono text-3xl text-text">{covPct}%</span>
                  <span className="block font-mono text-[11px] text-muted">gap {gapPct}%</span>
                </div>
              </div>
              <div className="flex w-full justify-around border-t border-[var(--border)] pt-4 text-center font-mono text-xs">
                <div>
                  <span className="block text-lg text-success">{data.covered_skills?.length || 0}</span>
                  <span className="text-muted">covered</span>
                </div>
                <div>
                  <span className="block text-lg text-warn">{data.missing_skills?.length || 0}</span>
                  <span className="text-muted">missing</span>
                </div>
              </div>
            </div>

            {/* Git-Diff Skill Comparison */}
            <div className="space-y-4 rounded-[18px] border border-[var(--border)] bg-surface p-6 lg:col-span-8">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 font-mono text-xs uppercase tracking-wider text-muted">
                  <GitBranch className="h-4 w-4 text-primary-bright" />
                  skills.diff() — rate what you already know
                </div>
                <span className="font-mono text-[11px] text-muted">
                  {data.mode === "llm" ? "AI-written" : "Rule-based fallback"}
                </span>
              </div>

              {/* Covered (green +) */}
              <div>
                <p className="mb-2 font-mono text-xs text-success">
                  + Covered ({data.covered_skills?.length || 0})
                </p>
                <div className="flex flex-wrap gap-2">
                  {(data.covered_skills || []).map((sk) => (
                    <span
                      key={sk.display_name}
                      className="inline-flex items-center gap-1.5 rounded-[10px] border border-success/40 bg-success/10 px-2.5 py-1 font-mono text-xs text-success"
                    >
                      <Plus className="h-3 w-3" />
                      {sk.display_name}
                      <span className="text-[10px] text-success/80">· {sk.evidence}</span>
                    </span>
                  ))}
                  {(!data.covered_skills || data.covered_skills.length === 0) && (
                    <span className="text-xs text-muted">No required skills covered yet.</span>
                  )}
                </div>
              </div>

              {/* Missing (red/amber -) grouped by category */}
              <div className="space-y-3 border-t border-[var(--border)] pt-3">
                <p className="font-mono text-xs text-warn">
                  - Missing ({data.missing_skills?.length || 0})
                </p>
                {Object.entries(groupedMissing).map(([cat, list]) => (
                  <div key={cat} className="space-y-2">
                    <p className="font-mono text-[11px] uppercase tracking-wider text-muted">{cat}</p>
                    <div className="space-y-2">
                      {list.map((sk) => (
                        <div
                          key={sk.display_name}
                          className="flex flex-col gap-2 rounded-[10px] border border-danger/30 bg-danger/5 p-3 sm:flex-row sm:items-center sm:justify-between"
                        >
                          <div className="flex flex-wrap items-center gap-2">
                            <Minus className="h-3.5 w-3.5 text-danger" />
                            <span className="font-mono text-sm text-text">{sk.display_name}</span>
                            {sk.demand_pct != null && (
                              <span className="rounded bg-surface-2 px-2 py-0.5 font-mono text-[11px] text-warn">
                                in {sk.demand_pct}% of postings
                              </span>
                            )}
                            <span className="font-mono text-[11px] text-muted">~{sk.est_hours}h</span>
                          </div>

                          <div className="flex flex-wrap items-center gap-2 print:hidden">
                            <div className="inline-flex rounded-[10px] border border-[var(--border)] bg-bg p-0.5">
                              {RATING_LABELS.map((lbl, idx) => (
                                <button
                                  key={lbl}
                                  type="button"
                                  onClick={() => handleRatingChange(sk.display_name, idx)}
                                  className={`rounded-lg px-2 py-1 font-mono text-[10px] transition ${
                                    (selfRatings[sk.display_name] ?? sk.self_rating ?? 0) === idx
                                      ? "bg-primary-bright text-bg"
                                      : "text-muted hover:text-text"
                                  }`}
                                >
                                  {lbl}
                                </button>
                              ))}
                            </div>
                            <button
                              type="button"
                              onClick={() => handleMarkLearned(sk.display_name)}
                              className="inline-flex items-center gap-1 rounded-[10px] border border-success/40 bg-success/10 px-2.5 py-1 font-mono text-[11px] text-success hover:bg-success/20"
                            >
                              <Check className="h-3 w-3" /> Learned
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
                {(!data.missing_skills || data.missing_skills.length === 0) && (
                  <p className="text-xs text-success">You already cover every core skill for this target.</p>
                )}
              </div>

              {data.nice_to_have_skills?.length > 0 && (
                <div className="space-y-2 border-t border-[var(--border)] pt-3">
                  <p className="font-mono text-xs text-muted">
                    Nice to have (Extended · not scored in gap)
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {data.nice_to_have_skills.map((sk) => (
                      <span
                        key={sk.display_name}
                        className={`rounded-[10px] border px-2.5 py-1 font-mono text-[11px] ${
                          sk.covered
                            ? "border-success/30 bg-success/5 text-success"
                            : "border-[var(--border)] bg-surface-2 text-muted"
                        }`}
                      >
                        {sk.display_name}
                        {sk.demand_pct != null ? ` (${sk.demand_pct}%)` : ""}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Roadmap Timeline */}
          <div className="space-y-4 rounded-[18px] border border-[var(--border)] bg-surface p-6">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h3 className="text-lg text-text">Weekly Learning Roadmap</h3>
                <p className="font-mono text-xs text-muted">
                  Progress: {data.roadmap?.done_count || 0}/{data.roadmap?.total_tasks || 0} tasks (
                  <span className="text-primary-bright">{data.roadmap?.progress_pct || 0}%</span>)
                </p>
              </div>
              <div className="flex flex-wrap gap-2 print:hidden">
                <button
                  type="button"
                  onClick={handleRegenerate}
                  disabled={updating}
                  className="inline-flex items-center gap-1.5 rounded-[10px] border border-[var(--border)] bg-surface-2 px-3 py-1.5 font-mono text-xs text-text hover:border-primary-bright/50"
                >
                  <RefreshCw className="h-3.5 w-3.5" /> Regenerate
                </button>
                <button
                  type="button"
                  onClick={() => window.print()}
                  className="inline-flex items-center gap-1.5 rounded-[10px] border border-[var(--border)] bg-surface-2 px-3 py-1.5 font-mono text-xs text-text hover:border-primary-bright/50"
                >
                  <Printer className="h-3.5 w-3.5" /> Print / PDF
                </button>
              </div>
            </div>

            <div className="h-2 w-full overflow-hidden rounded-full bg-bg">
              <div
                className="h-full rounded-full bg-gradient-to-r from-primary to-primary-bright transition-all"
                style={{ width: `${data.roadmap?.progress_pct || 0}%` }}
              />
            </div>

            {data.roadmap?.leftover_note && (
              <div className="rounded-[10px] border border-warn/40 bg-warn/10 px-4 py-2.5 font-mono text-xs text-warn">
                Capacity note: {data.roadmap.leftover_note}
              </div>
            )}

            <div className="grid gap-4 md:grid-cols-2">
              {(data.roadmap?.weeks || []).map((wk) => (
                <div
                  key={wk.week}
                  className="space-y-3 rounded-[18px] border border-[var(--border)] bg-surface-2/60 p-5"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-xs uppercase tracking-widest text-primary-bright">
                      Week {wk.week}
                    </span>
                    <span className="inline-flex items-center gap-1 font-mono text-xs text-muted">
                      <Clock className="h-3.5 w-3.5" /> {wk.hours}h
                    </span>
                  </div>
                  <p className="text-sm text-text">{wk.focus}</p>

                  <div className="space-y-2">
                    {wk.tasks.map((t) => (
                      <div
                        key={t.id}
                        className="space-y-2 rounded-[10px] border border-[var(--border)] bg-bg/70 p-3"
                      >
                        <label className="flex cursor-pointer items-start gap-2.5 text-sm">
                          <input
                            type="checkbox"
                            checked={Boolean(t.done)}
                            onChange={(e) => handleToggleTask(t.id, e.target.checked)}
                            className="mt-1 h-4 w-4 accent-primary-bright"
                          />
                          <span className={t.done ? "text-muted line-through" : "text-text"}>
                            {t.title}
                            <span className="ml-2 font-mono text-[11px] text-muted">({t.est_hours}h)</span>
                          </span>
                        </label>

                        {t.resources?.length > 0 && (
                          <div className="flex flex-wrap gap-1.5 pl-6">
                            {t.resources.map((res) => (
                              <a
                                key={res.id}
                                href={res.url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="inline-flex items-center gap-1 rounded-[10px] border border-[var(--border)] bg-surface px-2.5 py-1 font-mono text-[11px] text-primary-bright hover:border-primary-bright"
                              >
                                {res.title} · {res.provider} ({res.type})
                                <ExternalLink className="h-3 w-3" />
                              </a>
                            ))}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </>
      ) : null}
    </div>
  );
}
