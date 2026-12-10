import apiClient from "./client";

export async function recommendJobs(payload) {
  const { data } = await apiClient.post("/api/jobs/recommend", payload);
  return data;
}
