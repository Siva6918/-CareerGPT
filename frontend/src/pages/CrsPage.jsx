import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { extractApiError } from "../api/client";
import {
  deletePilotData,
  fetchCrs,
  fetchCrsMethodology,
  recomputeCrs,
  updatePilotConsent,
} from "../api/crs";
import Term from "../components/Term";

const CORE_CARDS = [
  { key: "ats_score", title: "Resume ATS", route: "/app/resume", suffix: "%" },
  { key: "answer_quality", title: "Interview Answers", route: "/app/interview", suffix: "%" },
  { key: "composure", title: "Interview Composure", route: "/app/interview", suffix: "%" },
  { key: "skill_readiness", title: "Skill Readiness", route: "/app/skillgap", suffix: "%" },
  { key: "academics", title: "Academics & Experience", route: "/app/profile", suffix: "%" },
];

function formatFeatureValue(key, feat) {
  if (!feat?.available || feat.value === null || feat.value === undefined) return "Not yet";
  if (key === "academics" && feat.raw_value && typeof feat.raw_value === "object") {
    return `${Math.round(feat.value * 100)}% (CGPA ${feat.raw_value.cgpa})`;
  }
  return `${Math.round(feat.value * 100)}%`;
}

export default function CrsPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [recomputing, setRecomputing] = useState(false);
  const [error, setError] = useState(null);

  const [showMethod, setShowMethod] = useState(false);
  const [methodology, setMethodology] = useState(null);
  const [methodLoading, setMethodLoading] = useState(false);

  const [pilotBusy, setPilotBusy] = useState(false);
  const [pilotNotice, setPilotNotice] = useState("");

  const load = useCallback(async () => {
    setError(null);
    try {
      const res = await fetchCrs();
      setData(res);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleRecompute = async () => {
    setRecomputing(true);
    setError(null);
    try {
      const res = await recomputeCrs();
      setData(res);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setRecomputing(false);
    }
  };

  const openMethodology = async () => {
    setShowMethod(true);
    if (methodology) return;
    setMethodLoading(true);
    try {
      const res = await fetchCrsMethodology();
      setMethodology(res);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setMethodLoading(false);
    }
  };

  const handleToggleConsent = async (checked) => {
    setPilotBusy(true);
    setPilotNotice("");
    try {
      const res = await updatePilotConsent(checked);
      setData((prev) => (prev ? { ...prev, pilot_consent: res.pilot_consent } : prev));
      setPilotNotice(
        res.pilot_consent
          ? "Opted in. Anonymized feature rows will be saved when 4+ core modules are complete."
          : "Opted out. No new pilot rows will be collected."
      );
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setPilotBusy(false);
    }
  };

  const handleDeletePilot = async () => {
    setPilotBusy(true);
    setPilotNotice("");
    try {
      const res = await deletePilotData();
      setPilotNotice(`Deleted ${res.deleted ?? 0} contributed pilot row(s).`);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setPilotBusy(false);
    }
  };

  if (loading) {
    return <div className="py-12 text-center text-muted">Loading readiness score...</div>;
  }

  if (error && !data) {
    return (
      <div className="glass-card rounded-2xl p-6 text-danger">
        <p>{error.message}</p>
        <button
          type="button"
          onClick={load}
          className="btn-secondary mt-3 rounded-xl px-4 py-2 text-sm"
        >
          Retry
        </button>
      </div>
    );
  }

  if (!data) return null;

  const score = data.crs;
  const hasScore = score !== null && score !== undefined;
  const radius = 56;
  const circumference = 2 * Math.PI * radius;
  const strokeDashoffset = hasScore
    ? circumference - (Math.max(0, Math.min(100, score)) / 100) * circumference
    : circumference;

  const codingFeat = data.features?.coding_solved;

  return (
    <div className="space-y-6">
      {error && (
        <div className="rounded-xl border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger">
          {error.message}
        </div>
      )}

      {/* Hero: CRS Ring (only glowing element) + Band + Mode */}
      <section className="glass-card flex flex-col gap-6 rounded-2xl p-5 sm:p-6 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex flex-col items-center gap-6 sm:flex-row">
          <div
            className="relative flex shrink-0 items-center justify-center rounded-full"
            style={{ boxShadow: "0 0 28px rgba(34, 197, 255, 0.28)" }}
          >
            <svg className="h-36 w-36 -rotate-90" viewBox="0 0 128 128" aria-label="Candidate Readiness Score gauge">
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

          <div className="space-y-2 text-center sm:text-left">
            <div className="flex flex-wrap items-center justify-center gap-2 sm:justify-start">
              <span className="font-mono text-xs uppercase tracking-wider text-primary-bright">
                Module 5 · <Term name="CRS">CRS</Term>
              </span>
              <span className="rounded-full border border-[var(--border)] bg-surface-2/80 px-2.5 py-0.5 font-mono text-xs text-text">
                {data.mode === "trained" ? "Trained model" : "Provisional"}
              </span>
              <span className="rounded-full border border-[var(--border)] bg-bg/70 px-2.5 py-0.5 font-mono text-xs text-muted">
                Confidence: {data.confidence}
              </span>
            </div>

            <h2 className="text-2xl text-text sm:text-3xl">{data.band || "Complete 2+ modules to unlock"}</h2>
            <p className="max-w-2xl text-sm text-muted">{data.explanation_text}</p>

            {data.mode === "trained" && data.model_info && (
              <p className="font-mono text-xs text-primary-bright">
                Trained on {data.model_info.trained_on_rows ?? "pilot"} rows · CV AUC{" "}
                {data.model_info.cv_auc ?? "N/A"}
              </p>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-center gap-3 lg:justify-end">
          <button
            type="button"
            onClick={handleRecompute}
            disabled={recomputing}
            className="btn-primary rounded-xl px-4 py-2.5 text-sm disabled:opacity-60"
          >
            {recomputing ? "Recomputing..." : "Recompute CRS"}
          </button>
          <button
            type="button"
            onClick={openMethodology}
            className="btn-secondary rounded-xl px-4 py-2.5 text-sm"
          >
            Methodology
          </button>
        </div>
      </section>

      {/* Core Feature Cards */}
      <section className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-lg text-text">Readiness Dimensions</h3>
          {codingFeat?.available && (
            <span className="font-mono text-xs text-muted">
              Coding solved (tracked for trained model): <strong className="text-text">{codingFeat.value}</strong>
            </span>
          )}
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {CORE_CARDS.map((card) => {
            const feat = data.features?.[card.key];
            const available = Boolean(feat?.available);
            return (
              <div
                key={card.key}
                className="glass-card flex flex-col justify-between rounded-2xl p-4"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-xs text-muted">{card.title}</p>
                    {feat?.stale && (
                      <span className="rounded bg-warn/20 px-1.5 py-0.5 font-mono text-[10px] text-warn">
                        Stale
                      </span>
                    )}
                  </div>
                  <p className="mt-2 font-mono text-xl text-primary-bright">
                    {formatFeatureValue(card.key, feat)}
                  </p>
                </div>

                <div className="mt-4 flex items-center justify-between gap-2 text-xs">
                  <span className="truncate text-muted">
                    {feat?.updated_at ? String(feat.updated_at).slice(0, 10) : "Not completed"}
                  </span>
                  <Link
                    to={card.route}
                    className="shrink-0 text-primary-bright hover:underline"
                  >
                    {available ? "Update" : "Unlock"}
                  </Link>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* Contributions + Trend Charts */}
      <section className="grid gap-6 lg:grid-cols-12">
        <div className="glass-card rounded-2xl p-5 sm:p-6 lg:col-span-5">
          <h3 className="mb-1 text-lg text-text">Score Contributions</h3>
          <p className="mb-4 text-xs text-muted">
            {data.mode === "trained"
              ? "Linear model contributions across core dimensions."
              : "Equal-weight provisional points across available modules."}
          </p>

          {data.contributions?.length > 0 ? (
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.contributions} layout="vertical" margin={{ left: 10, right: 16 }}>
                  <XAxis type="number" stroke="#9FB3DA" fontSize={12} />
                  <YAxis type="category" dataKey="label" width={125} stroke="#9FB3DA" fontSize={11} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0B1740",
                      borderColor: "rgba(80,140,255,0.35)",
                      color: "#EAF1FF",
                    }}
                  />
                  <Bar dataKey="points" radius={[0, 6, 6, 0]}>
                    {data.contributions.map((entry) => (
                      <Cell
                        key={entry.feature}
                        fill={entry.points >= 0 ? "#22C5FF" : "#F59E0B"}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <p className="py-10 text-center text-sm text-muted">
              Complete at least 2 core modules to view score contributions.
            </p>
          )}
        </div>

        <div className="glass-card rounded-2xl p-5 sm:p-6 lg:col-span-7">
          <h3 className="mb-1 text-lg text-text">Readiness History</h3>
          <p className="mb-4 text-xs text-muted">
            Snapshots are recorded when module scores update (at most once per hour).
          </p>
          {data.history?.length > 0 ? (
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={data.history}>
                  <XAxis dataKey="date" stroke="#9FB3DA" fontSize={12} />
                  <YAxis domain={[0, 100]} stroke="#9FB3DA" fontSize={12} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0B1740",
                      borderColor: "rgba(80,140,255,0.35)",
                      color: "#EAF1FF",
                    }}
                  />
                  <Area
                    type="monotone"
                    dataKey="crs"
                    stroke="#22C5FF"
                    fill="rgba(34, 197, 255, 0.2)"
                    strokeWidth={2}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="flex h-60 items-center justify-center rounded-xl border border-dashed border-[var(--border)] text-sm text-muted">
              No history snapshots yet. Click “Recompute CRS” after completing modules.
            </div>
          )}
        </div>
      </section>

      {/* Next Best Actions + Pilot Consent */}
      <section className="grid gap-6 lg:grid-cols-12">
        <div className="glass-card rounded-2xl p-5 sm:p-6 lg:col-span-7">
          <h3 className="mb-3 text-lg text-text">Next Best Actions</h3>
          {data.next_actions?.length > 0 ? (
            <div className="space-y-3">
              {data.next_actions.map((item) => (
                <div
                  key={`${item.type}-${item.feature}`}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--border)] bg-bg/60 px-4 py-3"
                >
                  <div>
                    <span className="font-mono text-xs uppercase text-primary-bright">
                      {item.type === "unlock" ? "Unlock" : `Potential +${item.potential_gain} pts`}
                    </span>
                    <p className="text-sm text-text">{item.action?.label}</p>
                  </div>
                  <Link
                    to={item.action?.route || "/app/dashboard"}
                    className="btn-secondary rounded-xl px-3.5 py-2 text-xs"
                  >
                    Open
                  </Link>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm text-muted">
              All core dimensions are strong. Keep practicing mock interviews and updating your roadmap.
            </p>
          )}
        </div>

        <div className="glass-card flex flex-col justify-between rounded-2xl p-5 sm:p-6 lg:col-span-5">
          <div className="space-y-3">
            <h3 className="text-lg text-text">Research Pilot Opt-In</h3>
            <p className="text-xs leading-relaxed text-muted">
              Help calibrate the multimodal CRS model. Only anonymized module scores and a pseudonymous
              HMAC ID are stored (at most once per day when 4+ core modules are complete). No name, email,
              roll number, resume text, or media is ever saved.
            </p>

            <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-[var(--border)] bg-bg/60 p-3 text-sm text-text">
              <input
                type="checkbox"
                checked={Boolean(data.pilot_consent)}
                disabled={pilotBusy}
                onChange={(e) => handleToggleConsent(e.target.checked)}
                className="mt-1 h-4 w-4 accent-[#22C5FF]"
              />
              <span>Contribute my scores anonymously to the CareerGPT research pilot</span>
            </label>

            {pilotNotice && <p className="text-xs text-primary-bright">{pilotNotice}</p>}
          </div>

          <div className="mt-4 flex justify-end">
            <button
              type="button"
              onClick={handleDeletePilot}
              disabled={pilotBusy}
              className="rounded-xl border border-danger/40 px-3.5 py-2 text-xs text-danger hover:bg-danger/10 disabled:opacity-50"
            >
              Delete my pilot data
            </button>
          </div>
        </div>
      </section>

      {/* Methodology Drawer / Modal */}
      {showMethod && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-end bg-black/60 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-label="CRS Methodology"
        >
          <div className="h-full w-full max-w-xl overflow-y-auto border-l border-[var(--border)] bg-surface p-6 shadow-2xl">
            <div className="flex items-center justify-between border-b border-[var(--border)] pb-4">
              <h3 className="text-xl text-text">CRS Methodology & Benchmark</h3>
              <button
                type="button"
                onClick={() => setShowMethod(false)}
                className="btn-secondary rounded-lg px-3 py-1.5 text-xs"
              >
                Close
              </button>
            </div>

            {methodLoading ? (
              <p className="py-8 text-sm text-muted">Loading methodology...</p>
            ) : methodology ? (
              <div className="mt-5 space-y-6 text-sm">
                <div>
                  <h4 className="font-mono text-xs uppercase text-primary-bright">Provisional Formula</h4>
                  <p className="mt-1 text-muted">{methodology.provisional_formula?.description}</p>
                </div>

                <div>
                  <h4 className="font-mono text-xs uppercase text-primary-bright">Multimodal Trained Pipeline</h4>
                  <p className="mt-1 text-muted">{methodology.trained_model?.description}</p>
                </div>

                <div>
                  <h4 className="font-mono text-xs uppercase text-primary-bright">
                    Academic Baseline Benchmark (Reference Only)
                  </h4>
                  <p className="mt-1 text-xs text-muted">{methodology.baseline_benchmark?.note}</p>
                  <div className="mt-3 overflow-x-auto rounded-xl border border-[var(--border)]">
                    <table className="w-full text-left font-mono text-xs">
                      <thead className="bg-bg/70 text-muted">
                        <tr>
                          <th className="px-3 py-2">Model</th>
                          <th className="px-3 py-2">CV AUC</th>
                          <th className="px-3 py-2">Holdout Acc</th>
                          <th className="px-3 py-2">Holdout AUC</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[var(--border)] text-text">
                        {(methodology.baseline_benchmark?.rows || []).map((row) => (
                          <tr key={row.model}>
                            <td className="px-3 py-2">{row.model}</td>
                            <td className="px-3 py-2">{row.cv_auc_mean ?? "—"}</td>
                            <td className="px-3 py-2">{row.holdout_acc ?? "—"}</td>
                            <td className="px-3 py-2">{row.holdout_auc ?? "—"}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                <div>
                  <h4 className="font-mono text-xs uppercase text-primary-bright">Limitations</h4>
                  <ul className="mt-2 list-disc space-y-1.5 pl-5 text-xs text-muted">
                    {(methodology.limitations || []).map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                </div>
              </div>
            ) : null}
          </div>
        </div>
      )}
    </div>
  );
}
