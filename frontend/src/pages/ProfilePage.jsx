import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import apiClient, { extractApiError } from "../api/client";
import {
  connectCodingPlatform,
  fetchFullPortfolio,
  seedSamplePortfolio,
  syncCodingPlatform,
  updatePortfolioSection,
  updatePortfolioVisibility,
  uploadProfileAsset,
} from "../api/profile";
import PortfolioView from "../components/PortfolioView";
import { useAuth } from "../context/AuthContext";

export default function ProfilePage() {
  const navigate = useNavigate();
  const { logout } = useAuth();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [savingLabel, setSavingLabel] = useState("");
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    fetchFullPortfolio()
      .then(setData)
      .catch((err) => setError(extractApiError(err)))
      .finally(() => setLoading(false));
  }, []);

  const flashSaved = () => {
    setSavingLabel("Saved");
    setTimeout(() => setSavingLabel(""), 2000);
  };

  if (loading) return <div className="text-muted">Loading portfolio...</div>;
  if (error) return <div className="text-danger">{error.message}</div>;
  if (!data) return null;

  return (
    <>
    <PortfolioView
      portfolio={data.portfolio}
      codingStats={data.coding_stats}
      completeness={data.completeness}
      editable
      savingLabel={savingLabel}
      onSaveSection={async (sec, payload) => {
        setSavingLabel("Saving...");
        const updated = await updatePortfolioSection(sec, payload);
        setData(updated);
        flashSaved();
      }}
      onUploadAsset={uploadProfileAsset}
      onConnectCoding={async (platform, username) => {
        await connectCodingPlatform(platform, username);
        const updated = await fetchFullPortfolio();
        setData(updated);
      }}
      onSyncCoding={async (platform) => {
        const res = await syncCodingPlatform(platform);
        const updated = await fetchFullPortfolio();
        setData(updated);
        return res;
      }}
      onSaveVisibility={async (visPayload) => {
        setSavingLabel("Saving...");
        const updated = await updatePortfolioVisibility(visPayload);
        setData(updated);
        flashSaved();
      }}
      onSeedSample={async () => {
        const updated = await seedSamplePortfolio();
        setData(updated);
        flashSaved();
      }}
    />
    <div className="mx-auto mt-6 max-w-6xl rounded-2xl border border-danger/30 bg-surface/80 p-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h3 className="text-sm text-danger">Delete Account &amp; All Data</h3>
          <p className="mt-1 text-xs text-muted">
            Permanently removes your account, resume files, interviews, skill roadmaps, CRS history, mentor log, and pilot rows.
          </p>
        </div>
        {!confirmDelete ? (
          <button
            type="button"
            onClick={() => setConfirmDelete(true)}
            className="rounded-xl border border-danger/50 px-4 py-2 text-xs text-danger hover:bg-danger/10"
          >
            Delete my account
          </button>
        ) : (
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={deleting}
              onClick={async () => {
                setDeleting(true);
                try {
                  await apiClient.delete("/api/me");
                  logout();
                  navigate("/", { replace: true });
                } catch (err) {
                  setError(extractApiError(err));
                  setDeleting(false);
                }
              }}
              className="rounded-xl bg-danger px-4 py-2 text-xs text-white disabled:opacity-50"
            >
              {deleting ? "Deleting..." : "Confirm permanent delete"}
            </button>
            <button
              type="button"
              onClick={() => setConfirmDelete(false)}
              className="btn-secondary rounded-xl px-3 py-2 text-xs"
            >
              Cancel
            </button>
          </div>
        )}
      </div>
    </div>
    </>
  );
}
