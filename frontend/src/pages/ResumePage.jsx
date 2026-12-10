import { useState } from "react";
import { extractApiError } from "../api/client";
import { analyzeResume } from "../api/resume";
import { useAuth } from "../context/AuthContext";

export default function ResumePage() {
  const { profile } = useAuth();
  const [file, setFile] = useState(null);
  const [jdText, setJdText] = useState("");
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!file) {
      setError({ message: "Please select a PDF or DOCX resume file." });
      return;
    }
    setError(null);
    setLoading(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      if (jdText.trim()) {
        fd.append("jd_text", jdText.trim());
      } else {
        fd.append("target_role_soc", profile?.target_role_soc || "15-1252.00");
      }
      const data = await analyzeResume(fd);
      setResult(data);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <form onSubmit={handleSubmit} className="glass-card space-y-4 rounded-2xl p-6">
        <h2 className="text-xl text-text">Module 1 · Resume ATS Diagnostics</h2>
        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <label htmlFor="resume-file" className="mb-1 block text-sm text-muted">
              Upload Resume (PDF or DOCX, max 5 MB)
            </label>
            <input
              id="resume-file"
              type="file"
              accept=".pdf,.docx"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              className="w-full rounded-xl border border-[var(--border)] bg-bg/70 p-2.5 text-sm text-muted"
            />
          </div>
          <div>
            <label htmlFor="jd-text" className="mb-1 block text-sm text-muted">
              Optional Job Description (uses target role if empty)
            </label>
            <textarea
              id="jd-text"
              rows={2}
              value={jdText}
              onChange={(e) => setJdText(e.target.value)}
              placeholder="Paste JD text or leave blank to benchmark against target role..."
              className="w-full rounded-xl border border-[var(--border)] bg-bg/70 p-2.5 text-sm text-text"
            />
          </div>
        </div>
        {error && <p className="text-sm text-danger">{error.message}</p>}
        <button type="submit" disabled={loading} className="btn-primary rounded-xl px-6 py-2.5 text-sm">
          {loading ? "Analyzing..." : "Analyze Resume"}
        </button>
      </form>

      {!result ? (
        <div className="glass-card rounded-2xl p-6 text-sm text-muted">
          Upload your resume to preview ATS score, matched/missing keywords, and improvement tips.
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="glass-card rounded-2xl p-6 lg:col-span-4">
            <p className="font-mono text-xs uppercase text-primary-bright">ATS Score</p>
            <p className="mt-2 font-mono text-5xl text-gold">{result.ats_score}%</p>
            <p className="mt-4 font-hand text-lg text-primary-bright">
              {result.tips?.[0]}
            </p>
          </div>
          <div className="glass-card space-y-4 rounded-2xl p-6 lg:col-span-8">
            <div>
              <h3 className="text-sm text-muted">Matched Keywords</h3>
              <div className="mt-2 flex flex-wrap gap-2">
                {result.matched_keywords?.map((kw) => (
                  <span key={kw} className="rounded-lg border border-success/40 bg-success/10 px-2.5 py-1 font-mono text-xs text-success">
                    {kw}
                  </span>
                ))}
              </div>
            </div>
            <div>
              <h3 className="text-sm text-muted">Missing Keywords</h3>
              <div className="mt-2 flex flex-wrap gap-2">
                {result.missing_keywords?.map((kw) => (
                  <span key={kw} className="rounded-lg border border-warn/40 bg-warn/10 px-2.5 py-1 font-mono text-xs text-warn">
                    {kw}
                  </span>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
