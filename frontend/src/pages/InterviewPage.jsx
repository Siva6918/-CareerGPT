import { useState } from "react";
import { extractApiError } from "../api/client";
import { finishInterview, startInterview, submitInterviewAnswer } from "../api/interview";
import { useAuth } from "../context/AuthContext";

export default function InterviewPage() {
  const { profile } = useAuth();
  const [sessionId, setSessionId] = useState(null);
  const [question, setQuestion] = useState(null);
  const [transcript, setTranscript] = useState("");
  const [recording, setRecording] = useState(false);
  const [rubricResult, setRubricResult] = useState(null);
  const [finalReport, setFinalReport] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleStart = async () => {
    setError(null);
    setFinalReport(null);
    setRubricResult(null);
    setLoading(true);
    try {
      const data = await startInterview({
        target_role_soc: profile?.target_role_soc || "15-1252.00",
        type: "mixed",
        num_questions: 3,
      });
      setSessionId(data.session_id);
      setQuestion(data.question);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  };

  const handleSubmitAnswer = async (e) => {
    e.preventDefault();
    if (!sessionId || !question || !transcript.trim()) return;
    setError(null);
    setLoading(true);
    try {
      const data = await submitInterviewAnswer({
        session_id: sessionId,
        question_id: question.id,
        transcript: transcript.trim(),
      });
      setRubricResult(data);
      setTranscript("");
      if (data.next_question) {
        setQuestion(data.next_question);
      } else {
        setQuestion(null);
      }
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  };

  const handleFinish = async () => {
    if (!sessionId) return;
    setLoading(true);
    try {
      const data = await finishInterview({ session_id: sessionId });
      setFinalReport(data);
      setQuestion(null);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Camera Preview & Emotion Placeholder */}
        <div className="glass-card space-y-4 rounded-2xl p-6 lg:col-span-5">
          <div className="flex items-center justify-between">
            <h2 className="text-lg text-text">Camera Preview (In-Memory)</h2>
            <span className="font-mono text-xs text-primary-bright">
              {recording ? "LIVE" : "STANDBY"}
            </span>
          </div>
          <div className="flex aspect-video items-center justify-center rounded-xl border border-[var(--border)] bg-bg/90 text-sm text-muted">
            Camera stream initializes in Step 4.4 (no video stored)
          </div>
          <div className="space-y-2">
            <div className="flex justify-between text-xs text-muted">
              <span>Emotion Composure Bar (Mock)</span>
              <span className="font-mono text-primary-bright">neutral · 72%</span>
            </div>
            <div className="h-2.5 overflow-hidden rounded-full bg-bg">
              <div className="h-full w-[72%] rounded-full bg-gradient-to-r from-primary to-primary-bright" />
            </div>
          </div>
          <div className="flex flex-wrap gap-3">
            {!sessionId ? (
              <button type="button" onClick={handleStart} disabled={loading} className="btn-primary rounded-xl px-5 py-2 text-sm">
                Start Mock Interview
              </button>
            ) : (
              <>
                <button
                  type="button"
                  onClick={() => setRecording((r) => !r)}
                  className="btn-secondary rounded-xl px-4 py-2 text-sm"
                >
                  {recording ? "Stop Recording" : "Record Answer"}
                </button>
                <button
                  type="button"
                  onClick={handleFinish}
                  disabled={loading}
                  className="btn-primary rounded-xl px-4 py-2 text-sm"
                >
                  Finish Session
                </button>
              </>
            )}
          </div>
        </div>

        {/* Question Card & Transcript */}
        <div className="glass-card space-y-4 rounded-2xl p-6 lg:col-span-7">
          <h2 className="text-lg text-text">Question & Transcript</h2>
          {error && <p className="text-sm text-danger">{error.message}</p>}

          {question ? (
            <div className="space-y-4">
              <div className="rounded-xl border border-primary-bright/30 bg-surface-2/60 p-4">
                <span className="font-mono text-xs uppercase text-gold">{question.category}</span>
                <p className="mt-1 text-base text-text">{question.text}</p>
              </div>

              <form onSubmit={handleSubmitAnswer} className="space-y-3">
                <textarea
                  rows={4}
                  value={transcript}
                  onChange={(e) => setTranscript(e.target.value)}
                  placeholder="Type or dictate your interview answer transcript..."
                  className="w-full rounded-xl border border-[var(--border)] bg-bg/80 p-3 text-sm text-text"
                />
                <button type="submit" disabled={loading} className="btn-primary rounded-xl px-5 py-2 text-sm">
                  {loading ? "Scoring..." : "Submit Answer"}
                </button>
              </form>
            </div>
          ) : (
            <p className="text-sm text-muted">
              Click “Start Mock Interview” to generate your first live question.
            </p>
          )}

          {rubricResult && (
            <div className="rounded-xl border border-[var(--border)] bg-bg/70 p-4 text-sm">
              <p className="font-mono text-xs text-primary-bright">
                Rubric — Correctness: {rubricResult.rubric.correctness}/10 · Completeness:{" "}
                {rubricResult.rubric.completeness}/10 · Relevance: {rubricResult.rubric.relevance}/10 ·
                Clarity: {rubricResult.rubric.clarity}/10
              </p>
              <p className="mt-2 font-hand text-lg text-text">{rubricResult.feedback}</p>
            </div>
          )}

          {finalReport && (
            <div className="rounded-xl border border-success/40 bg-success/10 p-4 text-sm">
              <p className="font-mono text-success">
                Session Complete · Answer Quality: {finalReport.answer_quality}% · Composure:{" "}
                {finalReport.composure}%
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
