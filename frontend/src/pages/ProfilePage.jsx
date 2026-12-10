import { useEffect, useState } from "react";
import { extractApiError } from "../api/client";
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

export default function ProfilePage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [savingLabel, setSavingLabel] = useState("");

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
  );
}
