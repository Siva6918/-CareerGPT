import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { searchRoles, updateProfile } from "../api/auth";
import { extractApiError } from "../api/client";
import LogoMark from "../components/LogoMark";
import { useAuth } from "../context/AuthContext";

export default function OnboardingPage() {
  const { applyProfile } = useAuth();
  const navigate = useNavigate();

  const [step, setStep] = useState(1);
  const [form, setForm] = useState({
    cgpa: "8.2",
    branch: "CSE",
    backlogs: "0",
    internships: "1",
    target_role_soc: "15-1252.00",
    target_role_title: "Software Developers",
    consent_camera_mic: false,
  });

  const [roleQuery, setRoleQuery] = useState("");
  const [roles, setRoles] = useState([]);
  const [error, setError] = useState(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    let active = true;
    searchRoles(roleQuery)
      .then((list) => {
        if (active && Array.isArray(list)) setRoles(list);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [roleQuery]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!form.consent_camera_mic) {
      setError({ message: "Please accept the camera & microphone consent to continue.", fields: {} });
      return;
    }
    setError(null);
    setSaving(true);
    try {
      const data = await updateProfile({
        cgpa: Number(form.cgpa),
        branch: form.branch,
        backlogs: Number(form.backlogs),
        internships: Number(form.internships),
        target_role_soc: form.target_role_soc,
        target_role_title: form.target_role_title,
        consent_camera_mic: form.consent_camera_mic,
      });
      applyProfile(data.profile, data.onboarding_done);
      navigate("/app/dashboard", { replace: true });
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-bg px-4 py-12">
      <div className="glass-card w-full max-w-xl rounded-2xl p-6 sm:p-8">
        <div className="mb-6 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <LogoMark size={38} />
            <div>
              <h1 className="text-xl tracking-wide text-text">Student Onboarding</h1>
              <p className="font-mono text-xs text-primary-bright">Step {step} of 3</p>
            </div>
          </div>
          <div className="flex gap-1.5">
            {[1, 2, 3].map((n) => (
              <span
                key={n}
                className={`h-2 w-8 rounded-full ${n <= step ? "bg-primary-bright" : "bg-surface-2"}`}
              />
            ))}
          </div>
        </div>

        {error && (
          <div className="mb-4 rounded-xl border border-danger/50 bg-danger/10 p-3 text-sm text-danger">
            {error.message}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-6">
          {step === 1 && (
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="cgpa" className="mb-1 block text-sm text-muted">
                  CGPA (0–10)
                </label>
                <input
                  id="cgpa"
                  type="number"
                  step="0.01"
                  min="0"
                  max="10"
                  required
                  value={form.cgpa}
                  onChange={(e) => setForm({ ...form, cgpa: e.target.value })}
                  className="w-full rounded-xl border border-[var(--border)] bg-bg/80 px-4 py-2.5 font-mono text-text"
                />
              </div>
              <div>
                <label htmlFor="branch" className="mb-1 block text-sm text-muted">
                  Branch
                </label>
                <input
                  id="branch"
                  required
                  value={form.branch}
                  onChange={(e) => setForm({ ...form, branch: e.target.value })}
                  className="w-full rounded-xl border border-[var(--border)] bg-bg/80 px-4 py-2.5 text-text"
                />
              </div>
              <div>
                <label htmlFor="backlogs" className="mb-1 block text-sm text-muted">
                  Active Backlogs
                </label>
                <input
                  id="backlogs"
                  type="number"
                  min="0"
                  required
                  value={form.backlogs}
                  onChange={(e) => setForm({ ...form, backlogs: e.target.value })}
                  className="w-full rounded-xl border border-[var(--border)] bg-bg/80 px-4 py-2.5 font-mono text-text"
                />
              </div>
              <div>
                <label htmlFor="internships" className="mb-1 block text-sm text-muted">
                  Internships Completed
                </label>
                <input
                  id="internships"
                  type="number"
                  min="0"
                  required
                  value={form.internships}
                  onChange={(e) => setForm({ ...form, internships: e.target.value })}
                  className="w-full rounded-xl border border-[var(--border)] bg-bg/80 px-4 py-2.5 font-mono text-text"
                />
              </div>
            </div>
          )}

          {step === 2 && (
            <div className="space-y-4">
              <div>
                <label htmlFor="role-search" className="mb-1 block text-sm text-muted">
                  Search Target O*NET Role
                </label>
                <input
                  id="role-search"
                  value={roleQuery}
                  onChange={(e) => setRoleQuery(e.target.value)}
                  placeholder="Type e.g. Software, Web, Data..."
                  className="w-full rounded-xl border border-[var(--border)] bg-bg/80 px-4 py-2.5 text-text"
                />
              </div>

              <div className="max-h-56 space-y-2 overflow-y-auto pr-1">
                {roles.map((r) => {
                  const selected = form.target_role_soc === r.soc_code;
                  return (
                    <button
                      key={r.soc_code}
                      type="button"
                      onClick={() =>
                        setForm({
                          ...form,
                          target_role_soc: r.soc_code,
                          target_role_title: r.title,
                        })
                      }
                      className={`flex w-full items-center justify-between rounded-xl border px-4 py-2.5 text-left text-sm transition ${
                        selected
                          ? "border-primary-bright bg-surface-2 text-text"
                          : "border-[var(--border)] bg-bg/60 text-muted hover:text-text"
                      }`}
                    >
                      <span>{r.title}</span>
                      <span className="font-mono text-xs text-primary-bright">{r.soc_code}</span>
                    </button>
                  );
                })}
              </div>
              <p className="text-xs text-muted">
                Selected:{" "}
                <span className="text-gold">
                  {form.target_role_title} ({form.target_role_soc})
                </span>
              </p>
            </div>
          )}

          {step === 3 && (
            <div className="space-y-4">
              <div className="rounded-xl border border-[var(--border)] bg-bg/70 p-4 text-xs leading-relaxed text-muted">
                <p>
                  <strong className="text-text">How your data is handled:</strong> Your uploaded resume is kept until you delete it.
                  During mock interviews, video frames are processed in memory and never stored, and audio recordings are deleted
                  immediately after transcription. Only the question and your answer text are sent to the AI provider (free-tier AI
                  providers may use submitted text to improve their products). Optional anonymous pilot rows are collected only if
                  you explicitly opt in on the CRS page.
                </p>
              </div>
              <label className="flex cursor-pointer items-start gap-3 text-sm text-text">
                <input
                  type="checkbox"
                  checked={form.consent_camera_mic}
                  onChange={(e) => setForm({ ...form, consent_camera_mic: e.target.checked })}
                  className="mt-1 h-4 w-4 accent-[#22C5FF]"
                />
                <span>I understand and consent to in-memory camera & mic usage during mock interviews.</span>
              </label>
            </div>
          )}

          <div className="flex items-center justify-between pt-2">
            {step > 1 ? (
              <button
                type="button"
                onClick={() => setStep((s) => s - 1)}
                className="btn-secondary rounded-xl px-5 py-2 text-sm"
              >
                Back
              </button>
            ) : (
              <span />
            )}

            {step < 3 ? (
              <button
                type="button"
                onClick={() => setStep((s) => s + 1)}
                className="btn-primary rounded-xl px-6 py-2 text-sm"
              >
                Next
              </button>
            ) : (
              <button
                type="submit"
                disabled={saving}
                className="btn-primary rounded-xl px-6 py-2 text-sm disabled:opacity-60"
              >
                {saving ? "Saving..." : "Finish Onboarding"}
              </button>
            )}
          </div>
        </form>
      </div>
    </div>
  );
}
