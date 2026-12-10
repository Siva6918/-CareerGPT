import { ArrowLeft, Eye, EyeOff } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { extractApiError } from "../api/client";
import LogoMark from "../components/LogoMark";
import { useAuth } from "../context/AuthContext";

export default function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ name: "", email: "", roll_no: "", password: "" });
  const [showPw, setShowPw] = useState(false);
  const [error, setError] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await register({
        name: form.name,
        email: form.email,
        password: form.password,
        roll_no: form.roll_no || undefined,
      });
      navigate("/onboarding", { replace: true });
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-bg px-4 py-12">
      <div className="glass-card w-full max-w-md rounded-2xl p-8">
        <Link
          to="/"
          className="mb-5 inline-flex items-center gap-1.5 rounded-[10px] border border-[var(--border)] bg-surface-2 px-3 py-1.5 font-mono text-xs text-muted transition hover:border-primary-bright/50 hover:text-text"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to home
        </Link>
        <div className="mb-6 flex items-center gap-3">
          <LogoMark size={40} />
          <div>
            <h1 className="text-2xl tracking-wide text-text">Create account</h1>
            <p className="text-xs text-muted">Start your placement readiness journey</p>
          </div>
        </div>

        {error && (
          <div className="mb-4 rounded-xl border border-danger/50 bg-danger/10 p-3 text-sm text-danger">
            <p>{error.message}</p>
            {Object.entries(error.fields || {}).map(([field, msg]) => (
              <p key={field} className="mt-1 font-mono text-xs">
                {field}: {msg}
              </p>
            ))}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="name" className="mb-1 block text-sm text-muted">
              Full Name
            </label>
            <input
              id="name"
              required
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              className="w-full rounded-xl border border-[var(--border)] bg-bg/80 px-4 py-2.5 text-text"
              placeholder="Vasantha Venkata Siva Reddy"
            />
          </div>

          <div>
            <label htmlFor="reg-email" className="mb-1 block text-sm text-muted">
              Email
            </label>
            <input
              id="reg-email"
              type="email"
              required
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
              className="w-full rounded-xl border border-[var(--border)] bg-bg/80 px-4 py-2.5 text-text"
              placeholder="student@rgmcet.ac.in"
            />
          </div>

          <div>
            <label htmlFor="roll_no" className="mb-1 block text-sm text-muted">
              Roll Number (optional)
            </label>
            <input
              id="roll_no"
              value={form.roll_no}
              onChange={(e) => setForm({ ...form, roll_no: e.target.value })}
              className="w-full rounded-xl border border-[var(--border)] bg-bg/80 px-4 py-2.5 font-mono text-text"
              placeholder="22091A0501"
            />
          </div>

          <div>
            <label htmlFor="reg-password" className="mb-1 block text-sm text-muted">
              Password
            </label>
            <div className="relative">
              <input
                id="reg-password"
                type={showPw ? "text" : "password"}
                required
                minLength={6}
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
                className="w-full px-4 py-2.5 pr-10"
                placeholder="At least 6 characters"
              />
              <button
                type="button"
                aria-label={showPw ? "Hide password" : "Show password"}
                onClick={() => setShowPw((v) => !v)}
                className="absolute right-3 top-3 text-muted hover:text-primary-bright"
              >
                {showPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="btn-primary w-full rounded-xl py-2.5 text-base disabled:opacity-60"
          >
            {submitting ? "Creating account..." : "Register"}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-muted">
          Already registered?{" "}
          <Link to="/login" className="text-primary-bright hover:underline">
            Login
          </Link>
        </p>
      </div>
    </div>
  );
}
