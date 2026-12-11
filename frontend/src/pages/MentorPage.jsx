import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { extractApiError } from "../api/client";
import {
  fetchMentorLog,
  fetchMentorNext,
  fetchMentorWeeklyPlan,
  sendMentorFeedback,
  updateMentorSettings,
} from "../api/mentor";
import Term from "../components/Term";

const STATUS_BADGE = {
  open: "border-primary-bright/40 text-primary-bright",
  done: "border-success/40 text-success",
  dismissed: "border-muted/40 text-muted",
  snoozed: "border-warn/40 text-warn",
  expired: "border-muted/30 text-muted",
};

export default function MentorPage() {
  const [rec, setRec] = useState(null);
  const [plan, setPlan] = useState([]);
  const [log, setLog] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState("");

  const loadAll = useCallback(async (force = false) => {
    setError(null);
    try {
      const [nextRes, planRes, logRes] = await Promise.all([
        fetchMentorNext(force),
        fetchMentorWeeklyPlan(),
        fetchMentorLog(20),
      ]);
      setRec(nextRes);
      setPlan(planRes.items || []);
      setLog(logRes.items || []);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll(false);
  }, [loadAll]);

  const handleFeedback = async (actionId, status) => {
    if (!actionId) return;
    setBusy(true);
    setNotice("");
    try {
      await sendMentorFeedback(actionId, status, rec?.settings?.snooze_hours);
      setNotice(status === "snoozed" ? "Snoozed for later." : status === "dismissed" ? "Suggestion dismissed." : "Marked complete.");
      await loadAll(true);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setBusy(false);
    }
  };

  const handleToggleLlm = async (checked) => {
    setBusy(true);
    setNotice("");
    try {
      await updateMentorSettings({ use_llm: checked });
      await loadAll(true);
      setNotice(checked ? "AI-worded suggestions enabled." : "Switched to template-only wording.");
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setBusy(false);
    }
  };

  const handleSnoozeChange = async (hours) => {
    setBusy(true);
    try {
      const updated = await updateMentorSettings({ snooze_hours: Number(hours) });
      setRec((prev) => (prev ? { ...prev, settings: updated } : prev));
      setNotice(`Default snooze set to ${hours} hours.`);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setBusy(false);
    }
  };

  if (loading) {
    return (
      <div className="space-y-4">
        <div className="glass-card h-44 animate-pulse rounded-2xl p-6" />
        <div className="glass-card h-36 animate-pulse rounded-2xl p-6" />
      </div>
    );
  }

  if (error && !rec) {
    return (
      <div className="glass-card rounded-2xl p-6">
        <p className="text-sm text-danger">{error.message}</p>
        <p className="mt-2 text-xs text-muted">
          The Mentor Agent is temporarily unavailable. You can continue directly from your dashboard or modules.
        </p>
        <div className="mt-4 flex gap-3">
          <button type="button" onClick={() => loadAll(false)} className="btn-secondary rounded-xl px-4 py-2 text-xs">
            Retry
          </button>
          <Link to="/app/dashboard" className="btn-primary rounded-xl px-4 py-2 text-xs">
            Go to Dashboard
          </Link>
        </div>
      </div>
    );
  }

  if (!rec) return null;

  return (
    <div className="space-y-6">
      {error && (
        <div className="rounded-xl border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger">
          {error.message}
        </div>
      )}

      {/* Current Recommendation Card */}
      <section className="glass-card space-y-5 rounded-2xl p-5 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <img
              src="/logo.png"
              alt="CareerGPT Mentor mascot"
              className="h-11 w-11 rounded-xl border border-[var(--border)] bg-bg object-cover"
            />
            <div>
              <span className="font-mono text-xs uppercase tracking-widest text-gold">
                <Term name="Mentor agent">Mentor Agent</Term> · Recommended Next Step
              </span>
              <p className="text-xs text-muted">
                Focus: <span className="font-mono text-primary-bright">{rec.weakest_dimension}</span>
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-full border border-[var(--border)] bg-bg/70 px-2.5 py-0.5 font-mono text-xs text-muted">
              {rec.mode === "llm" ? "AI-written" : "Rule-based fallback"}
            </span>
            {rec.expected_gain != null && (
              <span className="rounded-full border border-primary-bright/40 bg-primary-bright/10 px-2.5 py-0.5 font-mono text-xs text-primary-bright">
                Est. +{rec.expected_gain} pts
              </span>
            )}
          </div>
        </div>

        <div className="rounded-2xl border border-primary-bright/40 bg-surface-2/70 p-5 font-hand text-2xl leading-relaxed text-text">
          “{rec.message}”
        </div>

        {rec.tip && (
          <p className="font-hand text-lg text-primary-bright">
            Tip: {rec.tip}
          </p>
        )}

        {rec.last_outcome?.crs_delta != null && (
          <div className="rounded-xl border border-success/30 bg-success/10 px-4 py-2.5 text-xs text-success">
            Last completed step ({rec.last_outcome.type}): readiness{" "}
            {rec.last_outcome.crs_delta >= 0 ? `+${rec.last_outcome.crs_delta}` : rec.last_outcome.crs_delta} pts.
          </div>
        )}

        <div className="rounded-xl border border-[var(--border)] bg-bg/70 p-4 text-sm">
          <p className="text-muted">
            <span className="font-mono text-xs uppercase text-primary-bright">Why this? </span>
            {rec.reason}
          </p>
          {rec.context_chips?.length > 0 && (
            <div className="mt-3 flex flex-wrap gap-2">
              {rec.context_chips.map((chip) => (
                <span
                  key={chip}
                  className="rounded-lg border border-[var(--border)] bg-surface px-2.5 py-1 font-mono text-xs text-text"
                >
                  {chip}
                </span>
              ))}
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3">
            <Link to={rec.action?.route || "/app/dashboard"} className="btn-primary rounded-xl px-5 py-2.5 text-sm">
              {rec.action?.label || "Take Recommended Action"}
            </Link>
            <button
              type="button"
              disabled={busy}
              onClick={() => handleFeedback(rec.action_id, "snoozed")}
              className="btn-secondary rounded-xl px-4 py-2 text-xs disabled:opacity-50"
            >
              Not now
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => handleFeedback(rec.action_id, "dismissed")}
              className="rounded-xl border border-[var(--border)] px-4 py-2 text-xs text-muted hover:text-text disabled:opacity-50"
            >
              Dismiss
            </button>
          </div>
          {notice && <span className="text-xs text-primary-bright">{notice}</span>}
        </div>
      </section>

      {/* Weekly Plan + Settings */}
      <section className="grid gap-6 lg:grid-cols-12">
        <div className="glass-card rounded-2xl p-5 sm:p-6 lg:col-span-7">
          <h2 className="mb-3 text-lg text-text">This Week&apos;s Plan</h2>
          {plan.length > 0 ? (
            <div className="space-y-3">
              {plan.map((item) => (
                <div
                  key={item.action_id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--border)] bg-bg/60 px-4 py-3"
                >
                  <label className="flex cursor-pointer items-center gap-3 text-sm text-text">
                    <input
                      type="checkbox"
                      checked={Boolean(item.done)}
                      onChange={() => {
                        if (!item.done && item.action_id === rec.action_id) {
                          handleFeedback(item.action_id, "done");
                        }
                      }}
                      className="h-4 w-4 accent-[#22C5FF]"
                    />
                    <span className={item.done ? "line-through text-muted" : ""}>
                      {item.step}. {item.label}
                    </span>
                  </label>
                  <div className="flex items-center gap-3">
                    <span className="font-mono text-xs text-primary-bright">+{item.expected_gain} pts</span>
                    <Link to={item.route} className="btn-secondary rounded-lg px-3 py-1 text-xs">
                      Open
                    </Link>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm text-muted">Complete your profile to generate this week&apos;s plan.</p>
          )}
        </div>

        <div className="glass-card flex flex-col justify-between rounded-2xl p-5 sm:p-6 lg:col-span-5">
          <div className="space-y-4">
            <h2 className="text-lg text-text">Mentor Settings</h2>
            <label className="flex cursor-pointer items-center justify-between gap-3 rounded-xl border border-[var(--border)] bg-bg/60 p-3 text-sm text-text">
              <span>Use AI to word suggestions</span>
              <input
                type="checkbox"
                checked={rec.settings?.use_llm !== false}
                disabled={busy}
                onChange={(e) => handleToggleLlm(e.target.checked)}
                className="h-4 w-4 accent-[#22C5FF]"
              />
            </label>

            <label className="flex items-center justify-between gap-3 rounded-xl border border-[var(--border)] bg-bg/60 p-3 text-sm text-text">
              <span>Snooze length</span>
              <select
                value={rec.settings?.snooze_hours || 24}
                disabled={busy}
                onChange={(e) => handleSnoozeChange(e.target.value)}
                className="rounded-lg border border-[var(--border)] bg-surface px-2.5 py-1 font-mono text-xs text-text"
              >
                <option value={12}>12 hours</option>
                <option value={24}>24 hours</option>
                <option value={48}>48 hours</option>
                <option value={72}>72 hours</option>
              </select>
            </label>
          </div>

          <p className="mt-4 text-xs text-muted">
            Suggestions come from your own scores. The mentor never changes your data.
          </p>
        </div>
      </section>

      {/* Progress Log */}
      <section className="glass-card rounded-2xl p-5 sm:p-6">
        <h2 className="mb-3 text-lg text-text">Progress Log</h2>
        {log.length > 0 ? (
          <div className="space-y-2.5">
            {log.map((entry) => (
              <div
                key={entry.action_id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[var(--border)] bg-bg/60 px-4 py-3 text-xs"
              >
                <div className="space-y-0.5">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-sm text-text">{entry.label || entry.type}</span>
                    <span className={`rounded-full border px-2 py-0.5 font-mono text-[10px] uppercase ${STATUS_BADGE[entry.status] || STATUS_BADGE.open}`}>
                      {entry.status}
                    </span>
                  </div>
                  {entry.outcome?.crs_delta != null && (
                    <p className="text-success">
                      Readiness {entry.outcome.crs_delta >= 0 ? `+${entry.outcome.crs_delta}` : entry.outcome.crs_delta} after {entry.type}
                    </p>
                  )}
                </div>
                <span className="font-mono text-muted">
                  {entry.created_at ? String(entry.created_at).slice(0, 10) : ""}
                </span>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-sm text-muted">
            No mentor history yet. Follow your first recommendation above and your outcomes will be tracked here.
          </p>
        )}
      </section>
    </div>
  );
}
