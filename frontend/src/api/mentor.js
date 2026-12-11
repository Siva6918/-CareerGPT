import apiClient from "./client";

export async function fetchMentorNext(force = false) {
  const { data } = await apiClient.post("/api/mentor/next", force ? { force: true } : {});
  return data;
}

export async function sendMentorFeedback(actionId, status, snoozeHours) {
  const payload = { action_id: actionId, status };
  if (snoozeHours) payload.snooze_hours = snoozeHours;
  const { data } = await apiClient.post("/api/mentor/feedback", payload);
  return data;
}

export async function fetchMentorLog(limit = 20) {
  const { data } = await apiClient.get(`/api/mentor/log?limit=${limit}`);
  return data;
}

export async function fetchMentorWeeklyPlan() {
  const { data } = await apiClient.get("/api/mentor/weekly-plan");
  return data;
}

export async function updateMentorSettings(settings) {
  const { data } = await apiClient.put("/api/mentor/settings", settings);
  return data;
}
