import apiClient from "./client";

export async function startInterview(payload) {
  const { data } = await apiClient.post("/api/interview/start", payload);
  return data;
}

export async function transcribeAudio(sessionId, questionId, blob) {
  const form = new FormData();
  form.append("session_id", sessionId);
  form.append("question_id", questionId);
  form.append("audio", blob, "answer.webm");
  const { data } = await apiClient.post("/api/interview/transcribe", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data;
}

export async function submitInterviewAnswer(payload) {
  const { data } = await apiClient.post("/api/interview/answer", payload);
  return data;
}

export async function finishInterview(sessionId) {
  const { data } = await apiClient.post("/api/interview/finish", { session_id: sessionId });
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
