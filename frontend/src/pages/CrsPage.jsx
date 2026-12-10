import { useEffect, useState } from "react";
import { Area, AreaChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { extractApiError } from "../api/client";
import { fetchCrs } from "../api/crs";

export default function CrsPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchCrs()
      .then(setData)
      .catch((err) => setError(extractApiError(err)))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="text-muted">Loading readiness score...</div>;
  if (error) return <div className="text-danger">{error.message}</div>;
  if (!data) return null;

  return (
    <div className="space-y-6">
      <div className="glass-card flex flex-wrap items-center justify-between gap-4 rounded-2xl p-6">
        <div>
          <p className="font-mono text-xs uppercase text-primary-bright">Module 5 · CRS</p>
          <h2 className="mt-1 text-3xl text-text">{data.label}</h2>
        </div>
        <div className="text-right">
          <span className="font-mono text-5xl text-gold">{data.crs}</span>
          <span className="ml-1 font-mono text-sm text-muted">/ 100</span>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        <div className="glass-card rounded-2xl p-6 lg:col-span-5">
          <h3 className="mb-4 text-lg text-text">Feature Contributions</h3>
          <div className="space-y-3">
            {data.contributions.map((c) => (
              <div key={c.feature} className="flex items-center justify-between rounded-xl border border-[var(--border)] bg-bg/60 px-4 py-2.5 text-sm">
                <span className="font-mono text-text">{c.feature}</span>
                <span className={`font-mono ${c.delta_pct >= 0 ? "text-success" : "text-danger"}`}>
                  {c.delta_pct >= 0 ? `+${c.delta_pct}%` : `${c.delta_pct}%`}
                </span>
              </div>
            ))}
          </div>
        </div>

        <div className="glass-card rounded-2xl p-6 lg:col-span-7">
          <h3 className="mb-4 text-lg text-text">CRS Trend</h3>
          <div className="h-64 w-full">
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
        </div>
      </div>
    </div>
  );
}
