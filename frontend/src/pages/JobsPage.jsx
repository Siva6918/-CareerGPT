import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  ArrowLeft,
  Bookmark,
  Briefcase,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  Filter,
  MapPin,
  Plus,
  SlidersHorizontal,
  Sparkles,
  X,
} from "lucide-react";
import { searchRoles } from "../api/auth";
import { extractApiError } from "../api/client";
import { getJobFacets, getSavedJobs, recommendJobs, saveJob, unsaveJob } from "../api/jobs";
import { listResumes } from "../api/resume";
import Term from "../components/Term";
import { useAuth } from "../context/AuthContext";

function JobCardSkeleton() {
  return (
    <div className="animate-pulse space-y-3 rounded-[18px] border border-[var(--border)] bg-surface p-5">
      <div className="flex items-start justify-between gap-3">
        <div className="space-y-2">
          <div className="h-4 w-48 rounded bg-surface-2" />
          <div className="h-3 w-36 rounded bg-surface-2" />
        </div>
        <div className="h-6 w-14 rounded-lg bg-surface-2" />
      </div>
      <div className="h-1.5 w-full rounded bg-surface-2" />
      <div className="flex gap-2">
        <div className="h-5 w-16 rounded bg-surface-2" />
        <div className="h-5 w-20 rounded bg-surface-2" />
      </div>
    </div>
  );
}

export default function JobsPage() {
  const { profile } = useAuth();
  const navigate = useNavigate();

  const [tab, setTab] = useState("recommended");
  const [jobs, setJobs] = useState([]);
  const [savedJobs, setSavedJobs] = useState([]);
  const [selectedJob, setSelectedJob] = useState(null);
  const [mobileDetailOpen, setMobileDetailOpen] = useState(false);

  const [facets, setFacets] = useState({ experience_levels: [], work_types: [], has_posted_date: false });
  const [querySummary, setQuerySummary] = useState(null);
  const [resumes, setResumes] = useState([]);
  const [tracks, setTracks] = useState([]);

  // Search overrides ("Change" popover)
  const [changeOpen, setChangeOpen] = useState(false);
  const [selectedResumeId, setSelectedResumeId] = useState("");
  const [selectedTrack, setSelectedTrack] = useState("");
  const [customSkills, setCustomSkills] = useState(null);
  const [newSkillInput, setNewSkillInput] = useState("");

  // Filters
  const [experience, setExperience] = useState("Any");
  const [workType, setWorkType] = useState("Any");
  const [remoteOnly, setRemoteOnly] = useState(false);
  const [locationQuery, setLocationQuery] = useState("");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [noteOpen, setNoteOpen] = useState(false);
  const [savingId, setSavingId] = useState(null);

  const savedSet = useMemo(() => new Set(savedJobs.map((j) => j.job_id)), [savedJobs]);

  const loadRecommendations = async (opts = {}) => {
    setLoading(true);
    setError(null);
    const payload = {
      k: 15,
      resume_id: (opts.resumeId ?? selectedResumeId) || undefined,
      track: (opts.track ?? selectedTrack) || undefined,
      skills: opts.skills !== undefined ? opts.skills : customSkills ?? undefined,
      filters: {
        experience: (opts.experience ?? experience) !== "Any" ? (opts.experience ?? experience) : undefined,
        work_type: (opts.workType ?? workType) !== "Any" ? (opts.workType ?? workType) : undefined,
        remote: opts.remoteOnly ?? remoteOnly,
        location_query: (opts.locationQuery ?? locationQuery).trim() || undefined,
      },
    };
    try {
      const data = await recommendJobs(payload);
      const list = data.jobs || [];
      setJobs(list);
      setQuerySummary(data.query_summary || null);
      if (customSkills === null && data.query_summary?.skills_used) {
        setCustomSkills(data.query_summary.skills_used);
      }
      setSelectedJob((prev) => list.find((j) => j.job_id === prev?.job_id) || list[0] || null);
    } catch (err) {
      setError(extractApiError(err));
      setJobs([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    Promise.all([
      getJobFacets().catch(() => ({ experience_levels: [], work_types: [], has_posted_date: false })),
      getSavedJobs().catch(() => []),
      listResumes().catch(() => []),
      searchRoles("").catch(() => []),
    ]).then(([fData, sList, rList, roleList]) => {
      setFacets(fData);
      setSavedJobs(sList);
      setResumes(rList);
      setTracks((roleList || []).filter((r) => r.kind === "track"));
      if (profile?.target_role_soc) setSelectedTrack(profile.target_role_soc);
    });
    loadRecommendations({});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleToggleSave = async (job) => {
    if (!job) return;
    setSavingId(job.job_id);
    try {
      if (savedSet.has(job.job_id)) {
        await unsaveJob(job.job_id);
        setSavedJobs((prev) => prev.filter((j) => j.job_id !== job.job_id));
      } else {
        await saveJob(job.job_id, job);
        setSavedJobs((prev) => [{ ...job, saved_at: new Date().toISOString() }, ...prev.filter((j) => j.job_id !== job.job_id)]);
      }
    } catch {
      // ignore transient save error
    } finally {
      setSavingId(null);
    }
  };

  const handleCloseGap = (job) => {
    const missing = (job.missing_skills || []).join(",");
    const target = encodeURIComponent(`job:${job.job_id}`);
    navigate(`/app/skillgap?target=${target}&missing=${encodeURIComponent(missing)}&job=${encodeURIComponent(job.title)}`);
  };

  const handleAddCustomSkill = () => {
    const val = newSkillInput.trim();
    if (!val) return;
    const base = customSkills || [];
    if (!base.some((s) => s.toLowerCase() === val.toLowerCase())) {
      setCustomSkills([...base, val]);
    }
    setNewSkillInput("");
  };

  const activeList = tab === "saved" ? savedJobs : jobs;

  return (
    <div className="space-y-6">
      {/* Header strip */}
      <div className="flex flex-col gap-4 rounded-[18px] border border-[var(--border)] bg-surface p-6 lg:flex-row lg:items-center lg:justify-between">
        <div className="space-y-2">
          <p className="font-mono text-xs uppercase tracking-widest text-primary-bright">
            Module 4 · <Term name="semantic match">Semantic Job Match</Term>
          </p>
          <h2 className="text-2xl tracking-tight text-text">Jobs that fit you</h2>
          {querySummary && (
            <div className="flex flex-wrap items-center gap-2 pt-1">
              <span className="rounded-[10px] border border-[var(--border)] bg-surface-2 px-2.5 py-1 font-mono text-xs text-muted">
                Resume: <span className="text-text">{querySummary.resume_used || "Profile skills only"}</span>
              </span>
              <span className="rounded-[10px] border border-[var(--border)] bg-surface-2 px-2.5 py-1 font-mono text-xs text-muted">
                Track: <span className="text-text">{querySummary.track_or_role}</span>
              </span>
              <span className="rounded-[10px] border border-[var(--border)] bg-surface-2 px-2.5 py-1 font-mono text-xs text-primary-bright">
                {(querySummary.skills_used || []).length} skills
              </span>
              <button
                type="button"
                onClick={() => setChangeOpen((o) => !o)}
                className="inline-flex items-center gap-1.5 rounded-[10px] border border-primary-bright/40 bg-primary-bright/10 px-3 py-1 font-mono text-xs text-primary-bright transition hover:bg-primary-bright/20"
              >
                <SlidersHorizontal className="h-3.5 w-3.5" />
                Change
              </button>
            </div>
          )}
        </div>

        {/* Tabs */}
        <div className="flex items-center gap-2 self-start lg:self-center">
          <button
            type="button"
            onClick={() => {
              setTab("recommended");
              setSelectedJob(jobs[0] || null);
            }}
            className={`rounded-[10px] px-4 py-2 font-mono text-xs uppercase tracking-wider transition ${
              tab === "recommended"
                ? "bg-gradient-to-r from-primary to-primary-bright text-bg"
                : "border border-[var(--border)] bg-surface-2 text-muted hover:text-text"
            }`}
          >
            Recommended ({jobs.length})
          </button>
          <button
            type="button"
            onClick={() => {
              setTab("saved");
              setSelectedJob(savedJobs[0] || null);
            }}
            className={`rounded-[10px] px-4 py-2 font-mono text-xs uppercase tracking-wider transition ${
              tab === "saved"
                ? "bg-gradient-to-r from-primary to-primary-bright text-bg"
                : "border border-[var(--border)] bg-surface-2 text-muted hover:text-text"
            }`}
          >
            Saved ({savedJobs.length})
          </button>
        </div>
      </div>

      {/* Change Popover */}
      {changeOpen && (
        <div className="space-y-4 rounded-[18px] border border-primary-bright/30 bg-surface p-5">
          <div className="flex items-center justify-between">
            <p className="font-mono text-xs uppercase tracking-wider text-primary-bright">
              Customize match inputs
            </p>
            <button type="button" onClick={() => setChangeOpen(false)} className="text-muted hover:text-text" aria-label="Close">
              <X className="h-4 w-4" />
            </button>
          </div>
          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <label className="mb-1.5 block font-mono text-xs text-muted">Resume</label>
              <select
                value={selectedResumeId}
                onChange={(e) => setSelectedResumeId(e.target.value)}
                className="w-full rounded-[10px] px-3 py-2 text-sm"
              >
                <option value="">Latest uploaded resume (default)</option>
                {resumes.map((r) => (
                  <option key={r.resume_id} value={r.resume_id}>
                    {r.filename} ({r.latest_ats_score ?? "--"}/100)
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1.5 block font-mono text-xs text-muted">Career Track</label>
              <select
                value={selectedTrack}
                onChange={(e) => setSelectedTrack(e.target.value)}
                className="w-full rounded-[10px] px-3 py-2 text-sm"
              >
                <option value="">Profile target role</option>
                {tracks.map((t) => (
                  <option key={t.soc_code} value={t.soc_code}>
                    {t.title}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="mb-1.5 block font-mono text-xs text-muted">Skills used for this search</label>
            <div className="flex flex-wrap gap-1.5 pb-2">
              {(customSkills || []).map((sk) => (
                <span
                  key={sk}
                  className="inline-flex items-center gap-1 rounded-[10px] border border-[var(--border)] bg-surface-2 px-2.5 py-1 font-mono text-xs text-text"
                >
                  {sk}
                  <button
                    type="button"
                    onClick={() => setCustomSkills((prev) => (prev || []).filter((s) => s !== sk))}
                    className="text-muted hover:text-danger"
                    aria-label={`Remove ${sk}`}
                  >
                    <X className="h-3 w-3" />
                  </button>
                </span>
              ))}
            </div>
            <div className="flex gap-2">
              <input
                type="text"
                value={newSkillInput}
                onChange={(e) => setNewSkillInput(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && (e.preventDefault(), handleAddCustomSkill())}
                placeholder="Add skill (e.g. Docker, TypeScript)"
                className="flex-1 rounded-[10px] px-3 py-2 text-sm"
              />
              <button
                type="button"
                onClick={handleAddCustomSkill}
                className="inline-flex items-center gap-1 rounded-[10px] border border-[var(--border)] bg-surface-2 px-3 py-2 font-mono text-xs text-text hover:border-primary-bright/50"
              >
                <Plus className="h-3.5 w-3.5" /> Add
              </button>
            </div>
          </div>

          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => {
                setCustomSkills(null);
                setChangeOpen(false);
                loadRecommendations({ skills: null });
              }}
              className="rounded-[10px] border border-[var(--border)] px-3 py-2 font-mono text-xs text-muted hover:text-text"
            >
              Reset
            </button>
            <button
              type="button"
              onClick={() => {
                setChangeOpen(false);
                loadRecommendations({});
              }}
              className="rounded-[10px] bg-gradient-to-r from-primary to-primary-bright px-4 py-2 font-mono text-xs text-bg"
            >
              Apply &amp; Re-match
            </button>
          </div>
        </div>
      )}

      {/* Filters Row */}
      {tab === "recommended" && (
        <div className="flex flex-wrap items-end gap-3 rounded-[18px] border border-[var(--border)] bg-surface p-4">
          <div className="flex items-center gap-1.5 self-center pr-2 font-mono text-xs uppercase tracking-wider text-muted">
            <Filter className="h-3.5 w-3.5 text-primary-bright" />
            Filters
          </div>
          <div className="min-w-[140px] flex-1">
            <label className="mb-1 block font-mono text-[11px] text-muted">Experience</label>
            <select
              value={experience}
              onChange={(e) => {
                const v = e.target.value;
                setExperience(v);
                loadRecommendations({ experience: v });
              }}
              className="w-full rounded-[10px] px-3 py-1.5 text-sm"
            >
              <option value="Any">Any level</option>
              {facets.experience_levels.map((lv) => (
                <option key={lv} value={lv}>
                  {lv}
                </option>
              ))}
            </select>
          </div>
          <div className="min-w-[140px] flex-1">
            <label className="mb-1 block font-mono text-[11px] text-muted">Work type</label>
            <select
              value={workType}
              onChange={(e) => {
                const v = e.target.value;
                setWorkType(v);
                loadRecommendations({ workType: v });
              }}
              className="w-full rounded-[10px] px-3 py-1.5 text-sm"
            >
              <option value="Any">Any type</option>
              {facets.work_types.map((wt) => (
                <option key={wt} value={wt}>
                  {wt}
                </option>
              ))}
            </select>
          </div>
          <div className="min-w-[160px] flex-1">
            <label className="mb-1 block font-mono text-[11px] text-muted">Location</label>
            <input
              type="text"
              value={locationQuery}
              onChange={(e) => setLocationQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && loadRecommendations({})}
              placeholder="City, state, or US"
              className="w-full rounded-[10px] px-3 py-1.5 text-sm"
            />
          </div>
          <label className="flex cursor-pointer items-center gap-2 rounded-[10px] border border-[var(--border)] bg-surface-2 px-3 py-2 text-xs text-text">
            <input
              type="checkbox"
              checked={remoteOnly}
              onChange={(e) => {
                const checked = e.target.checked;
                setRemoteOnly(checked);
                loadRecommendations({ remoteOnly: checked });
              }}
              className="h-4 w-4 accent-primary-bright"
            />
            Remote only
          </label>
          <button
            type="button"
            onClick={() => loadRecommendations({})}
            className="rounded-[10px] border border-primary-bright/40 bg-primary-bright/10 px-4 py-2 font-mono text-xs text-primary-bright transition hover:bg-primary-bright/20"
          >
            Update
          </button>
        </div>
      )}

      {/* Collapsible dataset & attribution note */}
      <div className="rounded-[10px] border border-[var(--border)] bg-surface/70 px-4 py-2.5">
        <button
          type="button"
          onClick={() => setNoteOpen((o) => !o)}
          className="flex w-full items-center justify-between font-mono text-xs text-muted hover:text-text"
        >
          <span>
            Live India job listings (last 30 days) ·{" "}
            <a
              href="https://www.adzuna.in"
              target="_blank"
              rel="noreferrer"
              onClick={(e) => e.stopPropagation()}
              className="text-primary-bright underline"
            >
              Jobs by Adzuna
            </a>
          </span>
          {noteOpen ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
        </button>
        {noteOpen && (
          <p className="mt-2 text-xs text-muted">
            Current postings in India from the last 30 days, ranked by skill overlap and role relevance as a guide, not a hiring probability.
          </p>
        )}
      </div>

      {/* States */}
      {error?.code === "NO_PROFILE_DATA" && (
        <div className="rounded-[18px] border border-warn/40 bg-surface p-8 text-center">
          <Briefcase className="mx-auto mb-3 h-8 w-8 text-warn" />
          <h3 className="text-lg text-text">Upload a resume or add skills first</h3>
          <p className="mx-auto mt-2 max-w-md text-sm text-muted">
            {error.message}
          </p>
          <div className="mt-5 flex justify-center gap-3">
            <Link
              to="/app/resume"
              className="rounded-[10px] bg-gradient-to-r from-primary to-primary-bright px-4 py-2 font-mono text-xs text-bg"
            >
              Upload Resume
            </Link>
            <Link
              to="/app/profile"
              className="rounded-[10px] border border-[var(--border)] bg-surface-2 px-4 py-2 font-mono text-xs text-text"
            >
              Add Profile Skills
            </Link>
          </div>
        </div>
      )}

      {error && error.code !== "NO_PROFILE_DATA" && (
        <div className="rounded-[18px] border border-danger/40 bg-danger/10 p-4 text-sm text-danger">
          {error.message}
        </div>
      )}

      {/* Main Two-Pane List + Sticky Detail */}
      {!error && (
        <div className="grid gap-6 lg:grid-cols-12">
          {/* Left pane: job list */}
          <div className={`space-y-3 lg:col-span-5 ${mobileDetailOpen ? "hidden lg:block" : "block"}`}>
            {loading ? (
              <>
                <JobCardSkeleton />
                <JobCardSkeleton />
                <JobCardSkeleton />
                <JobCardSkeleton />
              </>
            ) : activeList.length === 0 ? (
              <div className="rounded-[18px] border border-[var(--border)] bg-surface p-6 text-center">
                <p className="text-sm text-text">
                  {tab === "saved" ? "No saved jobs yet." : "No jobs matched these filters."}
                </p>
                <p className="mt-1 text-xs text-muted">
                  {tab === "saved"
                    ? "Bookmark any recommended posting to compare it later."
                    : "Try clearing the location filter or switching Experience / Work type back to Any."}
                </p>
              </div>
            ) : (
              activeList.map((job) => {
                const isSelected = selectedJob?.job_id === job.job_id;
                const matchPct = job.match_pct;
                return (
                  <button
                    key={job.job_id}
                    type="button"
                    onClick={() => {
                      setSelectedJob(job);
                      setMobileDetailOpen(true);
                    }}
                    className={`w-full rounded-[18px] border p-5 text-left transition duration-150 ${
                      isSelected
                        ? "border-primary-bright/70 bg-surface-2"
                        : "border-[var(--border)] bg-surface hover:border-primary-bright/40"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <h3 className="truncate text-base text-text">{job.title}</h3>
                        <p className="mt-0.5 truncate text-xs text-muted">
                          {job.company} · {job.location || "Location unlisted"}
                        </p>
                      </div>
                      {typeof matchPct === "number" && (
                        <span
                          title={
                            job.breakdown
                              ? `Semantic: ${job.breakdown.semantic}% | Skill overlap: ${job.breakdown.skill_overlap}%`
                              : ""
                          }
                          className="shrink-0 rounded-[10px] border border-primary-bright/40 bg-primary-bright/10 px-2.5 py-1 font-mono text-xs text-primary-bright"
                        >
                          {matchPct}%
                        </span>
                      )}
                    </div>

                    {typeof matchPct === "number" && (
                      <div className="mt-3 h-1.5 w-full overflow-hidden rounded-full bg-bg/70">
                        <div
                          className="h-full rounded-full bg-gradient-to-r from-primary to-primary-bright"
                          style={{ width: `${Math.min(100, Math.max(4, matchPct))}%` }}
                        />
                      </div>
                    )}

                    <div className="mt-3 flex flex-wrap gap-1.5">
                      {job.fresher_friendly && (
                        <span className="rounded-[10px] border border-success/40 bg-success/10 px-2 py-0.5 font-mono text-[11px] text-success">
                          Fresher friendly
                        </span>
                      )}
                      {job.experience_level && (
                        <span className="rounded-[10px] border border-[var(--border)] bg-bg/60 px-2 py-0.5 font-mono text-[11px] text-muted">
                          {job.experience_level}
                        </span>
                      )}
                      {job.work_type && (
                        <span className="rounded-[10px] border border-[var(--border)] bg-bg/60 px-2 py-0.5 font-mono text-[11px] text-muted">
                          {job.work_type}
                        </span>
                      )}
                      {job.source && (
                        <span className="rounded-[10px] border border-[var(--border)] bg-bg/60 px-2 py-0.5 font-mono text-[11px] text-primary-bright">
                          {job.source}
                        </span>
                      )}
                      {(job.postedAt || job.posted) && (
                        <span className="rounded-[10px] border border-[var(--border)] bg-bg/60 px-2 py-0.5 font-mono text-[11px] text-muted">
                          {String(job.postedAt || job.posted).slice(0, 10)}
                        </span>
                      )}
                    </div>
                  </button>
                );
              })
            )}
          </div>

          {/* Right pane: sticky detail panel */}
          <div className={`lg:col-span-7 ${mobileDetailOpen ? "block" : "hidden lg:block"}`}>
            {selectedJob ? (
              <div className="sticky top-6 space-y-5 rounded-[18px] border border-[var(--border)] bg-surface p-6">
                <button
                  type="button"
                  onClick={() => setMobileDetailOpen(false)}
                  className="inline-flex items-center gap-1.5 font-mono text-xs text-primary-bright lg:hidden"
                >
                  <ArrowLeft className="h-3.5 w-3.5" /> Back to list
                </button>

                <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div>
                    <h3 className="text-xl text-text">{selectedJob.title}</h3>
                    <p className="mt-1 flex flex-wrap items-center gap-2 text-sm text-muted">
                      <span>{selectedJob.company}</span>
                      <span>·</span>
                      <span className="inline-flex items-center gap-1">
                        <MapPin className="h-3.5 w-3.5 text-primary-bright" />
                        {selectedJob.location || "Unlisted"}
                      </span>
                    </p>
                  </div>
                  {typeof selectedJob.match_pct === "number" && (
                    <div className="shrink-0 rounded-[10px] border border-primary-bright/40 bg-primary-bright/10 px-3.5 py-2 text-right">
                      <span className="block font-mono text-2xl text-primary-bright">{selectedJob.match_pct}%</span>
                      <span className="font-mono text-[10px] uppercase tracking-wider text-muted">Hybrid match</span>
                    </div>
                  )}
                </div>

                {selectedJob.breakdown && (
                  <div className="rounded-[10px] border border-[var(--border)] bg-surface-2 p-3.5 text-xs text-muted">
                    <span className="inline-flex items-center gap-1.5 font-mono text-primary-bright">
                      <Sparkles className="h-3.5 w-3.5" /> Why this match:
                    </span>{" "}
                    Semantic similarity is{" "}
                    <span className="font-mono text-text">{selectedJob.breakdown.semantic}%</span> and skill overlap is{" "}
                    <span className="font-mono text-text">{selectedJob.breakdown.skill_overlap}%</span> (weighted 60/40).
                  </div>
                )}

                <div>
                  <p className="mb-2 font-mono text-xs uppercase tracking-wider text-muted">Role snippet</p>
                  <p className="text-sm leading-relaxed text-text/90">{selectedJob.snippet}</p>
                </div>

                {(selectedJob.matched_skills?.length > 0 || selectedJob.missing_skills?.length > 0) && (
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div>
                      <p className="mb-2 font-mono text-xs uppercase tracking-wider text-success">
                        Matched skills ({selectedJob.matched_skills?.length || 0})
                      </p>
                      <div className="flex flex-wrap gap-1.5">
                        {(selectedJob.matched_skills || []).map((sk) => (
                          <span
                            key={sk}
                            className="rounded-[10px] border border-success/40 bg-success/10 px-2.5 py-1 font-mono text-xs text-success"
                          >
                            {sk}
                          </span>
                        ))}
                        {(!selectedJob.matched_skills || selectedJob.matched_skills.length === 0) && (
                          <span className="text-xs text-muted">None detected in snippet.</span>
                        )}
                      </div>
                    </div>

                    <div>
                      <p className="mb-2 font-mono text-xs uppercase tracking-wider text-warn">
                        Missing skills ({selectedJob.missing_skills?.length || 0})
                      </p>
                      <div className="flex flex-wrap gap-1.5">
                        {(selectedJob.missing_skills || []).map((sk) => (
                          <span
                            key={sk}
                            className="rounded-[10px] border border-warn/40 bg-warn/10 px-2.5 py-1 font-mono text-xs text-warn"
                          >
                            {sk}
                          </span>
                        ))}
                        {(!selectedJob.missing_skills || selectedJob.missing_skills.length === 0) && (
                          <span className="text-xs text-muted">No missing skills detected in snippet.</span>
                        )}
                      </div>
                    </div>
                  </div>
                )}

                {/* Action buttons */}
                <div className="flex flex-wrap items-center gap-3 border-t border-[var(--border)] pt-4">
                  {selectedJob.url && (
                    <a
                      href={selectedJob.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1.5 rounded-[10px] bg-gradient-to-r from-primary to-primary-bright px-4 py-2 font-mono text-xs text-bg transition hover:opacity-90"
                    >
                      Open posting <ExternalLink className="h-3.5 w-3.5" />
                    </a>
                  )}
                  <button
                    type="button"
                    disabled={savingId === selectedJob.job_id}
                    onClick={() => handleToggleSave(selectedJob)}
                    className={`inline-flex items-center gap-1.5 rounded-[10px] border px-4 py-2 font-mono text-xs transition ${
                      savedSet.has(selectedJob.job_id)
                        ? "border-gold/50 bg-gold/10 text-gold"
                        : "border-[var(--border)] bg-surface-2 text-text hover:border-primary-bright/50"
                    }`}
                  >
                    <Bookmark className="h-3.5 w-3.5" />
                    {savedSet.has(selectedJob.job_id) ? "Saved" : "Save"}
                  </button>
                  {selectedJob.missing_skills?.length > 0 && (
                    <button
                      type="button"
                      onClick={() => handleCloseGap(selectedJob)}
                      className="inline-flex items-center gap-1.5 rounded-[10px] border border-primary-bright/40 bg-primary-bright/10 px-4 py-2 font-mono text-xs text-primary-bright transition hover:bg-primary-bright/20"
                    >
                      Close the gap
                    </button>
                  )}
                </div>
              </div>
            ) : (
              <div className="rounded-[18px] border border-[var(--border)] bg-surface p-8 text-center text-sm text-muted">
                Select a job posting on the left to inspect its match breakdown and missing skills.
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
