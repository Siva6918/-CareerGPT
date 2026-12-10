import {
  ArrowDown,
  ArrowUp,
  Award,
  Briefcase,
  Camera,
  Check,
  Code2,
  ExternalLink,
  FileText,
  FolderGit2,
  GitBranch,
  Globe,
  GraduationCap,
  Mail,
  Pencil,
  Pin,
  Plus,
  Printer,
  RefreshCw,
  Share2,
  Sparkles,
  Terminal,
  Trash2,
  Upload,
} from "lucide-react";
import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import Script from "./Script";

const SECTIONS = [
  { id: "about", label: "About" },
  { id: "education", label: "Education" },
  { id: "coding", label: "Coding" },
  { id: "projects", label: "Projects" },
  { id: "experience", label: "Experience" },
  { id: "certificates", label: "Certificates" },
  { id: "skills", label: "Skills" },
  { id: "achievements", label: "Achievements" },
];

const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:5000";

function assetUrl(url) {
  if (!url) return "";
  if (url.startsWith("http")) return url;
  return `${API_BASE}${url}`;
}

function cfRankColor(rank = "") {
  const r = rank.toLowerCase();
  if (r.includes("grandmaster") || r.includes("master")) return "#F59E0B";
  if (r.includes("expert") || r.includes("candidate")) return "#22C5FF";
  if (r.includes("specialist")) return "#22C55E";
  if (r.includes("pupil")) return "#38BDF8";
  return "#9FB3DA";
}

export default function PortfolioView({
  portfolio,
  codingStats = {},
  completeness,
  editable = false,
  savingLabel = "",
  onSaveSection,
  onUploadAsset,
  onConnectCoding,
  onSyncCoding,
  onSaveVisibility,
  onSeedSample,
}) {
  const [activeSec, setActiveSec] = useState("about");
  const [editing, setEditing] = useState(null);
  const [draft, setDraft] = useState(null);
  const [connectInputs, setConnectInputs] = useState({ leetcode: "", codeforces: "", github: "" });
  const [codingBusy, setCodingBusy] = useState("");
  const [codingMsg, setCodingMsg] = useState("");
  const [shareCopied, setShareCopied] = useState(false);

  const [visForm, setVisForm] = useState({
    username: portfolio?.username || "",
    is_public: Boolean(portfolio?.is_public),
    public_sections: portfolio?.public_sections || {},
  });

  useEffect(() => {
    setVisForm({
      username: portfolio?.username || "",
      is_public: Boolean(portfolio?.is_public),
      public_sections: portfolio?.public_sections || {},
    });
  }, [portfolio?.username, portfolio?.is_public, portfolio?.public_sections]);

  useEffect(() => {
    const els = SECTIONS.map((s) => document.getElementById(`sec-${s.id}`)).filter(Boolean);
    if (!els.length || typeof IntersectionObserver === "undefined") return undefined;
    const obs = new IntersectionObserver(
      (entries) => {
        const visible = entries.find((e) => e.isIntersecting);
        if (visible) setActiveSec(visible.target.id.replace("sec-", ""));
      },
      { rootMargin: "-20% 0px -65% 0px" }
    );
    els.forEach((el) => obs.observe(el));
    return () => obs.disconnect();
  }, []);

  if (!portfolio) return null;

  const header = portfolio.header || {};
  const about = portfolio.about || {};
  const edu = portfolio.education || {};
  const btech = edu.btech || {};
  const projects = portfolio.projects || [];
  const experience = portfolio.experience || [];
  const certificates = portfolio.certificates || [];
  const skills = portfolio.skills || {};
  const achievements = portfolio.achievements || [];
  const aptitude = portfolio.aptitude || [];
  const codingManual = portfolio.coding_manual || {};

  const lc = codingStats.leetcode?.stats;
  const cf = codingStats.codeforces?.stats;
  const gh = codingStats.github?.stats;

  const totalSolved =
    (lc?.total_solved || 0) +
    (cf?.solved_count || 0) +
    (codingManual.codechef?.solved || 0) +
    (codingManual.geeksforgeeks?.solved || 0) +
    (codingManual.hackerrank?.solved || 0);

  const connectedCount =
    [lc, cf, gh].filter(Boolean).length +
    ["codechef", "geeksforgeeks", "hackerrank"].filter((k) => codingManual[k]?.username).length;

  const startEdit = (sec, initialValue) => {
    setEditing(sec);
    setDraft(JSON.parse(JSON.stringify(initialValue)));
  };

  const commitEdit = async (sec) => {
    await onSaveSection?.(sec, draft);
    setEditing(null);
    setDraft(null);
  };

  const handleShare = () => {
    if (!portfolio.username) return;
    const url = `${window.location.origin}/u/${portfolio.username}`;
    navigator.clipboard?.writeText(url).catch(() => {});
    setShareCopied(true);
    setTimeout(() => setShareCopied(false), 2000);
  };

  const handleConnect = async (platform) => {
    const uname = connectInputs[platform]?.trim();
    if (!uname) return;
    setCodingBusy(platform);
    setCodingMsg("");
    try {
      await onConnectCoding?.(platform, uname);
    } catch (err) {
      setCodingMsg(err?.message || `Failed to connect ${platform}`);
    } finally {
      setCodingBusy("");
    }
  };

  const handleSync = async (platform) => {
    setCodingBusy(platform);
    setCodingMsg("");
    try {
      const res = await onSyncCoding?.(platform);
      if (res?.note) setCodingMsg(res.note);
    } catch (err) {
      setCodingMsg(err?.message || `Could not refresh ${platform}`);
    } finally {
      setCodingBusy("");
    }
  };

  const lcPieData = lc
    ? [
        { name: "Easy", value: lc.easy || 0, color: "#22C55E" },
        { name: "Medium", value: lc.medium || 0, color: "#F59E0B" },
        { name: "Hard", value: lc.hard || 0, color: "#EF4444" },
      ]
    : [];

  return (
    <div className="space-y-6">
      {portfolio.is_sample && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-[10px] border border-gold/40 bg-gold/10 px-4 py-2 text-xs text-gold">
          <span>Sample portfolio data loaded for preview. Connect your real accounts or edit any section below.</span>
          <span className="font-mono uppercase">SAMPLE DATA</span>
        </div>
      )}

      {/* Header Card */}
      <section className="surface-card overflow-hidden">
        <div
          className="relative h-36 w-full border-b border-[var(--border)] sm:h-44"
          style={{
            background: header.cover_url
              ? `url(${assetUrl(header.cover_url)}) center/cover no-repeat`
              : "linear-gradient(125deg, #050B1F 0%, #0B1740 50%, #12235E 100%)",
          }}
        >
          {!header.cover_url && (
            <div
              className="h-full w-full opacity-25"
              style={{
                backgroundImage:
                  "radial-gradient(rgba(34, 197, 255, 0.35) 1px, transparent 1px)",
                backgroundSize: "18px 18px",
              }}
            />
          )}
          {editable && (
            <label className="no-print absolute right-3 top-3 flex cursor-pointer items-center gap-1.5 rounded-[10px] border border-[var(--border)] bg-bg/85 px-3 py-1.5 text-xs text-text hover:border-primary-bright">
              <Camera className="h-3.5 w-3.5" />
              <span>Cover</span>
              <input
                type="file"
                accept="image/*"
                className="hidden"
                onChange={async (e) => {
                  const f = e.target.files?.[0];
                  if (!f) return;
                  const res = await onUploadAsset?.(f, "cover");
                  if (res?.url) await onSaveSection?.("header", { ...header, cover_url: res.url });
                }}
              />
            </label>
          )}
        </div>

        <div className="p-5 sm:p-6">
          <div className="flex flex-col justify-between gap-5 md:flex-row md:items-end">
            <div className="flex flex-col gap-4 sm:flex-row sm:items-end">
              <div className="relative -mt-16 h-24 w-24 shrink-0 overflow-hidden rounded-full border-2 border-primary-bright bg-surface-2">
                {header.avatar_url ? (
                  <img src={assetUrl(header.avatar_url)} alt={header.name} className="h-full w-full object-cover" />
                ) : (
                  <div className="flex h-full w-full items-center justify-center font-mono text-2xl text-primary-bright">
                    {(header.name || "CG").slice(0, 2).toUpperCase()}
                  </div>
                )}
                {editable && (
                  <label className="no-print absolute bottom-0 inset-x-0 flex cursor-pointer justify-center bg-bg/80 py-1 text-[10px] text-primary-bright">
                    Upload
                    <input
                      type="file"
                      accept="image/*"
                      className="hidden"
                      onChange={async (e) => {
                        const f = e.target.files?.[0];
                        if (!f) return;
                        const res = await onUploadAsset?.(f, "avatar");
                        if (res?.url) await onSaveSection?.("header", { ...header, avatar_url: res.url });
                      }}
                    />
                  </label>
                )}
              </div>

              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2.5">
                  <h2 className="text-2xl tracking-wide text-text">{header.name || "Student"}</h2>
                  {header.open_to_internships && (
                    <span className="rounded-[10px] border border-success/40 bg-success/10 px-2.5 py-0.5 font-mono text-xs text-success">
                      Open to internships
                    </span>
                  )}
                </div>
                <p className="text-sm text-muted">{header.headline}</p>
                <p className="font-mono text-xs text-muted">{header.location}</p>
                {header.tagline && (
                  <p className="pt-1 text-2xl text-primary-bright">
                    <Script>{header.tagline}</Script>
                  </p>
                )}
              </div>
            </div>

            <div className="no-print flex flex-wrap items-center gap-2">
              {savingLabel && (
                <span className="font-mono text-xs text-success">{savingLabel}</span>
              )}
              {editable && import.meta.env.DEV && onSeedSample && (
                <button type="button" onClick={onSeedSample} className="btn-secondary flex items-center gap-1.5 px-3 py-2 text-xs">
                  <Sparkles className="h-3.5 w-3.5 text-gold" />
                  Seed Sample
                </button>
              )}
              {editable && (
                <button
                  type="button"
                  onClick={() => startEdit("header", header)}
                  className="btn-secondary flex items-center gap-1.5 px-3 py-2 text-xs"
                >
                  <Pencil className="h-3.5 w-3.5" />
                  Edit Header
                </button>
              )}
              {portfolio.username && (
                <button
                  type="button"
                  onClick={handleShare}
                  className="btn-secondary flex items-center gap-1.5 px-3 py-2 text-xs"
                >
                  <Share2 className="h-3.5 w-3.5" />
                  {shareCopied ? "Copied!" : "Share link"}
                </button>
              )}
              <button
                type="button"
                onClick={() => window.print()}
                className="btn-primary flex items-center gap-1.5 px-3 py-2 text-xs"
              >
                <Printer className="h-3.5 w-3.5" />
                Download PDF
              </button>
            </div>
          </div>

          {/* Social links row */}
          <div className="mt-4 flex flex-wrap gap-3 border-t border-[var(--border)] pt-4 text-xs text-muted">
            {header.links?.github && (
              <a href={header.links.github} target="_blank" rel="noreferrer" className="flex items-center gap-1.5 hover:text-primary-bright">
                <GitBranch className="h-4 w-4" /> GitHub
              </a>
            )}
            {header.links?.linkedin && (
              <a href={header.links.linkedin} target="_blank" rel="noreferrer" className="flex items-center gap-1.5 hover:text-primary-bright">
                <Briefcase className="h-4 w-4" /> LinkedIn
              </a>
            )}
            {header.links?.leetcode && (
              <a href={header.links.leetcode} target="_blank" rel="noreferrer" className="flex items-center gap-1.5 hover:text-primary-bright">
                <Code2 className="h-4 w-4" /> LeetCode
              </a>
            )}
            {header.links?.codeforces && (
              <a href={header.links.codeforces} target="_blank" rel="noreferrer" className="flex items-center gap-1.5 hover:text-primary-bright">
                <Terminal className="h-4 w-4" /> Codeforces
              </a>
            )}
            {header.links?.website && (
              <a href={header.links.website} target="_blank" rel="noreferrer" className="flex items-center gap-1.5 hover:text-primary-bright">
                <Globe className="h-4 w-4" /> Website
              </a>
            )}
            {header.links?.email && (
              <a href={`mailto:${header.links.email}`} className="flex items-center gap-1.5 hover:text-primary-bright">
                <Mail className="h-4 w-4" /> {header.links.email}
              </a>
            )}
          </div>

          {editing === "header" && draft && (
            <div className="mt-4 space-y-3 rounded-[10px] border border-primary-bright/40 bg-bg/80 p-4">
              <div className="grid gap-3 sm:grid-cols-2">
                <input
                  value={draft.name || ""}
                  onChange={(e) => setDraft({ ...draft, name: e.target.value })}
                  placeholder="Full Name"
                  className="px-3 py-2 text-sm"
                />
                <input
                  value={draft.headline || ""}
                  onChange={(e) => setDraft({ ...draft, headline: e.target.value })}
                  placeholder="Headline"
                  className="px-3 py-2 text-sm"
                />
                <input
                  value={draft.location || ""}
                  onChange={(e) => setDraft({ ...draft, location: e.target.value })}
                  placeholder="Location"
                  className="px-3 py-2 text-sm"
                />
                <input
                  value={draft.tagline || ""}
                  onChange={(e) => setDraft({ ...draft, tagline: e.target.value })}
                  placeholder="One-line about me"
                  className="px-3 py-2 text-sm"
                />
                <input
                  value={draft.links?.github || ""}
                  onChange={(e) => setDraft({ ...draft, links: { ...draft.links, github: e.target.value } })}
                  placeholder="GitHub URL"
                  className="px-3 py-2 text-sm"
                />
                <input
                  value={draft.links?.linkedin || ""}
                  onChange={(e) => setDraft({ ...draft, links: { ...draft.links, linkedin: e.target.value } })}
                  placeholder="LinkedIn URL"
                  className="px-3 py-2 text-sm"
                />
              </div>
              <label className="flex items-center gap-2 text-xs text-text">
                <input
                  type="checkbox"
                  checked={Boolean(draft.open_to_internships)}
                  onChange={(e) => setDraft({ ...draft, open_to_internships: e.target.checked })}
                />
                Open to internships
              </label>
              <div className="flex gap-2">
                <button type="button" onClick={() => commitEdit("header")} className="btn-primary px-4 py-1.5 text-xs">
                  Save
                </button>
                <button type="button" onClick={() => setEditing(null)} className="btn-secondary px-4 py-1.5 text-xs">
                  Cancel
                </button>
              </div>
            </div>
          )}
        </div>
      </section>

      {/* Two-Column Body */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left Sticky Mini-Nav + Completeness + Visibility */}
        <aside className="no-print space-y-5 lg:col-span-4">
          <div className="surface-card sticky top-20 space-y-5 p-5">
            <nav aria-label="Portfolio sections" className="space-y-1">
              {SECTIONS.map((sec) => (
                <a
                  key={sec.id}
                  href={`#sec-${sec.id}`}
                  className={`block rounded-[10px] px-3 py-2 text-xs tracking-wide transition ${
                    activeSec === sec.id
                      ? "border border-primary-bright/40 bg-surface-2 text-primary-bright"
                      : "text-muted hover:bg-surface-2/50 hover:text-text"
                  }`}
                >
                  {sec.label}
                </a>
              ))}
            </nav>

            {editable && completeness && (
              <div className="border-t border-[var(--border)] pt-4">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs uppercase text-muted">Completeness</span>
                  <span className="font-mono text-sm text-gold">{completeness.score}%</span>
                </div>
                <div className="mt-2 h-2 overflow-hidden rounded-full bg-bg">
                  <div
                    className="h-full bg-primary-bright"
                    style={{ width: `${completeness.score}%` }}
                  />
                </div>
                {completeness.suggestions?.length > 0 && (
                  <ul className="mt-3 space-y-1.5 text-xs text-muted">
                    {completeness.suggestions.map((s) => (
                      <li key={s}>• {s}</li>
                    ))}
                  </ul>
                )}
              </div>
            )}

            {editable && onSaveVisibility && (
              <div className="space-y-3 border-t border-[var(--border)] pt-4">
                <p className="font-mono text-xs uppercase text-primary-bright">Public Share</p>
                <input
                  value={visForm.username}
                  onChange={(e) => setVisForm({ ...visForm, username: e.target.value.toLowerCase() })}
                  placeholder="username (3-20 chars)"
                  className="w-full px-3 py-1.5 font-mono text-xs"
                />
                <label className="flex items-center gap-2 text-xs text-text">
                  <input
                    type="checkbox"
                    checked={visForm.is_public}
                    onChange={(e) => setVisForm({ ...visForm, is_public: e.target.checked })}
                  />
                  Public at /u/{visForm.username || "..."}
                </label>
                <div className="grid grid-cols-2 gap-1.5 text-[11px] text-muted">
                  {SECTIONS.map((s) => (
                    <label key={s.id} className="flex items-center gap-1.5">
                      <input
                        type="checkbox"
                        checked={visForm.public_sections?.[s.id] !== false}
                        onChange={(e) =>
                          setVisForm({
                            ...visForm,
                            public_sections: {
                              ...visForm.public_sections,
                              [s.id]: e.target.checked,
                            },
                          })
                        }
                      />
                      {s.label}
                    </label>
                  ))}
                </div>
                <button
                  type="button"
                  onClick={() => onSaveVisibility(visForm)}
                  className="btn-secondary w-full py-1.5 text-xs"
                >
                  Save Visibility
                </button>
              </div>
            )}
          </div>
        </aside>

        {/* Right Content Column */}
        <div className="space-y-6 lg:col-span-8">
          {/* 1. About */}
          {(editable || portfolio.about) && (
            <section id="sec-about" className="surface-card space-y-3 p-6">
              <div className="flex items-center justify-between">
                <h3 className="text-lg text-text">About</h3>
                {editable && (
                  <button type="button" onClick={() => startEdit("about", about)} className="no-print text-xs text-primary-bright hover:underline">
                    <Pencil className="inline h-3.5 w-3.5 mr-1" />Edit
                  </button>
                )}
              </div>
              {editing === "about" && draft ? (
                <div className="space-y-3">
                  <textarea
                    rows={3}
                    value={draft.bio || ""}
                    onChange={(e) => setDraft({ ...draft, bio: e.target.value })}
                    placeholder="Short bio..."
                    className="w-full p-3 text-sm"
                  />
                  <input
                    value={(draft.interests || []).join(", ")}
                    onChange={(e) =>
                      setDraft({
                        ...draft,
                        interests: e.target.value.split(",").map((x) => x.trim()).filter(Boolean),
                      })
                    }
                    placeholder="Interests (comma separated)"
                    className="w-full px-3 py-2 text-sm"
                  />
                  <input
                    value={(draft.languages || []).join(", ")}
                    onChange={(e) =>
                      setDraft({
                        ...draft,
                        languages: e.target.value.split(",").map((x) => x.trim()).filter(Boolean),
                      })
                    }
                    placeholder="Languages known (comma separated)"
                    className="w-full px-3 py-2 text-sm"
                  />
                  <div className="flex gap-2">
                    <button type="button" onClick={() => commitEdit("about")} className="btn-primary px-4 py-1.5 text-xs">Save</button>
                    <button type="button" onClick={() => setEditing(null)} className="btn-secondary px-4 py-1.5 text-xs">Cancel</button>
                  </div>
                </div>
              ) : (
                <>
                  <p className="text-sm text-muted">{about.bio || "No bio added yet."}</p>
                  <div className="flex flex-wrap gap-2 pt-1">
                    {(about.interests || []).map((i) => (
                      <span key={i} className="rounded-[10px] border border-[var(--border)] bg-bg px-2.5 py-1 font-mono text-xs text-primary-bright">
                        {i}
                      </span>
                    ))}
                    {(about.languages || []).map((l) => (
                      <span key={l} className="rounded-[10px] border border-[var(--border)] bg-bg px-2.5 py-1 font-mono text-xs text-muted">
                        {l}
                      </span>
                    ))}
                  </div>
                </>
              )}
            </section>
          )}

          {/* 2. Education & Marks */}
          {(editable || portfolio.education) && (
            <section id="sec-education" className="surface-card space-y-4 p-6">
              <div className="flex items-center justify-between">
                <h3 className="flex items-center gap-2 text-lg text-text">
                  <GraduationCap className="h-5 w-5 text-primary-bright" />
                  Education & Marks
                </h3>
                {editable && (
                  <button type="button" onClick={() => startEdit("education", edu)} className="no-print text-xs text-primary-bright hover:underline">
                    <Pencil className="inline h-3.5 w-3.5 mr-1" />Edit
                  </button>
                )}
              </div>

              {editing === "education" && draft ? (
                <div className="space-y-3">
                  <div className="grid gap-3 sm:grid-cols-2">
                    <input
                      value={draft.btech?.college || ""}
                      onChange={(e) => setDraft({ ...draft, btech: { ...draft.btech, college: e.target.value } })}
                      placeholder="College"
                      className="px-3 py-2 text-sm"
                    />
                    <input
                      type="number"
                      step="0.01"
                      min="0"
                      max="10"
                      value={draft.btech?.cgpa ?? ""}
                      onChange={(e) => setDraft({ ...draft, btech: { ...draft.btech, cgpa: Number(e.target.value) } })}
                      placeholder="CGPA (0-10)"
                      className="px-3 py-2 font-mono text-sm"
                    />
                    <input
                      type="number"
                      step="0.1"
                      value={draft.inter_pct ?? ""}
                      onChange={(e) => setDraft({ ...draft, inter_pct: Number(e.target.value) })}
                      placeholder="12th / Inter %"
                      className="px-3 py-2 font-mono text-sm"
                    />
                    <input
                      type="number"
                      step="0.1"
                      value={draft.tenth_pct ?? ""}
                      onChange={(e) => setDraft({ ...draft, tenth_pct: Number(e.target.value) })}
                      placeholder="10th %"
                      className="px-3 py-2 font-mono text-sm"
                    />
                  </div>
                  <div className="flex gap-2">
                    <button type="button" onClick={() => commitEdit("education")} className="btn-primary px-4 py-1.5 text-xs">Save</button>
                    <button type="button" onClick={() => setEditing(null)} className="btn-secondary px-4 py-1.5 text-xs">Cancel</button>
                  </div>
                </div>
              ) : (
                <div className="space-y-4">
                  <div className="grid gap-3 sm:grid-cols-3">
                    <div className="rounded-[10px] border border-[var(--border)] bg-bg/70 p-3">
                      <p className="text-xs text-muted">B.Tech ({btech.branch || "CSE"})</p>
                      <p className="font-mono text-xl text-gold">{btech.cgpa ?? "—"} CGPA</p>
                      <p className="text-xs text-muted">Backlogs: {btech.backlogs ?? 0}</p>
                    </div>
                    <div className="rounded-[10px] border border-[var(--border)] bg-bg/70 p-3">
                      <p className="text-xs text-muted">Intermediate / 12th</p>
                      <p className="font-mono text-xl text-primary-bright">{edu.inter_pct ? `${edu.inter_pct}%` : "—"}</p>
                    </div>
                    <div className="rounded-[10px] border border-[var(--border)] bg-bg/70 p-3">
                      <p className="text-xs text-muted">SSC / 10th</p>
                      <p className="font-mono text-xl text-primary-bright">{edu.tenth_pct ? `${edu.tenth_pct}%` : "—"}</p>
                    </div>
                  </div>
                  {btech.sgpa_history?.length > 0 && (
                    <div className="h-44 w-full">
                      <p className="mb-2 font-mono text-xs text-muted">Semester-wise SGPA</p>
                      <ResponsiveContainer width="100%" height="100%">
                        <LineChart data={btech.sgpa_history}>
                          <XAxis dataKey="sem" stroke="#9FB3DA" fontSize={11} />
                          <YAxis domain={[5, 10]} stroke="#9FB3DA" fontSize={11} />
                          <Tooltip contentStyle={{ backgroundColor: "#0B1740", borderColor: "rgba(80,140,255,0.3)" }} />
                          <Line type="monotone" dataKey="sgpa" stroke="#22C5FF" strokeWidth={2} dot={{ r: 3 }} />
                        </LineChart>
                      </ResponsiveContainer>
                    </div>
                  )}
                </div>
              )}
            </section>
          )}

          {/* 3. Coding Performance */}
          {(editable || portfolio.coding_stats || codingStats) && (
            <section id="sec-coding" className="surface-card space-y-5 p-6">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="flex items-center gap-2 text-lg text-text">
                  <Code2 className="h-5 w-5 text-primary-bright" />
                  Coding Performance
                </h3>
                <div className="flex gap-4 font-mono text-xs text-muted">
                  <span>Solved: <strong className="text-gold font-normal">{totalSolved}</strong></span>
                  <span>Connected: <strong className="text-primary-bright font-normal">{connectedCount}</strong></span>
                </div>
              </div>

              {codingMsg && <p className="font-mono text-xs text-warn">{codingMsg}</p>}

              <div className="grid gap-4 md:grid-cols-2">
                {/* LeetCode */}
                <div className="rounded-[10px] border border-[var(--border)] bg-bg/70 p-4 space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-sm text-gold">LeetCode</span>
                    {lc && editable && (
                      <button type="button" onClick={() => handleSync("leetcode")} className="text-xs text-primary-bright hover:underline">
                        <RefreshCw className={`inline h-3 w-3 mr-1 ${codingBusy === "leetcode" ? "animate-spin" : ""}`} />
                        Refresh
                      </button>
                    )}
                  </div>
                  {lc ? (
                    <>
                      <div className="flex items-center gap-4">
                        <div className="h-24 w-24 shrink-0">
                          <ResponsiveContainer width="100%" height="100%">
                            <PieChart>
                              <Pie data={lcPieData} dataKey="value" innerRadius={26} outerRadius={40} stroke="none">
                                {lcPieData.map((entry) => (
                                  <Cell key={entry.name} fill={entry.color} />
                                ))}
                              </Pie>
                            </PieChart>
                          </ResponsiveContainer>
                        </div>
                        <div className="font-mono text-xs space-y-1">
                          <p className="text-base text-text">{lc.total_solved} solved</p>
                          <p className="text-success">Easy: {lc.easy}</p>
                          <p className="text-warn">Med: {lc.medium}</p>
                          <p className="text-danger">Hard: {lc.hard}</p>
                          {lc.contest_rating > 0 && <p className="text-primary-bright">Rating: {lc.contest_rating}</p>}
                        </div>
                      </div>
                      {lc.topics?.length > 0 && (
                        <div className="h-28 w-full">
                          <ResponsiveContainer width="100%" height="100%">
                            <BarChart data={lc.topics}>
                              <XAxis dataKey="topic" stroke="#9FB3DA" fontSize={10} />
                              <YAxis stroke="#9FB3DA" fontSize={10} />
                              <Bar dataKey="count" fill="#22C5FF" radius={[4, 4, 0, 0]} />
                            </BarChart>
                          </ResponsiveContainer>
                        </div>
                      )}
                    </>
                  ) : editable ? (
                    <div className="flex gap-2">
                      <input
                        value={connectInputs.leetcode}
                        onChange={(e) => setConnectInputs({ ...connectInputs, leetcode: e.target.value })}
                        placeholder="LeetCode username"
                        className="flex-1 px-3 py-1.5 text-xs"
                      />
                      <button type="button" onClick={() => handleConnect("leetcode")} className="btn-primary px-3 py-1.5 text-xs">
                        Connect
                      </button>
                    </div>
                  ) : (
                    <p className="text-xs text-muted">Not connected.</p>
                  )}
                </div>

                {/* Codeforces */}
                <div className="rounded-[10px] border border-[var(--border)] bg-bg/70 p-4 space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-sm text-primary-bright">Codeforces</span>
                    {cf && editable && (
                      <button type="button" onClick={() => handleSync("codeforces")} className="text-xs text-primary-bright hover:underline">
                        <RefreshCw className={`inline h-3 w-3 mr-1 ${codingBusy === "codeforces" ? "animate-spin" : ""}`} />
                        Refresh
                      </button>
                    )}
                  </div>
                  {cf ? (
                    <>
                      <div className="flex items-baseline justify-between">
                        <div>
                          <p className="font-mono text-2xl text-text">{cf.rating}</p>
                          <p className="font-mono text-xs capitalize" style={{ color: cfRankColor(cf.rank) }}>
                            {cf.rank} (max {cf.max_rating})
                          </p>
                        </div>
                        <span className="font-mono text-xs text-muted">{cf.solved_count} solved</span>
                      </div>
                      {cf.rating_history?.length > 0 && (
                        <div className="h-28 w-full">
                          <ResponsiveContainer width="100%" height="100%">
                            <LineChart data={cf.rating_history}>
                              <XAxis dataKey="contest" hide />
                              <YAxis stroke="#9FB3DA" fontSize={10} />
                              <Line type="monotone" dataKey="rating" stroke="#F5B93A" strokeWidth={2} dot={false} />
                            </LineChart>
                          </ResponsiveContainer>
                        </div>
                      )}
                    </>
                  ) : editable ? (
                    <div className="flex gap-2">
                      <input
                        value={connectInputs.codeforces}
                        onChange={(e) => setConnectInputs({ ...connectInputs, codeforces: e.target.value })}
                        placeholder="Codeforces handle"
                        className="flex-1 px-3 py-1.5 text-xs"
                      />
                      <button type="button" onClick={() => handleConnect("codeforces")} className="btn-primary px-3 py-1.5 text-xs">
                        Connect
                      </button>
                    </div>
                  ) : (
                    <p className="text-xs text-muted">Not connected.</p>
                  )}
                </div>

                {/* GitHub */}
                <div className="rounded-[10px] border border-[var(--border)] bg-bg/70 p-4 space-y-3 md:col-span-2">
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-sm text-text">GitHub</span>
                    {gh && editable && (
                      <button type="button" onClick={() => handleSync("github")} className="text-xs text-primary-bright hover:underline">
                        <RefreshCw className={`inline h-3 w-3 mr-1 ${codingBusy === "github" ? "animate-spin" : ""}`} />
                        Refresh
                      </button>
                    )}
                  </div>
                  {gh ? (
                    <div className="space-y-3">
                      <div className="flex flex-wrap gap-6 font-mono text-xs">
                        <span>Repos: <strong className="text-primary-bright font-normal">{gh.public_repos}</strong></span>
                        <span>Stars: <strong className="text-gold font-normal">{gh.total_stars}</strong></span>
                        <span>Languages: {(gh.top_languages || []).map((l) => `${l.name} (${l.count})`).join(" · ")}</span>
                      </div>
                      <div className="grid gap-2 sm:grid-cols-2">
                        {(gh.pinned_repos || []).map((repo) => (
                          <a
                            key={repo.name}
                            href={repo.url}
                            target="_blank"
                            rel="noreferrer"
                            className="rounded-[10px] border border-[var(--border)] bg-surface/60 p-3 hover:border-primary-bright"
                          >
                            <div className="flex items-center justify-between text-xs">
                              <span className="font-mono text-primary-bright">{repo.name}</span>
                              <span className="font-mono text-gold">★ {repo.stars}</span>
                            </div>
                            <p className="mt-1 line-clamp-1 text-xs text-muted">{repo.description}</p>
                          </a>
                        ))}
                      </div>
                    </div>
                  ) : editable ? (
                    <div className="flex max-w-md gap-2">
                      <input
                        value={connectInputs.github}
                        onChange={(e) => setConnectInputs({ ...connectInputs, github: e.target.value })}
                        placeholder="GitHub username"
                        className="flex-1 px-3 py-1.5 text-xs"
                      />
                      <button type="button" onClick={() => handleConnect("github")} className="btn-primary px-3 py-1.5 text-xs">
                        Connect
                      </button>
                    </div>
                  ) : (
                    <p className="text-xs text-muted">Not connected.</p>
                  )}
                </div>
              </div>

              {/* CodeChef, GFG, HackerRank manual + Aptitude */}
              <div className="grid gap-4 md:grid-cols-2">
                <div className="rounded-[10px] border border-[var(--border)] bg-bg/70 p-4 space-y-2">
                  <p className="font-mono text-xs uppercase text-muted">CodeChef · GeeksforGeeks · HackerRank</p>
                  {["codechef", "geeksforgeeks", "hackerrank"].map((p) => (
                    <div key={p} className="flex items-center justify-between text-xs">
                      <span className="capitalize text-text">{p}</span>
                      <span className="font-mono text-muted">
                        {codingManual[p]?.username
                          ? `@${codingManual[p].username} · ${codingManual[p].solved || 0} solved`
                          : "Connect (manual)"}
                      </span>
                    </div>
                  ))}
                </div>

                <div className="rounded-[10px] border border-[var(--border)] bg-bg/70 p-4 space-y-2">
                  <div className="flex items-center justify-between">
                    <p className="font-mono text-xs uppercase text-muted">Aptitude & Mock Tests</p>
                    <span className="font-mono text-xs text-primary-bright">
                      DSA vs Aptitude: {totalSolved} vs {aptitude.length} tests
                    </span>
                  </div>
                  {aptitude.length > 0 ? (
                    <div className="h-24 w-full">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={aptitude}>
                          <XAxis dataKey="name" hide />
                          <YAxis domain={[0, 100]} stroke="#9FB3DA" fontSize={10} />
                          <Bar dataKey="score" fill="#F5B93A" radius={[4, 4, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  ) : (
                    <p className="text-xs text-muted">No aptitude scores logged yet.</p>
                  )}
                </div>
              </div>
            </section>
          )}

          {/* 4. Projects */}
          {(editable || portfolio.projects) && (
            <section id="sec-projects" className="surface-card space-y-4 p-6">
              <div className="flex items-center justify-between">
                <h3 className="flex items-center gap-2 text-lg text-text">
                  <FolderGit2 className="h-5 w-5 text-primary-bright" />
                  Projects
                </h3>
                {editable && (
                  <button
                    type="button"
                    onClick={() =>
                      startEdit("projects", [
                        ...projects,
                        { id: `proj-${Date.now()}`, title: "", description: "", tags: [], github_url: "", live_url: "", pinned: false },
                      ])
                    }
                    className="no-print flex items-center gap-1 text-xs text-primary-bright hover:underline"
                  >
                    <Plus className="h-3.5 w-3.5" /> Add Project
                  </button>
                )}
              </div>

              {editing === "projects" && Array.isArray(draft) ? (
                <div className="space-y-3">
                  {draft.map((proj, idx) => (
                    <div key={proj.id || idx} className="space-y-2 rounded-[10px] border border-[var(--border)] bg-bg/70 p-3">
                      <div className="flex gap-2">
                        <input
                          value={proj.title}
                          onChange={(e) => {
                            const next = [...draft];
                            next[idx] = { ...proj, title: e.target.value };
                            setDraft(next);
                          }}
                          placeholder="Project title"
                          className="flex-1 px-3 py-1.5 text-sm"
                        />
                        <button
                          type="button"
                          onClick={() => setDraft(draft.filter((_, i) => i !== idx))}
                          className="text-danger p-1.5"
                          aria-label="Delete project"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                      <textarea
                        rows={2}
                        value={proj.description}
                        onChange={(e) => {
                          const next = [...draft];
                          next[idx] = { ...proj, description: e.target.value };
                          setDraft(next);
                        }}
                        placeholder="Short description"
                        className="w-full p-2 text-xs"
                      />
                      <input
                        value={(proj.tags || []).join(", ")}
                        onChange={(e) => {
                          const next = [...draft];
                          next[idx] = {
                            ...proj,
                            tags: e.target.value.split(",").map((t) => t.trim()).filter(Boolean),
                          };
                          setDraft(next);
                        }}
                        placeholder="Tech tags (comma separated)"
                        className="w-full px-3 py-1.5 text-xs"
                      />
                    </div>
                  ))}
                  <div className="flex gap-2">
                    <button type="button" onClick={() => commitEdit("projects")} className="btn-primary px-4 py-1.5 text-xs">Save Projects</button>
                    <button type="button" onClick={() => setEditing(null)} className="btn-secondary px-4 py-1.5 text-xs">Cancel</button>
                  </div>
                </div>
              ) : projects.length === 0 ? (
                <p className="text-sm text-muted">No projects added yet.</p>
              ) : (
                <div className="grid gap-4 sm:grid-cols-2">
                  {projects.map((p, idx) => (
                    <div key={p.id || idx} className="rounded-[10px] border border-[var(--border)] bg-bg/70 p-4 space-y-2">
                      <div className="flex items-start justify-between gap-2">
                        <h4 className="text-base text-text">{p.title}</h4>
                        {p.pinned && <Pin className="h-3.5 w-3.5 shrink-0 text-gold" />}
                      </div>
                      <p className="text-xs text-muted">{p.description}</p>
                      <div className="flex flex-wrap gap-1.5">
                        {(p.tags || []).map((t) => (
                          <span key={t} className="rounded bg-surface-2 px-2 py-0.5 font-mono text-[11px] text-primary-bright">
                            {t}
                          </span>
                        ))}
                      </div>
                      <div className="flex items-center justify-between pt-1 text-xs">
                        <div className="flex gap-3">
                          {p.github_url && (
                            <a href={p.github_url} target="_blank" rel="noreferrer" className="text-muted hover:text-primary-bright">
                              Code <ExternalLink className="inline h-3 w-3" />
                            </a>
                          )}
                        </div>
                        {editable && idx > 0 && (
                          <button
                            type="button"
                            onClick={() => {
                              const reordered = [...projects];
                              [reordered[idx - 1], reordered[idx]] = [reordered[idx], reordered[idx - 1]];
                              onSaveSection?.("projects", reordered);
                            }}
                            className="no-print text-muted hover:text-text"
                            aria-label="Move project up"
                          >
                            <ArrowUp className="h-3.5 w-3.5" />
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>
          )}

          {/* 5. Experience */}
          {(editable || portfolio.experience) && (
            <section id="sec-experience" className="surface-card space-y-4 p-6">
              <div className="flex items-center justify-between">
                <h3 className="flex items-center gap-2 text-lg text-text">
                  <Briefcase className="h-5 w-5 text-primary-bright" />
                  Internships & Experience
                </h3>
                {editable && (
                  <button
                    type="button"
                    onClick={() =>
                      startEdit("experience", [
                        ...experience,
                        { id: `exp-${Date.now()}`, role: "", company: "", dates: "", bullets: [] },
                      ])
                    }
                    className="no-print flex items-center gap-1 text-xs text-primary-bright hover:underline"
                  >
                    <Plus className="h-3.5 w-3.5" /> Add
                  </button>
                )}
              </div>

              {editing === "experience" && Array.isArray(draft) ? (
                <div className="space-y-3">
                  {draft.map((exp, idx) => (
                    <div key={exp.id || idx} className="space-y-2 rounded-[10px] border border-[var(--border)] bg-bg/70 p-3">
                      <div className="grid gap-2 sm:grid-cols-3">
                        <input
                          value={exp.role}
                          onChange={(e) => {
                            const next = [...draft];
                            next[idx] = { ...exp, role: e.target.value };
                            setDraft(next);
                          }}
                          placeholder="Role"
                          className="px-3 py-1.5 text-xs"
                        />
                        <input
                          value={exp.company}
                          onChange={(e) => {
                            const next = [...draft];
                            next[idx] = { ...exp, company: e.target.value };
                            setDraft(next);
                          }}
                          placeholder="Company"
                          className="px-3 py-1.5 text-xs"
                        />
                        <input
                          value={exp.dates}
                          onChange={(e) => {
                            const next = [...draft];
                            next[idx] = { ...exp, dates: e.target.value };
                            setDraft(next);
                          }}
                          placeholder="May 2025 - Jul 2025"
                          className="px-3 py-1.5 text-xs"
                        />
                      </div>
                      <button type="button" onClick={() => setDraft(draft.filter((_, i) => i !== idx))} className="text-xs text-danger">
                        Remove
                      </button>
                    </div>
                  ))}
                  <div className="flex gap-2">
                    <button type="button" onClick={() => commitEdit("experience")} className="btn-primary px-4 py-1.5 text-xs">Save</button>
                    <button type="button" onClick={() => setEditing(null)} className="btn-secondary px-4 py-1.5 text-xs">Cancel</button>
                  </div>
                </div>
              ) : experience.length === 0 ? (
                <p className="text-sm text-muted">No internships added yet.</p>
              ) : (
                <div className="space-y-4 border-l border-[var(--border)] pl-4">
                  {experience.map((exp, idx) => (
                    <div key={exp.id || idx} className="space-y-1">
                      <p className="text-sm text-text">
                        {exp.role} · <span className="text-primary-bright">{exp.company}</span>
                      </p>
                      <p className="font-mono text-xs text-muted">{exp.dates}</p>
                      <ul className="list-disc pl-4 text-xs text-muted">
                        {(exp.bullets || []).map((b) => (
                          <li key={b}>{b}</li>
                        ))}
                      </ul>
                    </div>
                  ))}
                </div>
              )}
            </section>
          )}

          {/* 6. Certificates */}
          {(editable || portfolio.certificates) && (
            <section id="sec-certificates" className="surface-card space-y-4 p-6">
              <div className="flex items-center justify-between">
                <h3 className="flex items-center gap-2 text-lg text-text">
                  <FileText className="h-5 w-5 text-primary-bright" />
                  Certificates
                </h3>
                {editable && (
                  <label className="no-print flex cursor-pointer items-center gap-1 text-xs text-primary-bright hover:underline">
                    <Upload className="h-3.5 w-3.5" /> Upload Cert
                    <input
                      type="file"
                      accept=".png,.jpg,.jpeg,.webp,.pdf"
                      className="hidden"
                      onChange={async (e) => {
                        const f = e.target.files?.[0];
                        if (!f) return;
                        const res = await onUploadAsset?.(f, "certificate");
                        if (res?.url) {
                          const next = [
                            ...certificates,
                            {
                              id: `cert-${Date.now()}`,
                              title: f.name.replace(/\.[^.]+$/, ""),
                              issuer: "Uploaded Credential",
                              date: new Date().toISOString().slice(0, 7),
                              credential_url: "",
                              file_url: res.url,
                            },
                          ];
                          await onSaveSection?.("certificates", next);
                        }
                      }}
                    />
                  </label>
                )}
              </div>
              {certificates.length === 0 ? (
                <p className="text-sm text-muted">No certificates added yet.</p>
              ) : (
                <div className="grid gap-3 sm:grid-cols-3">
                  {certificates.map((c, idx) => (
                    <div key={c.id || idx} className="rounded-[10px] border border-[var(--border)] bg-bg/70 p-3 space-y-1.5">
                      <p className="text-sm text-text">{c.title}</p>
                      <p className="text-xs text-muted">{c.issuer}</p>
                      <p className="font-mono text-[11px] text-primary-bright">{c.date}</p>
                    </div>
                  ))}
                </div>
              )}
            </section>
          )}

          {/* 7. Skills */}
          {(editable || portfolio.skills) && (
            <section id="sec-skills" className="surface-card space-y-4 p-6">
              <h3 className="text-lg text-text">Skills</h3>
              <div className="space-y-3">
                {Object.entries(skills).map(([group, list]) => {
                  const items = Array.isArray(list) ? list : [];
                  if (!items.length) return null;
                  return (
                    <div key={group}>
                      <p className="mb-1.5 font-mono text-xs text-muted">{group}</p>
                      <div className="flex flex-wrap gap-2">
                        {items.map((item) => {
                          const name = typeof item === "string" ? item : item.name;
                          const fromResume = typeof item === "object" && item.from_resume;
                          return (
                            <span
                              key={name}
                              className="inline-flex items-center gap-1.5 rounded-[10px] border border-[var(--border)] bg-bg/70 px-3 py-1 font-mono text-xs text-text"
                            >
                              {name}
                              {fromResume && (
                                <span className="rounded bg-primary-bright/15 px-1.5 py-0.5 text-[10px] text-primary-bright">
                                  from resume
                                </span>
                              )}
                            </span>
                          );
                        })}
                      </div>
                    </div>
                  );
                })}
              </div>
            </section>
          )}

          {/* 8. Achievements */}
          {(editable || portfolio.achievements) && (
            <section id="sec-achievements" className="surface-card space-y-3 p-6">
              <div className="flex items-center justify-between">
                <h3 className="flex items-center gap-2 text-lg text-text">
                  <Award className="h-5 w-5 text-gold" />
                  Achievements
                </h3>
                {editable && (
                  <button type="button" onClick={() => startEdit("achievements", achievements)} className="no-print text-xs text-primary-bright hover:underline">
                    <Pencil className="inline h-3.5 w-3.5 mr-1" />Edit
                  </button>
                )}
              </div>
              {editing === "achievements" && Array.isArray(draft) ? (
                <div className="space-y-2">
                  <textarea
                    rows={3}
                    value={draft.join("\n")}
                    onChange={(e) => setDraft(e.target.value.split("\n").map((x) => x.trim()).filter(Boolean))}
                    placeholder="One achievement per line"
                    className="w-full p-3 text-sm"
                  />
                  <div className="flex gap-2">
                    <button type="button" onClick={() => commitEdit("achievements")} className="btn-primary px-4 py-1.5 text-xs">Save</button>
                    <button type="button" onClick={() => setEditing(null)} className="btn-secondary px-4 py-1.5 text-xs">Cancel</button>
                  </div>
                </div>
              ) : achievements.length === 0 ? (
                <p className="text-sm text-muted">No achievements listed yet.</p>
              ) : (
                <ul className="space-y-1.5 text-sm text-muted">
                  {achievements.map((a) => (
                    <li key={a} className="flex items-center gap-2">
                      <Check className="h-4 w-4 shrink-0 text-gold" />
                      <span>{a}</span>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          )}
        </div>
      </div>
    </div>
  );
}
