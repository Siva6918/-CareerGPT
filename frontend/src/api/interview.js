import apiClient from "./client";

export async function startInterview(payload) {
  const { data } = await apiClient.post("/api/interview/start", payload, { timeout: 25000 });
  return data;
}

export async function submitInterviewAnswer(payload) {
  const { data } = await apiClient.post("/api/interview/answer", payload, { timeout: 45000 });
  return data;
}

export async function finishInterview(sessionId) {
  const { data } = await apiClient.post("/api/interview/finish", { session_id: sessionId }, { timeout: 45000 });
  return data;
}

export async function listInterviewSessions() {
  const { data } = await apiClient.get("/api/interview/sessions");
  return data.sessions || [];
}

export async function getInterviewReport(reportId) {
  const { data } = await apiClient.get(`/api/interview/report/${encodeURIComponent(reportId)}`);
  return data;
}

export async function deleteInterviewSession(sessionId) {
  const { data } = await apiClient.delete(`/api/interview/session/${encodeURIComponent(sessionId)}`);
  return data;
}
