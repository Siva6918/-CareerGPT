import apiClient from "./client";

export async function fetchCrs() {
  const { data } = await apiClient.get("/api/crs");
  return data;
}

export async function recomputeCrs() {
  const { data } = await apiClient.post("/api/crs/recompute");
  return data;
}

export async function fetchCrsHistory(limit = 20) {
  const { data } = await apiClient.get(`/api/crs/history?limit=${limit}`);
  return data;
}

export async function fetchCrsMethodology() {
  const { data } = await apiClient.get("/api/crs/methodology");
  return data;
}

export async function updatePilotConsent(contribute) {
  const { data } = await apiClient.put("/api/crs/pilot-consent", { contribute });
  return data;
}

export async function deletePilotData() {
  const { data } = await apiClient.delete("/api/crs/pilot-data");
  return data;
}
