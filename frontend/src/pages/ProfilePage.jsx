import { useState } from "react";
import { updateProfile } from "../api/auth";
import { extractApiError } from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function ProfilePage() {
  const { user, profile, applyProfile } = useAuth();
  const [form, setForm] = useState({
    cgpa: profile?.cgpa ?? 8.0,
    branch: profile?.branch ?? "CSE",
    backlogs: profile?.backlogs ?? 0,
    internships: profile?.internships ?? 0,
    target_role_soc: profile?.target_role_soc ?? "15-1252.00",
    target_role_title: profile?.target_role_title ?? "Software Developers",
    consent_camera_mic: Boolean(profile?.consent_camera_mic),
  });
  const [status, setStatus] = useState("");
  const [error, setError] = useState(null);

  const handleSave = async (e) => {
    e.preventDefault();
    setStatus("");
    setError(null);
    try {
      const data = await updateProfile({
        ...form,
        cgpa: Number(form.cgpa),
        backlogs: Number(form.backlogs),
        internships: Number(form.internships),
      });
      applyProfile(data.profile, data.onboarding_done);
      setStatus("Profile updated.");
    } catch (err) {
      setError(extractApiError(err));
    }
  };

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div className="glass-card rounded-2xl p-6">
        <h2 className="text-xl text-text">{user?.name}</h2>
        <p className="font-mono text-xs text-muted">
          {user?.email} {user?.roll_no ? `· ${user.roll_no}` : ""}
        </p>
      </div>

      <form onSubmit={handleSave} className="glass-card space-y-4 rounded-2xl p-6">
        <h3 className="text-lg text-text">Academic & Target Role Settings</h3>
        {error && <p className="text-sm text-danger">{error.message}</p>}
        {status && <p className="text-sm text-success">{status}</p>}

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="prof-cgpa" className="mb-1 block text-sm text-muted">CGPA</label>
            <input
              id="prof-cgpa"
              type="number"
              step="0.01"
              min="0"
              max="10"
              value={form.cgpa}
              onChange={(e) => setForm({ ...form, cgpa: e.target.value })}
              className="w-full rounded-xl border border-[var(--border)] bg-bg/80 px-3 py-2 font-mono text-text"
            />
          </div>
          <div>
            <label htmlFor="prof-branch" className="mb-1 block text-sm text-muted">Branch</label>
            <input
              id="prof-branch"
              value={form.branch}
              onChange={(e) => setForm({ ...form, branch: e.target.value })}
              className="w-full rounded-xl border border-[var(--border)] bg-bg/80 px-3 py-2 text-text"
            />
          </div>
          <div>
            <label htmlFor="prof-backlogs" className="mb-1 block text-sm text-muted">Backlogs</label>
            <input
              id="prof-backlogs"
              type="number"
              min="0"
              value={form.backlogs}
              onChange={(e) => setForm({ ...form, backlogs: e.target.value })}
              className="w-full rounded-xl border border-[var(--border)] bg-bg/80 px-3 py-2 font-mono text-text"
            />
          </div>
          <div>
            <label htmlFor="prof-internships" className="mb-1 block text-sm text-muted">Internships</label>
            <input
              id="prof-internships"
              type="number"
              min="0"
              value={form.internships}
              onChange={(e) => setForm({ ...form, internships: e.target.value })}
              className="w-full rounded-xl border border-[var(--border)] bg-bg/80 px-3 py-2 font-mono text-text"
            />
          </div>
        </div>

        <button type="submit" className="btn-primary rounded-xl px-6 py-2.5 text-sm">
          Save Profile
        </button>
      </form>
    </div>
  );
}
