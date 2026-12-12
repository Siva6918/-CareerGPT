import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, ChevronDown, ChevronUp, Sparkles, Trash2 } from "lucide-react";
import { Area, AreaChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { extractApiError } from "../api/client";
import { deleteInterviewSession, getInterviewReport } from "../api/interview";

export default function InterviewReportPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [openIdx, setOpenIdx] = useState(0);

  useEffect(() => {
    setLoading(true);
    getInterviewReport(id)
      .then(setReport)
      .catch((err) => setError(extractApiError(err)))
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) return <div className="h-64 animate-pulse rounded-[18px] border border-[var(--border)] bg-surface" />;
  if (error) return <div className="rounded-[18px] border border-danger/40 bg-danger/10 p-4 text-sm text-danger">{error.message}</div>;
  if (!report) return null;

  const dims = Object.entries(report.dimension_means || {});
  const weakestDim = dims.length ? dims.reduce((a, b) => (b[1] < a[1] ? b : a))[0] : "completeness";

  const chartData = (report.emotion_timeline || []).map((f, idx) => ({
    t: `${Math.round(f.ts || idx)}s`,
    happy: Math.round((f.probs?.happy || 0) * 100),
    neutral: Math.round((f.probs?.neutral || 0) * 100),
  }));

  const handleDelete = async () => {
    try {
      await deleteInterviewSession(report.session_id);
      navigate("/app/interview", { replace: true });
    } catch (err) {
      setError(extractApiError(err));
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          to="/app/interview"
          className="inline-flex items-center gap-1.5 font-mono text-xs text-primary-bright hover:underline"
        >
          <ArrowLeft className="h-4 w-4" /> Back to Mock Interview
        </Link>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => navigate(`/app/interview?focus=${encodeURIComponent(weakestDim)}`)}
            className="inline-flex items-center gap-1.5 rounded-[10px] bg-gradient-to-r from-primary to-primary-bright px-4 py-2 font-mono text-xs text-bg"
          >
            <Sparkles className="h-3.5 w-3.5" /> Practice weakest area ({weakestDim})
          </button>
          <button
            type="button"
            onClick={handleDelete}
            className="inline-flex items-center gap-1.5 rounded-[10px] border border-danger/40 bg-danger/10 px-3 py-2 font-mono text-xs text-danger hover:bg-danger/20"
          >
            <Trash2 className="h-3.5 w-3.5" /> Delete session
          </button>
        </div>
      </div>

      {/* Top Metrics */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="flex flex-col items-center justify-center rounded-[18px] border border-primary-bright/30 bg-surface p-6 shadow-[0_0_24px_rgba(34,197,255,0.12)] lg:col-span-4">
          <p className="font-mono text-xs uppercase tracking-widest text-primary-bright">Answer Quality</p>
          <p className="mt-3 font-mono text-4xl text-text">{report.answer_quality}/100</p>
          <span
            className={`mt-2 rounded px-2.5 py-0.5 font-mono text-[11px] ${
              report.estimated ? "bg-warn/15 text-warn" : "bg-primary-bright/15 text-primary-bright"
            }`}
          >
            {report.estimated ? "Rule-based fallback" : "AI-written"}
          </span>
          <div className="mt-5 w-full border-t border-[var(--border)] pt-4 text-center">
            <p className="font-mono text-xs text-muted">Composure (expression-based, advisory)</p>
            <p className="mt-1 font-mono text-2xl text-gold">
              {report.composure != null ? `${report.composure}/100` : "N/A (no video / <10 frames)"}
            </p>
          </div>
        </div>

        <div className="space-y-4 rounded-[18px] border border-[var(--border)] bg-surface p-6 lg:col-span-8">
          <p className="font-mono text-xs uppercase tracking-widest text-muted">
            Rubric Breakdown ({report.role_title})
          </p>
          <div className="space-y-3">
            {dims.map(([k, v]) => (
              <div key={k}>
                <div className="mb-1 flex justify-between font-mono text-xs">
                  <span className="capitalize text-text">{k}</span>
                  <span className="text-primary-bright">{v} / 10</span>
                </div>
                <div className="h-2 w-full overflow-hidden rounded-full bg-bg">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-primary to-primary-bright"
                    style={{ width: `${Math.min(100, v * 10)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>

          {chartData.length > 0 && (
            <div className="pt-3">
              <p className="mb-2 font-mono text-xs text-muted">Emotion Timeline (%)</p>
              <div className="h-40 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={chartData}>
                    <XAxis dataKey="t" stroke="#9FB3DA" fontSize={11} />
                    <YAxis stroke="#9FB3DA" fontSize={11} domain={[0, 100]} />
                    <Tooltip contentStyle={{ backgroundColor: "#0B1740", borderColor: "rgba(80,140,255,0.25)" }} />
                    <Area type="monotone" dataKey="neutral" stroke="#22C5FF" fill="#22C5FF" fillOpacity={0.18} />
                    <Area type="monotone" dataKey="happy" stroke="#22C55E" fill="#22C55E" fillOpacity={0.18} />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Plain-text Expression Summary */}
      {report.expression_summary_text && (
        <div className="space-y-3 rounded-[18px] border border-[var(--border)] bg-surface p-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="font-mono text-xs uppercase tracking-widest text-muted">Expression summary</p>
            {report.expression_summary_text.composure_score !== null && (
              <span className="font-mono text-xs text-primary-bright">
                Composure: {report.expression_summary_text.composure_score}/100 (advisory)
              </span>
            )}
          </div>
          {Array.isArray(report.expression_summary_text.overall_shares) &&
            report.expression_summary_text.overall_shares.length > 0 && (
              <div className="flex flex-wrap gap-2 font-mono text-xs">
                {report.expression_summary_text.overall_shares.map((s) => (
                  <span key={s.raw} className="rounded-lg border border-[var(--border)] bg-surface-2 px-2.5 py-1 text-text">
                    {s.friendly} ({s.raw}): {s.pct}%
                  </span>
                ))}
              </div>
            )}
          {Array.isArray(report.expression_summary_text.per_question) &&
            report.expression_summary_text.per_question.length > 0 && (
              <ul className="space-y-1 text-xs text-muted">
                {report.expression_summary_text.per_question.map((line, i) => (
                  <li key={i}>{line}</li>
                ))}
              </ul>
            )}
          <p className="font-mono text-[11px] text-muted">{report.expression_summary_text.advisory_note}</p>
        </div>
      )}

      {/* Per-question accordions */}
      <div className="space-y-3">
        <h3 className="font-mono text-xs uppercase tracking-widest text-muted">Per-question review</h3>
        {(report.per_question || []).map((pq, idx) => {
          const isOpen = openIdx === idx;
          return (
            <div key={pq.question_id} className="rounded-[18px] border border-[var(--border)] bg-surface p-5">
              <button
                type="button"
                onClick={() => setOpenIdx(isOpen ? -1 : idx)}
                className="flex w-full items-center justify-between gap-4 text-left"
              >
                <div>
                  <span className="font-mono text-xs text-primary-bright">
                    Q{idx + 1} · {pq.category}
                    {pq.skill_tag ? ` · ${pq.skill_tag}` : ""} · diff {pq.difficulty}
                  </span>
                  <p className="mt-1 text-base text-text">{pq.question}</p>
                  {pq.reason && <p className="mt-1 font-mono text-[11px] text-muted">Why this question: {pq.reason}</p>}
                </div>
                {isOpen ? <ChevronUp className="h-4 w-4 shrink-0 text-muted" /> : <ChevronDown className="h-4 w-4 shrink-0 text-muted" />}
              </button>

              {isOpen && (
                <div className="mt-4 space-y-4 border-t border-[var(--border)] pt-4 text-sm">
                  <div>
                    <p className="font-mono text-xs uppercase tracking-wider text-muted">Your Answer</p>
                    <p className="mt-1.5 rounded-[10px] bg-bg/70 p-3 text-text/90">
                      {pq.transcript || "Skipped"}
                    </p>
                  </div>

                  {(() => {
                    const keyPoints =
                      Array.isArray(pq.expected_points) && pq.expected_points.length > 0
                        ? pq.expected_points
                        : [...(pq.covered_points || []), ...(pq.missing_points || [])];
                    if (!keyPoints.length) return null;
                    return (
                      <div className="rounded-[12px] border border-primary-bright/30 bg-primary-bright/5 p-3.5">
                        <p className="font-mono text-xs uppercase tracking-wider text-primary-bright">
                          What You Should Know (Model Answer Key Points)
                        </p>
                        <ul className="mt-2 list-disc space-y-1 pl-5 text-xs leading-relaxed text-text/90">
                          {keyPoints.map((pt, i) => (
                            <li key={i}>{pt}</li>
                          ))}
                        </ul>
                      </div>
                    );
                  })()}

                  {((pq.covered_points || []).length > 0 || (pq.missing_points || []).length > 0) && (
                    <div className="grid gap-3 text-xs sm:grid-cols-2">
                      <div className="rounded-[10px] border border-success/30 bg-success/5 p-3">
                        <p className="mb-1.5 font-mono text-success">Covered</p>
                        {(pq.covered_points || []).length > 0 ? (
                          <ul className="list-disc space-y-1 pl-4 text-text/85">
                            {pq.covered_points.map((pt, i) => (
                              <li key={i}>{pt}</li>
                            ))}
                          </ul>
                        ) : (
                          <p className="text-muted">None detected</p>
                        )}
                      </div>
                      <div className="rounded-[10px] border border-warn/30 bg-warn/5 p-3">
                        <p className="mb-1.5 font-mono text-warn">Missed</p>
                        {(pq.missing_points || []).length > 0 ? (
                          <ul className="list-disc space-y-1 pl-4 text-text/85">
                            {pq.missing_points.map((pt, i) => (
                              <li key={i}>{pt}</li>
                            ))}
                          </ul>
                        ) : (
                          <p className="text-muted">All key points covered</p>
                        )}
                      </div>
                    </div>
                  )}

                  <div className="flex flex-wrap gap-2 font-mono text-xs">
                    {Object.entries(pq.rubric || {}).map(([rk, rv]) => (
                      <span key={rk} className="rounded-[10px] border border-[var(--border)] bg-surface-2 px-2.5 py-1 text-text">
                        {rk}: <span className="text-primary-bright">{rv}/10</span>
                      </span>
                    ))}
                  </div>
                  {pq.feedback && (
                    <div className="rounded-[10px] border border-[var(--border)] bg-surface-2/60 p-3 text-xs leading-relaxed text-muted">
                      <span className="font-mono text-text">Feedback: </span>
                      {pq.feedback}
                    </div>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
