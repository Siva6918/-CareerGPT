import {
  AlertCircle,
  Check,
  ChevronDown,
  ChevronUp,
  Copy,
  Download,
  FileText,
  Info,
  Plus,
  RefreshCw,
  ShieldCheck,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { useEffect, useState } from "react";
import { Area, AreaChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { searchRoles } from "../api/auth";
import { extractApiError } from "../api/client";
import {
  analyzeResume,
  applyResumeSkills,
  deleteResume,
  downloadResumeFile,
  fetchHealth,
  getResumeAnalysis,
  getResumeHistory,
  listResumes,
} from "../api/resume";
import Term from "../components/Term";
import { useAuth } from "../context/AuthContext";

const PROGRESS_STEPS = [
  "Uploading",
  "Reading",
  "Reading scanned pages with OCR (up to ~30s if image)",
  "Matching skills",
  "Scoring",
];

function scoreBand(score) {
  if (score >= 85) return { label: "Excellent", color: "text-success" };
  if (score >= 70) return { label: "Strong", color: "text-primary-bright" };
  if (score >= 50) return { label: "Getting there", color: "text-gold" };
  return { label: "Needs work", color: "text-danger" };
}

export default function ResumePage() {
  const { profile } = useAuth();
  const [ocrStatus, setOcrStatus] = useState("up");
  const [resumes, setResumes] = useState([]);
  const [history, setHistory] = useState([]);
  const [result, setResult] = useState(null);

  const [file, setFile] = useState(null);
  const [replaceMode, setReplaceMode] = useState(false);
  const [targetTab, setTargetTab] = useState("role");
  const [selectedSoc, setSelectedSoc] = useState(profile?.target_role_soc || "track:full-stack");
  const [selectedTitle, setSelectedTitle] = useState(profile?.target_role_title || "Full Stack Developer");
  const [roleQuery, setRoleQuery] = useState("");
  const [roles, setRoles] = useState([]);
  const [rolesOpen, setRolesOpen] = useState(false);
  const [jdText, setJdText] = useState("");

  const [analyzing, setAnalyzing] = useState(false);
  const [stepIdx, setStepIdx] = useState(0);
  const [error, setError] = useState(null);
  const [showStoredInfo, setShowStoredInfo] = useState(false);
  const [showPreview, setShowPreview] = useState(false);
  const [checkedTips, setCheckedTips] = useState({});
  const [copiedTip, setCopiedTip] = useState(null);
  const [compareId, setCompareId] = useState(null);

  // Apply-skills modal
  const [skillsModalOpen, setSkillsModalOpen] = useState(false);
  const [selectedSkills, setSelectedSkills] = useState([]);
  const [applyStatus, setApplyStatus] = useState("");

  const loadSidebarData = async () => {
    try {
      const [resList, histList, health] = await Promise.all([
        listResumes(),
        getResumeHistory(),
        fetchHealth().catch(() => ({ ocr: "down" })),
      ]);
      setResumes(resList);
      setHistory(histList);
      setOcrStatus(health?.ocr || "down");
      if (!result && histList.length > 0) {
        const latest = await getResumeAnalysis(histList[0].analysis_id);
        setResult(latest);
      }
    } catch {
      // Initial empty state handled gracefully
    }
  };

  useEffect(() => {
    loadSidebarData();
  }, []);

  useEffect(() => {
    let active = true;
    searchRoles(roleQuery)
      .then((list) => {
        if (active && Array.isArray(list)) setRoles(list.slice(0, 15));
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [roleQuery]);

  useEffect(() => {
    if (!analyzing) return undefined;
    const t = setInterval(() => {
      setStepIdx((prev) => (prev < PROGRESS_STEPS.length - 1 ? prev + 1 : prev));
    }, 650);
    return () => clearInterval(t);
  }, [analyzing]);

  const activeResume = resumes[0] || null;

  const handleAnalyze = async (e) => {
    e.preventDefault();
    setError(null);

    const usingStored = Boolean(activeResume && !replaceMode && !file);
    if (!usingStored && !file) {
      setError({ message: "Select a PDF, DOCX, PNG, or JPG resume to analyse." });
      return;
    }

    setAnalyzing(true);
    setStepIdx(0);
    try {
      let data;
      if (usingStored) {
        data = await analyzeResume({
          resume_id: activeResume.resume_id,
          ...(targetTab === "jd" ? { jd_text: jdText } : { target_role_soc: selectedSoc }),
        });
      } else {
        const fd = new FormData();
        fd.append("file", file);
        if (targetTab === "jd") {
          fd.append("jd_text", jdText);
        } else {
          fd.append("target_role_soc", selectedSoc);
        }
        data = await analyzeResume(fd);
      }
      setResult(data);
      setFile(null);
      setReplaceMode(false);
      await loadSidebarData();
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setAnalyzing(false);
    }
  };

  const handleDelete = async (resumeId) => {
    setError(null);
    try {
      await deleteResume(resumeId);
      setResult(null);
      setFile(null);
      setReplaceMode(false);
      await loadSidebarData();
    } catch (err) {
      setError(extractApiError(err));
    }
  };

  const openSkillsModal = () => {
    setSelectedSkills(result?.extracted_skills || []);
    setApplyStatus("");
    setSkillsModalOpen(true);
  };

  const handleApplySkills = async () => {
    if (!result?.resume_id || !selectedSkills.length) return;
    try {
      const res = await applyResumeSkills(result.resume_id, selectedSkills);
      setApplyStatus(`Added ${res.added?.length || 0} skill(s) to your profile.`);
      setTimeout(() => setSkillsModalOpen(false), 1100);
    } catch (err) {
      setApplyStatus(extractApiError(err).message);
    }
  };

  const score = result?.ats_score ?? 0;
  const band = scoreBand(score);
  const radius = 56;
  const circ = 2 * Math.PI * radius;
  const dashOffset = circ - (score / 100) * circ;

  const prevEntry = history.find((h) => h.analysis_id !== result?.analysis_id);
  const delta = prevEntry ? score - prevEntry.ats_score : null;
  const comparedItem = compareId ? history.find((h) => h.analysis_id === compareId) : null;

  return (
    <div className="grid gap-6 lg:grid-cols-12">
      {/* Left Column: Input */}
      <div className="space-y-5 lg:col-span-5">
        <form onSubmit={handleAnalyze} className="surface-card space-y-5 p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="font-mono text-xs uppercase tracking-widest text-primary-bright">
                Module 1 · <Term name="ATS">ATS</Term>
              </p>
              <h2 className="mt-1 text-xl text-text">Resume Diagnostics</h2>
            </div>
            <span className="font-mono text-[11px] text-muted">
              OCR: <span className={ocrStatus === "up" ? "text-success" : "text-warn"}>{ocrStatus}</span>
            </span>
          </div>

          {activeResume && !replaceMode ? (
            <div className="rounded-[10px] border border-[var(--border)] bg-bg/75 p-4 space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2.5 min-w-0">
                  <FileText className="h-5 w-5 shrink-0 text-primary-bright" />
                  <div className="min-w-0">
                    <p className="truncate text-sm text-text">{activeResume.filename}</p>
                    <p className="font-mono text-[11px] text-muted">
                      {(activeResume.size / 1024).toFixed(1)} KB · {activeResume.kind.toUpperCase()}
                    </p>
                  </div>
                </div>
                {activeResume.latest_score !== null && (
                  <span className="font-mono text-sm text-gold">{activeResume.latest_score}/100</span>
                )}
              </div>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => downloadResumeFile(activeResume.resume_id, activeResume.filename)}
                  className="btn-secondary flex items-center gap-1.5 px-3 py-1.5 text-xs"
                >
                  <Download className="h-3.5 w-3.5" /> Download
                </button>
                <button
                  type="button"
                  onClick={() => setReplaceMode(true)}
                  className="btn-secondary flex items-center gap-1.5 px-3 py-1.5 text-xs"
                >
                  <RefreshCw className="h-3.5 w-3.5" /> Replace
                </button>
                <button
                  type="button"
                  onClick={() => handleDelete(activeResume.resume_id)}
                  className="flex items-center gap-1.5 rounded-[10px] border border-danger/40 px-3 py-1.5 text-xs text-danger hover:bg-danger/10"
                >
                  <Trash2 className="h-3.5 w-3.5" /> Delete
                </button>
              </div>
            </div>
          ) : (
            <div className="space-y-2">
              <label
                htmlFor="resume-upload"
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  e.preventDefault();
                  const f = e.dataTransfer.files?.[0];
                  if (f) setFile(f);
                }}
                className="flex cursor-pointer flex-col items-center justify-center rounded-[10px] border border-dashed border-[var(--border)] bg-bg/70 p-6 text-center hover:border-primary-bright"
              >
                <Upload className="h-6 w-6 text-primary-bright" />
                <p className="mt-2 text-sm text-text">
                  {file ? file.name : "Drop PDF, DOCX, PNG, or JPG here"}
                </p>
                <p className="mt-1 font-mono text-[11px] text-muted">
                  {file ? `${(file.size / 1024).toFixed(1)} KB` : "Max 5 MB · up to 8 pages"}
                </p>
                <input
                  id="resume-upload"
                  type="file"
                  accept=".pdf,.docx,.png,.jpg,.jpeg"
                  className="hidden"
                  onChange={(e) => setFile(e.target.files?.[0] || null)}
                />
              </label>
              {replaceMode && (
                <button
                  type="button"
                  onClick={() => {
                    setReplaceMode(false);
                    setFile(null);
                  }}
                  className="text-xs text-muted hover:text-text"
                >
                  Cancel replace
                </button>
              )}
              {ocrStatus === "down" && file && /\.(png|jpe?g)$/i.test(file.name) && (
                <p className="text-xs text-warn">
                  OCR is currently offline on the server. Upload a text-based PDF or DOCX instead.
                </p>
              )}
            </div>
          )}

          {/* Privacy note + What we store */}
          <div className="rounded-[10px] border border-[var(--border)] bg-bg/60 p-3 text-xs text-muted">
            <div className="flex items-center justify-between gap-2">
              <span className="flex items-center gap-1.5 text-text">
                <ShieldCheck className="h-4 w-4 text-success" />
                Your resume file is stored only for you. Delete it any time.
              </span>
              <button
                type="button"
                onClick={() => setShowStoredInfo((v) => !v)}
                className="font-mono text-[11px] text-primary-bright hover:underline"
              >
                What we store
              </button>
            </div>
            {showStoredInfo && (
              <p className="mt-2 border-t border-[var(--border)] pt-2 text-[11px] text-muted">
                We store your original file in owner-only GridFS, extracted plain text, detected skills,
                and up to 20 past analyses. Deleting removes the file, text, and analyses permanently.
              </p>
            )}
          </div>

          {/* Target Selector */}
          <div className="space-y-3">
            <div className="grid grid-cols-2 gap-2 rounded-[10px] bg-bg p-1">
              <button
                type="button"
                onClick={() => setTargetTab("role")}
                className={`rounded-[8px] py-1.5 text-xs ${
                  targetTab === "role" ? "bg-surface-2 text-primary-bright" : "text-muted"
                }`}
              >
                My target role
              </button>
              <button
                type="button"
                onClick={() => setTargetTab("jd")}
                className={`rounded-[8px] py-1.5 text-xs ${
                  targetTab === "jd" ? "bg-surface-2 text-primary-bright" : "text-muted"
                }`}
              >
                Paste a job description
              </button>
            </div>

            {targetTab === "role" ? (
              <div className="space-y-2">
                <p className="text-xs text-muted">
                  Benchmarking against:{" "}
                  <span className="text-gold">{result?.target_label || selectedTitle}</span>{" "}
                  {result?.target_n_postings ? (
                    <span className="font-mono text-[11px] text-primary-bright">
                      (market data from {result.target_n_postings} postings)
                    </span>
                  ) : (
                    <span className="font-mono text-[11px]">({selectedSoc})</span>
                  )}
                </p>
                {result?.target_n_postings && (
                  <p className="text-[11px] text-muted">
                    Note: postings are a 2023–24 sample.
                  </p>
                )}
                <input
                  value={roleQuery}
                  onFocus={() => setRolesOpen(true)}
                  onChange={(e) => {
                    setRoleQuery(e.target.value);
                    setRolesOpen(true);
                  }}
                  placeholder="Search career track or O*NET role (e.g. MERN, SDE, Data Analyst)..."
                  className="w-full px-3 py-2 text-xs"
                />
                {(rolesOpen || roleQuery.trim()) && (
                  <div className="max-h-48 space-y-1 overflow-y-auto rounded-[10px] border border-[var(--border)] bg-bg p-1.5">
                    {roles.length === 0 ? (
                      <p className="px-2.5 py-2 text-xs text-muted">
                        No close match, try &quot;full stack developer&quot;
                      </p>
                    ) : (
                      roles.map((r) => (
                        <button
                          key={r.soc_code}
                          type="button"
                          onClick={() => {
                            setSelectedSoc(r.soc_code);
                            setSelectedTitle(r.title);
                            setRoleQuery("");
                            setRolesOpen(false);
                          }}
                          className="flex w-full items-center justify-between rounded px-2.5 py-1.5 text-left text-xs text-muted hover:bg-surface-2 hover:text-text"
                        >
                          <span className="truncate">{r.title}</span>
                          <span className="ml-2 shrink-0 font-mono text-[10px] text-primary-bright">
                            {r.kind === "track" ? `Track · ${r.n_postings || 0}` : r.soc_code}
                          </span>
                        </button>
                      ))
                    )}
                  </div>
                )}
              </div>
            ) : (
              <div>
                <textarea
                  rows={4}
                  value={jdText}
                  onChange={(e) => setJdText(e.target.value)}
                  placeholder="Paste at least 50 words from a job description..."
                  className="w-full p-3 text-xs"
                />
                <p className="mt-1 font-mono text-[11px] text-muted">
                  {jdText.trim() ? jdText.trim().split(/\s+/).length : 0} / 50+ words
                </p>
              </div>
            )}
          </div>

          {error && (
            <div className="flex items-start gap-2 rounded-[10px] border border-danger/50 bg-danger/10 p-3 text-xs text-danger">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error.message}</span>
            </div>
          )}

          <button
            type="submit"
            disabled={analyzing}
            className="btn-primary w-full py-2.5 text-sm disabled:opacity-60"
          >
            {analyzing ? PROGRESS_STEPS[stepIdx] : "Analyse"}
          </button>
        </form>
      </div>

      {/* Right Column: Results */}
      <div className="space-y-6 lg:col-span-7">
        {analyzing ? (
          <div className="surface-card space-y-4 p-6 animate-pulse">
            <div className="h-6 w-48 rounded bg-surface-2" />
            <div className="h-32 w-full rounded bg-surface-2" />
            <div className="h-24 w-full rounded bg-surface-2" />
          </div>
        ) : !result ? (
          <div className="surface-card p-8 text-center">
            <p className="font-mono text-xs uppercase tracking-widest text-primary-bright">No analysis yet</p>
            <h3 className="mt-2 text-xl text-text">Upload a resume to run ATS diagnostics</h3>
            <p className="mt-2 text-sm text-muted">
              You&apos;ll see your 0–100 ATS estimate, matched &amp; missing O*NET keywords, section checks, and concrete bullet fixes.
            </p>
          </div>
        ) : (
          <>
            {result.stats?.ocr_used && (
              <div className="flex items-start gap-3 rounded-[10px] border border-warn/40 bg-warn/10 p-4 text-xs text-warn">
                <Info className="mt-0.5 h-4 w-4 shrink-0" />
                <div>
                  <p className="text-text">
                    Read via OCR (mean confidence {result.stats.ocr_confidence ?? "—"}%).
                  </p>
                  <p className="mt-1 text-muted">
                    Scanned resumes receive a 50% format penalty because many ATS tools cannot parse images. See the high-priority tip below.
                  </p>
                </div>
              </div>
            )}

            {/* Score Ring + Breakdown */}
            <div className="surface-card grid gap-6 p-6 sm:grid-cols-12">
              <div className="flex flex-col items-center justify-center sm:col-span-5">
                <div className="relative flex items-center justify-center">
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
                      strokeDashoffset={dashOffset}
                      style={{ filter: "drop-shadow(0 0 8px rgba(34,197,255,0.5))" }}
                    />
                  </svg>
                  <div className="absolute text-center">
                    <span className="font-mono text-3xl text-gold">{score}</span>
                    <span className="block font-mono text-[11px] text-muted">/ 100</span>
                  </div>
                </div>
                <p className={`mt-2 text-sm ${band.color}`}>{band.label}</p>
                {delta !== null && (
                  <p className="mt-1 font-mono text-xs text-muted">
                    {delta >= 0 ? `+${delta}` : delta} since {prevEntry.created_at?.slice(0, 10)}
                  </p>
                )}
              </div>

              <div className="space-y-3 sm:col-span-7">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm text-text">Score Breakdown</h3>
                  <span
                    title="This is an ATS-compatibility estimate. Real ATS products differ."
                    className="inline-flex items-center gap-1 font-mono text-[11px] text-muted cursor-help"
                  >
                    <Info className="h-3.5 w-3.5 text-primary-bright" /> Proxy estimate
                  </span>
                </div>
                {Object.entries(result.breakdown || {}).map(([key, item]) => (
                  <div key={key} className="space-y-1">
                    <div className="flex justify-between font-mono text-xs">
                      <span className="text-text">
                        {key.replace("_", " ")} ({Math.round(item.weight * 100)}%)
                      </span>
                      <span className="text-primary-bright">{item.score}%</span>
                    </div>
                    <div className="h-1.5 rounded bg-bg">
                      <div className="h-full rounded bg-primary-bright" style={{ width: `${item.score}%` }} />
                    </div>
                    <p className="text-[11px] text-muted">{item.explanation}</p>
                  </div>
                ))}
              </div>
            </div>

            {/* Skills */}
            <div className="surface-card space-y-4 p-6">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-base text-text">Skills &amp; Keywords</h3>
                {result.extracted_skills?.length > 0 && (
                  <button type="button" onClick={openSkillsModal} className="btn-secondary flex items-center gap-1.5 px-3 py-1.5 text-xs">
                    <Plus className="h-3.5 w-3.5 text-primary-bright" /> Add detected skills to my profile
                  </button>
                )}
              </div>

              <div>
                <p className="mb-2 font-mono text-xs text-success">Matched ({result.matched_keywords?.length || 0})</p>
                <div className="flex flex-wrap gap-1.5">
                  {(result.matched_keywords || []).map((k) => (
                    <span key={k} className="rounded-[8px] border border-success/40 bg-success/10 px-2.5 py-1 font-mono text-xs text-success">
                      {k}
                    </span>
                  ))}
                </div>
              </div>

              <div>
                <p className="mb-2 font-mono text-xs text-warn">Missing by demand ({result.missing_keywords?.length || 0})</p>
                <div className="flex flex-wrap gap-1.5">
                  {(result.missing_keywords || []).map((m) => (
                    <span key={m.name} className="rounded-[8px] border border-warn/40 bg-warn/10 px-2.5 py-1 font-mono text-xs text-warn">
                      {m.name}{" "}
                      <span className="opacity-75">
                        {m.share ? `(in ${Math.round(m.share * 100)}% of postings)` : `(${m.importance})`}
                      </span>
                    </span>
                  ))}
                </div>
              </div>

              {result.extra_skills?.length > 0 && (
                <div>
                  <p className="mb-2 font-mono text-xs text-muted">Extra detected skills</p>
                  <div className="flex flex-wrap gap-1.5">
                    {result.extra_skills.map((s) => (
                      <span key={s} className="rounded-[8px] border border-[var(--border)] bg-bg px-2.5 py-1 font-mono text-xs text-muted">
                        {s}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {result.soft_skills_mentioned?.length > 0 && (
                <div>
                  <p className="mb-2 font-mono text-xs text-primary-bright">Soft skills mentioned (not scored)</p>
                  <div className="flex flex-wrap gap-1.5">
                    {result.soft_skills_mentioned.map((s) => (
                      <span key={s} className="rounded-[8px] border border-primary-bright/30 bg-primary-bright/10 px-2.5 py-1 font-mono text-xs text-primary-bright">
                        {s}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* Sections Checklist */}
            <div className="surface-card p-6 space-y-3">
              <h3 className="text-base text-text">Sections Checklist</h3>
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 font-mono text-xs">
                {(result.sections_found || []).map((s) => (
                  <div key={s} className="flex items-center gap-1.5 rounded-[8px] border border-success/30 bg-success/10 px-3 py-2 text-success">
                    <Check className="h-3.5 w-3.5" /> {s}
                  </div>
                ))}
                {(result.sections_missing || []).map((s) => (
                  <div key={s} className="flex items-center gap-1.5 rounded-[8px] border border-danger/30 bg-danger/10 px-3 py-2 text-danger">
                    <X className="h-3.5 w-3.5" /> {s}
                  </div>
                ))}
              </div>
            </div>

            {/* Tips */}
            <div className="surface-card space-y-3 p-6">
              <h3 className="text-base text-text">Actionable Tips</h3>
              {(result.tips || []).map((tip, idx) => (
                <div key={tip.title} className="rounded-[10px] border border-[var(--border)] bg-bg/70 p-4 space-y-2">
                  <div className="flex items-start justify-between gap-3">
                    <label className="flex cursor-pointer items-start gap-2.5 text-sm text-text">
                      <input
                        type="checkbox"
                        checked={Boolean(checkedTips[idx])}
                        onChange={(e) => setCheckedTips({ ...checkedTips, [idx]: e.target.checked })}
                        className="mt-1"
                      />
                      <span className={checkedTips[idx] ? "line-through text-muted" : ""}>{tip.title}</span>
                    </label>
                    <span
                      className={`shrink-0 rounded px-2 py-0.5 font-mono text-[10px] uppercase ${
                        tip.priority === "high"
                          ? "bg-danger/15 text-danger"
                          : tip.priority === "medium"
                          ? "bg-warn/15 text-warn"
                          : "bg-surface-2 text-muted"
                      }`}
                    >
                      {tip.priority}
                    </span>
                  </div>
                  <p className="text-xs text-muted">{tip.detail}</p>
                  {tip.example && (
                    <div className="flex items-center justify-between gap-2 rounded bg-surface px-3 py-2 font-mono text-[11px] text-primary-bright">
                      <span className="truncate">{tip.example}</span>
                      <button
                        type="button"
                        onClick={() => {
                          navigator.clipboard?.writeText(tip.example).catch(() => {});
                          setCopiedTip(idx);
                          setTimeout(() => setCopiedTip(null), 1500);
                        }}
                        className="shrink-0 text-muted hover:text-text"
                      >
                        <Copy className="h-3.5 w-3.5" /> {copiedTip === idx ? "Copied" : ""}
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>

            {/* What the ATS sees */}
            <div className="surface-card p-6">
              <button
                type="button"
                onClick={() => setShowPreview((v) => !v)}
                className="flex w-full items-center justify-between text-sm text-text"
              >
                <span>What the ATS sees (extracted text preview)</span>
                {showPreview ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
              </button>
              {showPreview && (
                <pre className="mt-3 max-h-64 overflow-auto whitespace-pre-wrap rounded-[10px] border border-[var(--border)] bg-bg p-4 font-mono text-xs text-muted">
                  {result.extracted_text_preview}
                </pre>
              )}
            </div>

            {/* History */}
            {history.length > 0 && (
              <div className="surface-card space-y-4 p-6">
                <div className="flex items-center justify-between">
                  <h3 className="text-base text-text">Analysis History</h3>
                  {comparedItem && (
                    <span className="font-mono text-xs text-primary-bright">
                      Delta vs selected: {score - comparedItem.ats_score >= 0 ? `+${score - comparedItem.ats_score}` : score - comparedItem.ats_score}
                    </span>
                  )}
                </div>
                <div className="h-40 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={[...history].reverse().map((h) => ({ date: h.created_at?.slice(5, 10), score: h.ats_score }))}>
                      <XAxis dataKey="date" stroke="#9FB3DA" fontSize={11} />
                      <YAxis domain={[0, 100]} stroke="#9FB3DA" fontSize={11} />
                      <Tooltip contentStyle={{ backgroundColor: "#0B1740", borderColor: "rgba(80,140,255,0.3)" }} />
                      <Area type="monotone" dataKey="score" stroke="#22C5FF" fill="rgba(34,197,255,0.18)" />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
                <div className="space-y-2 text-xs">
                  {history.slice(0, 6).map((h) => (
                    <div key={h.analysis_id} className="flex items-center justify-between rounded-[8px] border border-[var(--border)] bg-bg/60 px-3 py-2">
                      <span className="truncate text-muted">
                        {h.created_at?.slice(0, 10)} · {h.target_label}
                      </span>
                      <div className="flex items-center gap-3 shrink-0">
                        <span className="font-mono text-gold">{h.ats_score}/100</span>
                        <button
                          type="button"
                          onClick={() => setCompareId(h.analysis_id)}
                          className="font-mono text-[11px] text-primary-bright hover:underline"
                        >
                          Compare
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </>
        )}
      </div>

      {/* Apply Skills Modal */}
      {skillsModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <div className="surface-card w-full max-w-md space-y-4 p-6">
            <div className="flex items-center justify-between">
              <h3 className="text-lg text-text">Add Detected Skills to Profile</h3>
              <button type="button" onClick={() => setSkillsModalOpen(false)} className="text-muted hover:text-text">
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="max-h-60 space-y-2 overflow-y-auto pr-1">
              {(result?.extracted_skills || []).map((sk) => (
                <label key={sk} className="flex items-center gap-2 text-xs text-text">
                  <input
                    type="checkbox"
                    checked={selectedSkills.includes(sk)}
                    onChange={(e) => {
                      if (e.target.checked) setSelectedSkills([...selectedSkills, sk]);
                      else setSelectedSkills(selectedSkills.filter((x) => x !== sk));
                    }}
                  />
                  <span className="font-mono">{sk}</span>
                </label>
              ))}
            </div>
            {applyStatus && <p className="font-mono text-xs text-success">{applyStatus}</p>}
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setSkillsModalOpen(false)} className="btn-secondary px-4 py-2 text-xs">
                Cancel
              </button>
              <button type="button" onClick={handleApplySkills} className="btn-primary px-4 py-2 text-xs">
                Confirm &amp; Save
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
