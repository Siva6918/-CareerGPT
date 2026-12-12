import apiClient from "./client";

export async function recommendJobs(payload = {}) {
  const { data } = await apiClient.post("/api/jobs/recommend", payload, { timeout: 30000 });
  return data;
}

export async function getLiveJobs(params = {}) {
  const { data } = await apiClient.get("/api/live-jobs", { params, timeout: 30000 });
  return data;
}

export async function getJobFacets() {
  const { data } = await apiClient.get("/api/jobs/facets");
  return data;
}

export async function getJobDetail(jobId) {
  const { data } = await apiClient.get(`/api/jobs/${encodeURIComponent(jobId)}`);
  return data;
}

export async function getSavedJobs() {
  const { data } = await apiClient.get("/api/jobs/saved");
  return data.jobs || [];
}

export async function saveJob(jobId, job = null) {
  const { data } = await apiClient.post("/api/jobs/saved", { job_id: jobId, ...(job ? { job } : {}) });
  return data;
}

export async function unsaveJob(jobId) {
  const { data } = await apiClient.delete(`/api/jobs/saved/${encodeURIComponent(jobId)}`);
  return data;
}
